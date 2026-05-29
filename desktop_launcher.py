import os
import sys
import shutil
import time
import threading
from datetime import datetime
import uvicorn
from config import APP_DATA_DIR
import multiprocessing

# Define Base directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DATA_DIR, "family_tree.db")
BACKUPS_DIR = os.path.join(APP_DATA_DIR, "backups")

def perform_database_backup():
    """
    نظام النسخ الاحتياطي التلقائي:
    يتحقق من وجود قاعدة البيانات ويأخذ نسخة احتياطية مؤرخة مع إبقاء حد أقصى 30 نسخة فقط.
    """
    if not os.path.exists(DB_PATH):
        print("قاعدة البيانات غير موجودة بعد، سيتم إنشاؤها عند تشغيل الخادم.")
        return

    os.makedirs(BACKUPS_DIR, exist_ok=True)
    
    # Generate backup filename with timestamp
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_filename = f"family_tree_backup_{timestamp}.db"
    backup_path = os.path.join(BACKUPS_DIR, backup_filename)
    
    try:
        shutil.copy2(DB_PATH, backup_path)
        print(f"تم إنشاء نسخة احتياطية لقاعدة البيانات بنجاح في: {backup_path}")
        
        # Maintain maximum of 30 backups (delete oldest)
        backups = [
            os.path.join(BACKUPS_DIR, f)
            for f in os.listdir(BACKUPS_DIR)
            if f.startswith("family_tree_backup_") and f.endswith(".db")
        ]
        # Sort by creation time
        backups.sort(key=os.path.getctime)
        
        while len(backups) > 30:
            oldest = backups.pop(0)
            os.remove(oldest)
            print(f"تم مسح النسخة الاحتياطية القديمة لعدم تجاوز الحد الأقصى (30): {oldest}")
            
    except Exception as e:
        print(f"فشل إنشاء نسخة احتياطية لقاعدة البيانات: {e}")

def run_fastapi_server():
    """تشغيل خادم FastAPI محلياً في الخلفية."""
    print("جاري تشغيل خادم FastAPI المحلي...")
    # Import inside thread to prevent import conflicts
    from main import app
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")

def main():
    # Required for PyInstaller multi-threading
    multiprocessing.freeze_support()
    
    # 1. Perform database backup
    perform_database_backup()
    
    # 2. Run FastAPI in a background daemon thread
    server_thread = threading.Thread(target=run_fastapi_server, daemon=True)
    server_thread.start()
    
    # Give the server a small moment to bind to the port
    time.sleep(1.5)
    
    # 3. Import pywebview and run desktop window
    try:
        import webview
    except ImportError:
        print("مكتبة pywebview غير مثبتة. جاري تثبيتها تلقائياً...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pywebview"])
        import webview

    print("جاري تشغيل نافذة تطبيق سُلالة لسطح المكتب...")
    
    # Create webview native window
    # min_size guarantees good proportions for responsive design
    window = webview.create_window(
        title="سُلالة - شجرة العائلة التفاعلية الذكية",
        url="http://127.0.0.1:8000",
        width=1280,
        height=800,
        min_size=(1024, 768),
        text_select=True,  # Allow users to copy text
        zoomable=True      # Support zoom gesture
    )
    
    # Start webview loop
    webview.start()
    print("تم إغلاق نافذة تطبيق سُلالة. جاري إيقاف الخادم والخروج...")

if __name__ == "__main__":
    main()
