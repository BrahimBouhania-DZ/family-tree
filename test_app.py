import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database import Base, get_db
from main import app
import models
import crud
import schemas
import os
import uuid

# Setup test SQLite database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_family_tree.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Override get_db dependency in FastAPI app
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

@pytest.fixture(autouse=True, scope="module")
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    import os
    if os.path.exists("test_family_tree.db"):
        os.remove("test_family_tree.db")

def test_user_flow():
    # 1. Register User
    reg_data = {"email": "test@example.com", "name": "أحمد عبدالله", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text
    assert res.json()["email"] == "test@example.com"
    
    # 2. Login
    login_data = {"username": "test@example.com", "password": "securepassword123"}
    res = client.post("/api/api/auth/login" if "/api/auth/login" not in [r.path for r in app.routes] else "/api/auth/login", data=login_data)
    # Note: oauth2 form matches tokenUrl in main
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    
    # Auth headers
    headers = {"Authorization": f"Bearer {token}"}
    
    # 3. Create Tree
    tree_data = {"name": "شجرة عائلة آل زايد", "privacy": "private"}
    res = client.post("/api/trees/", json=tree_data, headers=headers)
    assert res.status_code == 200
    tree_id = res.json()["id"]
    
    # 4. Add People
    # Person 1 (Father)
    p1 = client.post(f"/api/people/{tree_id}", json={"first_name": "سليمان", "last_name": "زايد", "gender": "male", "birth_date": "1950"}, headers=headers).json()
    # Person 2 (Mother)
    p2 = client.post(f"/api/people/{tree_id}", json={"first_name": "فاطمة", "last_name": "حسن", "gender": "female", "birth_date": "1955"}, headers=headers).json()
    # Person 3 (Child - Son)
    p3 = client.post(f"/api/people/{tree_id}", json={"first_name": "عبد الله", "last_name": "سليمان", "gender": "male", "birth_date": "1980"}, headers=headers).json()
    # Person 4 (Child - Daughter)
    p4 = client.post(f"/api/people/{tree_id}", json={"first_name": "سارة", "last_name": "سليمان", "gender": "female", "birth_date": "1985"}, headers=headers).json()

    # 5. Add Spouses
    rel_spouse = client.post("/api/relationships/", json={"person1_id": p1["id"], "person2_id": p2["id"], "relationship_type": "spouse"}, headers=headers)
    assert rel_spouse.status_code == 200

    # 6. Add Parent-Child relationships
    rel_child1 = client.post("/api/relationships/", json={"person1_id": p1["id"], "person2_id": p3["id"], "relationship_type": "parent"}, headers=headers)
    assert rel_child1.status_code == 200
    rel_child2 = client.post("/api/relationships/", json={"person1_id": p1["id"], "person2_id": p4["id"], "relationship_type": "parent"}, headers=headers)
    assert rel_child2.status_code == 200

    # 7. Test Circular validation (make son p3 a parent of his father p1) -> Should fail
    rel_fail = client.post("/api/relationships/", json={"person1_id": p3["id"], "person2_id": p1["id"], "relationship_type": "parent"}, headers=headers)
    assert rel_fail.status_code == 400
    assert "لا يمكن للوالد أن يكون من نسل ابنه" in rel_fail.json()["detail"]

    # 8. Test self relation -> Should fail
    rel_self = client.post("/api/relationships/", json={"person1_id": p1["id"], "person2_id": p1["id"], "relationship_type": "spouse"}, headers=headers)
    assert rel_self.status_code == 400

    # 9. Test Relationship calculation
    # P1 (Father) and P3 (Son)
    calc_res = client.get(f"/api/relationships/calculate?p1_id={p1['id']}&p2_id={p3['id']}", headers=headers).json()
    assert calc_res["path_arabic"] == "ابن"
    
    # P3 (Son) and P4 (Daughter) -> Siblings (Brother/Sister)
    calc_res2 = client.get(f"/api/relationships/calculate?p1_id={p3['id']}&p2_id={p4['id']}", headers=headers).json()
    assert calc_res2["path_arabic"] == "أخت"

    print("\nAll automated API tests passed perfectly!")


def test_private_tree_read_access_requires_owner_token():
    reg_data = {"email": "privacy@example.com", "name": "مالك الشجرة", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "privacy@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    res = client.post("/api/trees/", json={"name": "شجرة خاصة", "privacy": "private"}, headers=headers)
    assert res.status_code == 200, res.text
    tree_id = res.json()["id"]

    person_res = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "سالم", "last_name": "العائلة", "gender": "male"},
        headers=headers,
    )
    assert person_res.status_code == 200, person_res.text
    person_id = person_res.json()["id"]

    assert client.get(f"/api/trees/{tree_id}/graph").status_code == 403
    assert client.get(f"/api/people/{person_id}").status_code == 403
    assert client.get(f"/api/media/{person_id}").status_code == 403

    assert client.get(f"/api/trees/{tree_id}/graph", headers=headers).status_code == 200
    assert client.get(f"/api/people/{person_id}", headers=headers).status_code == 200
    assert client.get(f"/api/media/{person_id}", headers=headers).status_code == 200


