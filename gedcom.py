"""
سُلالة - نظام الاستيراد والتصدير GEDCOM
Sulalah - GEDCOM Import/Export System
GEDCOM Standard: https://gedcom.io/specs/
"""

import re
import datetime
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

@dataclass
class GEDCOMPerson:
    """تمثيل شخص في GEDCOM."""
    xref: str
    first_name: str
    last_name: str = ""
    gender: str = "U"  # M, F, U
    birth_date: str = ""
    birth_place: str = ""
    death_date: str = ""
    death_place: str = ""
    occupation: str = ""
    notes: str = ""
    
    # Additional names (for Arabic + English)
    call_name: str = ""
    name_prefix: str = ""
    name_suffix: str = ""
    tribe: str = ""
    clan: str = ""
    big_family: str = ""
    small_family: str = ""
    father_name: str = ""
    mother_name: str = ""
    spouses_names: str = ""
    marital_status: str = ""

@dataclass
class GEDCOMFamily:
    """تمثيل أسرة في GEDCOM."""
    xref: str
    husband_ref: str = ""
    wife_ref: str = ""
    children_refs: List[str] = None
    
    def __post_init__(self):
        if self.children_refs is None:
            self.children_refs = []

class GEDCOMParser:
    """
    محلل ملفات GEDCOM القياسية.
    يدعم GEDCOM 5.5.1
    """
    
    # أنواع الأحداث المدعومة
    EVENT_TYPES = {
        "BIRT": "birth",
        "DEAT": "death",
        "OCCU": "occupation",
        "EDUC": "education",
        "PLAC": "place",
        "MARR": "marriage",
        "DIV": "divorce",
        "NOTE": "note"
    }
    
    # أنواع الجنوس المدعومة
    GENDER_MAP = {
        "M": "male",
        "F": "female",
        "U": None  # Unknown
    }
    
    def __init__(self):
        self.people: Dict[str, GEDCOMPerson] = {}
        self.families: Dict[str, GEDCOMFamily] = {}
        self.header: Dict = {}
        self.errors: List[str] = []
    
    def parse_date(self, date_str: str) -> str:
        """
        تحويل تاريخ GEDCOM إلى صيغة مقروءة.
        GEDCOM dates: @#DHEBREW@, @#DFRENCH R@, @#DITALIAN@, @#DGREGORIAN@, @#DJULIAN@, or plain text
        """
        if not date_str:
            return ""
        
        # إزالة المؤشرات الخاصة
        date_str = re.sub(r'@[^@]+@', '', date_str)
        date_str = date_str.strip()
        
        # تنسيق التاريخ التقريبي
        date_str = re.sub(r'\bABT\b', 'حوالي', date_str, flags=re.IGNORECASE)
        date_str = re.sub(r'\bBET\b', 'بين', date_str, flags=re.IGNORECASE)
        date_str = re.sub(r'\bAND\b', 'و', date_str, flags=re.IGNORECASE)
        date_str = re.sub(r'\bFROM\b', 'من', date_str, flags=re.IGNORECASE)
        date_str = re.sub(r'\bTO\b', 'إلى', date_str, flags=re.IGNORECASE)
        
        return date_str
    
    def parse_file(self, content: str) -> Tuple[bool, str]:
        """
        تحليل محتوى ملف GEDCOM.
        
        Args:
            content: محتوى الملف كنص
            
        Returns:
            (نجاح, رسالة)
        """
        self.people.clear()
        self.families.clear()
        self.errors.clear()
        
        lines = content.split('\n')
        current_level = 0
        current_xref = ""
        current_tag = ""
        current_data = ""
        current_person = None
        current_family = None
        current_event = ""
        pointer_stack = []
        
        i = 0
        while i < len(lines):
            line = lines[i].rstrip('\r')
            
            # تخطي الأسطر الفارغة
            if not line.strip():
                i += 1
                continue
            
            # تحليل المستوى والـ XREF والـ TAG والـ DATA
            match = re.match(r'^(\d+)\s+(?:(@[^@]+@\s+)?(\w+)(?:\s+(.*))?|(@[^@]+@)\s+(\w+)(?:\s+(.*))?)$', line)
            
            if not match:
                # سطر غير صالح
                self.errors.append(f"سطر غير صالح: {line[:50]}...")
                i += 1
                continue
            
            level = int(match.group(1))
            
            if match.group(2):  # @XREF@ TAG DATA format
                xref = match.group(2).strip()
                tag = match.group(3).upper()
                data = match.group(4) or ""
            elif match.group(5):  # TAG DATA format with pointer
                tag = match.group(6).upper()
                data = match.group(7) or ""
            else:  # TAG DATA format without pointer
                xref = None
                tag = match.group(3).upper()
                data = match.group(4) or ""
            
            # تحديث المستوى الحالي
            if level == 0:
                # حفظ الشخص/الأسرة السابق
                if current_person and current_xref:
                    self.people[current_xref] = current_person
                if current_family and current_xref:
                    self.families[current_xref] = current_family
                
                current_xref = ""
                current_person = None
                current_family = None
                
                # فحص XREF جديد
                if tag == "INDI":
                    current_xref = xref or f"@I{len(self.people) + 1}@"
                    current_person = GEDCOMPerson(xref=current_xref, first_name="", last_name="")
                elif tag == "FAM":
                    current_xref = xref or f"@F{len(self.families) + 1}@"
                    current_family = GEDCOMFamily(xref=current_xref)
                elif tag == "HEAD":
                    self.header['format'] = 'GEDCOM'
                elif tag in ("TRLR", "NOTE", "CONT"):
                    pass  # نهاية الملف أو ملاحظات عامة
                else:
                    # قد يكون XREF
                    if tag and not xref:
                        current_xref = tag
                        
            elif level == 1:
                current_event = ""
                
                if tag == "NAME":
                    # اسم الشخص
                    name_parts = data.split('/')
                    if current_person:
                        current_person.first_name = name_parts[0].strip()
                        if len(name_parts) > 1:
                            current_person.last_name = name_parts[1].strip()
                        # إضافة اللقب (ما بعد الاسم)
                        if '(' in data:
                            match_suffix = re.search(r'\(([^)]+)\)', data)
                            if match_suffix:
                                current_person.name_suffix = match_suffix.group(1)
                
                elif tag == "SEX":
                    if current_person:
                        current_person.gender = self.GENDER_MAP.get(data.upper(), "U")
                
                elif tag == "_TRIBE":
                    if current_person:
                        current_person.tribe = data.strip()
                elif tag == "_CLAN":
                    if current_person:
                        current_person.clan = data.strip()
                elif tag == "_BIGFAM":
                    if current_person:
                        current_person.big_family = data.strip()
                elif tag == "_SMALFAM":
                    if current_person:
                        current_person.small_family = data.strip()
                elif tag == "_FATHER_NAME":
                    if current_person:
                        current_person.father_name = data.strip()
                elif tag == "_MOTHER_NAME":
                    if current_person:
                        current_person.mother_name = data.strip()
                elif tag == "_SPOUSES_NAMES":
                    if current_person:
                        current_person.spouses_names = data.strip()
                elif tag == "_MARITAL_STATUS":
                    if current_person:
                        current_person.marital_status = data.strip()
                
                elif tag == "FAMC":  # Family where person is child
                    pass  # سيتم معالجته لاحقاً
                
                elif tag == "FAMS":  # Family where person is spouse
                    pass  # سيتم معالجته لاحقاً
                
                elif tag in self.EVENT_TYPES:
                    current_event = self.EVENT_TYPES[tag]
                
                elif tag == "CONT":
                    # استمرار من السطر السابق
                    if current_person and current_event:
                        setattr(current_person, current_event + ("_place" if tag == "PLAC" else "_date"), data)
                
                elif tag == "HUSB":
                    if current_family:
                        current_family.husband_ref = data.strip()
                
                elif tag == "WIFE":
                    if current_family:
                        current_family.wife_ref = data.strip()
                
                elif tag == "CHIL":
                    if current_family:
                        current_family.children_refs.append(data.strip())
                
                elif tag == "NOTE":
                    if current_person:
                        current_person.notes += data + "\n"
                
            elif level >= 2:
                if current_event:
                    if tag == "DATE":
                        date_value = self.parse_date(data)
                        if current_person:
                            if current_event == "birth":
                                current_person.birth_date = date_value
                            elif current_event == "death":
                                current_person.death_date = date_value
                    elif tag == "PLAC":
                        if current_person:
                            if current_event == "birth":
                                current_person.birth_place = data
                            elif current_event == "death":
                                current_person.death_place = data
                    elif tag == "OCCU":
                        if current_person:
                            current_person.occupation = data
                    elif tag == "NOTE":
                        if current_person:
                            current_person.notes += data + "\n"
            
            i += 1
        
        # حفظ آخر شخص/أسرة
        if current_person and current_xref:
            self.people[current_xref] = current_person
        if current_family and current_xref:
            self.families[current_xref] = current_family
        
        return True, f"تم استيراد {len(self.people)} فرد و {len(self.families)} أسرة"
    
    def get_relationships(self) -> List[Dict]:
        """
        استخراج العلاقات من البيانات المحللة.
        
        Returns:
            قائمة من العلاقات
        """
        relationships = []
        
        for family_xref, family in self.families.items():
            # علاقة الزواج
            if family.husband_ref and family.wife_ref:
                relationships.append({
                    "person1_id": self._find_person_db_id(family.husband_ref),
                    "person2_id": self._find_person_db_id(family.wife_ref),
                    "type": "spouse",
                    "start_date": ""
                })
            
            # علاقات الأبوة
            if family.husband_ref:
                for child_ref in family.children_refs:
                    relationships.append({
                        "person1_id": self._find_person_db_id(family.husband_ref),
                        "person2_id": self._find_person_db_id(child_ref),
                        "type": "parent",
                        "subtype": "biological",
                        "direction": "parent_of"
                    })
            
            if family.wife_ref:
                for child_ref in family.children_refs:
                    # تجنب التكرار إذا كان الأب والأم في نفس الأسرة
                    existing = any(
                        r['person1_id'] == self._find_person_db_id(family.wife_ref) and
                        r['person2_id'] == self._find_person_db_id(child_ref) and
                        r['type'] == 'parent'
                        for r in relationships
                    )
                    if not existing:
                        relationships.append({
                            "person1_id": self._find_person_db_id(family.wife_ref),
                            "person2_id": self._find_person_db_id(child_ref),
                            "type": "parent",
                            "subtype": "biological",
                            "direction": "parent_of"
                        })
        
        return relationships
    
    def _find_person_db_id(self, xref: str) -> Optional[int]:
        """البحث عن معرف الشخص في قاعدة البيانات بواسطة XREF."""
        # يتم استدعاء هذا من Flask route حيث نمرر db_connection
        pass
    
    def get_people_data(self) -> List[Dict]:
        """استرجاع بيانات الأفراد للتحويل."""
        return [
            {
                "xref": xref,
                "first_name": person.first_name,
                "last_name": person.last_name,
                "gender": person.gender,
                "birth_date": person.birth_date,
                "birth_place": person.birth_place,
                "death_date": person.death_date,
                "death_place": person.death_place,
                "occupation": person.occupation,
                "notes": person.notes.strip(),
                "tribe": person.tribe,
                "clan": person.clan,
                "big_family": person.big_family,
                "small_family": person.small_family
            }
            for xref, person in self.people.items()
        ]


