import os
import sys
import subprocess

def build():
    print("جاري بناء تطبيق سُلالة لسطح المكتب...")
    
    # التأكد من تثبيت PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller غير مثبت. جاري التثبيت...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        
    import shutil
    # Clean previous builds to avoid PermissionError
    if os.path.exists("build"):
        shutil.rmtree("build", ignore_errors=True)
    if os.path.exists("dist/FamilyTree"):
        shutil.rmtree("dist/FamilyTree", ignore_errors=True)
        
    # إعدادات PyInstaller
    # نستخدم --onedir (مجلد واحد) بدلاً من --onefile (ملف واحد) 
    # لأن التطبيق يحتوي على مكتبات كبيرة (مثل FastAPI و PyWebView) وملف واحد سيجعل التطبيق بطيئاً جداً في الفتح
    args = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onedir",
        "--windowed", # إخفاء شاشة الكونسول السوداء
        "--name=FamilyTree",
        "--add-data=templates;templates",
        "--add-data=static;static",
        "--hidden-import=uvicorn.logging",
        "--hidden-import=uvicorn.loops",
        "--hidden-import=uvicorn.loops.auto",
        "--hidden-import=uvicorn.protocols",
        "--hidden-import=uvicorn.protocols.http",
        "--hidden-import=uvicorn.protocols.http.auto",
        "--hidden-import=uvicorn.protocols.websockets",
        "--hidden-import=uvicorn.protocols.websockets.auto",
        "--hidden-import=uvicorn.lifespan",
        "--hidden-import=uvicorn.lifespan.on",
        "--hidden-import=sqlite3",
        "--hidden-import=pytesseract",
        "desktop_launcher.py"
    ]
    
    print(f"Running command: {' '.join(args)}")
    subprocess.check_call(args)
    print("\nتم الانتهاء من البناء بنجاح! يمكنك العثور على التطبيق في مجلد dist/FamilyTree")

if __name__ == "__main__":
    build()