def test_public_tree_read_access_without_token():
    reg_data = {"email": "public@example.com", "name": "مالك عام", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "public@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    res = client.post("/api/trees/", json={"name": "شجرة عامة", "privacy": "public"}, headers=headers)
    assert res.status_code == 200, res.text
    tree_id = res.json()["id"]

    person_res = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "نور", "last_name": "العائلة", "gender": "female"},
        headers=headers,
    )
    assert person_res.status_code == 200, person_res.text
    person_id = person_res.json()["id"]

    assert client.get(f"/api/trees/{tree_id}/graph").status_code == 200
    assert client.get(f"/api/people/{person_id}").status_code == 200
    assert client.get(f"/api/media/{person_id}").status_code == 200


def test_gedcom_export_and_import():
    reg_data = {"email": "gedcom@example.com", "name": "مالك GEDCOM", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "gedcom@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    source_tree = client.post("/api/trees/", json={"name": "مصدر GEDCOM", "privacy": "private"}, headers=headers).json()
    source_tree_id = source_tree["id"]

    father = client.post(
        f"/api/people/{source_tree_id}",
        json={"first_name": "زيد", "last_name": "العائلة", "gender": "male", "birth_date": "1950"},
        headers=headers,
    ).json()
    mother = client.post(
        f"/api/people/{source_tree_id}",
        json={"first_name": "هند", "last_name": "العائلة", "gender": "female", "birth_date": "1955"},
        headers=headers,
    ).json()
    child = client.post(
        f"/api/people/{source_tree_id}",
        json={"first_name": "عمر", "last_name": "العائلة", "gender": "male", "birth_date": "1980"},
        headers=headers,
    ).json()

    assert client.post(
        "/api/relationships/",
        json={"person1_id": father["id"], "person2_id": mother["id"], "relationship_type": "spouse"},
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/relationships/",
        json={"person1_id": father["id"], "person2_id": child["id"], "relationship_type": "parent"},
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/api/relationships/",
        json={"person1_id": mother["id"], "person2_id": child["id"], "relationship_type": "parent"},
        headers=headers,
    ).status_code == 200

    export_res = client.get(f"/api/gedcom/export/{source_tree_id}", headers=headers)
    assert export_res.status_code == 200, export_res.text
    exported = export_res.json()
    assert exported["filename"].endswith(".ged")
    assert "0 HEAD" in exported["content"]
    assert "0 TRLR" in exported["content"]
    assert "1 NAME زيد /العائلة/" in exported["content"]

    target_tree = client.post("/api/trees/", json={"name": "هدف GEDCOM", "privacy": "private"}, headers=headers).json()
    import_res = client.post(
        f"/api/gedcom/import/{target_tree['id']}",
        json={"content": exported["content"]},
        headers=headers,
    )
    assert import_res.status_code == 200, import_res.text
    imported = import_res.json()
    assert imported["imported_people"] == 3
    assert imported["imported_relationships"] >= 3

    graph_res = client.get(f"/api/trees/{target_tree['id']}/graph", headers=headers)
    assert graph_res.status_code == 200, graph_res.text
    graph = graph_res.json()
    assert len(graph["nodes"]) == 3
    assert any(edge["type"] == "spouse" for edge in graph["edges"])
    assert sum(1 for edge in graph["edges"] if edge["type"] == "parent") >= 2


def test_people_search_respects_tree_privacy_and_filters():
    reg_data = {"email": "search@example.com", "name": "باحث", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "search@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    tree = client.post("/api/trees/", json={"name": "بحث خاص", "privacy": "private"}, headers=headers).json()
    tree_id = tree["id"]

    client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "ليلى", "last_name": "الخطيب", "gender": "female", "occupation": "طبيبة"},
        headers=headers,
    )
    client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "لؤي", "last_name": "الخطيب", "gender": "male", "occupation": "مهندس"},
        headers=headers,
    )

    assert client.get(f"/api/trees/{tree_id}/people/search?q=الخطيب").status_code == 403

    res = client.get(f"/api/trees/{tree_id}/people/search?q=الخطيب", headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["total"] == 2

    res = client.get(f"/api/trees/{tree_id}/people/search?q=الخطيب&gender=female", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["total"] == 1
    assert data["results"][0]["first_name"] == "ليلى"


def test_tree_quality_reports_common_data_issues():
    reg_data = {"email": "quality@example.com", "name": "مدقق", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "quality@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    tree = client.post("/api/trees/", json={"name": "جودة البيانات", "privacy": "private"}, headers=headers).json()
    tree_id = tree["id"]

    young_parent = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "والد", "last_name": "صغير", "gender": "male", "birth_date": "2000"},
        headers=headers,
    ).json()
    child = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "طفل", "last_name": "صغير", "gender": "male", "birth_date": "2008"},
        headers=headers,
    ).json()
    isolated = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "منفرد", "last_name": "وحيد", "gender": "female", "birth_date": "1980", "death_date": "1970"},
        headers=headers,
    ).json()
    assert isolated["id"]

    assert client.post(
        "/api/relationships/",
        json={"person1_id": young_parent["id"], "person2_id": child["id"], "relationship_type": "parent"},
        headers=headers,
    ).status_code == 200

    res = client.get(f"/api/trees/{tree_id}/quality", headers=headers)
    assert res.status_code == 200, res.text
    codes = {issue["code"] for issue in res.json()["issues"]}
    assert "parent_too_young" in codes
    assert "isolated_person" in codes
    assert "death_before_birth" in codes

    assert client.get(f"/api/trees/{tree_id}/quality").status_code == 401


