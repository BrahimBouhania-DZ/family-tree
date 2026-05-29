from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.concurrency import run_in_threadpool
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional
import os
import re
import uuid
import logging

logger = logging.getLogger(__name__)

import database
import models
import schemas
import crud
import auth
from gedcom import GEDCOMExporter, GEDCOMParser
from config import settings
import tempfile
from fastapi import BackgroundTasks
from fastapi.responses import FileResponse
from pdf_generator import HeritageBookGenerator
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
try:
    import pytesseract
    # Try common Windows installation paths
    _tess_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for _p in _tess_paths:
        if os.path.exists(_p):
            pytesseract.pytesseract.tesseract_cmd = _p
            break
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

# Create database tables
models.Base.metadata.create_all(bind=database.engine)

# Run SQLite migrations dynamically to support new columns
try:
    from migrate_db import migrate_database
    migrate_database("family_tree.db")
except Exception as e:
    print(f"Migration error on startup: {e}")

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="سُلالة API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS configurations
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "font-src 'self'; "
        "img-src 'self' data: blob:; "
        "connect-src 'self'"
    )
    return response

import sys

def get_resource_path(relative_path: str) -> str:
    """الحصول على المسار المطلق للموارد، يدعم PyInstaller"""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)

STATIC_DIR = get_resource_path("static")
TEMPLATES_DIR = get_resource_path("templates")

# Ensure folders exist (for local development)
try:
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    os.makedirs(STATIC_DIR, exist_ok=True)
    os.makedirs(os.path.join(STATIC_DIR, "css"), exist_ok=True)
    os.makedirs(os.path.join(STATIC_DIR, "js"), exist_ok=True)
    os.makedirs(os.path.join(STATIC_DIR, "img"), exist_ok=True)
except Exception:
    pass

# Mount media folder to serve uploaded files
app.mount("/media", StaticFiles(directory=settings.UPLOAD_DIR), name="media")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


ALLOWED_IMAGE_TYPES = {
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
ALLOWED_DOCUMENT_TYPES = {
    ".pdf": "application/pdf",
}


def _validate_file_signature(content: bytes, content_type: str) -> bool:
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8")
    if content_type == "image/gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if content_type == "image/webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    if content_type == "application/pdf":
        return content.startswith(b"%PDF-")
    return False


async def save_upload_file(file: UploadFile, subfolder: str, allowed_types: dict[str, str]) -> str:
    file_extension = os.path.splitext(file.filename or "")[1].lower()
    expected_content_type = allowed_types.get(file_extension)
    if not expected_content_type or file.content_type != expected_content_type:
        raise HTTPException(status_code=400, detail="نوع الملف غير مسموح")

    content = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)
    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="حجم الملف أكبر من الحد المسموح")
    if not _validate_file_signature(content, expected_content_type):
        raise HTTPException(status_code=400, detail="محتوى الملف لا يطابق نوعه")

    unique_filename = f"{uuid.uuid4()}{file_extension}"
    filepath = os.path.join(settings.UPLOAD_DIR, subfolder, unique_filename)
    with open(filepath, "wb") as buffer:
        buffer.write(content)
    return f"/media/{subfolder}/{unique_filename}"


def _resolve_media_path(file_url: str) -> str:
    """
    تحويل file_url المخزّن في قاعدة البيانات إلى مسار مطلق آمن.

    يُطبّق فحص Path Traversal: يُرفض أي مسار لا يقع داخل UPLOAD_DIR.
    يرفع HTTPException 400 إذا كان المسار خارج النطاق المسموح.
    """
    relative_path = file_url.lstrip("/")
    if relative_path.startswith("media/"):
        relative_path = relative_path[6:]

    abs_upload_dir = os.path.realpath(settings.UPLOAD_DIR)
    candidate = os.path.realpath(os.path.join(settings.UPLOAD_DIR, relative_path))

    # الفحص الأمني الأساسي: المسار يجب أن يبدأ بمجلد الرفع
    if not candidate.startswith(abs_upload_dir + os.sep) and candidate != abs_upload_dir:
        raise HTTPException(
            status_code=400,
            detail="مسار الملف غير مسموح به"
        )
    return candidate


ACCESS_RANKS = {"read": 1, "write": 2, "admin": 3}


def validate_access_level(access_level: str) -> str:
    if access_level not in ACCESS_RANKS:
        raise HTTPException(status_code=400, detail="مستوى الصلاحية غير صالح")
    return access_level


def get_tree_access_level(db: Session, tree: models.FamilyTree, current_user: Optional[models.User]) -> Optional[str]:
    if current_user is None:
        return "read" if tree.privacy == "public" else None
    if tree.owner_id == current_user.id:
        return "owner"
    access = db.query(models.TreeAccess).filter(
        models.TreeAccess.tree_id == tree.id,
        models.TreeAccess.user_id == current_user.id,
    ).first()
    if access:
        return access.access_level
    if tree.privacy == "public":
        return "read"
    return None


