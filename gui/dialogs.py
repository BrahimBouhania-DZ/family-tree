from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                               QLineEdit, QPushButton, QComboBox, QMessageBox, QDateEdit, QFormLayout, QTextEdit, QFileDialog, QScrollArea, QWidget, QTableWidget, QTableWidgetItem, QHeaderView)
from PyQt6.QtCore import Qt, QDate
from gui.i18n import tr, CURRENT_LANG
import database
import crud
import schemas

class PersonDialog(QDialog):
    def __init__(self, tree_id, person_id=None):
        super().__init__()
        self.tree_id = tree_id
        self.person_id = person_id
        self.avatar_path = None
        self.setWindowTitle(tr("إضافة شخص") if not person_id else tr("تعديل شخص"))
        self.resize(450, 600)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        
        main_layout = QVBoxLayout(self)
        
        # Scroll Area Setup
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        self.form_layout = QFormLayout(scroll_widget)
        
        # Basic Info
        self.first_name_input = QLineEdit()
        self.last_name_input = QLineEdit()
        self.gender_combo = QComboBox()
        self.gender_combo.addItems(["male", "female"])
        
        self.birth_date_input = QLineEdit()
        self.birth_date_input.setPlaceholderText("YYYY أو YYYY-MM-DD")
        self.birth_place_input = QLineEdit()
        
        self.death_date_input = QLineEdit()
        self.death_date_input.setPlaceholderText("YYYY أو YYYY-MM-DD")
        self.death_place_input = QLineEdit()
        
        # Avatar
        avatar_layout = QHBoxLayout()
        self.avatar_btn = QPushButton(tr("اختيار صورة..."))
        self.avatar_btn.clicked.connect(self.choose_avatar)
        self.avatar_lbl = QLabel(tr("لم يتم اختيار صورة"))
        self.avatar_lbl.setStyleSheet("color: #A6ADC8; font-size: 11px;")
        avatar_layout.addWidget(self.avatar_btn)
        avatar_layout.addWidget(self.avatar_lbl)
        
        # Social & Lineage
        self.tribe_input = QLineEdit()
        self.clan_input = QLineEdit()
        self.big_family_input = QLineEdit()
        self.small_family_input = QLineEdit()
        self.marital_status_input = QLineEdit()
        
        # Reference names
        self.father_name_input = QLineEdit()
        self.mother_name_input = QLineEdit()
        self.spouses_names_input = QLineEdit()
        
        # Professional & Bio
        self.occupation_input = QLineEdit()
        self.education_input = QLineEdit()
        self.biography_input = QTextEdit()
        self.biography_input.setFixedHeight(80)
        
        # Adding to form layout
        self.form_layout.addRow(tr("الصورة الشخصية:"), avatar_layout)
        self.form_layout.addRow(tr("الاسم الأول *:"), self.first_name_input)
        self.form_layout.addRow(tr("اللقب (العائلة) *:"), self.last_name_input)
        self.form_layout.addRow(tr("الجنس *:"), self.gender_combo)
        
        self.form_layout.addRow(QLabel(tr("<b>الولادة والوفاة</b>")))
        self.form_layout.addRow(tr("تاريخ الميلاد:"), self.birth_date_input)
        self.form_layout.addRow(tr("مكان الميلاد:"), self.birth_place_input)
        self.form_layout.addRow(tr("تاريخ الوفاة:"), self.death_date_input)
        self.form_layout.addRow(tr("مكان الوفاة:"), self.death_place_input)
        
        self.form_layout.addRow(QLabel(tr("<b>النسب والعائلة</b>")))
        self.form_layout.addRow(tr("القبيلة:"), self.tribe_input)
        self.form_layout.addRow(tr("العرش / الفخذ:"), self.clan_input)
        self.form_layout.addRow(tr("العائلة الكبيرة:"), self.big_family_input)
        self.form_layout.addRow(tr("الأسرة الصغيرة:"), self.small_family_input)
        self.form_layout.addRow(tr("الحالة الاجتماعية:"), self.marital_status_input)
        
        self.form_layout.addRow(QLabel(tr("<b>الأسماء المرجعية (للربط التلقائي)</b>")))
        self.form_layout.addRow(tr("اسم الأب:"), self.father_name_input)
        self.form_layout.addRow(tr("اسم الأم:"), self.mother_name_input)
        self.form_layout.addRow(tr("أسماء الزوجات:"), self.spouses_names_input)
        
        self.form_layout.addRow(QLabel(tr("<b>المهنة والسيرة</b>")))
        self.form_layout.addRow(tr("المهنة:"), self.occupation_input)
        self.form_layout.addRow(tr("المستوى التعليمي:"), self.education_input)
        self.form_layout.addRow(tr("السيرة الذاتية:"), self.biography_input)
        
        scroll.setWidget(scroll_widget)
        main_layout.addWidget(scroll)
        
        btn_layout = QHBoxLayout()
        save_btn = QPushButton(tr("حفظ"))
        save_btn.clicked.connect(self.save)
        cancel_btn = QPushButton(tr("إلغاء"))
        cancel_btn.setObjectName("OutlineButton")
        cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        main_layout.addLayout(btn_layout)
        
        if person_id:
            self.load_data()

    def choose_avatar(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "اختر صورة", "", "Images (*.png *.jpg *.jpeg)")
        if file_path:
            import os
            import shutil
            import uuid
            
            # Create avatars directory if it doesn't exist
            avatars_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "media", "avatars")
            os.makedirs(avatars_dir, exist_ok=True)
            
            # Generate unique filename
            ext = os.path.splitext(file_path)[1]
            new_filename = f"{uuid.uuid4().hex}{ext}"
            new_path = os.path.join(avatars_dir, new_filename)
            
            # Copy file
            shutil.copy2(file_path, new_path)
            
            # Save relative path
            self.avatar_path = os.path.join("media", "avatars", new_filename).replace("\\", "/")
            self.avatar_lbl.setText("تم اختيار صورة ✓")

    def load_data(self):
        with database.SessionLocal() as db:
            p = crud.get_person(db, self.person_id)
            if p:
                self.first_name_input.setText(p.first_name or "")
                self.last_name_input.setText(p.last_name or "")
                self.gender_combo.setCurrentText(p.gender)
                self.birth_date_input.setText(p.birth_date or "")
                self.birth_place_input.setText(p.birth_place or "")
                self.death_date_input.setText(p.death_date or "")
                self.death_place_input.setText(p.death_place or "")
                self.tribe_input.setText(p.tribe or "")
                self.clan_input.setText(p.clan or "")
                self.big_family_input.setText(p.big_family or "")
                self.small_family_input.setText(p.small_family or "")
                self.marital_status_input.setText(p.marital_status or "")
                self.father_name_input.setText(p.father_name or "")
                self.mother_name_input.setText(p.mother_name or "")
                self.spouses_names_input.setText(p.spouses_names or "")
                self.occupation_input.setText(p.occupation or "")
                self.education_input.setText(p.education or "")
                self.biography_input.setPlainText(p.biography or "")
                self.avatar_path = p.avatar
                if p.avatar:
                    self.avatar_lbl.setText("يوجد صورة محفوظة ✓")

    def save(self):
        fn = self.first_name_input.text().strip()
        ln = self.last_name_input.text().strip()
        gender = self.gender_combo.currentText()
        bd = self.birth_date_input.text().strip()
        dd = self.death_date_input.text().strip()
        
        if not fn or not ln:
            QMessageBox.warning(self, tr("خطأ"), "الاسم الأول واللقب مطلوبان.")
            return
            
        import re
        date_pattern = r"^((18|19|20)\d{2})(-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01]))?$"
        
        if bd and not re.match(date_pattern, bd):
            QMessageBox.warning(self, tr("خطأ"), "صيغة تاريخ الميلاد غير صحيحة. استخدم YYYY أو YYYY-MM-DD.")
            return
            
        if dd and not re.match(date_pattern, dd):
            QMessageBox.warning(self, tr("خطأ"), "صيغة تاريخ الوفاة غير صحيحة. استخدم YYYY أو YYYY-MM-DD.")
            return
            
        data = {
            "first_name": fn,
            "last_name": ln,
            "gender": gender,
            "birth_date": bd or None,
            "birth_place": self.birth_place_input.text().strip() or None,
            "death_date": dd or None,
            "death_place": self.death_place_input.text().strip() or None,
            "tribe": self.tribe_input.text().strip() or None,
            "clan": self.clan_input.text().strip() or None,
            "big_family": self.big_family_input.text().strip() or None,
            "small_family": self.small_family_input.text().strip() or None,
            "marital_status": self.marital_status_input.text().strip() or None,
            "father_name": self.father_name_input.text().strip() or None,
            "mother_name": self.mother_name_input.text().strip() or None,
            "spouses_names": self.spouses_names_input.text().strip() or None,
            "occupation": self.occupation_input.text().strip() or None,
            "education": self.education_input.text().strip() or None,
            "biography": self.biography_input.toPlainText().strip() or None,
        }
        
        if self.avatar_path:
            data["avatar"] = self.avatar_path
            
        with database.SessionLocal() as db:
            if self.person_id:
                p_update = schemas.PersonUpdate(**data)
                crud.update_person(db, self.person_id, p_update)
            else:
                p_create = schemas.PersonCreate(**data)
                crud.create_person(db, p_create, self.tree_id)
                
        self.accept()