def test_tree_access_grants_read_write_and_revoke():
    owner_data = {"email": "owner-share@example.com", "name": "مالك مشاركة", "password": "securepassword123"}
    editor_data = {"email": "editor-share@example.com", "name": "محرر مشاركة", "password": "securepassword123"}
    assert client.post("/api/auth/register", json=owner_data).status_code == 200
    assert client.post("/api/auth/register", json=editor_data).status_code == 200

    owner_login = client.post(
        "/api/auth/login",
        data={"username": owner_data["email"], "password": owner_data["password"]},
    )
    assert owner_login.status_code == 200, owner_login.text
    owner_headers = {"Authorization": f"Bearer {owner_login.json()['access_token']}"}

    editor_login = client.post(
        "/api/auth/login",
        data={"username": editor_data["email"], "password": editor_data["password"]},
    )
    assert editor_login.status_code == 200, editor_login.text
    editor_headers = {"Authorization": f"Bearer {editor_login.json()['access_token']}"}

    tree = client.post("/api/trees/", json={"name": "شجرة مشاركة", "privacy": "private"}, headers=owner_headers).json()
    tree_id = tree["id"]

    access_res = client.post(
        f"/api/trees/{tree_id}/access",
        json={"email": editor_data["email"], "access_level": "read"},
        headers=owner_headers,
    )
    assert access_res.status_code == 200, access_res.text
    editor_user_id = access_res.json()["user_id"]
    assert access_res.json()["access_level"] == "read"

    assert client.get(f"/api/trees/{tree_id}/graph", headers=editor_headers).status_code == 200
    add_res = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "لا", "last_name": "يكتب", "gender": "male"},
        headers=editor_headers,
    )
    assert add_res.status_code == 403

    update_res = client.put(
        f"/api/trees/{tree_id}/access/{editor_user_id}",
        json={"access_level": "write"},
        headers=owner_headers,
    )
    assert update_res.status_code == 200, update_res.text
    assert update_res.json()["access_level"] == "write"

    add_res = client.post(
        f"/api/people/{tree_id}",
        json={"first_name": "يستطيع", "last_name": "الكتابة", "gender": "male"},
        headers=editor_headers,
    )
    assert add_res.status_code == 200, add_res.text

    revoke_res = client.delete(f"/api/trees/{tree_id}/access/{editor_user_id}", headers=owner_headers)
    assert revoke_res.status_code == 200, revoke_res.text
    assert client.get(f"/api/trees/{tree_id}/graph", headers=editor_headers).status_code == 403

