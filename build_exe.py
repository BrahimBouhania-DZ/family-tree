import os
import sys
import subprocess
import shutil

def build():
    print("جاري بناء تطبيق سُلالة لسطح المكتب (PyQt6)...")
    
    # التأكد من تثبيت PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller غير مثبت. جاري التثبيت...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        
    # Clean previous builds to avoid PermissionError
    if os.path.exists("build"):
        shutil.rmtree("build", ignore_errors=True)
    if os.path.exists("dist/FamilyTree"):
        shutil.rmtree("dist/FamilyTree", ignore_errors=True)
        
    # إعدادات PyInstaller لـ PyQt6
    args = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onedir",
        "--windowed", # إخفاء شاشة الكونسول السوداء
        "--name=FamilyTree",
        "--icon=icon.ico",
        "--add-data=gui/styles.qss;gui",
        "--hidden-import=sqlite3",
        "--hidden-import=pytesseract",
        "--hidden-import=PyQt6",
        "desktop_main.py"
    ]
    
    print(f"Running command: {' '.join(args)}")
    subprocess.check_call(args)
    print("\nتم الانتهاء من البناء بنجاح! يمكنك العثور على التطبيق في مجلد dist/FamilyTree")

if __name__ == "__main__":
    build()
