import sys
import os
from PyQt6.QtWidgets import QApplication, QDialog
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt

# Ensure APP_DATA_DIR exists from config
try:
    import config
    os.makedirs(config.APP_DATA_DIR, exist_ok=True)
except Exception as e:
    print(f"Failed to initialize config dirs: {e}")

from gui.auth_window import AuthWindow
from gui.main_window import MainWindow

def load_stylesheet():
    try:
        style_path = os.path.join(os.path.dirname(__file__), "gui", "styles.qss")
        if os.path.exists(style_path):
            with open(style_path, "r", encoding="utf-8") as f:
                return f.read()
    except Exception as e:
        print(f"Could not load stylesheet: {e}")
    return ""

def main():
    app = QApplication(sys.argv)
    
    # Set application icon globally
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    
    # Load and apply QSS style
    app.setStyleSheet(load_stylesheet())
    
    # Enable High DPI scaling
    if hasattr(Qt.ApplicationAttribute, "AA_EnableHighDpiScaling"):
        app.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    if hasattr(Qt.ApplicationAttribute, "AA_UseHighDpiPixmaps"):
        app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    auth = AuthWindow()
    
    # Check if auth succeeds
    if auth.exec() == QDialog.DialogCode.Accepted:
        # Pass the user_id to main window (we need to capture it from a signal or property)
        pass # The Auth window could expose user_id. We will handle it by getting user_id from auth object
        # but for now, we assume success
        user_id = getattr(auth, 'current_user_id', 1)  # Default fallback
        
        main_win = MainWindow(user_id=user_id)
        main_win.show()
        sys.exit(app.exec())
    else:
        sys.exit(0)

if __name__ == "__main__":
    main()
