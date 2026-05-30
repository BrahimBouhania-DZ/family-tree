import re
import os

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Add import
    if "from gui.i18n import tr, CURRENT_LANG" not in content:
        if "from PyQt6.QtCore import Qt" in content and "QThread" in content:
            content = content.replace("from PyQt6.QtCore import Qt, QThread, pyqtSignal", "from PyQt6.QtCore import Qt, QThread, pyqtSignal\nfrom gui.i18n import tr, CURRENT_LANG")
        else:
            content = content.replace("from PyQt6.QtCore import Qt, QDate", "from PyQt6.QtCore import Qt, QDate\nfrom gui.i18n import tr, CURRENT_LANG")

    # Fix layout direction
    content = content.replace("self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)", "self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)")

    reps = [
        ('"سُلالة - شجرة العائلة"', 'tr("تطبيق سلالة")'),
        ('"أشجاري"', 'tr("أشجاري")'),
        ('"+ شجرة جديدة"', 'tr("+ شجرة جديدة")'),
        ('"تسجيل الخروج"', 'tr("تسجيل خروج")'),
        ('"اختر شجرة لعرضها أو قم بإنشاء شجرة جديدة."', 'tr("اختر شجرة لعرضها أو قم بإنشاء شجرة جديدة.")'),
        ('"اسم الشجرة"', 'tr("اسم الشجرة")'),
        ('"+ إضافة فرد"', 'tr("+ إضافة فرد")'),
        ('"إضافة علاقة"', 'tr("إضافة علاقة")'),
        ('"ابحث بالاسم..."', 'tr("ابحث بالاسم...")'),
        ('"بحث"', 'tr("بحث")'),
        ('"خيارات إضافية ▾"', 'tr("خيارات إضافية ▾")'),
        ('"ربط تلقائي للعلاقات"', 'tr("ربط تلقائي للعلاقات")'),
        ('"إحصائيات الشجرة"', 'tr("إحصائيات الشجرة")'),
        ('"حساب صلة القرابة"', 'tr("حساب صلة القرابة")'),
        ('"إدارة العلاقات"', 'tr("إدارة العلاقات")'),
        ('"استيراد GEDCOM"', 'tr("استيراد GEDCOM")'),
        ('"تصدير GEDCOM"', 'tr("تصدير GEDCOM")'),
        ('"تصدير كـ PDF"', 'tr("تصدير كـ PDF")'),
        ('"الاسم"', 'tr("الاسم")'),
        ('"المعلومات هنا"', 'tr("المعلومات هنا")'),
        ('"تعديل البيانات"', 'tr("تعديل البيانات")'),
        ('"تحسين الصورة بالذكاء الاصطناعي"', 'tr("تحسين الصورة بالذكاء الاصطناعي")'),
        ('"حذف الشخص"', 'tr("حذف الشخص")'),
        ('"تنبيه"', 'tr("تنبيه")'),
        ('"شجرة جديدة"', 'tr("شجرة جديدة")'),
        ('"خطأ"', 'tr("خطأ")'),
        ('"نجاح"', 'tr("نجاح")'),
        ('"تأكيد الحذف"', 'tr("تأكيد الحذف")'),
        ('"هل أنت متأكد من رغبتك في حذف هذا الشخص وكافة علاقاته؟"', 'tr("هل أنت متأكد من رغبتك في حذف هذا الشخص وكافة علاقاته؟")'),
        ('"جاري المعالجة"', 'tr("جاري المعالجة")'),
        ('"نجاح الذكاء الاصطناعي"', 'tr("نجاح الذكاء الاصطناعي")')
    ]
    for old, new in reps:
        content = content.replace(old, new)

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