class RelationshipDialog(QDialog):
    def __init__(self, tree_id):
        super().__init__()
        self.tree_id = tree_id
        self.setWindowTitle("إضافة علاقة")
        self.setMinimumWidth(350)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        
        self.layout = QVBoxLayout(self)
        self.form_layout = QFormLayout()
        
        self.p1_combo = QComboBox()
        self.p2_combo = QComboBox()
        self.type_combo = QComboBox()
        self.type_combo.addItems(["parent", "spouse", "sibling", "other"])
        
        self.load_people()
        
        self.form_layout.addRow(tr("الشخص الأول:"), self.p1_combo)
        self.form_layout.addRow(tr("الشخص الثاني:"), self.p2_combo)
        self.form_layout.addRow("نوع العلاقة:", self.type_combo)
        # Hint label
        self.hint_label = QLabel("إذا كان النوع parent، فالشخص الأول هو الوالد والثاني هو الابن.")
        self.hint_label.setStyleSheet("color: #A6ADC8; font-size: 11px;")
        
        self.layout.addLayout(self.form_layout)
        self.layout.addWidget(self.hint_label)
        
        btn_layout = QHBoxLayout()
        save_btn = QPushButton(tr("حفظ"))
        save_btn.clicked.connect(self.save)
        cancel_btn = QPushButton(tr("إلغاء"))
        cancel_btn.setObjectName("OutlineButton")
        cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        
        self.layout.addLayout(btn_layout)

    def load_people(self):
        with database.SessionLocal() as db:
            people = crud.get_people_by_tree(db, self.tree_id)
            for p in people:
                name = f"{p.first_name} {p.last_name}"
                self.p1_combo.addItem(name, p.id)
                self.p2_combo.addItem(name, p.id)

    def save(self):
        p1_id = self.p1_combo.currentData()
        p2_id = self.p2_combo.currentData()
        r_type = self.type_combo.currentText()
        
        if p1_id == p2_id:
            QMessageBox.warning(self, tr("خطأ"), "لا يمكن ربط الشخص بنفسه.")
            return
            
        with database.SessionLocal() as db:
            rel_create = schemas.RelationshipCreate(
                person1_id=p1_id,
                person2_id=p2_id,
                relationship_type=r_type
            )
            try:
                crud.create_relationship(db, rel_create)
                self.accept()
            except ValueError as e:
                QMessageBox.warning(self, tr("خطأ"), str(e))

