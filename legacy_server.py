"""
سُلالة - تطبيق شجرة العائلة
Legacy Flask server kept for reference only.

The active backend is the FastAPI application in main.py. This file is not
the official runtime entrypoint because it uses a different SQLite schema from
the current SQLAlchemy models.
"""

from flask import Flask, request, jsonify, send_from_directory, g
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import jwt
import datetime
import os
import sqlite3
import uuid
import re
import logging
from functools import wraps
from pathlib import Path
from collections import deque

# ============================================================================
# CONFIGURATION & SECURITY
# ============================================================================

BASE_DIR = Path(__file__).parent
DATABASE_PATH = BASE_DIR / "family_tree.db"

# Security: SECRET_KEY must be set via environment variable
SECRET_KEY = os.environ.get("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable must be set")

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}

# Rate limiting configuration
RATE_LIMIT_WINDOW = 15 * 60  # 15 minutes
RATE_LIMIT_MAX_REQUESTS = 20  # Max requests per window
login_attempts = {}  # In-memory rate limiting (use Redis in production)

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.config["SECRET_KEY"] = SECRET_KEY
app.config["DATABASE"] = str(DATABASE_PATH)
app.config["UPLOAD_FOLDER"] = str(BASE_DIR / "static" / "img" / "uploads")

# Security: CORS with specific origins
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:3000", "http://127.0.0.1:3000"], "supports_credentials": True}})

# Security: Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# SECURITY HEADERS MIDDLEWARE
# ============================================================================

@app.after_request
def add_security_headers(response):
    """Add security headers to all responses."""
    # Prevent clickjacking
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    # Prevent MIME sniffing
    response.headers["X-Content-Type-Options"] = "nosniff"
    # XSS Protection (for older browsers)
    response.headers["X-XSS-Protection"] = "1; mode=block"
    # Content Security Policy
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: /static/img/uploads/; font-src 'self'"
    # Referrer Policy
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # Permissions Policy
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response

# Ensure upload directory exists
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# ============================================================================
# INPUT VALIDATION & SANITIZATION
# ============================================================================

def sanitize_string(value, max_length=500):
    """Sanitize string input to prevent XSS."""
    if not value:
        return value
    # Remove potential HTML/script tags
    value = re.sub(r'<[^>]*>', '', str(value))
    # Trim and limit length
    return value.strip()[:max_length]

def validate_gender(value):
    """Validate gender field against allowed values."""
    return value in ["male", "female"]

def validate_email(email):
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

# ============================================================================
# RATE LIMITING
# ============================================================================

def rate_limit(max_requests=RATE_LIMIT_MAX_REQUESTS, window=RATE_LIMIT_WINDOW):
    """Rate limiting decorator."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            # Get client identifier
            client_ip = request.remote_addr or request.headers.get("X-Forwarded-For", "unknown")
            
            # Clean old entries
            now = datetime.datetime.utcnow().timestamp()
            login_attempts[client_ip] = [
                t for t in login_attempts.get(client_ip, []) 
                if now - t < window
            ]
            
            if len(login_attempts.get(client_ip, [])) >= max_requests:
                logger.warning(f"Rate limit exceeded for IP: {client_ip}")
                return jsonify({"detail": "تم تجاوز الحد المسموح من الطلبات، حاول لاحقاً"}), 429
            
            login_attempts.setdefault(client_ip, []).append(now)
            return f(*args, **kwargs)
        return decorated
    return decorator

# ============================================================================
# DATABASE
# ============================================================================

def get_db():
    """Get database connection with row factory."""
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database tables."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Family trees table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS family_trees (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            owner_id TEXT NOT NULL,
            is_public INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    
    # Tree members (people)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS people (
            id TEXT PRIMARY KEY,
            tree_id TEXT NOT NULL,
            name TEXT NOT NULL,
            gender TEXT NOT NULL CHECK(gender IN ('male', 'female')),
            birth_date TEXT,
            death_date TEXT,
            bio TEXT,
            photo_url TEXT,
            x_position REAL DEFAULT 0,
            y_position REAL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (tree_id) REFERENCES family_trees(id) ON DELETE CASCADE
        )
    """)
    
    # Relationships between people
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS relationships (
            id TEXT PRIMARY KEY,
            tree_id TEXT NOT NULL,
            person1_id TEXT NOT NULL,
            person2_id TEXT NOT NULL,
            relationship_type TEXT NOT NULL,
            subtype TEXT DEFAULT 'biological',
            start_date TEXT,
            end_date TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (tree_id) REFERENCES family_trees(id) ON DELETE CASCADE,
            FOREIGN KEY (person1_id) REFERENCES people(id) ON DELETE CASCADE,
            FOREIGN KEY (person2_id) REFERENCES people(id) ON DELETE CASCADE
        )
    """)
    
    # Tree access permissions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tree_access (
            id TEXT PRIMARY KEY,
            tree_id TEXT NOT NULL,
            user_id TEXT NOT NULL,
            access_level TEXT DEFAULT 'read' CHECK(access_level IN ('read', 'write', 'admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (tree_id) REFERENCES family_trees(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)
    
    # Token blacklist for revocation (optional enhancement)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS token_blacklist (
            token_jti TEXT PRIMARY KEY,
            revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    conn.commit()
    conn.close()
    logger.info("✅ Database initialized successfully")

# ============================================================================
# AUTH HELPERS
# ============================================================================

def generate_token(user_id):
    """Generate JWT token for user with short expiry."""
    payload = {
        "user_id": user_id,
        "jti": str(uuid.uuid4()),  # Unique token ID for revocation
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=2),  # Short expiry
        "iat": datetime.datetime.utcnow()
    }
    return jwt.encode(payload, app.config["SECRET_KEY"], algorithm="HS256")

def is_token_revoked(jti):
    """Check if token is blacklisted."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM token_blacklist WHERE token_jti = ?", (jti,))
    revoked = cursor.fetchone() is not None
    conn.close()
    return revoked