def process_dialogs():
    filepath = "gui/dialogs.py"
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Add import
    if "from gui.i18n import tr, CURRENT_LANG" not in content:
        content = content.replace("from PyQt6.QtCore import Qt, QDate", "from PyQt6.QtCore import Qt, QDate\nfrom gui.i18n import tr, CURRENT_LANG")

    # Fix layout direction
    content = content.replace("self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)", "self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if CURRENT_LANG == 'ar' else Qt.LayoutDirection.LeftToRight)")

    reps = [
        ('"إضافة شخص"', 'tr("إضافة شخص")'),
        ('"تعديل شخص"', 'tr("تعديل شخص")'),
        ('"الصورة الشخصية:"', 'tr("الصورة الشخصية:")'),
        ('"اختيار صورة..."', 'tr("اختيار صورة...")'),
        ('"لم يتم اختيار صورة"', 'tr("لم يتم اختيار صورة")'),
        ('"الاسم الأول *:"', 'tr("الاسم الأول *:")'),
        ('"اللقب (العائلة) *:"', 'tr("اللقب (العائلة) *:")'),
        ('"الجنس *:"', 'tr("الجنس *:")'),
        ('"<b>الولادة والوفاة</b>"', 'tr("<b>الولادة والوفاة</b>")'),
        ('"تاريخ الميلاد:"', 'tr("تاريخ الميلاد:")'),
        ('"مكان الميلاد:"', 'tr("مكان الميلاد:")'),
        ('"تاريخ الوفاة:"', 'tr("تاريخ الوفاة:")'),
        ('"مكان الوفاة:"', 'tr("مكان الوفاة:")'),
        ('"<b>النسب والعائلة</b>"', 'tr("<b>النسب والعائلة</b>")'),
        ('"القبيلة:"', 'tr("القبيلة:")'),
        ('"العرش / الفخذ:"', 'tr("العرش / الفخذ:")'),
        ('"العائلة الكبيرة:"', 'tr("العائلة الكبيرة:")'),
        ('"الأسرة الصغيرة:"', 'tr("الأسرة الصغيرة:")'),
        ('"الحالة الاجتماعية:"', 'tr("الحالة الاجتماعية:")'),
        ('"<b>الأسماء المرجعية (للربط التلقائي)</b>"', 'tr("<b>الأسماء المرجعية (للربط التلقائي)</b>")'),
        ('"اسم الأب:"', 'tr("اسم الأب:")'),
        ('"اسم الأم:"', 'tr("اسم الأم:")'),
        ('"أسماء الزوجات:"', 'tr("أسماء الزوجات:")'),
        ('"<b>المهنة والسيرة</b>"', 'tr("<b>المهنة والسيرة</b>")'),
        ('"المهنة:"', 'tr("المهنة:")'),
        ('"المستوى التعليمي:"', 'tr("المستوى التعليمي:")'),
        ('"السيرة الذاتية:"', 'tr("السيرة الذاتية:")'),
        ('"حفظ"', 'tr("حفظ")'),
        ('"إلغاء"', 'tr("إلغاء")'),
        ('"إغلاق"', 'tr("إغلاق")'),
        ('"خطأ"', 'tr("خطأ")'),
        ('"نجاح"', 'tr("نجاح")'),
        ('"إحصائيات الشجرة"', 'tr("إحصائيات الشجرة")'),
        ('"حساب صلة القرابة"', 'tr("حساب صلة القرابة")'),
        ('"إدارة العلاقات"', 'tr("إدارة العلاقات")'),
        ('"الشخص الأول:"', 'tr("الشخص الأول:")'),
        ('"الشخص الثاني:"', 'tr("الشخص الثاني:")'),
        ('"احسب صلة القرابة"', 'tr("احسب صلة القرابة")')
    ]
    for old, new in reps:
        content = content.replace(old, new)

    # Some dynamic strings f"..."
    content = content.replace('f"إجمالي الأفراد: {total}"', 'f"{tr(\'إجمالي الأفراد:\')} {total}"')
    content = content.replace('f"عدد الذكور: {males}"', 'f"{tr(\'عدد الذكور:\')} {males}"')
    content = content.replace('f"عدد الإناث: {females}"', 'f"{tr(\'عدد الإناث:\')} {females}"')
    content = content.replace('f"إجمالي العلاقات: {rels}"', 'f"{tr(\'إجمالي العلاقات:\')} {rels}"')
    content = content.replace('["الشخص 1", "الرابط", "الشخص 2", "الإجراء"]', '[tr("الشخص 1"), tr("الرابط"), tr("الشخص 2"), tr("الإجراء")]')
    content = content.replace('"حذف"', 'tr("حذف")')
    content = content.replace('"تأكيد الحذف"', 'tr("تأكيد الحذف")')
    content = content.replace('"هل أنت متأكد من حذف هذه العلاقة؟"', 'tr("هل أنت متأكد من حذف هذه العلاقة؟")')

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

process_file("gui/main_window.py")
process_dialogs()
