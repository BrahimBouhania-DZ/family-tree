import json
import os

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "settings.json")

TRANSLATIONS = {
    "en": {
        "تسجيل الدخول": "Login",
        "إنشاء حساب": "Sign Up",
        "البريد الإلكتروني:": "Email:",
        "كلمة المرور:": "Password:",
        "الاسم الكامل:": "Full Name:",
        "تأكيد كلمة المرور:": "Confirm Password:",
        "هل نسيت كلمة المرور؟": "Forgot Password?",
        "أليس لديك حساب؟": "Don't have an account?",
        "لديك حساب بالفعل؟": "Already have an account?",
        "تسجيل": "Register",
        "تنبيه": "Warning",
        "خطأ": "Error",
        "نجاح": "Success",
        "تطبيق سلالة": "Sulala Family Tree",
        "الرجاء ملء جميع الحقول": "Please fill all fields",
        "كلمة المرور يجب أن تكون 6 أحرف على الأقل": "Password must be at least 6 characters",
        "كلمتا المرور غير متطابقتين": "Passwords do not match",
        "تم إنشاء الحساب بنجاح!": "Account created successfully!",
        "بريد إلكتروني أو كلمة مرور غير صحيحة": "Invalid email or password",
        
        # MainWindow
        "شجرة عائلة جديدة": "New Family Tree",
        "+ إضافة شجرة": "+ Add Tree",
        "+ إضافة فرد": "+ Add Person",
        "إضافة علاقة": "Add Relationship",
        "بحث": "Search",
        "ابحث بالاسم...": "Search by name...",
        "خيارات إضافية ▾": "More Options ▾",
        "ربط تلقائي للعلاقات": "Auto-Link Relationships",
        "إحصائيات الشجرة": "Tree Stats",
        "حساب صلة القرابة": "Calculate Kinship",
        "إدارة العلاقات": "Manage Relationships",
        "استيراد GEDCOM": "Import GEDCOM",
        "تصدير GEDCOM": "Export GEDCOM",
        "تصدير كـ PDF": "Export as PDF",
        "الاسم": "Name",
        "تعديل البيانات": "Edit Details",
        "تحسين الصورة بالذكاء الاصطناعي": "AI Avatar Enhancement",
        "حذف الشخص": "Delete Person",
        "تسجيل خروج": "Logout",
        "تأكيد الحذف": "Confirm Deletion",
        "هل أنت متأكد من رغبتك في حذف هذا الشخص وكافة علاقاته؟": "Are you sure you want to delete this person and all their relationships?",
        "نجاح الذكاء الاصطناعي": "AI Success",
        
        # Dialogs
        "إضافة شخص": "Add Person",
        "تعديل شخص": "Edit Person",
        "الصورة الشخصية:": "Avatar:",
        "اختيار صورة...": "Choose Image...",
        "لم يتم اختيار صورة": "No image selected",
        "تم اختيار صورة ✓": "Image selected ✓",
        "الاسم الأول *:": "First Name *:",
        "اللقب (العائلة) *:": "Last Name *:",
        "الجنس *:": "Gender *:",
        "ذكر": "Male",
        "أنثى": "Female",
        "الولادة والوفاة": "Birth & Death",
        "تاريخ الميلاد:": "Birth Date:",
        "مكان الميلاد:": "Birth Place:",
        "تاريخ الوفاة:": "Death Date:",
        "مكان الوفاة:": "Death Place:",
        "النسب والعائلة": "Lineage & Family",
        "القبيلة:": "Tribe:",
        "العرش / الفخذ:": "Clan:",
        "العائلة الكبيرة:": "Extended Family:",
        "الأسرة الصغيرة:": "Nuclear Family:",
        "الحالة الاجتماعية:": "Marital Status:",
        "الأسماء المرجعية (للربط التلقائي)": "Reference Names (Auto-Link)",
        "اسم الأب:": "Father's Name:",
        "اسم الأم:": "Mother's Name:",
        "أسماء الزوجات:": "Spouses' Names:",
        "المهنة والسيرة": "Profession & Biography",
        "المهنة:": "Occupation:",
        "المستوى التعليمي:": "Education Level:",
        "السيرة الذاتية:": "Biography:",
        "حفظ": "Save",
        "إلغاء": "Cancel",
        "إغلاق": "Close",
        
        "إجمالي الأفراد:": "Total People:",
        "عدد الذكور:": "Total Males:",
        "عدد الإناث:": "Total Females:",
        "إجمالي العلاقات:": "Total Relationships:",
        "الشخص الأول:": "First Person:",
        "الشخص الثاني:": "Second Person:",
        "احسب صلة القرابة": "Calculate Kinship",
        "النتيجة:": "Result:",
        "الشخص 1": "Person 1",
        "الرابط": "Link",
        "الشخص 2": "Person 2",
        "الإجراء": "Action",
        "حذف": "Delete"
    },
    "fr": {
        "تسجيل الدخول": "Connexion",
        "إنشاء حساب": "S'inscrire",
        "البريد الإلكتروني:": "E-mail :",
        "كلمة المرور:": "Mot de passe :",
        "الاسم الكامل:": "Nom complet :",
        "تأكيد كلمة المرور:": "Confirmer le mot de passe :",
        "هل نسيت كلمة المرور؟": "Mot de passe oublié ?",
        "أليس لديك حساب؟": "Vous n'avez pas de compte ?",
        "لديك حساب بالفعل؟": "Vous avez déjà un compte ?",
        "تسجيل": "S'inscrire",
        "تنبيه": "Avertissement",
        "خطأ": "Erreur",
        "نجاح": "Succès",
        "تطبيق سلالة": "Arbre Généalogique Sulala",
        "الرجاء ملء جميع الحقول": "Veuillez remplir tous les champs",
        "كلمة المرور يجب أن تكون 6 أحرف على الأقل": "Le mot de passe doit comporter au moins 6 caractères",
        "كلمتا المرور غير متطابقتين": "Les mots de passe ne correspondent pas",
        "تم إنشاء الحساب بنجاح!": "Compte créé avec succès !",
        "بريد إلكتروني أو كلمة مرور غير صحيحة": "E-mail ou mot de passe incorrect",
        
        # MainWindow
        "شجرة عائلة جديدة": "Nouvel Arbre",
        "+ إضافة شجرة": "+ Ajouter un arbre",
        "+ إضافة فرد": "+ Ajouter une personne",
        "إضافة علاقة": "Ajouter une relation",
        "بحث": "Rechercher",
        "ابحث بالاسم...": "Rechercher par nom...",
        "خيارات إضافية ▾": "Plus d'options ▾",
        "ربط تلقائي للعلاقات": "Liaison automatique",
        "إحصائيات الشجرة": "Statistiques de l'arbre",
        "حساب صلة القرابة": "Calculer la parenté",
        "إدارة العلاقات": "Gérer les relations",
        "استيراد GEDCOM": "Importer GEDCOM",
        "تصدير GEDCOM": "Exporter GEDCOM",
        "تصدير كـ PDF": "Exporter en PDF",
        "الاسم": "Nom",
        "تعديل البيانات": "Modifier les détails",
        "تحسين الصورة بالذكاء الاصطناعي": "Amélioration IA de l'avatar",
        "حذف الشخص": "Supprimer la personne",
        "تسجيل خروج": "Déconnexion",
        "تأكيد الحذف": "Confirmer la suppression",
        "هل أنت متأكد من رغبتك في حذف هذا الشخص وكافة علاقاته؟": "Voulez-vous vraiment supprimer cette personne et toutes ses relations ?",
        "نجاح الذكاء الاصطناعي": "Succès IA",
        
        # Dialogs
        "إضافة شخص": "Ajouter une personne",
        "تعديل شخص": "Modifier la personne",
        "الصورة الشخصية:": "Avatar :",
        "اختيار صورة...": "Choisir une image...",
        "لم يتم اختيار صورة": "Aucune image sélectionnée",
        "تم اختيار صورة ✓": "Image sélectionnée ✓",
        "الاسم الأول *:": "Prénom * :",
        "اللقب (العائلة) *:": "Nom de famille * :",
        "الجنس *:": "Sexe * :",
        "ذكر": "Homme",
        "أنثى": "Femme",
        "الولادة والوفاة": "Naissance & Décès",
        "تاريخ الميلاد:": "Date de naissance :",
        "مكان الميلاد:": "Lieu de naissance :",
        "تاريخ الوفاة:": "Date de décès :",
        "مكان الوفاة:": "Lieu de décès :",
        "النسب والعائلة": "Lignée & Famille",
        "القبيلة:": "Tribu :",
        "العرش / الفخذ:": "Clan :",
        "العائلة الكبيرة:": "Famille élargie :",
        "الأسرة الصغيرة:": "Famille nucléaire :",
        "الحالة الاجتماعية:": "Situation de famille :",
        "الأسماء المرجعية (للربط التلقائي)": "Noms de référence",
        "اسم الأب:": "Nom du père :",
        "اسم الأم:": "Nom de la mère :",
        "أسماء الزوجات:": "Noms des épouses :",
        "المهنة والسيرة": "Profession & Biographie",
        "المهنة:": "Profession :",
        "المستوى التعليمي:": "Niveau d'éducation :",
        "السيرة الذاتية:": "Biographie :",
        "حفظ": "Enregistrer",
        "إلغاء": "Annuler",
        "إغلاق": "Fermer",
        
        "إجمالي الأفراد:": "Total des personnes :",
        "عدد الذكور:": "Total des hommes :",
        "عدد الإناث:": "Total des femmes :",
        "إجمالي العلاقات:": "Total des relations :",
        "الشخص الأول:": "Première personne :",
        "الشخص الثاني:": "Deuxième personne :",
        "احسب صلة القرابة": "Calculer la parenté",
        "النتيجة:": "Résultat :",
        "الشخص 1": "Personne 1",
        "الرابط": "Lien",
        "الشخص 2": "Personne 2",
        "الإجراء": "Action",
        "حذف": "Supprimer"
    }
}

def load_language():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                settings = json.load(f)
                return settings.get("language", "ar")
        except:
            pass
    return "ar"

def save_language(lang_code):
    settings = {}
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                settings = json.load(f)
        except:
            pass
    settings["language"] = lang_code
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f)

CURRENT_LANG = load_language()

def tr(text):
    """Translates the given Arabic text into the current language"""
    if CURRENT_LANG == "ar":
        return text
    
    if CURRENT_LANG in TRANSLATIONS:
        return TRANSLATIONS[CURRENT_LANG].get(text, text)
        
    return text