def ensure_tree_read_access(db: Session, tree: models.FamilyTree, current_user: Optional[models.User]):
    if get_tree_access_level(db, tree, current_user):
        return
    raise HTTPException(status_code=403, detail="ليس لديك صلاحية لعرض هذه الشجرة")


def ensure_tree_write_access(db: Session, tree: models.FamilyTree, current_user: models.User):
    access_level = get_tree_access_level(db, tree, current_user)
    if access_level == "owner" or ACCESS_RANKS.get(access_level or "", 0) >= ACCESS_RANKS["write"]:
        return
    raise HTTPException(status_code=403, detail="لا تملك صلاحية تعديل هذه الشجرة")


def ensure_tree_admin_access(db: Session, tree: models.FamilyTree, current_user: models.User):
    access_level = get_tree_access_level(db, tree, current_user)
    if access_level == "owner" or access_level == "admin":
        return
    raise HTTPException(status_code=403, detail="لا تملك صلاحية إدارة مشاركة هذه الشجرة")


def ensure_tree_owner(tree: models.FamilyTree, current_user: models.User):
    if tree.owner_id == current_user.id:
        return
    raise HTTPException(status_code=403, detail="هذه العملية متاحة لمالك الشجرة فقط")


def ensure_tree_export_access(db: Session, tree: models.FamilyTree, current_user: models.User):
    access_level = get_tree_access_level(db, tree, current_user)
    if access_level == "owner" or ACCESS_RANKS.get(access_level or "", 0) >= ACCESS_RANKS["read"]:
        return
    raise HTTPException(status_code=403, detail="لا تملك صلاحية تصدير هذه الشجرة")


def ensure_tree_import_access(db: Session, tree: models.FamilyTree, current_user: models.User):
    ensure_tree_write_access(db, tree, current_user)


# --- System Health Endpoint ---

@app.get("/api/health")
def health_check(db: Session = Depends(database.get_db)):
    """نقطة فحص صحة النظام لمعرفة حالة الخادم وقاعدة البيانات."""
    health_status = {"status": "ok", "db": "ok"}
    try:
        # Simple DB query to check connection
        db.execute(text("SELECT 1"))
    except Exception as e:
        logger.error("Health check DB connection failed: %s", e)
        health_status["db"] = "error"
        health_status["status"] = "error"
        raise HTTPException(status_code=503, detail="خدمة قاعدة البيانات غير متاحة")
        
    return health_status


# --- Auth Router Endpoints ---

@app.post("/api/auth/register", response_model=schemas.UserResponse)
@limiter.limit("10/minute")
def register(request: Request, user: schemas.UserCreate, db: Session = Depends(database.get_db)):
    db_user = crud.get_user_by_email(db, user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="البريد الإلكتروني مسجل بالفعل")
    return crud.create_user(db, user)

@app.post("/api/auth/login", response_model=schemas.Token)
@limiter.limit("20/minute")
def login(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(database.get_db)):
    user = crud.get_user_by_email(db, form_data.username)
    if not user or not crud.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="البريد الإلكتروني أو كلمة المرور غير صحيحة",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = auth.create_access_token(data={"sub": user.email})
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me", response_model=schemas.UserResponse)
def get_me(current_user: models.User = Depends(auth.get_current_user)):
    return current_user


# --- Family Tree Router Endpoints ---

