import os
import secrets
import sys

def get_app_data_dir() -> str:
    """الحصول على مسار مجلد بيانات التطبيق في نظام التشغيل."""
    home = os.path.expanduser("~")
    app_data_dir = os.path.join(home, "AppData", "Roaming", "FamilyTreeApp") if os.name == "nt" else os.path.join(home, ".family_tree_app")
    os.makedirs(app_data_dir, exist_ok=True)
    return app_data_dir

APP_DATA_DIR = get_app_data_dir()


# ---------------------------------------------------------------------------
# SECRET KEY — آمن وغير مضمّن في الكود
# ---------------------------------------------------------------------------
# الأولوية:
#   1. متغير البيئة SECRET_KEY (الأنسب لبيئات الإنتاج)
#   2. ملف .secret_key في مجلد المشروع (يُنشأ تلقائياً للاستخدام المحلي)
# تحذير: لا تُدرج .secret_key في مستودع Git
# ---------------------------------------------------------------------------

def _load_or_generate_secret_key() -> str:
    """تحميل المفتاح السري من البيئة أو توليده وحفظه تلقائياً."""
    # 1. فحص متغير البيئة
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key

    # 2. فحص ملف .secret_key المحلي
    key_file = os.path.join(APP_DATA_DIR, ".secret_key")
    if os.path.exists(key_file):
        with open(key_file, "r", encoding="utf-8") as f:
            stored = f.read().strip()
            if stored:
                return stored

    # 3. توليد مفتاح جديد آمن وحفظه
    new_key = secrets.token_hex(64)  # 128 حرف عشوائي (512 بت)
    try:
        with open(key_file, "w", encoding="utf-8") as f:
            f.write(new_key)
        print(f"[أمان] تم توليد مفتاح سري جديد وحفظه في: {key_file}")
        print("[تحذير] لا تُشارك هذا الملف أو تُدرجه في Git!")
    except OSError as e:
        print(f"[تحذير] تعذّر حفظ المفتاح السري: {e}")

    return new_key


class Settings:
    PROJECT_NAME: str = "تطبيق شجرة العائلة"
    _db_path = os.path.join(APP_DATA_DIR, "family_tree.db").replace('\\', '/')
    DATABASE_URL: str = f"sqlite:///{_db_path}"
    SECRET_KEY: str = _load_or_generate_secret_key()
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 ساعة للاستخدام المحلي
    UPLOAD_DIR: str = os.path.join(APP_DATA_DIR, "media")
    MAX_UPLOAD_SIZE_BYTES: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024)))
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:3000,http://localhost:3000",
        ).split(",")
        if origin.strip()
    ]

settings = Settings()

# Ensure upload directory exists
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(settings.UPLOAD_DIR, "avatars"), exist_ok=True)
os.makedirs(os.path.join(settings.UPLOAD_DIR, "documents"), exist_ok=True)