class GEDCOMExporter:
    """
    مُصدّر GEDCOM - تحويل بيانات الشجرة إلى صيغة GEDCOM 5.5.1
    """
    
    GEDCOM_VERSION = "5.5.1"
    CHARSET = "UTF-8"
    
    def __init__(self, people: List[Dict], relationships: List[Dict], 
                 tree_name: str = "Family Tree"):
        self.people = people
        self.relationships = relationships
        self.tree_name = tree_name
        self.lines: List[str] = []
        self.xref_map: Dict[int, str] = {}  # db_id -> XREF
        self.family_map: Dict[str, Dict] = {}  # family_key -> family_data
        
        # ترقيم XREFs
        self._generate_xrefs()
    
    def _generate_xrefs(self):
        """توليد XREFs للأفراد."""
        for i, person in enumerate(self.people, 1):
            self.xref_map[person['id']] = f"@I{i}@"
    
    def _xref(self, db_id: int) -> str:
        """الحصول على XREF من معرف قاعدة البيانات."""
        return self.xref_map.get(db_id, f"@I{db_id}@")
    
    def _escape_gedcom(self, text: str) -> str:
        """تهريب أحرف GEDCOM الخاصة."""
        if not text:
            return ""
        # GEDCOM requires escaping these characters
        text = text.replace("\\", "\\\\")
        text = text.replace("\n", "\\n")
        text = text.replace("\r", "\\r")
        return text
    
    def _format_date(self, date_str: str) -> str:
        """تنسيق التاريخ لـ GEDCOM."""
        if not date_str:
            return ""
        # تحويل التاريخ العربي إلى صيغة GEDCOM
        # مثال: "حوالي 1950" -> "~ 1950"
        date_str = re.sub(r'^حوالي\s*', 'ABT ', date_str)
        date_str = re.sub(r'^من\s*', 'FROM ', date_str)
        date_str = re.sub(r'^إلى\s*', 'TO ', date_str)
        date_str = re.sub(r'^بين\s*', 'BET ', date_str)
        return date_str
    
    def export(self) -> str:
        """
        تصدير الشجرة إلى صيغة GEDCOM.
        
        Returns:
            محتوى ملف GEDCOM كنص
        """
        self.lines.clear()
        
        # 1. Header
        self._write_header()
        
        # 2. Individuals
        for person in self.people:
            self._write_person(person)
        
        # 3. Families
        self._write_families()
        
        # 4. Trailer
        self.lines.append("0 TRLR")
        
        return '\n'.join(self.lines)
    
    def _write_header(self):
        """كتابة ترويسة GEDCOM."""
        self.lines.append("0 HEAD")
        self.lines.append("1 SOUR سُلالة - تطبيق شجرة العائلة")
        self.lines.append("2 NAME Sulalah Family Tree")
        self.lines.append("2 VERS 1.0")
        self.lines.append("1 DEST ANSTFILE")
        self.lines.append("1 DATE gregorian")
        self.lines.append(f"2 PLAC {datetime.datetime.now().strftime('%d %b %Y')}")
        self.lines.append("1 SUBM @SUB1@")
        self.lines.append("1 GEDC")
        self.lines.append("2 VERS 5.5.1")
        self.lines.append("2 FORM LINEAGE-LINKED")
        self.lines.append("1 CHAR UTF-8")
        self.lines.append("1 LANG Arabic")
        self.lines.append("0 @SUB1@ SUBM")
        self.lines.append("1 NAME Submitter")
    
    def _write_person(self, person: Dict):
        """كتابة سجل فرد."""
        xref = self._xref(person['id'])
        
        self.lines.append(f"0 {xref} INDI")
        
        # الاسم
        name_parts = []
        if person.get('first_name'):
            name_parts.append(person['first_name'])
        if person.get('last_name'):
            name_parts.append(f"/{person['last_name']}/")
        
        if name_parts:
            name_str = ' '.join(name_parts)
            self.lines.append(f"1 NAME {self._escape_gedcom(name_str)}")
            if person.get('first_name'):
                self.lines.append(f"2 GIVN {self._escape_gedcom(person['first_name'])}")
            if person.get('last_name'):
                self.lines.append(f"2 SURN {self._escape_gedcom(person['last_name'])}")
        
        # الجنس
        gender = person.get('gender', 'U')
        gender_code = 'M' if gender == 'male' else 'F' if gender == 'female' else 'U'
        self.lines.append(f"1 SEX {gender_code}")
        
        # تاريخ ومكان الميلاد
        if person.get('birth_date'):
            self.lines.append("1 BIRT")
            self.lines.append(f"2 DATE {self._format_date(person['birth_date'])}")
        if person.get('birth_place'):
            self.lines.append(f"2 PLAC {self._escape_gedcom(person['birth_place'])}")
        
        # تاريخ ومكان الوفاة
        if person.get('death_date'):
            self.lines.append("1 DEAT")
            self.lines.append(f"2 DATE {self._format_date(person['death_date'])}")
        if person.get('death_place'):
            self.lines.append(f"2 PLAC {self._escape_gedcom(person['death_place'])}")
        
        # المهنة
        if person.get('occupation'):
            self.lines.append(f"1 OCCU {self._escape_gedcom(person['occupation'])}")
        
        # التعليم
        if person.get('education'):
            self.lines.append(f"1 EDUC {self._escape_gedcom(person['education'])}")
        
        # ملاحظات
        if person.get('biography'):
            notes = person['biography'][:1000]  # Limit length
            self.lines.append(f"1 NOTE {self._escape_gedcom(notes)}")
        
        # القبيلة والعرش والعائلة الكبيرة والعائلة الصغيرة
        if person.get('tribe'):
            self.lines.append(f"1 _TRIBE {self._escape_gedcom(person['tribe'])}")
        if person.get('clan'):
            self.lines.append(f"1 _CLAN {self._escape_gedcom(person['clan'])}")
        if person.get('big_family'):
            self.lines.append(f"1 _BIGFAM {self._escape_gedcom(person['big_family'])}")
        if person.get('small_family'):
            self.lines.append(f"1 _SMALFAM {self._escape_gedcom(person['small_family'])}")
        
        # معلومات المرحلة الثالثة للربط
        if person.get('father_name'):
            self.lines.append(f"1 _FATHER_NAME {self._escape_gedcom(person['father_name'])}")
        if person.get('mother_name'):
            self.lines.append(f"1 _MOTHER_NAME {self._escape_gedcom(person['mother_name'])}")
        if person.get('spouses_names'):
            self.lines.append(f"1 _SPOUSES_NAMES {self._escape_gedcom(person['spouses_names'])}")
        if person.get('marital_status'):
            self.lines.append(f"1 _MARITAL_STATUS {self._escape_gedcom(person['marital_status'])}")

        # العلاقات العائلية
        person_id = person['id']
        
        # الأزواج
        spouses = self._get_spouses(person_id)
        for spouse_id in spouses:
            family_xref = f"@F{spouse_id}@"  # Simplified
            self.lines.append(f"1 FAMS {family_xref}")
        
        # الآباء
        parents = self._get_parents(person_id)
        if parents:
            parent_xref = f"@F{parents[0]}@"  # Simplified
            self.lines.append(f"1 FAMC {parent_xref}")
    
    def _write_families(self):
        """كتابة سجلات الأسر."""
        # تجميع الأفراد في أسر
        family_counter = 1
        
        for person in self.people:
            person_id = person['id']
            spouses = self._get_spouses(person_id)
            
            for spouse_id in spouses:
                if spouse_id > person_id:  # تجنب التكرار
                    family_key = f"{min(person_id, spouse_id)}_{max(person_id, spouse_id)}"
                    family_xref = f"@F{family_counter}@"
                    
                    self.lines.append(f"0 {family_xref} FAM")
                    
                    # الزوج
                    spouse_gender = self._get_gender(spouse_id)
                    if spouse_gender == 'male':
                        self.lines.append(f"1 HUSB {self._xref(spouse_id)}")
                    elif spouse_gender == 'female':
                        self.lines.append(f"1 WIFE {self._xref(spouse_id)}")
                    
                    # الزوجة
                    person_gender = person.get('gender', 'U')
                    if person_gender == 'male':
                        self.lines.append(f"1 HUSB {self._xref(person_id)}")
                    elif person_gender == 'female':
                        self.lines.append(f"1 WIFE {self._xref(person_id)}")
                    
                    # الأبناء المشتركون
                    children = self._get_common_children(person_id, spouse_id)
                    for child_id in children:
                        self.lines.append(f"1 CHIL {self._xref(child_id)}")
                    
                    family_counter += 1
        
        # الأسر ذات الآباء فقط (بدون أزواج مسجلين - من relationshp)
        for person in self.people:
            person_id = person['id']
            parents = self._get_parents(person_id)
            
            if parents:
                for parent_id in parents:
                    family_key = f"parent_{parent_id}_{person_id}"
                    family_xref = f"@F{family_counter}@"
                    
                    # التحقق من عدم وجود هذه الأسرة
                    existing = any(line.startswith(f"0 {family_xref}") for line in self.lines)
                    if not existing:
                        parent_gender = self._get_gender(parent_id)
                        
                        self.lines.append(f"0 {family_xref} FAM")
                        if parent_gender == 'male':
                            self.lines.append(f"1 HUSB {self._xref(parent_id)}")
                        elif parent_gender == 'female':
                            self.lines.append(f"1 WIFE {self._xref(parent_id)}")
                        self.lines.append(f"1 CHIL {self._xref(person_id)}")
                        
                        family_counter += 1
    
    def _get_spouses(self, person_id: int) -> List[int]:
        """الحصول على معرفات الأزواج."""
        spouses = []
        for rel in self.relationships:
            if rel['type'] == 'spouse':
                if rel['person1_id'] == person_id:
                    spouses.append(rel['person2_id'])
                elif rel['person2_id'] == person_id:
                    spouses.append(rel['person1_id'])
        return spouses
    
    def _get_parents(self, person_id: int) -> List[int]:
        """الحصول على معرفات الآباء."""
        parents = []
        for rel in self.relationships:
            if rel['type'] == 'parent' and rel.get('person2_id') == person_id:
                parents.append(rel['person1_id'])
        return parents
    
    def _get_common_children(self, person1_id: int, person2_id: int) -> List[int]:
        """الحصول على الأبناء المشتركين بين شخصين."""
        children1 = set()
        children2 = set()
        
        for rel in self.relationships:
            if rel['type'] == 'parent':
                if rel['person1_id'] == person1_id:
                    children1.add(rel['person2_id'])
                elif rel['person1_id'] == person2_id:
                    children2.add(rel['person2_id'])
        
        return list(children1 & children2)
    
    def _get_gender(self, person_id: int) -> str:
        """الحصول على جنس الشخص."""
        for person in self.people:
            if person['id'] == person_id:
                return person.get('gender', 'U')
        return 'U'

    @classmethod
    def export_tree(cls, tree_name: str, people: List[Dict], relationships: List[Dict]) -> str:
        """
        تصدير شجرة العائلة إلى GEDCOM.
        
        Args:
            tree_name: اسم الشجرة
            people: قائمة الأفراد
            relationships: قائمة العلاقات
            
        Returns:
            محتوى GEDCOM كنص
        """
        exporter = cls(people, relationships, tree_name)
        return exporter.export()