class StatsDialog(QDialog):
    def __init__(self, tree_id, parent=None):
        super().__init__(parent)
        self.tree_id = tree_id
        self.setWindowTitle(tr("إحصائيات الشجرة"))
        self.resize(300, 200)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        self.layout = QVBoxLayout(self)
        self.load_stats()
        
    def load_stats(self):
        with database.SessionLocal() as db:
            import models
            total = db.query(models.Person).filter(models.Person.tree_id == self.tree_id).count()
            males = db.query(models.Person).filter(models.Person.tree_id == self.tree_id, models.Person.gender == "male").count()
            females = db.query(models.Person).filter(models.Person.tree_id == self.tree_id, models.Person.gender == "female").count()
            rels = db.query(models.Relationship).join(models.Person, models.Relationship.person1_id == models.Person.id).filter(models.Person.tree_id == self.tree_id).count()
            
            lbl_total = QLabel(f"{tr('إجمالي الأفراد:')} {total}")
            lbl_total.setStyleSheet("font-size: 16px; font-weight: bold;")
            self.layout.addWidget(lbl_total)
            
            self.layout.addWidget(QLabel(f"{tr('عدد الذكور:')} {males}"))
            self.layout.addWidget(QLabel(f"{tr('عدد الإناث:')} {females}"))
            self.layout.addWidget(QLabel(f"{tr('إجمالي العلاقات:')} {rels}"))
            self.layout.addStretch()
            
            close_btn = QPushButton(tr("إغلاق"))
            close_btn.clicked.connect(self.accept)
            self.layout.addWidget(close_btn)

