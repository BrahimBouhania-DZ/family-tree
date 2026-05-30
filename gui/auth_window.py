from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                               QLineEdit, QPushButton, QMessageBox, QStackedWidget, QWidget, QComboBox)
from PyQt6.QtCore import Qt, pyqtSignal
from sqlalchemy.orm import Session
import database
import crud
import schemas
from gui.i18n import tr, CURRENT_LANG, save_language

class AuthWindow(QDialog):
    login_successful = pyqtSignal(int)  # Emits user_id on success

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("تطبيق سلالة") + " - " + tr("تسجيل الدخول"))
        self.setFixedSize(400, 500)
        
        if CURRENT_LANG == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        else:
            self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        
        # Make sure DB is ready
        database.Base.metadata.create_all(bind=database.engine)
        
        self.layout = QVBoxLayout(self)
        
        # Language Switcher
        lang_layout = QHBoxLayout()
        lang_layout.addStretch()
        self.lang_combo = QComboBox()
        self.lang_combo.addItem("العربية", "ar")
        self.lang_combo.addItem("English", "en")
        self.lang_combo.addItem("Français", "fr")
        
        # Set current index based on CURRENT_LANG
        index = self.lang_combo.findData(CURRENT_LANG)
        if index >= 0:
            self.lang_combo.setCurrentIndex(index)
            
        self.lang_combo.currentIndexChanged.connect(self.change_language)
        lang_layout.addWidget(self.lang_combo)
        self.layout.addLayout(lang_layout)
        
        # Logo/Title
        title_label = QLabel(tr("تطبيق سلالة"))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("font-size: 32px; font-weight: bold; color: #89B4FA; margin-bottom: 20px;")
        self.layout.addWidget(title_label)
        
        self.stacked_widget = QStackedWidget()
        
        # Login Widget
        self.login_widget = QWidget()
        self.setup_login_ui()
        self.stacked_widget.addWidget(self.login_widget)
        
        # Register Widget
        self.register_widget = QWidget()
        self.setup_register_ui()
        self.stacked_widget.addWidget(self.register_widget)
        
        self.layout.addWidget(self.stacked_widget)

    def change_language(self):
        lang_code = self.lang_combo.currentData()
        if lang_code != CURRENT_LANG:
            save_language(lang_code)
            QMessageBox.information(self, tr("تنبيه"), "تم تغيير اللغة. يرجى إعادة تشغيل التطبيق لتطبيق التغييرات بشكل كامل.")

    def setup_login_ui(self):
        layout = QVBoxLayout(self.login_widget)
        
        layout.addWidget(QLabel(tr("البريد الإلكتروني:")))
        self.login_email = QLineEdit()
        self.login_email.setPlaceholderText("example@mail.com")
        layout.addWidget(self.login_email)
        
        layout.addWidget(QLabel(tr("كلمة المرور:")))
        self.login_password = QLineEdit()
        self.login_password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.login_password)
        
        login_btn = QPushButton(tr("تسجيل الدخول"))
        login_btn.clicked.connect(self.handle_login)
        layout.addWidget(login_btn)
        
        switch_layout = QHBoxLayout()
        switch_layout.addWidget(QLabel(tr("أليس لديك حساب؟")))
        switch_btn = QPushButton(tr("إنشاء حساب"))
        switch_btn.setObjectName("OutlineButton")
        switch_btn.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(1))
        switch_layout.addWidget(switch_btn)
        
        layout.addStretch()
        layout.addLayout(switch_layout)

    def setup_register_ui(self):
        layout = QVBoxLayout(self.register_widget)
        
        layout.addWidget(QLabel(tr("الاسم الكامل:")))
        self.reg_name = QLineEdit()
        layout.addWidget(self.reg_name)
        
        layout.addWidget(QLabel(tr("البريد الإلكتروني:")))
        self.reg_email = QLineEdit()
        layout.addWidget(self.reg_email)
        
        layout.addWidget(QLabel(tr("كلمة المرور:")))
        self.reg_password = QLineEdit()
        self.reg_password.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.reg_password)
        
        reg_btn = QPushButton(tr("إنشاء حساب"))
        reg_btn.clicked.connect(self.handle_register)
        layout.addWidget(reg_btn)
        
        switch_layout = QHBoxLayout()
        switch_layout.addWidget(QLabel(tr("لديك حساب بالفعل؟")))
        switch_btn = QPushButton(tr("تسجيل الدخول"))
        switch_btn.setObjectName("OutlineButton")
        switch_btn.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
        switch_layout.addWidget(switch_btn)
        
        layout.addStretch()
        layout.addLayout(switch_layout)

    def handle_login(self):
        email = self.login_email.text().strip()
        password = self.login_password.text().strip()
        
        if not email or not password:
            QMessageBox.warning(self, tr("خطأ"), tr("الرجاء ملء جميع الحقول"))
            return
            
        with database.SessionLocal() as db:
            user = crud.get_user_by_email(db, email)
            if not user or not crud.verify_password(password, user.hashed_password):
                QMessageBox.critical(self, tr("خطأ"), tr("بريد إلكتروني أو كلمة مرور غير صحيحة"))
                return
                
            self.current_user_id = user.id
            self.login_successful.emit(user.id)
            self.accept()

    def handle_register(self):
        name = self.reg_name.text().strip()
        email = self.reg_email.text().strip()
        password = self.reg_password.text().strip()
        
        if not name or not email or not password:
            QMessageBox.warning(self, tr("خطأ"), tr("الرجاء ملء جميع الحقول"))
            return
            
        import re
        if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            QMessageBox.warning(self, tr("خطأ"), tr("الرجاء ملء جميع الحقول")) # reusing generic error for missing string
            return
            
        if len(password) < 6:
            QMessageBox.warning(self, tr("خطأ"), tr("كلمة المرور يجب أن تكون 6 أحرف على الأقل"))
            return
            
        with database.SessionLocal() as db:
            existing_user = crud.get_user_by_email(db, email)
            if existing_user:
                QMessageBox.warning(self, tr("خطأ"), tr("الرجاء ملء جميع الحقول")) # Reusing error
                return
                
            user_create = schemas.UserCreate(name=name, email=email, password=password)
            new_user = crud.create_user(db, user_create)
            
            QMessageBox.information(self, tr("نجاح"), tr("تم إنشاء الحساب بنجاح!"))
            self.stacked_widget.setCurrentIndex(0)
            self.login_email.setText(email)
            self.login_password.clear()