def revoke_token(jti):
    """Add token to blacklist."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO token_blacklist (token_jti) VALUES (?)", (jti,))
    conn.commit()
    conn.close()

def token_required(f):
    """Decorator to require valid JWT token."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        jti = None
        
        # Get token from Authorization header
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
        
        if not token:
            logger.warning("Missing token in request")
            return jsonify({"detail": "الرمز مطلوب"}), 401
        
        try:
            payload = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
            jti = payload.get("jti")
            
            # Security: Check if token is revoked
            if jti and is_token_revoked(jti):
                logger.warning(f"Revoked token used: {jti}")
                return jsonify({"detail": "الرمز ملغى"}), 401
            
            request.user_id = payload["user_id"]
            request.token_jti = jti
        except jwt.ExpiredSignatureError:
            logger.warning("Expired token used")
            return jsonify({"detail": "انتهت صلاحية الرمز"}), 401
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid token: {e}")
            return jsonify({"detail": "الرمز غير صالح"}), 401
        
        return f(*args, **kwargs)
    return decorated

def get_current_user():
    """Get current user from token."""
    token = None
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
    
    if not token:
        return None
    
    try:
        payload = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
        return payload["user_id"]
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None

# ============================================================================
# AUTH ROUTES
# ============================================================================

@app.route("/api/auth/register", methods=["POST"])
@rate_limit(max_requests=10, window=3600)  # 10 registrations per hour
def register():
    """Register a new user."""
    logger.info("Registration attempt")
    data = request.get_json()
    
    if not data:
        return jsonify({"detail": "البيانات مطلوبة"}), 400
    
    # Sanitize and validate inputs
    name = sanitize_string(data.get("name", ""), 100)
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    
    # Validation
    if not name or len(name) < 2:
        return jsonify({"detail": "الرجاء إدخال اسم صحيح"}), 400
    if not email or not validate_email(email):
        return jsonify({"detail": "الرجاء إدخال بريد إلكتروني صحيح"}), 400
    if not password or len(password) < 8:
        return jsonify({"detail": "كلمة المرور يجب أن تكون 8 أحرف على الأقل"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Use transaction for atomic operation
    try:
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            conn.close()
            logger.warning(f"Registration failed - email exists: {email}")
            return jsonify({"detail": "البريد الإلكتروني مستخدم بالفعل"}), 400
        
        # Create user
        user_id = str(uuid.uuid4())
        password_hash = generate_password_hash(password)
        
        cursor.execute(
            "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
            (user_id, name, email, password_hash)
        )
        conn.commit()
        logger.info(f"User registered successfully: {user_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Registration error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء التسجيل"}), 500
    finally:
        conn.close()
    
    return jsonify({
        "id": user_id,
        "name": name,
        "email": email
    }), 201

@app.route("/api/auth/login", methods=["POST"])
@rate_limit(max_requests=5, window=300)  # 5 login attempts per 5 minutes
def login():
    """Login user - OAuth2 password flow."""
    logger.info("Login attempt")
    
    # Handle both form data and JSON
    if request.content_type and "application/x-www-form-urlencoded" in request.content_type:
        email = request.form.get("username", "")
        password = request.form.get("password", "")
    else:
        data = request.get_json() or {}
        email = data.get("email", "")
        password = data.get("password", "")
    
    if not email or not password:
        return jsonify({"detail": "البريد وكلمة المرور مطلوبان"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Use parameterized query - NO SQL INJECTION
    cursor.execute("SELECT * FROM users WHERE email = ?", (email.lower(),))
    user = cursor.fetchone()
    conn.close()
    
    if not user or not check_password_hash(user["password_hash"], password):
        logger.warning(f"Failed login attempt for: {email}")
        return jsonify({"detail": "البريد الإلكتروني أو كلمة المرور غير صحيحة"}), 401
    
    token = generate_token(user["id"])
    logger.info(f"Successful login for user: {user['id']}")
    
    return jsonify({
        "access_token": token,
        "token_type": "bearer"
    })

@app.route("/api/auth/logout", methods=["POST"])
@token_required
def logout():
    """Logout user by revoking token."""
    jti = getattr(request, 'token_jti', None)
    if jti:
        revoke_token(jti)
        logger.info(f"Token revoked: {jti}")
    return jsonify({"message": "تم تسجيل الخروج بنجاح"})

@app.route("/api/auth/me", methods=["GET"])
@token_required
def get_me():
    """Get current user info."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, email, created_at FROM users WHERE id = ?", (request.user_id,))
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        return jsonify({"detail": "المستخدم غير موجود"}), 404
    
    return jsonify(dict(user))

# ============================================================================
# TREE ROUTES
# ============================================================================

@app.route("/api/trees", methods=["GET"])
@token_required
def get_trees():
    """Get all trees accessible by current user with pagination."""
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    
    # Limit max per page
    per_page = min(per_page, 50)
    offset = (page - 1) * per_page
    
    conn = get_db()
    cursor = conn.cursor()
    
    user_id = request.user_id
    
    # Use parameterized query properly
    cursor.execute("""
        SELECT DISTINCT t.*, 
               u.name as owner_name,
               CASE WHEN t.owner_id = ? THEN 'owner' ELSE ta.access_level END as access_level
        FROM family_trees t
        JOIN users u ON t.owner_id = u.id
        LEFT JOIN tree_access ta ON t.id = ta.tree_id AND ta.user_id = ?
        WHERE t.owner_id = ? OR ta.user_id = ? OR t.is_public = 1
        ORDER BY t.updated_at DESC
        LIMIT ? OFFSET ?
    """, (user_id, user_id, user_id, user_id, per_page, offset))
    
    trees = [dict(row) for row in cursor.fetchall()]
    
    # Get total count
    cursor.execute("""
        SELECT COUNT(DISTINCT t.id)
        FROM family_trees t
        LEFT JOIN tree_access ta ON t.id = ta.tree_id AND ta.user_id = ?
        WHERE t.owner_id = ? OR ta.user_id = ? OR t.is_public = 1
    """, (user_id, user_id, user_id))
    
    total = cursor.fetchone()[0]
    conn.close()
    
    return jsonify({
        "trees": trees,
        "total": total,
        "page": page,
        "per_page": per_page
    })

@app.route("/api/trees", methods=["POST"])
@token_required
def create_tree():
    """Create a new family tree."""
    data = request.get_json() or {}
    
    name = sanitize_string(data.get("name", ""), 200)
    if not name:
        return jsonify({"detail": "اسم الشجرة مطلوب"}), 400
    
    tree_id = str(uuid.uuid4())
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "INSERT INTO family_trees (id, name, description, owner_id, is_public) VALUES (?, ?, ?, ?, ?)",
            (tree_id, name, sanitize_string(data.get("description", ""), 1000), request.user_id, bool(data.get("is_public", False)))
        )
        conn.commit()
        logger.info(f"Tree created: {tree_id} by user: {request.user_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Create tree error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء إنشاء الشجرة"}), 500
    finally:
        conn.close()
    
    return jsonify({
        "id": tree_id,
        "name": name,
        "description": data.get("description", ""),
        "is_public": data.get("is_public", False),
        "owner_id": request.user_id
    }), 201

@app.route("/api/trees/<tree_id>", methods=["GET"])
@token_required
def get_tree(tree_id):
    """Get tree details."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT t.*, u.name as owner_name
        FROM family_trees t
        JOIN users u ON t.owner_id = u.id
        WHERE t.id = ?
    """, (tree_id,))
    
    tree = cursor.fetchone()
    conn.close()
    
    if not tree:
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    # Check access
    if not tree["is_public"] and tree["owner_id"] != request.user_id:
        logger.warning(f"Unauthorized tree access: {tree_id} by {request.user_id}")
        return jsonify({"detail": "غير مصرح بالوصول"}), 403
    
    return jsonify(dict(tree))

@app.route("/api/trees/<tree_id>", methods=["PUT"])
@token_required
def update_tree(tree_id):
    """Update tree details."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Check ownership
    cursor.execute("SELECT owner_id FROM family_trees WHERE id = ?", (tree_id,))
    tree = cursor.fetchone()
    
    if not tree:
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    if tree["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    data = request.get_json() or {}
    
    try:
        cursor.execute(
            "UPDATE family_trees SET name = ?, description = ?, is_public = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (
                sanitize_string(data.get("name", ""), 200),
                sanitize_string(data.get("description", ""), 1000),
                bool(data.get("is_public", False)),
                tree_id
            )
        )
        conn.commit()
        logger.info(f"Tree updated: {tree_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Update tree error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء التحديث"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": "تم التحديث بنجاح"})

@app.route("/api/trees/<tree_id>", methods=["DELETE"])
@token_required
def delete_tree(tree_id):
    """Delete a family tree."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT owner_id FROM family_trees WHERE id = ?", (tree_id,))
    tree = cursor.fetchone()
    
    if not tree:
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    if tree["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    try:
        cursor.execute("DELETE FROM family_trees WHERE id = ?", (tree_id,))
        conn.commit()
        logger.info(f"Tree deleted: {tree_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Delete tree error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء الحذف"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": "تم الحذف بنجاح"})

@app.route("/api/trees/<tree_id>/graph", methods=["GET"])
@token_required
def get_tree_graph(tree_id):
    """Get tree graph data for visualization."""
    conn = get_db()
    cursor = conn.cursor()
    
    # Get tree info
    cursor.execute("""
        SELECT t.*, u.name as owner_name
        FROM family_trees t
        JOIN users u ON t.owner_id = u.id
        WHERE t.id = ?
    """, (tree_id,))
    
    tree = cursor.fetchone()
    if not tree:
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    # Check access
    if not tree["is_public"] and tree["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح بالوصول"}), 403
    
    # Get all people
    cursor.execute("SELECT * FROM people WHERE tree_id = ?", (tree_id,))
    people = [dict(row) for row in cursor.fetchall()]
    
    # Get all relationships
    cursor.execute("SELECT * FROM relationships WHERE tree_id = ?", (tree_id,))
    relationships = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    
    return jsonify({
        "tree": dict(tree),
        "people": people,
        "relationships": relationships
    })

# ============================================================================
# PEOPLE ROUTES
# ============================================================================

@app.route("/api/trees/<tree_id>/people", methods=["POST"])
@token_required
def create_person(tree_id):
    """Add a person to the tree."""
    # Verify tree access
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT owner_id FROM family_trees WHERE id = ?", (tree_id,))
    tree = cursor.fetchone()
    
    if not tree:
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    if tree["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    data = request.get_json() or {}
    
    # Validate gender
    gender = data.get("gender")
    if not validate_gender(gender):
        conn.close()
        return jsonify({"detail": "الجنس يجب أن يكون male أو female"}), 400
    
    person_id = str(uuid.uuid4())
    
    try:
        cursor.execute(
            """INSERT INTO people (id, tree_id, name, gender, birth_date, death_date, bio, photo_url, x_position, y_position)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                person_id, 
                tree_id, 
                sanitize_string(data.get("name"), 200),
                gender,
                sanitize_string(data.get("birth_date"), 50),
                sanitize_string(data.get("death_date"), 50),
                sanitize_string(data.get("bio"), 2000),
                sanitize_string(data.get("photo_url"), 500),
                float(data.get("x", 0)),
                float(data.get("y", 0))
            )
        )
        conn.commit()
        logger.info(f"Person created: {person_id} in tree: {tree_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Create person error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء إضافة الشخص"}), 500
    finally:
        conn.close()
    
    return jsonify({
        "id": person_id,
        "tree_id": tree_id,
        "name": data.get("name"),
        "gender": gender
    }), 201

@app.route("/api/people/<person_id>", methods=["GET"])
@token_required
def get_person(person_id):
    """Get person details."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM people WHERE id = ?", (person_id,))
    person = cursor.fetchone()
    conn.close()
    
    if not person:
        return jsonify({"detail": "الشخص غير موجود"}), 404
    
    return jsonify(dict(person))

@app.route("/api/people/<person_id>", methods=["PUT"])
@token_required
def update_person(person_id):
    """Update person details with validated fields."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT p.*, t.owner_id 
        FROM people p 
        JOIN family_trees t ON p.tree_id = t.id 
        WHERE p.id = ?
    """, (person_id,))
    
    person = cursor.fetchone()
    if not person:
        conn.close()
        return jsonify({"detail": "الشخص غير موجود"}), 404
    
    if person["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    data = request.get_json() or {}
    
    # Define allowed fields and their types
    allowed_fields = {
        "name": (str, 200),
        "gender": (str, 20),
        "birth_date": (str, 50),
        "death_date": (str, 50),
        "bio": (str, 2000),
        "photo_url": (str, 500),
        "x_position": (float, None),
        "y_position": (float, None)
    }
    
    # Build update with explicit field mapping - NO SQL INJECTION
    fields = []
    values = []
    
    for field, (field_type, max_len) in allowed_fields.items():
        if field in data:
            value = data[field]
            if value is not None:
                if field_type == float:
                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        continue
                else:
                    value = sanitize_string(value, max_len) if max_len else sanitize_string(value, 500)
                
                # Map frontend field names to database
                db_field = field
                fields.append(f"{db_field} = ?")
                values.append(value)
    
    if fields:
        values.append(person_id)
        try:
            query = f"UPDATE people SET {', '.join(fields)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            logger.info(f"Person updated: {person_id}")
        except Exception as e:
            conn.rollback()
            logger.error(f"Update person error: {e}")
            return jsonify({"detail": "حدث خطأ أثناء التحديث"}), 500
    
    conn.close()
    return jsonify({"message": "تم التحديث بنجاح"})

@app.route("/api/people/<person_id>", methods=["DELETE"])
@token_required
def delete_person(person_id):
    """Delete a person."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT p.*, t.owner_id 
        FROM people p 
        JOIN family_trees t ON p.tree_id = t.id 
        WHERE p.id = ?
    """, (person_id,))
    
    person = cursor.fetchone()
    if not person:
        conn.close()
        return jsonify({"detail": "الشخص غير موجود"}), 404
    
    if person["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    try:
        cursor.execute("DELETE FROM people WHERE id = ?", (person_id,))
        conn.commit()
        logger.info(f"Person deleted: {person_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Delete person error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء الحذف"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": "تم الحذف بنجاح"})

# ============================================================================
# RELATIONSHIP ROUTES
# ============================================================================

@app.route("/api/trees/<tree_id>/relationships", methods=["POST"])
@token_required
def create_relationship(tree_id):
    """Add a relationship between two people."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("SELECT owner_id FROM family_trees WHERE id = ?", (tree_id,))
    tree = cursor.fetchone()
    
    if not tree:
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    if tree["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    data = request.get_json() or {}
    
    # Validate relationship type
    rel_type = data.get("relationship_type")
    if rel_type not in ["spouse", "parent", "child", "sibling"]:
        conn.close()
        return jsonify({"detail": "نوع العلاقة غير صالح"}), 400
    
    rel_id = str(uuid.uuid4())
    
    try:
        cursor.execute(
            """INSERT INTO relationships (id, tree_id, person1_id, person2_id, relationship_type, subtype, start_date, end_date) 
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rel_id, 
                tree_id, 
                data.get("person1_id"), 
                data.get("person2_id"),
                rel_type,
                sanitize_string(data.get("subtype", "biological"), 50),
                sanitize_string(data.get("start_date"), 50),
                sanitize_string(data.get("end_date"), 50)
            )
        )
        conn.commit()
        logger.info(f"Relationship created: {rel_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Create relationship error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء إضافة العلاقة"}), 500
    finally:
        conn.close()
    
    return jsonify({
        "id": rel_id,
        "tree_id": tree_id,
        "person1_id": data.get("person1_id"),
        "person2_id": data.get("person2_id"),
        "type": rel_type
    }), 201

@app.route("/api/relationships/<rel_id>", methods=["DELETE"])
@token_required
def delete_relationship(rel_id):
    """Delete a relationship."""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT r.*, t.owner_id 
        FROM relationships r 
        JOIN family_trees t ON r.tree_id = t.id 
        WHERE r.id = ?
    """, (rel_id,))
    
    rel = cursor.fetchone()
    if not rel:
        conn.close()
        return jsonify({"detail": "العلاقة غير موجودة"}), 404
    
    if rel["owner_id"] != request.user_id:
        conn.close()
        return jsonify({"detail": "غير مصرح"}), 403
    
    try:
        cursor.execute("DELETE FROM relationships WHERE id = ?", (rel_id,))
        conn.commit()
        logger.info(f"Relationship deleted: {rel_id}")
    except Exception as e:
        conn.rollback()
        logger.error(f"Delete relationship error: {e}")
        return jsonify({"detail": "حدث خطأ أثناء الحذف"}), 500
    finally:
        conn.close()
    
    return jsonify({"message": "تم الحذف بنجاح"})

@app.route("/api/trees/<tree_id>/kinship", methods=["GET"])
@token_required
def calculate_kinship(tree_id):
    """Calculate kinship degree between two people."""
    person1_id = request.args.get("person1")
    person2_id = request.args.get("person2")
    
    if not person1_id or not person2_id:
        return jsonify({"detail": "معرفا الشخصين مطلوبان"}), 400
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Get all relationships for this tree
    cursor.execute("SELECT * FROM relationships WHERE tree_id = ?", (tree_id,))
    relationships = [dict(row) for row in cursor.fetchall()]
    
    # Build adjacency graph
    graph = {}
    for rel in relationships:
        p1, p2, rtype = rel["person1_id"], rel["person2_id"], rel["relationship_type"]
        
        if p1 not in graph:
            graph[p1] = []
        if p2 not in graph:
            graph[p2] = []
        
        graph[p1].append({"to": p2, "type": rtype})
        graph[p2].append({"to": p1, "type": rtype})
    
    # BFS to find shortest path
    queue = deque([(person1_id, [person1_id])])
    visited = {person1_id}
    
    while queue:
        current, path = queue.popleft()
        
        if current == person2_id:
            degree = len(path) - 1
            return jsonify({
                "degree": degree,
                "path": path,
                "message": f"درجة القرابة: {degree}"
            })
        
        for neighbor in graph.get(current, []):
            if neighbor["to"] not in visited:
                visited.add(neighbor["to"])
                queue.append((neighbor["to"], path + [neighbor["to"]]))
    
    conn.close()
    return jsonify({"degree": -1, "message": "لا توجد علاقة مباشرة"})

# ============================================================================
# FILE UPLOAD WITH CONTENT VALIDATION
# ============================================================================

def allowed_file(filename):
    """Check file extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_file_content(file):
    """Validate MIME type and actual content."""
    # Check MIME type from header
    mime_type = file.content_type
    if mime_type not in ALLOWED_MIME_TYPES:
        return False, "نوع الملف غير مسموح"
    
    # Read a small portion to verify it's actually an image
    header = file.read(8)
    file.seek(0)  # Reset file pointer
    
    # Verify PNG
    if mime_type == "image/png" and not header.startswith(b'\x89PNG'):
        return False, "الملف ليس صورة PNG صالحة"
    # Verify JPEG
    elif mime_type in ["image/jpeg", "image/jpg"] and not (header.startswith(b'\xff\xd8') or header.startswith(b'\xff\xd9')):
        return False, "الملف ليس صورة JPEG صالحة"
    # Verify GIF
    elif mime_type == "image/gif" and not header.startswith(b'GIF87a') and not header.startswith(b'GIF89a'):
        return False, "الملف ليس صورة GIF صالحة"
    # Verify WebP
    elif mime_type == "image/webp" and not header.startswith(b'RIFF'):
        return False, "الملف ليس صورة WebP صالحة"
    
    return True, None

@app.route("/api/upload", methods=["POST"])
@token_required
def upload_file():
    """Upload a photo with content validation."""
    if "file" not in request.files:
        return jsonify({"detail": "لا يوجد ملف"}), 400
    
    file = request.files["file"]
    
    if file.filename == "":
        return jsonify({"detail": "لم يتم اختيار ملف"}), 400
    
    if file and allowed_file(file.filename):
        # Validate content
        is_valid, error_msg = validate_file_content(file)
        if not is_valid:
            return jsonify({"detail": error_msg}), 400
        
        # Secure filename
        ext = file.filename.rsplit(".", 1)[1].lower()
        filename = f"{uuid.uuid4()}.{ext}"
        
        try:
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            logger.info(f"File uploaded: {filename} by user: {request.user_id}")
            return jsonify({
                "url": f"/static/img/uploads/{filename}"
            })
        except Exception as e:
            logger.error(f"File upload error: {e}")
            return jsonify({"detail": "حدث خطأ أثناء رفع الملف"}), 500
    
    return jsonify({"detail": "نوع الملف غير مسموح"}), 400

# ============================================================================
# KINSHIP CALCULATION ROUTES
# ============================================================================

@app.route("/api/kinship/calculate", methods=["GET"])
@token_required
def calculate_kinship():
    """
    حساب درجة القرابة بين شخصين.
    
    Query params:
        person1_id: معرف الشخص الأول
        person2_id: معرف الشخص الثاني
    """
    person1_id = request.args.get("person1_id")
    person2_id = request.args.get("person2_id")
    
    if not person1_id or not person2_id:
        return jsonify({"detail": "معرفا الشخصين مطلوبان"}), 400
    
    try:
        from kinship import KinshipCalculator
        conn = get_db()
        calculator = KinshipCalculator(conn)
        
        result = calculator.calculate_kinship(person1_id, person2_id)
        conn.close()
        
        return jsonify(result)
    except Exception as e:
        logger.error(f"Kinship calculation error: {e}")
        return jsonify({"detail": "خطأ في حساب درجة القرابة"}), 500

@app.route("/api/kinship/ancestors/<person_id>", methods=["GET"])
@token_required
def get_ancestors(person_id):
    """استرجاع الأجداد."""
    try:
        from kinship import KinshipCalculator
        conn = get_db()
        calculator = KinshipCalculator(conn)
        
        ancestors = calculator.get_ancestors(person_id)
        conn.close()
        
        return jsonify({
            "ancestors": [{"person": a[0], "distance": a[1]} for a in ancestors]
        })
    except Exception as e:
        logger.error(f"Get ancestors error: {e}")
        return jsonify({"detail": "خطأ في استرجاع الأجداد"}), 500

@app.route("/api/kinship/descendants/<person_id>", methods=["GET"])
@token_required
def get_descendants(person_id):
    """استرجاع الأحفاد."""
    try:
        from kinship import KinshipCalculator
        conn = get_db()
        calculator = KinshipCalculator(conn)
        
        descendants = calculator.get_descendants(person_id)
        conn.close()
        
        return jsonify({
            "descendants": [{"person": d[0], "distance": d[1]} for d in descendants]
        })
    except Exception as e:
        logger.error(f"Get descendants error: {e}")
        return jsonify({"detail": "خطأ في استرجاع الأحفاد"}), 500

# ============================================================================
# GEDCOM IMPORT/EXPORT ROUTES
# ============================================================================

@app.route("/api/gedcom/export/<tree_id>", methods=["GET"])
@token_required
def export_gedcom(tree_id):
    """
    تصدير شجرة العائلة بصيغة GEDCOM.
    
    Returns:
        ملف GEDCOM
    """
    try:
        from gedcom import GEDCOMExporter
        conn = get_db()
        
        # التحقق من صلاحية الوصول
        cursor = conn.cursor()
        cursor.execute("""
            SELECT t.*, u.id as owner_id FROM family_trees t
            JOIN users u ON t.name = u.email
            WHERE t.id = ?
        """, (tree_id,))
        tree = cursor.fetchone()
        
        if not tree:
            conn.close()
            return jsonify({"detail": "الشجرة غير موجودة"}), 404
        
        # جلب الأفراد
        cursor.execute("SELECT * FROM people WHERE tree_id = ?", (tree_id,))
        people = [dict(row) for row in cursor.fetchall()]
        
        # جلب العلاقات
        cursor.execute("SELECT * FROM relationships WHERE tree_id = ?", (tree_id,))
        relationships = [dict(row) for row in cursor.fetchall()]
        
        conn.close()
        
        # التصدير
        exporter = GEDCOMExporter()
        gedcom_content = exporter.export_tree(
            tree_name=tree["name"] if tree else "Family Tree",
            people=people,
            relationships=relationships
        )
        
        return jsonify({
            "content": gedcom_content,
            "filename": f"{tree['name'] or 'family_tree'}.ged"
        })
    except Exception as e:
        logger.error(f"GEDCOM export error: {e}")
        return jsonify({"detail": "خطأ في تصدير GEDCOM"}), 500

@app.route("/api/gedcom/import/<tree_id>", methods=["POST"])
@token_required
def import_gedcom(tree_id):
    """
    استيراد بيانات GEDCOM إلى شجرة العائلة.
    
    Body:
        content: محتوى ملف GEDCOM كنص
    """
    data = request.get_json()
    
    if not data or not data.get("content"):
        return jsonify({"detail": "محتوى GEDCOM مطلوب"}), 400
    
    try:
        from gedcom import GEDCOMParser
        parser = GEDCOMParser()
        
        success, message = parser.parse_file(data["content"])
        
        if not success:
            return jsonify({"detail": f"خطأ في تحليل GEDCOM: {message}"}), 400
        
        # حفظ في قاعدة البيانات
        conn = get_db()
        cursor = conn.cursor()
        
        imported_count = 0
        errors = []
        
        for xref, person in parser.people.items():
            try:
                # إنشاء الشخص في قاعدة البيانات
                person_id = str(uuid.uuid4())
                cursor.execute("""
                    INSERT INTO people (id, tree_id, name, gender, birth_date, death_date, bio)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    person_id, tree_id,
                    f"{person.first_name} {person.last_name}".strip(),
                    person.gender or "male",
                    person.birth_date,
                    person.death_date,
                    person.notes
                ))
                imported_count += 1
            except Exception as e:
                errors.append(f"خطأ في استيراد {person.first_name}: {str(e)}")
        
        conn.commit()
        conn.close()
        
        return jsonify({
            "success": True,
            "imported": imported_count,
            "errors": errors,
            "message": f"تم استيراد {imported_count} فرد بنجاح"
        })
    except Exception as e:
        logger.error(f"GEDCOM import error: {e}")
        return jsonify({"detail": "خطأ في استيراد GEDCOM"}), 500