@app.post("/api/trees/", response_model=schemas.FamilyTreeResponse)
def create_tree(tree: schemas.FamilyTreeCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    return crud.create_family_tree(db, tree, current_user.id)

@app.get("/api/trees/", response_model=list[schemas.FamilyTreeResponse])
def get_my_trees(current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    return crud.get_user_trees(db, current_user.id)

@app.get("/api/trees/{tree_id}", response_model=schemas.FamilyTreeResponse)
def get_tree(tree_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)
    return tree

@app.put("/api/trees/{tree_id}", response_model=schemas.FamilyTreeResponse)
def update_tree(tree_id: int, tree_update: schemas.FamilyTreeUpdate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_admin_access(db, tree, current_user)
    return crud.update_family_tree(db, tree_id, tree_update)

@app.delete("/api/trees/{tree_id}")
def delete_tree(tree_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_owner(tree, current_user)
    crud.delete_family_tree(db, tree_id)
    return {"message": "تم حذف شجرة العائلة بنجاح"}


@app.post("/api/trees/{tree_id}/auto-link")
def auto_link_relationships(tree_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_write_access(db, tree, current_user)
    
    from auto_link import auto_link_tree
    try:
        linked_count = auto_link_tree(db, tree_id)
        return {"message": f"تم بنجاح الربط التلقائي الذكي لـ ({linked_count}) علاقة قرابة جديدة", "linked_count": linked_count}
    except Exception as e:
        logger.error(f"Auto-link failed for tree {tree_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="حدث خطأ أثناء الربط التلقائي")



@app.get("/api/trees/{tree_id}/access", response_model=list[schemas.TreeAccessResponse])
def list_tree_access(tree_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_admin_access(db, tree, current_user)
    return db.query(models.TreeAccess).filter(models.TreeAccess.tree_id == tree_id).all()


@app.post("/api/trees/{tree_id}/access", response_model=schemas.TreeAccessResponse)
def grant_tree_access(
    tree_id: int,
    access_request: schemas.TreeAccessCreate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_admin_access(db, tree, current_user)
    access_level = validate_access_level(access_request.access_level)

    target_user = crud.get_user_by_email(db, access_request.email)
    if not target_user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")
    if target_user.id == tree.owner_id:
        raise HTTPException(status_code=400, detail="مالك الشجرة يملك الصلاحيات بالفعل")

    access = db.query(models.TreeAccess).filter(
        models.TreeAccess.tree_id == tree_id,
        models.TreeAccess.user_id == target_user.id,
    ).first()
    if access:
        access.access_level = access_level
    else:
        access = models.TreeAccess(tree_id=tree_id, user_id=target_user.id, access_level=access_level)
        db.add(access)
    db.commit()
    db.refresh(access)
    return access


@app.put("/api/trees/{tree_id}/access/{user_id}", response_model=schemas.TreeAccessResponse)
def update_tree_access(
    tree_id: int,
    user_id: int,
    access_update: schemas.TreeAccessUpdate,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_admin_access(db, tree, current_user)
    access_level = validate_access_level(access_update.access_level)

    access = db.query(models.TreeAccess).filter(
        models.TreeAccess.tree_id == tree_id,
        models.TreeAccess.user_id == user_id,
    ).first()
    if not access:
        raise HTTPException(status_code=404, detail="الصلاحية غير موجودة")
    access.access_level = access_level
    db.commit()
    db.refresh(access)
    return access


@app.delete("/api/trees/{tree_id}/access/{user_id}")
def revoke_tree_access(
    tree_id: int,
    user_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_admin_access(db, tree, current_user)

    access = db.query(models.TreeAccess).filter(
        models.TreeAccess.tree_id == tree_id,
        models.TreeAccess.user_id == user_id,
    ).first()
    if not access:
        raise HTTPException(status_code=404, detail="الصلاحية غير موجودة")
    db.delete(access)
    db.commit()
    return {"message": "تم إلغاء صلاحية المشاركة بنجاح"}



@app.get("/api/trees/{tree_id}/graph", response_model=schemas.FamilyTreeGraphResponse)
def get_tree_graph(
    tree_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)
    return crud.get_family_tree_graph(db, tree_id)

@app.get("/api/trees/{tree_id}/stats")
def get_tree_stats(
    tree_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)
    
    people = db.query(models.Person).filter(models.Person.tree_id == tree_id).all()
    total_people = len(people)
    males = sum(1 for p in people if p.gender == 'male')
    females = sum(1 for p in people if p.gender == 'female')
    
    # Calculate average age of living people with valid birth years
    import datetime
    current_year = datetime.datetime.now().year
    total_age = 0
    age_count = 0
    tribes = {}
    
    for p in people:
        if p.tribe:
            tribes[p.tribe] = tribes.get(p.tribe, 0) + 1
            
        if not p.death_date and p.birth_date:
            # Extract 4 digit year
            match = re.search(r'\b(18|19|20)\d{2}\b', p.birth_date)
            if match:
                birth_year = int(match.group(0))
                age = current_year - birth_year
                if 0 <= age <= 120:
                    total_age += age
                    age_count += 1
                    
    avg_age = round(total_age / age_count) if age_count > 0 else 0
    top_tribes = sorted([{"name": k, "count": v} for k, v in tribes.items()], key=lambda x: x["count"], reverse=True)[:5]
    
    return {
        "total_people": total_people,
        "males": males,
        "females": females,
        "average_age": avg_age,
        "top_tribes": top_tribes
    }


# --- Person Router Endpoints ---

@app.get("/api/trees/{tree_id}/person/{person_id}/report")
def generate_person_report(
    tree_id: int,
    person_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)
    
    person = crud.get_person(db, person_id)
    if not person or person.tree_id != tree_id:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
        
    # Get all nodes and edges to extract a subgraph
    graph = crud.get_family_tree_graph(db, tree_id)
    
    # Filter to only the person, their spouses, parents, and children
    related_ids = {person_id}
    for e in graph["edges"]:
        if e["source"] == person_id:
            related_ids.add(e["target"])
        elif e["target"] == person_id:
            related_ids.add(e["source"])
            
    filtered_people = [p for p in graph["nodes"] if p["id"] in related_ids]
    filtered_edges = [e for e in graph["edges"] if e["source"] in related_ids and e["target"] in related_ids]
    
    # Generate PDF
    output_filename = f"report_{tree_id}_{person_id}_{uuid.uuid4().hex[:8]}.pdf"
    output_path = os.path.join(tempfile.gettempdir(), output_filename)
    
    generator = HeritageBookGenerator(
        tree_name=f"تقرير عائلة: {person.first_name} {person.last_name}",
        people=filtered_people,
        relationships=[
            {"person1_id": e["source"], "person2_id": e["target"], "type": e["type"]} 
            for e in filtered_edges
        ]
    )
    generator.generate_pdf(output_path)
    
    return FileResponse(
        path=output_path,
        media_type="application/pdf",
        filename=f"Family_Report_{person.first_name}_{person.last_name}.pdf"
    )

@app.post("/api/people/{tree_id}", response_model=schemas.PersonResponse)
def add_person(tree_id: int, person: schemas.PersonCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_write_access(db, tree, current_user)
    return crud.create_person(db, person, tree_id)


@app.get("/api/trees/{tree_id}/people/search", response_model=schemas.PeopleSearchResponse)
def search_people(
    tree_id: int,
    q: Optional[str] = "",
    gender: Optional[str] = None,
    tribe: Optional[str] = None,
    clan: Optional[str] = None,
    family: Optional[str] = None,
    limit: int = 50,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)

    query = q.strip() if q else ""
    if not query and not tribe and not clan and not family and not gender:
        raise HTTPException(status_code=400, detail="يجب إدخال معيار بحث واحد على الأقل")
        
    if gender is not None and gender not in ("male", "female"):
        raise HTTPException(status_code=400, detail="قيمة الجنس غير صالحة")

    limit = max(1, min(limit, 100))
    
    db_query = db.query(models.Person).filter(models.Person.tree_id == tree_id)
    
    if query:
        search_term = f"%{query}%"
        db_query = db_query.filter(
            (models.Person.first_name.ilike(search_term))
            | (models.Person.last_name.ilike(search_term))
            | (models.Person.occupation.ilike(search_term))
            | (models.Person.birth_place.ilike(search_term))
        )
        
    if gender:
        db_query = db_query.filter(models.Person.gender == gender)
        
    if tribe:
        db_query = db_query.filter(models.Person.tribe.ilike(f"%{tribe.strip()}%"))
        
    if clan:
        db_query = db_query.filter(models.Person.clan.ilike(f"%{clan.strip()}%"))
        
    if family:
        db_query = db_query.filter(
            (models.Person.big_family.ilike(f"%{family.strip()}%")) |
            (models.Person.small_family.ilike(f"%{family.strip()}%"))
        )

    results = db_query.order_by(models.Person.first_name, models.Person.last_name).limit(limit).all()
    return {
        "results": results,
        "total": len(results),
        "query": query,
    }

@app.get("/api/people/{person_id}", response_model=schemas.PersonResponse)
def get_person_profile(
    person_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_read_access(db, tree, current_user)
    return person

@app.put("/api/people/{person_id}", response_model=schemas.PersonResponse)
def update_person_profile(person_id: int, person_update: schemas.PersonUpdate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)
    return crud.update_person(db, person_id, person_update)

@app.delete("/api/people/{person_id}")
def remove_person(person_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)
    
    media_list = crud.get_person_media(db, person_id)
    avatar_url = person.avatar

    crud.delete_person(db, person_id)

    # Clean up physical files
    for m in media_list:
        try:
            fp = _resolve_media_path(m.file_url)
            if os.path.exists(fp):
                os.remove(fp)
        except Exception:
            pass
            
    if avatar_url:
        try:
            fp = _resolve_media_path(avatar_url)
            if os.path.exists(fp):
                os.remove(fp)
        except Exception:
            pass
            
    return {"message": "تم حذف الشخص بنجاح"}

@app.post("/api/people/{person_id}/avatar", response_model=schemas.PersonResponse)
async def upload_person_avatar(
    person_id: int, 
    file: UploadFile = File(...), 
    current_user: models.User = Depends(auth.get_current_user), 
    db: Session = Depends(database.get_db)
):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)
    
    avatar_url = await save_upload_file(file, "avatars", ALLOWED_IMAGE_TYPES)
    person_update = schemas.PersonUpdate(avatar=avatar_url)
    return crud.update_person(db, person_id, person_update)


# --- Relationship Router Endpoints ---

@app.post("/api/relationships/", response_model=schemas.RelationshipResponse)
def add_relationship(rel: schemas.RelationshipCreate, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    p1 = crud.get_person(db, rel.person1_id)
    p2 = crud.get_person(db, rel.person2_id)
    if not p1 or not p2 or p1.tree_id != p2.tree_id:
        raise HTTPException(status_code=404, detail="الأشخاص غير موجودين في نفس الشجرة")
    tree = crud.get_family_tree(db, p1.tree_id)
    ensure_tree_write_access(db, tree, current_user)
    try:
        return crud.create_relationship(db, rel)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/relationships/{rel_id}")
def remove_relationship(rel_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    rel = crud.get_relationship(db, rel_id)
    if not rel:
        raise HTTPException(status_code=404, detail="العلاقة غير موجودة")
    
    p = crud.get_person(db, rel.person1_id)
    tree = crud.get_family_tree(db, p.tree_id)
    ensure_tree_write_access(db, tree, current_user)
        
    crud.delete_relationship(db, rel_id)
    return {"message": "تم حذف العلاقة بنجاح"}

@app.get("/api/relationships/calculate", response_model=schemas.RelationshipPathResponse)
def calculate_relation(
    p1_id: int,
    p2_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    p1 = crud.get_person(db, p1_id)
    p2 = crud.get_person(db, p2_id)
    if not p1 or not p2 or p1.tree_id != p2.tree_id:
        raise HTTPException(status_code=404, detail="الأشخاص غير موجودين في نفس الشجرة")
    tree = crud.get_family_tree(db, p1.tree_id)
    ensure_tree_read_access(db, tree, current_user)
    res = crud.calculate_relationship(db, p1_id, p2_id)
    return schemas.RelationshipPathResponse(
        path_arabic=res["path_arabic"],
        path_english=res["path_english"],
        distance=res["distance"]
    )


def extract_year(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = re.search(r"\d{3,4}", value)
    if not match:
        return None
    return int(match.group(0))


@app.get("/api/trees/{tree_id}/quality", response_model=schemas.TreeQualityResponse)
def get_tree_quality(
    tree_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)

    people = crud.get_people_by_tree(db, tree_id)
    people_ids = [person.id for person in people]
    relationships = []
    if people_ids:
        relationships = db.query(models.Relationship).filter(
            models.Relationship.person1_id.in_(people_ids),
            models.Relationship.person2_id.in_(people_ids),
        ).all()

    issues = []
    rels_by_person: dict[int, list[models.Relationship]] = {person.id: [] for person in people}
    parent_counts: dict[int, int] = {person.id: 0 for person in people}
    people_by_id = {person.id: person for person in people}

    for rel in relationships:
        rels_by_person.setdefault(rel.person1_id, []).append(rel)
        rels_by_person.setdefault(rel.person2_id, []).append(rel)
        if rel.relationship_type == "parent":
            parent_counts[rel.person2_id] = parent_counts.get(rel.person2_id, 0) + 1
        if rel.person1_id == rel.person2_id:
            issues.append({
                "code": "self_relationship",
                "severity": "error",
                "message": "توجد علاقة تربط الشخص بنفسه",
                "relationship_id": rel.id,
            })

    for person in people:
        birth_year = extract_year(person.birth_date)
        death_year = extract_year(person.death_date)

        if not rels_by_person.get(person.id):
            issues.append({
                "code": "isolated_person",
                "severity": "warning",
                "message": "هذا الشخص غير مرتبط بأي علاقة في الشجرة",
                "person_id": person.id,
            })
        if parent_counts.get(person.id, 0) == 0:
            issues.append({
                "code": "missing_parents",
                "severity": "info",
                "message": "لا توجد بيانات والدين لهذا الشخص",
                "person_id": person.id,
            })
        if birth_year and death_year and death_year < birth_year:
            issues.append({
                "code": "death_before_birth",
                "severity": "error",
                "message": "تاريخ الوفاة أقدم من تاريخ الميلاد",
                "person_id": person.id,
            })

    for rel in relationships:
        if rel.relationship_type != "parent":
            continue
        parent = people_by_id.get(rel.person1_id)
        child = people_by_id.get(rel.person2_id)
        if not parent or not child:
            continue
        parent_birth_year = extract_year(parent.birth_date)
        child_birth_year = extract_year(child.birth_date)
        if parent_birth_year and child_birth_year and child_birth_year - parent_birth_year < 12:
            issues.append({
                "code": "parent_too_young",
                "severity": "warning",
                "message": "فرق العمر بين الوالد والابن أقل من 12 سنة",
                "person_id": child.id,
                "relationship_id": rel.id,
            })

    summary: dict[str, int] = {}
    for issue in issues:
        severity = issue["severity"]
        summary[severity] = summary.get(severity, 0) + 1

    return {
        "tree_id": tree_id,
        "issues": issues,
        "summary": summary,
    }


# --- Media Router Endpoints ---

@app.post("/api/media/{person_id}", response_model=schemas.MediaResponse)
async def upload_document(
    person_id: int,
    media_type: str = Form(...),  # "image" or "document"
    title: str = Form(...),
    file: UploadFile = File(...),
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db)
):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)

    if media_type == "image":
        file_url = await save_upload_file(file, "avatars", ALLOWED_IMAGE_TYPES)
    elif media_type == "document":
        file_url = await save_upload_file(file, "documents", ALLOWED_DOCUMENT_TYPES)
    else:
        raise HTTPException(status_code=400, detail="نوع الوسائط غير مسموح")
    
    media_create = schemas.MediaCreate(
        person_id=person_id,
        media_type=media_type,
        title=title,
        file_url=file_url
    )
    return crud.create_media(db, media_create)

@app.get("/api/media/{person_id}", response_model=list[schemas.MediaResponse])
def get_media_gallery(
    person_id: int,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    person = crud.get_person(db, person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_read_access(db, tree, current_user)
    return crud.get_person_media(db, person_id)

@app.delete("/api/media/{media_id}")
def delete_document(media_id: int, current_user: models.User = Depends(auth.get_current_user), db: Session = Depends(database.get_db)):
    # Fetch media to verify owner
    media = db.query(models.Media).filter(models.Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
        
    p = crud.get_person(db, media.person_id)
    tree = crud.get_family_tree(db, p.tree_id)
    ensure_tree_write_access(db, tree, current_user)
        
    try:
        file_path = _resolve_media_path(media.file_url)
    except Exception:
        file_path = None
        
    crud.delete_media(db, media_id)
    
    if file_path and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            logger.warning("Failed to delete physical file %s: %s", file_path, e)
            
    return {"message": "تم حذف الملف بنجاح"}


@app.post("/api/media/{media_id}/enhance", response_model=schemas.MediaResponse)
@limiter.limit("5/minute")
async def enhance_photo(
    request: Request,
    media_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db)
):
    media = db.query(models.Media).filter(models.Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="الملف غير موجود")
    
    person = crud.get_person(db, media.person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)
    
    if media.media_type != "image":
        raise HTTPException(status_code=400, detail="يمكن فقط ترميم الصور")

    file_path = _resolve_media_path(media.file_url)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="ملف الصورة غير موجود على القرص")
        
    def process_image(img_path: str) -> str:
        enhanced_img = None
        try:
            from ai_image_enhancer import ImageColorizerONNX, ONNX_AVAILABLE
            if ONNX_AVAILABLE:
                colorizer = ImageColorizerONNX()
                with Image.open(img_path) as img:
                    enhanced_img = colorizer.colorize(img, render_factor=35)
        except Exception as e:
            logger.warning(f"AI enhancer failed, falling back to PIL: {e}")
            pass
            
        if enhanced_img is None:
            with Image.open(img_path) as img:
                if img.mode != "RGB":
                    img = img.convert("RGB")
                
                # Autocontrast to restore dynamic range
                img = ImageOps.autocontrast(img, cutoff=2)
                
                # Enhance Sharpness
                sharpness_enhancer = ImageEnhance.Sharpness(img)
                img = sharpness_enhancer.enhance(1.6)
                
                # Enhance Contrast
                contrast_enhancer = ImageEnhance.Contrast(img)
                img = contrast_enhancer.enhance(1.25)
                
                # Color Colorization/Tuning
                stat = img.convert("L").getextrema()
                is_grayscale = (stat[0] == stat[1]) or (ImageOps.grayscale(img).difference(img).getbbox() is None)
                
                if is_grayscale:
                    sepia_img = ImageOps.colorize(ImageOps.grayscale(img), "#2e1a05", "#dfd0b8")
                    img = Image.blend(img, sepia_img, 0.7)
                else:
                    color_enhancer = ImageEnhance.Color(img)
                    img = color_enhancer.enhance(1.35)
                
                enhanced_img = img.filter(ImageFilter.DETAIL)
                
        # Save the enhanced file with unique name
        dir_name = os.path.dirname(img_path)
        file_extension = os.path.splitext(img_path)[1]
        unique_filename = f"{uuid.uuid4()}_enhanced{file_extension}"
        new_file_path = os.path.join(dir_name, unique_filename)
        enhanced_img.save(new_file_path)
        
        subfolder = os.path.basename(dir_name)
        return f"/media/{subfolder}/{unique_filename}"

    try:
        new_file_url = await run_in_threadpool(process_image, file_path)
    except Exception as e:
        logger.error("enhance_photo failed for media_id=%s: %s", media_id, e, exc_info=True)
        raise HTTPException(status_code=500, detail="حدث خطأ أثناء معالجة الصورة. يُرجى المحاولة لاحقاً.")

    orig_title = media.title or "صورة"
    enhanced_title = f"{orig_title} (مُرممة بالذكاء الاصطناعي)"
    
    media_create = schemas.MediaCreate(
        person_id=media.person_id,
        media_type="image",
        title=enhanced_title,
        file_url=new_file_url
    )
    return crud.create_media(db, media_create)


# --- OCR Endpoint ---

@app.post("/api/media/{media_id}/ocr")
async def extract_text_from_media(
    media_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db)
):
    """
    استخراج النصوص من صورة أو وثيقة باستخدام Tesseract OCR (أوفلاين بالكامل).
    يدعم اللغة العربية والإنجليزية والمختلطة.
    """
    if not TESSERACT_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="محرك OCR غير مثبت على هذا الجهاز. الرجاء تثبيت Tesseract OCR ثم إعادة تشغيل التطبيق."
        )

    media = db.query(models.Media).filter(models.Media.id == media_id).first()
    if not media:
        raise HTTPException(status_code=404, detail="الملف غير موجود")

    person = crud.get_person(db, media.person_id)
    if not person:
        raise HTTPException(status_code=404, detail="الشخص غير موجود")
    tree = crud.get_family_tree(db, person.tree_id)
    ensure_tree_write_access(db, tree, current_user)

    # بناء المسار المطلق مع فحص Path Traversal
    file_path = _resolve_media_path(media.file_url)

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="ملف الصورة غير موجود على القرص")

    def run_ocr(img_path: str):
        with Image.open(img_path) as img:
            # Convert to RGB/L for processing
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")

            # --- Preprocessing for better OCR accuracy ---
            # 1. Convert to grayscale
            gray = img.convert("L")

            # 2. Autocontrast to boost contrast
            gray = ImageOps.autocontrast(gray, cutoff=2)

            # 3. Scale up if image is small (OCR works better on larger images)
            w, h = gray.size
            if w < 1000:
                scale = max(2, int(1000 / w))
                gray = gray.resize((w * scale, h * scale), Image.LANCZOS)

            # 4. Sharpen
            sharpener = ImageEnhance.Sharpness(gray)
            gray = sharpener.enhance(2.0)

            # --- Run OCR with Arabic + English language pack ---
            # Try Arabic first, fall back to English if Arabic pack missing
            try:
                lang_config = "ara+eng"
                raw_text = pytesseract.image_to_string(
                    gray,
                    lang=lang_config,
                    config="--psm 3 --oem 3"
                )
                language_used = "ara+eng"
            except pytesseract.pytesseract.TesseractError:
                try:
                    raw_text = pytesseract.image_to_string(gray, lang="eng", config="--psm 3 --oem 3")
                    language_used = "eng"
                except Exception as e2:
                    raise RuntimeError(f"فشل محرك OCR: {str(e2)}")

            # Clean up extracted text
            cleaned_text = raw_text.strip()

            # Estimate confidence via data output
            try:
                ocr_data = pytesseract.image_to_data(
                    gray,
                    lang=language_used,
                    config="--psm 3 --oem 3",
                    output_type=pytesseract.Output.DICT
                )
                confidences = [int(c) for c in ocr_data["conf"] if str(c).lstrip("-").isdigit() and int(c) >= 0]
                avg_confidence = round(sum(confidences) / len(confidences)) if confidences else 0
            except Exception:
                avg_confidence = -1

            word_count = len(cleaned_text.split()) if cleaned_text else 0
            
            return cleaned_text, language_used, avg_confidence, word_count

    try:
        cleaned_text, language_used, avg_confidence, word_count = await run_in_threadpool(run_ocr, file_path)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("OCR failed for media_id=%s: %s", media_id, e, exc_info=True)
        raise HTTPException(status_code=500, detail="حدث خطأ أثناء تحليل الملف. يُرجى التأكد من صحة الصورة والمحاولة لاحقاً.")

    return {
        "media_id": media_id,
        "extracted_text": cleaned_text,
        "language": language_used,
        "confidence": avg_confidence,
        "word_count": word_count,
        "has_text": len(cleaned_text) > 5,
    }




@app.get("/api/gedcom/export/{tree_id}", response_model=schemas.GEDCOMExportResponse)
def export_gedcom(
    tree_id: int,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_export_access(db, tree, current_user)

    people = [
        {
            "id": person.id,
            "first_name": person.first_name,
            "last_name": person.last_name,
            "gender": person.gender,
            "birth_date": person.birth_date,
            "birth_place": person.birth_place,
            "death_date": person.death_date,
            "death_place": person.death_place,
            "occupation": person.occupation,
            "education": person.education,
            "biography": person.biography,
        }
        for person in crud.get_people_by_tree(db, tree_id)
    ]

    people_ids = [person["id"] for person in people]
    relationships = []
    if people_ids:
        relationships = [
            {
                "person1_id": rel.person1_id,
                "person2_id": rel.person2_id,
                "type": rel.relationship_type,
                "subtype": rel.subtype,
                "start_date": rel.start_date,
                "end_date": rel.end_date,
            }
            for rel in db.query(models.Relationship).filter(
                models.Relationship.person1_id.in_(people_ids),
                models.Relationship.person2_id.in_(people_ids),
            ).all()
        ]

    content = GEDCOMExporter.export_tree(tree.name, people, relationships)
    safe_name = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in tree.name).strip("_")
    return {
        "content": content,
        "filename": f"{safe_name or 'family_tree'}.ged",
    }


@app.get("/api/trees/{tree_id}/export-pdf")
def export_tree_pdf(
    tree_id: int,
    background_tasks: BackgroundTasks,
    current_user: Optional[models.User] = Depends(auth.get_optional_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_read_access(db, tree, current_user)

    people_models = crud.get_people_by_tree(db, tree_id)
    people = [
        {
            "id": p.id,
            "first_name": p.first_name,
            "last_name": p.last_name,
            "gender": p.gender,
            "birth_date": p.birth_date,
            "birth_place": p.birth_place,
            "death_date": p.death_date,
            "death_place": p.death_place,
            "occupation": p.occupation,
            "education": p.education,
            "biography": p.biography,
            "tribe": p.tribe,
            "clan": p.clan,
            "big_family": p.big_family,
            "small_family": p.small_family,
        }
        for p in people_models
    ]

    people_ids = [p["id"] for p in people]
    relationships = []
    if people_ids:
        relationships = [
            {
                "person1_id": rel.person1_id,
                "person2_id": rel.person2_id,
                "type": rel.relationship_type,
                "subtype": rel.subtype,
                "start_date": rel.start_date,
                "end_date": rel.end_date,
            }
            for rel in db.query(models.Relationship).filter(
                models.Relationship.person1_id.in_(people_ids),
                models.Relationship.person2_id.in_(people_ids),
            ).all()
        ]

    fd, temp_path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)

    try:
        generator = HeritageBookGenerator(tree.name, people, relationships)
        generator.generate_pdf(temp_path)

        safe_name = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in tree.name).strip("_")
        filename = f"{safe_name or 'family_book'}.pdf"

        def cleanup_temp_file(path: str):
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass

        background_tasks.add_task(cleanup_temp_file, temp_path)

        return FileResponse(
            path=temp_path,
            media_type="application/pdf",
            filename=filename,
        )
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(status_code=500, detail=f"حدث خطأ أثناء توليد ملف PDF: {str(e)}")


@app.post("/api/gedcom/import/{tree_id}", response_model=schemas.GEDCOMImportResponse)
def import_gedcom(
    tree_id: int,
    payload: schemas.GEDCOMImportRequest,
    current_user: models.User = Depends(auth.get_current_user),
    db: Session = Depends(database.get_db),
):
    tree = crud.get_family_tree(db, tree_id)
    if not tree:
        raise HTTPException(status_code=404, detail="الشجرة غير موجودة")
    ensure_tree_import_access(db, tree, current_user)

    parser = GEDCOMParser()
    success, message = parser.parse_file(payload.content)
    if not success:
        raise HTTPException(status_code=400, detail=f"خطأ في تحليل GEDCOM: {message}")

    xref_to_person_id: dict[str, int] = {}
    imported_relationships = 0
    errors: list[str] = []

    try:
        for xref, gedcom_person in parser.people.items():
            person_create = schemas.PersonCreate(
                first_name=gedcom_person.first_name or "غير معروف",
                last_name=gedcom_person.last_name or "",
                gender=gedcom_person.gender or "male",
                birth_date=gedcom_person.birth_date or None,
                birth_place=gedcom_person.birth_place or None,
                death_date=gedcom_person.death_date or None,
                death_place=gedcom_person.death_place or None,
                occupation=gedcom_person.occupation or None,
                biography=gedcom_person.notes.strip() or None,
                tribe=gedcom_person.tribe or None,
                clan=gedcom_person.clan or None,
                big_family=gedcom_person.big_family or None,
                small_family=gedcom_person.small_family or None,
                father_name=gedcom_person.father_name or None,
                mother_name=gedcom_person.mother_name or None,
                spouses_names=gedcom_person.spouses_names or None,
                marital_status=gedcom_person.marital_status or None,
            )
            db_person = crud.create_person(db, person_create, tree_id)
            xref_to_person_id[xref] = db_person.id

        for family in parser.families.values():
            husband_id = xref_to_person_id.get(family.husband_ref)
            wife_id = xref_to_person_id.get(family.wife_ref)

            if husband_id and wife_id:
                try:
                    crud.create_relationship(
                        db,
                        schemas.RelationshipCreate(
                            person1_id=husband_id,
                            person2_id=wife_id,
                            relationship_type="spouse",
                        ),
                    )
                    imported_relationships += 1
                except ValueError as exc:
                    errors.append(str(exc))

            for child_ref in family.children_refs:
                child_id = xref_to_person_id.get(child_ref)
                if not child_id:
                    continue

                for parent_id in (husband_id, wife_id):
                    if not parent_id:
                        continue
                    try:
                        crud.create_relationship(
                            db,
                            schemas.RelationshipCreate(
                                person1_id=parent_id,
                                person2_id=child_id,
                                relationship_type="parent",
                                subtype="biological",
                            ),
                        )
                        imported_relationships += 1
                    except ValueError as exc:
                        errors.append(str(exc))
    except Exception:
        db.rollback()
        raise

    return {
        "success": True,
        "imported_people": len(xref_to_person_id),
        "imported_relationships": imported_relationships,
        "errors": errors,
        "message": f"تم استيراد {len(xref_to_person_id)} فرد و {imported_relationships} علاقة",
    }


# --- Page Routing ---

@app.get("/", response_class=HTMLResponse)
def index():
    index_path = os.path.join(TEMPLATES_DIR, "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>تطبيق شجرة العائلة</h1><p>الصفحة الرئيسية غير متوفرة بعد.</p>", status_code=404)
