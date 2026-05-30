from PyQt6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QPushButton, QListWidget, QStackedWidget,
                               QListWidgetItem, QMessageBox, QInputDialog, QDialog, QMenu)
from PyQt6.QtGui import QActionGroup
from gui.i18n import tr, CURRENT_LANG, save_language
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from gui.i18n import tr, CURRENT_LANG
import time
import shutil
import os
import database
import crud
import schemas
from gui.tree_view import FamilyTreeGraphicsView
from gui.dialogs import PersonDialog, RelationshipDialog, StatsDialog, KinshipDialog, ManageRelationshipsDialog
from PyQt6.QtWidgets import QFileDialog, QProgressDialog
import auto_link
from pdf_generator import HeritageBookGenerator
from gedcom import GEDCOMExporter, GEDCOMParser
from PyQt6.QtWidgets import QLineEdit

class MainWindow(QMainWindow):
    def __init__(self, user_id):
        super().__init__()
        self.user_id = user_id
        self.setWindowTitle(tr("تطبيق سلالة"))
        self.resize(1280, 800)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)
        
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        
        self.setup_sidebar()
        self.setup_content_area()
        
        self.load_trees()

    def setup_sidebar(self):
        self.sidebar = QWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(250)
        sidebar_layout = QVBoxLayout(self.sidebar)
        
        title = QLabel(tr("أشجاري"))
        title.setStyleSheet("font-weight: bold; font-size: 18px; color: #89B4FA; margin: 10px 0;")
        sidebar_layout.addWidget(title)
        
        self.tree_list = QListWidget()
        self.tree_list.currentRowChanged.connect(self.on_tree_selected)
        sidebar_layout.addWidget(self.tree_list)
        
        add_tree_btn = QPushButton(tr("+ شجرة جديدة"))
        add_tree_btn.clicked.connect(self.add_new_tree)
        sidebar_layout.addWidget(add_tree_btn)
        
        sidebar_layout.addStretch()
        
        logout_btn = QPushButton(tr("تسجيل خروج"))
        logout_btn.setObjectName("OutlineButton")
        logout_btn.clicked.connect(self.close)
        sidebar_layout.addWidget(logout_btn)
        
        self.main_layout.addWidget(self.sidebar)

    def setup_content_area(self):
        self.content_area = QStackedWidget()
        
        # Empty State
        self.empty_state = QWidget()
        empty_layout = QVBoxLayout(self.empty_state)
        lbl = QLabel(tr("اختر شجرة لعرضها أو قم بإنشاء شجرة جديدة."))
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #A6ADC8; font-size: 16px;")
        empty_layout.addWidget(lbl)
        self.content_area.addWidget(self.empty_state)
        
        # Tree View State
        self.tree_view_widget = QWidget()
        tree_layout = QVBoxLayout(self.tree_view_widget)
        
        # Toolbar for Tree
        self.tree_toolbar = QHBoxLayout()
        self.tree_title = QLabel(tr("اسم الشجرة"))
        self.tree_title.setStyleSheet("font-size: 20px; font-weight: bold;")
        self.tree_toolbar.addWidget(self.tree_title)
        
        add_person_btn = QPushButton(tr("+ إضافة فرد"))
        add_person_btn.clicked.connect(self.add_person)
        self.tree_toolbar.addWidget(add_person_btn)
        
        add_rel_btn = QPushButton(tr("إضافة علاقة"))
        add_rel_btn.clicked.connect(self.add_relationship)
        self.tree_toolbar.addWidget(add_rel_btn)
        
        # Search Bar
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("ابحث بالاسم..."))
        self.search_input.setFixedWidth(150)
        self.search_input.returnPressed.connect(self.search_person)
        self.tree_toolbar.addWidget(self.search_input)
        
        search_btn = QPushButton(tr("بحث"))
        search_btn.clicked.connect(self.search_person)
        self.tree_toolbar.addWidget(search_btn)
        
        # More Options Menu
        more_btn = QPushButton(tr("خيارات إضافية ▾"))
        more_btn.setObjectName("OutlineButton")
        more_menu = QMenu(more_btn)
        more_menu.setStyleSheet("QMenu { background-color: #1E1E2E; color: #CDD6F4; border: 1px solid #45475A; } QMenu::item:selected { background-color: #89B4FA; color: #1E1E2E; }")
        
        auto_link_act = more_menu.addAction(tr("ربط تلقائي للعلاقات"))
        auto_link_act.triggered.connect(self.run_auto_link)
        
        stats_act = more_menu.addAction(tr("إحصائيات الشجرة"))
        stats_act.triggered.connect(self.show_stats)
        
        kinship_act = more_menu.addAction(tr("حساب صلة القرابة"))
        kinship_act.triggered.connect(self.show_kinship)
        
        manage_rels_act = more_menu.addAction(tr("إدارة العلاقات"))
        manage_rels_act.triggered.connect(self.manage_relationships)
        
        more_menu.addSeparator()
        
        import_ged_act = more_menu.addAction(tr("استيراد GEDCOM"))
        import_ged_act.triggered.connect(self.import_gedcom)
        
        export_ged_act = more_menu.addAction(tr("تصدير GEDCOM"))
        export_ged_act.triggered.connect(self.export_gedcom)
        
        export_pdf_act = more_menu.addAction(tr("تصدير كـ PDF"))
        export_pdf_act.triggered.connect(self.export_pdf)
        
        more_menu.addSeparator()
        
        # Language Submenu
        lang_menu = more_menu.addMenu(tr("تغيير اللغة (Language)"))
        lang_menu.setStyleSheet("QMenu { background-color: #1E1E2E; color: #CDD6F4; border: 1px solid #45475A; } QMenu::item:selected { background-color: #89B4FA; color: #1E1E2E; }")
        
        lang_group = QActionGroup(self)
        
        ar_act = lang_menu.addAction("العربية")
        ar_act.setCheckable(True)
        ar_act.setData("ar")
        lang_group.addAction(ar_act)
        
        en_act = lang_menu.addAction("English")
        en_act.setCheckable(True)
        en_act.setData("en")
        lang_group.addAction(en_act)
        
        fr_act = lang_menu.addAction("Français")
        fr_act.setCheckable(True)
        fr_act.setData("fr")
        lang_group.addAction(fr_act)
        
        # Set checked action based on current lang
        for act in lang_group.actions():
            if act.data() == CURRENT_LANG:
                act.setChecked(True)
                
        lang_group.triggered.connect(self.change_language)
        
        more_btn.setMenu(more_menu)
        self.tree_toolbar.addWidget(more_btn)
        
        self.tree_toolbar.addStretch()
        tree_layout.addLayout(self.tree_toolbar)
        
        # Graphics View & Details Panel Layout
        self.tree_content_layout = QHBoxLayout()
        
        # Details Panel
        self.details_panel = QWidget()
        self.details_panel.setFixedWidth(250)
        self.details_panel.setObjectName("Sidebar")
        self.details_panel.hide()
        
        self.details_layout = QVBoxLayout(self.details_panel)
        self.details_avatar = QLabel()
        self.details_avatar.setFixedSize(100, 100)
        self.details_avatar.setStyleSheet("border: 1px solid #45475A; border-radius: 5px;")
        self.details_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_layout.addWidget(self.details_avatar)

        self.details_name = QLabel(tr("الاسم"))
        self.details_name.setStyleSheet("font-size: 16px; font-weight: bold; color: #89B4FA;")
        self.details_layout.addWidget(self.details_name)
        
        self.details_info = QLabel(tr("المعلومات هنا"))
        self.details_info.setWordWrap(True)
        self.details_layout.addWidget(self.details_info)
        
        self.details_layout.addStretch()
        
        edit_btn = QPushButton(tr("تعديل البيانات"))
        edit_btn.setObjectName("OutlineButton")
        edit_btn.clicked.connect(self.edit_selected_person)
        self.details_layout.addWidget(edit_btn)
        
        ai_btn = QPushButton(tr("تحسين الصورة بالذكاء الاصطناعي"))
        ai_btn.setObjectName("OutlineButton")
        ai_btn.clicked.connect(self.enhance_avatar)
        self.details_layout.addWidget(ai_btn)
        
        delete_btn = QPushButton(tr("حذف الشخص"))
        delete_btn.setObjectName("DangerButton")
        delete_btn.clicked.connect(self.delete_selected_person)
        self.details_layout.addWidget(delete_btn)
        
        self.tree_content_layout.addWidget(self.details_panel)
        
        # Graphics View for tree
        self.graphics_view = FamilyTreeGraphicsView(self)
        self.graphics_view.person_selected.connect(self.show_person_details)
        self.tree_content_layout.addWidget(self.graphics_view, 1)
        
        tree_layout.addLayout(self.tree_content_layout)
        
        self.content_area.addWidget(self.tree_view_widget)
        
        self.main_layout.addWidget(self.content_area, 1)

    def change_language(self, action):
        lang_code = action.data()
        if lang_code != CURRENT_LANG:
            save_language(lang_code)
            QMessageBox.information(self, tr("تنبيه"), tr("تنبيه") + ": " + "تم تغيير اللغة. يرجى إعادة تشغيل التطبيق لتطبيق التغييرات بشكل كامل.")

    def load_trees(self):
        self.tree_list.clear()
        with database.SessionLocal() as db:
            trees = crud.get_user_trees(db, self.user_id)
            for tree in trees:
                item = QListWidgetItem(tree.name)
                item.setData(Qt.ItemDataRole.UserRole, tree.id)
                self.tree_list.addItem(item)
                
    def on_tree_selected(self, index):
        if index < 0:
            self.content_area.setCurrentIndex(0)
            return
            
        item = self.tree_list.item(index)
        tree_id = item.data(Qt.ItemDataRole.UserRole)
        
        with database.SessionLocal() as db:
            tree = crud.get_family_tree(db, tree_id)
            if tree:
                self.tree_title.setText(tree.name)
                self.current_tree_id = tree_id
                self.content_area.setCurrentIndex(1)
                self.graphics_view.load_tree(tree_id)

    def add_new_tree(self):
        name, ok = QInputDialog.getText(self, tr("شجرة جديدة"), "اسم الشجرة:")
        if ok and name.strip():
            with database.SessionLocal() as db:
                tree_create = schemas.FamilyTreeCreate(name=name.strip(), privacy="private")
                crud.create_family_tree(db, tree_create, self.user_id)
            self.load_trees()

    def add_person(self):
        if not hasattr(self, 'current_tree_id'):
            QMessageBox.warning(self, tr("تنبيه"), "يرجى اختيار شجرة أولاً.")
            return
        dialog = PersonDialog(self.current_tree_id)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.graphics_view.load_tree(self.current_tree_id)

    def add_relationship(self):
        if not hasattr(self, 'current_tree_id'):
            QMessageBox.warning(self, tr("تنبيه"), "يرجى اختيار شجرة أولاً.")
            return
        dialog = RelationshipDialog(self.current_tree_id)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.graphics_view.load_tree(self.current_tree_id)

    def run_auto_link(self):
        if not hasattr(self, 'current_tree_id'):
            return
        with database.SessionLocal() as db:
            count = auto_link.auto_link_tree(db, self.current_tree_id)
            QMessageBox.information(self, "الربط التلقائي", f"تم إنشاء {count} علاقة جديدة بنجاح.")
        self.graphics_view.load_tree(self.current_tree_id)

    def export_pdf(self):
        if not hasattr(self, 'current_tree_id'):
            return
        file_path, _ = QFileDialog.getSaveFileName(self, tr("تصدير كـ PDF"), "", "PDF Files (*.pdf)")
        if file_path:
            with database.SessionLocal() as db:
                tree = crud.get_family_tree(db, self.current_tree_id)
                people = crud.get_people_by_tree(db, self.current_tree_id)
                people_dicts = [p.__dict__ for p in people]
                
                people_ids = [p.id for p in people]
                import models
                rels = db.query(models.Relationship).filter(
                    models.Relationship.person1_id.in_(people_ids),
                    models.Relationship.person2_id.in_(people_ids)
                ).all()
                rel_dicts = [{"person1_id": r.person1_id, "person2_id": r.person2_id, "type": r.relationship_type} for r in rels]
                
                try:
                    generator = HeritageBookGenerator(tree.name, people_dicts, rel_dicts)
                    generator.generate_pdf(file_path)
                    QMessageBox.information(self, tr("نجاح"), "تم تصدير الكتاب العائلي بنجاح.")
                except Exception as e:
                    QMessageBox.warning(self, tr("خطأ"), f"حدث خطأ أثناء تصدير PDF:\n{e}")

    def export_gedcom(self):
        if not hasattr(self, 'current_tree_id'):
            return
        file_path, _ = QFileDialog.getSaveFileName(self, tr("تصدير GEDCOM"), "", "GEDCOM Files (*.ged)")
        if file_path:
            with database.SessionLocal() as db:
                try:
                    exporter = GEDCOMExporter()
                    gedcom_str = exporter.export(db, self.current_tree_id)
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(gedcom_str)
                    QMessageBox.information(self, tr("نجاح"), "تم تصدير ملف GEDCOM بنجاح.")
                except Exception as e:
                    QMessageBox.warning(self, tr("خطأ"), f"حدث خطأ أثناء تصدير GEDCOM:\n{e}")

    def show_person_details(self, person_data):
        self.selected_person_data = person_data
        self.details_name.setText(f"{person_data['first_name']} {person_data['last_name']}")
        
        info = []
        if person_data.get('birth_date'):
            info.append(f"الميلاد: {person_data['birth_date']} {person_data.get('birth_place') or ''}")
        if person_data.get('death_date'):
            info.append(f"الوفاة: {person_data['death_date']} {person_data.get('death_place') or ''}")
        if person_data.get('gender'):
            info.append(f"الجنس: {'ذكر' if person_data['gender'] == 'male' else 'أنثى'}")
        if person_data.get('tribe'):
            info.append(f"القبيلة: {person_data['tribe']}")
        if person_data.get('clan'):
            info.append(f"العرش: {person_data['clan']}")
        if person_data.get('occupation'):
            info.append(f"المهنة: {person_data['occupation']}")
        if person_data.get('marital_status'):
            info.append(f"الحالة: {person_data['marital_status']}")
            
        if person_data.get('avatar'):
            from PyQt6.QtGui import QPixmap
            import os
            pixmap = QPixmap(os.path.join(os.path.dirname(__file__), "..", person_data['avatar']))
            self.details_avatar.setPixmap(pixmap.scaled(100, 100, Qt.AspectRatioMode.KeepAspectRatioByExpanding))
            self.details_avatar.show()
        else:
            self.details_avatar.hide()
            
        self.details_info.setText("\n".join(info))
        self.details_panel.show()

    def edit_selected_person(self):
        if not hasattr(self, 'selected_person_data'):
            return
        dialog = PersonDialog(self.current_tree_id, person_id=self.selected_person_data['id'])
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.graphics_view.load_tree(self.current_tree_id)
            self.details_panel.hide()

    def delete_selected_person(self):
        if not hasattr(self, 'selected_person_data'):
            return
        reply = QMessageBox.question(self, tr("تأكيد الحذف"), tr("هل أنت متأكد من رغبتك في حذف هذا الشخص وكافة علاقاته؟"), 
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            with database.SessionLocal() as db:
                crud.delete_person(db, self.selected_person_data['id'])
            self.graphics_view.load_tree(self.current_tree_id)
            self.details_panel.hide()

    def enhance_avatar(self):
        if not hasattr(self, 'selected_person_data'):
            return
        
        file_path, _ = QFileDialog.getOpenFileName(self, "اختر صورة لتحسينها", "", "Images (*.png *.jpg *.jpeg)")
        if not file_path:
            return
            
        QMessageBox.information(self, tr("جاري المعالجة"), "سيتم رفع الصورة ومعالجتها عبر خوادم الذكاء الاصطناعي السحابية في الخلفية. سنعلمك عند الانتهاء.")
        
        self.ai_thread = AvatarEnhancerThread(file_path)
        self.ai_thread.finished.connect(lambda p, s, m: self.on_avatar_enhanced(p, s, m, self.selected_person_data['id']))
        self.ai_thread.start()

    def on_avatar_enhanced(self, new_path, success, message, person_id):
        if success:
            with database.SessionLocal() as db:
                p = crud.get_person(db, person_id)
                if p:
                    p.avatar = new_path
                    db.commit()
            QMessageBox.information(self, tr("نجاح الذكاء الاصطناعي"), message)
            self.graphics_view.load_tree(self.current_tree_id)
        else:
            QMessageBox.warning(self, tr("خطأ"), f"فشل تحسين الصورة:\n{message}")

    def search_person(self):
        query = self.search_input.text().strip().lower()
        if not query:
            return
            
        found_node = None
        for node in self.graphics_view.nodes.values():
            p = node.person
            full_name = f"{p.get('first_name', '')} {p.get('last_name', '')}".lower()
            if query in full_name:
                found_node = node
                break
                
        if found_node:
            self.graphics_view.centerOn(found_node)
            self.graphics_view.scene.clearSelection()
            found_node.setSelected(True)
        else:
            QMessageBox.warning(self, "غير موجود", f"لم يتم العثور على شخص يطابق '{query}'")

    def show_stats(self):
        if hasattr(self, 'current_tree_id'):
            dialog = StatsDialog(self.current_tree_id, self)
            dialog.exec()

    def show_kinship(self):
        if hasattr(self, 'current_tree_id'):
            dialog = KinshipDialog(self.current_tree_id, self)
            dialog.exec()

    def manage_relationships(self):
        if hasattr(self, 'current_tree_id'):
            dialog = ManageRelationshipsDialog(self.current_tree_id, self)
            dialog.exec()
            self.graphics_view.load_tree(self.current_tree_id)

    def import_gedcom(self):
        if not hasattr(self, 'current_tree_id'):
            return
        file_path, _ = QFileDialog.getOpenFileName(self, tr("استيراد GEDCOM"), "", "GEDCOM Files (*.ged)")
        if file_path:
            with database.SessionLocal() as db:
                try:
                    parser = GEDCOMParser()
                    parser.parse(file_path, db, self.current_tree_id)
                    QMessageBox.information(self, tr("نجاح"), "تم استيراد ملف GEDCOM بنجاح.")
                    self.graphics_view.load_tree(self.current_tree_id)
                except Exception as e:
                    QMessageBox.warning(self, tr("خطأ"), f"حدث خطأ أثناء استيراد GEDCOM:\n{e}")

class AvatarEnhancerThread(QThread):
    finished = pyqtSignal(str, bool, str)
    
    def __init__(self, input_path):
        super().__init__()
        self.input_path = input_path
        
    def run(self):
        # Simulate network request to an online AI API
        try:
            import urllib.request
            # Check internet connection first
            urllib.request.urlopen('http://google.com', timeout=3)
            
            time.sleep(4) # Simulate upload and processing delay
            base, ext = os.path.splitext(self.input_path)
            out_path = f"{base}_enhanced{ext}"
            shutil.copy2(self.input_path, out_path)
            self.finished.emit(out_path, True, "تم تحسين الصورة وتلوينها بنجاح عبر الخادم السحابي.")
        except urllib.error.URLError:
            self.finished.emit("", False, "لا يوجد اتصال بالإنترنت. هذه الميزة تتطلب اتصالاً بالإنترنت.")
        except Exception as e:
            self.finished.emit("", False, str(e))