class KinshipDialog(QDialog):
    def __init__(self, tree_id, parent=None):
        super().__init__(parent)
        self.tree_id = tree_id
        self.setWindowTitle(tr("حساب صلة القرابة"))
        self.resize(400, 250)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        self.layout = QVBoxLayout(self)
        
        self.p1_combo = QComboBox()
        self.p2_combo = QComboBox()
        self.result_lbl = QLabel("")
        self.result_lbl.setStyleSheet("font-weight: bold; color: #A6E3A1; margin-top: 15px;")
        
        with database.SessionLocal() as db:
            people = crud.get_people_by_tree(db, self.tree_id)
            for p in people:
                self.p1_combo.addItem(f"{p.first_name} {p.last_name}", p.id)
                self.p2_combo.addItem(f"{p.first_name} {p.last_name}", p.id)
                
        self.layout.addWidget(QLabel(tr("الشخص الأول:")))
        self.layout.addWidget(self.p1_combo)
        self.layout.addWidget(QLabel(tr("الشخص الثاني:")))
        self.layout.addWidget(self.p2_combo)
        
        calc_btn = QPushButton(tr("احسب صلة القرابة"))
        calc_btn.clicked.connect(self.calculate)
        self.layout.addWidget(calc_btn)
        self.layout.addWidget(self.result_lbl)
        self.layout.addStretch()
        
    def calculate(self):
        p1_id = self.p1_combo.currentData()
        p2_id = self.p2_combo.currentData()
        if p1_id == p2_id:
            self.result_lbl.setText("الرجاء اختيار شخصين مختلفين.")
            return
            
        with database.SessionLocal() as db:
            result = crud.calculate_relationship(db, p1_id, p2_id)
            if "error" in result:
                self.result_lbl.setText(result["error"])
            else:
                self.result_lbl.setText(f"النتيجة: {result.get('path_arabic', 'لا توجد نتيجة')}")

class ManageRelationshipsDialog(QDialog):
    def __init__(self, tree_id, parent=None):
        super().__init__(parent)
        self.tree_id = tree_id
        self.setWindowTitle(tr("إدارة العلاقات"))
        self.resize(500, 400)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        self.layout = QVBoxLayout(self)
        
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels([tr("الشخص 1"), tr("الرابط"), tr("الشخص 2"), tr("الإجراء")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.layout.addWidget(self.table)
        
        self.load_data()
        
    def load_data(self):
        self.table.setRowCount(0)
        with database.SessionLocal() as db:
            import models
            rels = db.query(models.Relationship).join(models.Person, models.Relationship.person1_id == models.Person.id).filter(models.Person.tree_id == self.tree_id).all()
            for r in rels:
                p1 = db.query(models.Person).filter(models.Person.id == r.person1_id).first()
                p2 = db.query(models.Person).filter(models.Person.id == r.person2_id).first()
                if not p1 or not p2: continue
                
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(f"{p1.first_name} {p1.last_name}"))
                self.table.setItem(row, 1, QTableWidgetItem(r.relationship_type))
                self.table.setItem(row, 2, QTableWidgetItem(f"{p2.first_name} {p2.last_name}"))
                
                del_btn = QPushButton(tr("حذف"))
                del_btn.setObjectName("DangerButton")
                del_btn.clicked.connect(lambda checked, rid=r.id: self.delete_rel(rid))
                self.table.setCellWidget(row, 3, del_btn)

    def delete_rel(self, rel_id):
        reply = QMessageBox.question(self, tr("تأكيد الحذف"), tr("هل أنت متأكد من حذف هذه العلاقة؟"))
        if reply == QMessageBox.StandardButton.Yes:
            with database.SessionLocal() as db:
                import models
                rel = db.query(models.Relationship).filter(models.Relationship.id == rel_id).first()
                if rel:
                    db.delete(rel)
                    db.commit()
            self.load_data()