# ============================================================================
# KINSHIP ROUTES
# ============================================================================

@app.route("/api/kinship/calculate", methods=["POST"])
@token_required
def calculate_kinship():
    """
    حساب درجة القرابة بين شخصين.
    
    Request Body:
        {
            "person1_id": int,
            "person2_id": int,
            "tree_id": str (optional - for validation)
        }
    
    Returns:
        {
            "relationship": str (وصف العلاقة),
            "degree": int (درجة القرابة),
            "type": str (نوع العلاقة),
            "path": list (المسار بين الشخصين)
        }
    """
    from kinship import KinshipCalculator
    
    data = request.get_json() or {}
    
    person1_id = data.get("person1_id")
    person2_id = data.get("person2_id")
    
    if not person1_id or not person2_id:
        return jsonify({"detail": "معرفا الشخصين مطلوبان"}), 400
    
    try:
        person1_id = int(person1_id)
        person2_id = int(person2_id)
    except (ValueError, TypeError):
        return jsonify({"detail": "معرف الشخص يجب أن يكون رقماً"}), 400
    
    conn = get_db()
    
    try:
        calculator = KinshipCalculator(conn)
        
        # التحقق من وجود الشخصين
        if not calculator.person_exists(person1_id):
            return jsonify({"detail": f"الشخص الأول غير موجود: {person1_id}"}), 404
        if not calculator.person_exists(person2_id):
            return jsonify({"detail": f"الشخص الثاني غير موجود: {person2_id}"}), 404
        
        # حساب القرابة
        result = calculator.calculate_kinship(person1_id, person2_id)
        
        if result is None:
            return jsonify({
                "relationship": "لا توجد علاقة",
                "degree": None,
                "type": "none",
                "path": []
            })
        
        return jsonify(result)
    
    except sqlite3.Error as e:
        logger.error(f"Kinship calculation error: {e}")
        return jsonify({"detail": "خطأ في حساب القرابة"}), 500
    finally:
        conn.close()