def test_person_new_enriched_fields():
    reg_data = {"email": "enriched@example.com", "name": "مثري", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "enriched@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    tree = client.post("/api/trees/", json={"name": "شجرة إثراء", "privacy": "private"}, headers=headers).json()
    tree_id = tree["id"]

    person_data = {
        "first_name": "سعد",
        "last_name": "العتيبي",
        "gender": "male",
        "marital_status": "married",
        "father_name": "عبد الله العتيبي",
        "mother_name": "فاطمة القحطاني",
        "spouses_names": "هند الحربي"
    }

    # Add person
    add_res = client.post(f"/api/people/{tree_id}", json=person_data, headers=headers)
    assert add_res.status_code == 200, add_res.text
    added_person = add_res.json()
    assert added_person["marital_status"] == "married"
    assert added_person["father_name"] == "عبد الله العتيبي"
    assert added_person["mother_name"] == "فاطمة القحطاني"
    assert added_person["spouses_names"] == "هند الحربي"

    # Update person
    update_data = {
        "marital_status": "divorced",
        "spouses_names": "هند الحربي، سارة الدوسري"
    }
    update_res = client.put(f"/api/people/{added_person['id']}", json=update_data, headers=headers)
    assert update_res.status_code == 200, update_res.text
    updated_person = update_res.json()
    assert updated_person["marital_status"] == "divorced"
    assert updated_person["spouses_names"] == "هند الحربي، سارة الدوسري"
    assert updated_person["father_name"] == "عبد الله العتيبي"

    # Graph check
    graph_res = client.get(f"/api/trees/{tree_id}/graph", headers=headers)
    assert graph_res.status_code == 200
    graph = graph_res.json()
    node = graph["nodes"][0]
    assert node["marital_status"] == "divorced"
    assert node["father_name"] == "عبد الله العتيبي"

def test_photo_enhancement_endpoint():
    reg_data = {"email": "enhance_test@example.com", "name": "مرمم", "password": "securepassword123"}
    res = client.post("/api/auth/register", json=reg_data)
    assert res.status_code == 200, res.text

    login_data = {"username": "enhance_test@example.com", "password": "securepassword123"}
    res = client.post("/api/auth/login", data=login_data)
    assert res.status_code == 200, res.text
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    tree = client.post("/api/trees/", json={"name": "شجرة الترميم", "privacy": "private"}, headers=headers).json()
    person = client.post(f"/api/people/{tree['id']}", json={"first_name": "صالح", "last_name": "الزهيري", "gender": "male"}, headers=headers).json()

    os.makedirs("media/avatars", exist_ok=True)
    mock_filename = f"{uuid.uuid4()}.jpg"
    mock_filepath = os.path.join("media", "avatars", mock_filename)
    
    from PIL import Image
    img = Image.new("RGB", (10, 10), color="red")
    img.save(mock_filepath)

    db_media = client.post(
        f"/api/media/{person['id']}",
        data={"media_type": "image", "title": "صورة قديمة"},
        files={"file": ("mock.jpg", open(mock_filepath, "rb"), "image/jpeg")},
        headers=headers
    ).json()

    enhance_res = client.post(f"/api/media/{db_media['id']}/enhance", headers=headers)
    assert enhance_res.status_code == 200, enhance_res.text
    enhanced = enhance_res.json()
    assert enhanced["title"] == "صورة قديمة (مُرممة بالذكاء الاصطناعي)"
    assert "_enhanced" in enhanced["file_url"]

    new_relative = enhanced["file_url"].lstrip("/")
    if new_relative.startswith("media/"):
        new_relative = new_relative[6:]
    new_filepath = os.path.join("media", new_relative)
    assert os.path.exists(new_filepath)

    try:
        os.remove(mock_filepath)
        os.remove(new_filepath)
    except:
        pass


def test_ocr_endpoint():
    """اختبار نقطة استخراج النص OCR من صورة."""
    # Register + login
    reg_data = {"email": "ocr_test@example.com", "name": "محمد اختبار", "password": "testpassword123"}
    client.post("/api/auth/register", json=reg_data)
    login_res = client.post("/api/auth/login", data={"username": "ocr_test@example.com", "password": "testpassword123"})
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create tree and person
    tree = client.post("/api/trees/", json={"name": "شجرة OCR", "privacy": "private"}, headers=headers).json()
    person = client.post(f"/api/people/{tree['id']}", json={"first_name": "اختبار", "last_name": "OCR", "gender": "male"}, headers=headers).json()

    # Create a synthetic image with text using PIL
    os.makedirs("media/avatars", exist_ok=True)
    ocr_filename = f"{uuid.uuid4()}.png"
    ocr_filepath = os.path.join("media", "avatars", ocr_filename)

    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (400, 100), color="white")
    draw = ImageDraw.Draw(img)
    # Draw simple text (English to avoid font dependency)
    draw.text((10, 30), "Family Tree Test Document 2024", fill="black")
    img.save(ocr_filepath)

    # Upload as media
    db_media = client.post(
        f"/api/media/{person['id']}",
        data={"media_type": "image", "title": "وثيقة اختبار OCR"},
        files={"file": (ocr_filename, open(ocr_filepath, "rb"), "image/png")},
        headers=headers
    ).json()
    assert "id" in db_media

    # Call OCR endpoint
    ocr_res = client.post(f"/api/media/{db_media['id']}/ocr", headers=headers)

    # If Tesseract not available, expect 503
    from main import TESSERACT_AVAILABLE
    if not TESSERACT_AVAILABLE:
        assert ocr_res.status_code == 503
    else:
        assert ocr_res.status_code == 200, ocr_res.text
        result = ocr_res.json()
        # Verify response schema
        assert "extracted_text" in result
        assert "word_count" in result
        assert "has_text" in result
        assert "confidence" in result
        assert "language" in result
        assert result["word_count"] >= 0

    # Cleanup
    try:
        os.remove(ocr_filepath)
    except:
        pass


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main(["-v", __file__]))