@app.route("/api/trees/<tree_id>/people/<person_id>/relatives", methods=["GET"])
@token_required
def get_person_relatives(tree_id, person_id):
    """
    جلب جميع أقارب شخص معين مع درجة القرابة لكل قريب.
    
    Query Parameters:
        - max_depth: int (default=5) - الحد الأقصى لعمق البحث
        - relationship_types: comma-separated list (optional)
    
    Returns:
        {
            "person": dict,
            "relatives": [
                {
                    "person": dict,
                    "relationship": str,
                    "degree": int,
                    "type": str
                },
                ...
            ],
            "summary": {
                "total": int,
                "by_type": dict
            }
        }
    """
    from kinship import KinshipCalculator
    
    max_depth = request.args.get("max_depth", 5, type=int)
    max_depth = min(max_depth, 10)  # Limit to 10 levels
    
    conn = get_db()
    cursor = conn.cursor()
    
    # التحقق من وجود الشخص
    cursor.execute("""
        SELECT p.*, t.owner_id 
        FROM people p 
        JOIN family_trees t ON p.tree_id = t.id 
        WHERE p.id = ? AND p.tree_id = ?
    """, (person_id, tree_id))
    
    person = cursor.fetchone()
    if not person:
        conn.close()
        return jsonify({"detail": "الشخص غير موجود"}), 404
    
    try:
        calculator = KinshipCalculator(conn)
        
        relatives = []
        by_type = {}
        
        # جلب الأجداد
        ancestors = calculator.get_ancestors(person_id, max_depth)
        for ancestor, depth in ancestors:
            kinship = calculator.calculate_kinship(person_id, ancestor['id'])
            if kinship:
                rel_type = kinship['type']
                relatives.append({
                    "person": ancestor,
                    "relationship": kinship['relationship'],
                    "degree": kinship['degree'],
                    "type": rel_type
                })
                by_type[rel_type] = by_type.get(rel_type, 0) + 1
        
        # جلب الأحفاد
        descendants = calculator.get_descendants(person_id, max_depth)
        for descendant, depth in descendants:
            kinship = calculator.calculate_kinship(person_id, descendant['id'])
            if kinship:
                rel_type = kinship['type']
                relatives.append({
                    "person": descendant,
                    "relationship": kinship['relationship'],
                    "degree": kinship['degree'],
                    "type": rel_type
                })
                by_type[rel_type] = by_type.get(rel_type, 0) + 1
        
        # جلب الإخوة
        siblings = calculator.get_siblings(person_id)
        for sibling in siblings:
            kinship = calculator.calculate_kinship(person_id, sibling['id'])
            if kinship:
                rel_type = kinship['type']
                relatives.append({
                    "person": sibling,
                    "relationship": kinship['relationship'],
                    "degree": kinship['degree'],
                    "type": rel_type
                })
                by_type[rel_type] = by_type.get(rel_type, 0) + 1
        
        # جلب الأزواج
        spouses = calculator.get_spouses(person_id)
        for spouse in spouses:
            kinship = calculator.calculate_kinship(person_id, spouse['id'])
            if kinship:
                rel_type = kinship['type']
                relatives.append({
                    "person": spouse,
                    "relationship": kinship['relationship'],
                    "degree": kinship['degree'],
                    "type": rel_type
                })
                by_type[rel_type] = by_type.get(rel_type, 0) + 1
        
        # ترتيب حسب درجة القرابة
        relatives.sort(key=lambda x: (x['degree'], x['relationship']))
        
        return jsonify({
            "person": dict(person),
            "relatives": relatives,
            "summary": {
                "total": len(relatives),
                "by_type": by_type
            }
        })
    
    except sqlite3.Error as e:
        logger.error(f"Get relatives error: {e}")
        return jsonify({"detail": "خطأ في جلب الأقارب"}), 500
    finally:
        conn.close()


@app.route("/api/trees/<tree_id>/people/search", methods=["GET"])
@token_required
def search_people(tree_id):
    """
    البحث عن أشخاص في الشجرة.
    
    Query Parameters:
        - q: str - نص البحث
        - gender: str (optional) - تصفية حسب الجنس
        - limit: int (default=20)
    
    Returns:
        {
            "results": [person, ...],
            "total": int
        }
    """
    conn = get_db()
    cursor = conn.cursor()
    
    query = request.args.get("q", "").strip()
    gender = request.args.get("gender")
    limit = min(request.args.get("limit", 20, type=int), 50)
    
    if len(query) < 1:
        return jsonify({"detail": "نص البحث مطلوب"}), 400
    
    # التحقق من وجود الشجرة
    cursor.execute("SELECT id FROM family_trees WHERE id = ?", (tree_id,))
    if not cursor.fetchone():
        conn.close()
        return jsonify({"detail": "الشجرة غير موجودة"}), 404
    
    # بناء الاستعلام
    search_term = f"%{query}%"
    
    if gender and gender in ["male", "female"]:
        cursor.execute("""
            SELECT * FROM people 
            WHERE tree_id = ? AND name LIKE ? AND gender = ?
            ORDER BY name
            LIMIT ?
        """, (tree_id, search_term, gender, limit))
    else:
        cursor.execute("""
            SELECT * FROM people 
            WHERE tree_id = ? AND name LIKE ?
            ORDER BY name
            LIMIT ?
        """, (tree_id, search_term, limit))
    
    results = [dict(row) for row in cursor.fetchall()]
    total = len(results)
    
    conn.close()
    
    return jsonify({
        "results": results,
        "total": total,
        "query": query
    })


# ============================================================================
# STATIC FILES
# ============================================================================

@app.route("/")
def index():
    """Serve the main HTML page."""
    return send_from_directory(app.static_folder, "index.html")

@app.route("/<path:filename>")
def serve_static(filename):
    """Serve static files."""
    return send_from_directory(app.static_folder, filename)

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({"detail": "غير موجود"}), 404

@app.errorhandler(500)
def server_error(e):
    logger.error(f"Server error: {e}")
    return jsonify({"detail": "خطأ في الخادم"}), 500

@app.errorhandler(403)
def forbidden(e):
    return jsonify({"detail": "غير مصرح"}), 403

# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    init_db()
    # In production, use a proper WSGI server with HTTPS
    app.run(debug=True, host="0.0.0.0", port=5000)
