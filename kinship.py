"""
سُلالة - نظام حساب درجة القرابة
Sulalah - Kinship Calculation System
"""

import sqlite3
from collections import deque
from typing import Dict, List, Optional, Tuple

class KinshipCalculator:
    """
    نظام حساب درجة القرابة بين شخصين في شجرة العائلة.
    يعتمد على خوارزمية BFS (Breadth-First Search) للبحث في الشجرة النسبية.
    """
    
    # تعريف درجات القرابة
    KINSHIP_DEGREES = {
        # DEGREE 1: العلاقات المباشرة (أقارب من الدرجة الأولى)
        ("parent", "child"): "أب/أم - ابن/ابنة",
        ("child", "parent"): "ابن/ابنة - أب/أم",
        ("spouse", "spouse"): "زوج/زوجة",
        ("sibling", "sibling"): "أخ/أخت شقيقة/شقيقة",
        
        # DEGREE 2: الأقارب من الدرجة الثانية
        ("grandparent", "grandchild"): "جد/جدة - حفيد/حفيدة",
        ("grandchild", "grandparent"): "حفيد/حفيدة - جد/جدة",
        ("uncle_aunt", "nephew_niece"): "عم/عمة - ابن/ابنة الأخ/الأخت",
        ("nephew_niece", "uncle_aunt"): "ابن/ابنة الأخ/الأخت - عم/عمة",
        
        # DEGREE 3: الأجداد الكبار والأحفاد البعيدون
        ("great_grandparent", "great_grandchild"): "جَدّ الأكبر - حفيد بعيد",
        ("great_grandchild", "great_grandparent"): "حفيد بعيد - جَدّ الأكبر",
        ("great_great_grandparent", "great_great_grandchild"): "جَدّ الأكبر الأكبر - حفيد بعيد جداً",
        ("great_great_grandchild", "great_great_grandparent"): "حفيد بعيد جداً - جَدّ الأكبر الأكبر",
        
        # COUSINS: أبناء العم والعمة
        ("cousin", "cousin"): "ابن/ابنة العم/العمة (الدرجة الأولى)",
        ("cousin_1_removal", "cousin_1_removal"): "ابن/ابنة العم/العمة من الدرجة الأولى",
        ("cousin_2", "cousin_2"): "ابن/ابنة العم/العمة من الدرجة الثانية",
        
        # IN-LAW: العلاقات بالصهار
        ("parent_in_law", "child_in_law"): "حما/حماة - زوج/زوجة الابن",
        ("child_in_law", "parent_in_law"): "زوج/زوجة الابن - حما/حماة",
        ("sibling_in_law", "sibling_in_law"): "صهر/لالة - أخ/أخت بالزواج",
        
        # STEP: العلاقات بالضرائر
        ("step_parent", "step_child"): "أب/أم بالضرورة - ابن/ابنة بالضرورة",
        ("step_child", "step_parent"): "ابن/ابنة بالضرورة - أب/أم بالضرورة",
        ("step_sibling", "step_sibling"): "أخ/أخت بالضرورة",
        ("half_sibling", "half_sibling"): "أخ/أخت نصفي/نصفية",
        
        # EXTENDED: علاقات ممتدة
        ("great_uncle_aunt", "great_nephew_niece"): "عم/عمة الكبرى - حفيد/حفيدة الأخ",
        ("great_nephew_niece", "great_uncle_aunt"): "حفيد/حفيدة الأخ - عم/عمة الكبرى",
    }
    
    def __init__(self, db_connection):
        """
        تهيئة الحاسبة باتصال قاعدة البيانات.
        
        Args:
            db_connection: اتصال sqlite3 بقاعدة البيانات
            
        Raises:
            TypeError: إذا لم يكن الاتصال صالحاً
        """
        if db_connection is None:
            raise TypeError("Database connection cannot be None")
        
        self.conn = db_connection
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
    
    def person_exists(self, person_id: int) -> bool:
        """التحقق من وجود شخص في قاعدة البيانات."""
        self.cursor.execute("SELECT 1 FROM people WHERE id = ?", (person_id,))
        return self.cursor.fetchone() is not None
    
    def _safe_execute(self, query: str, params: tuple = ()) -> List[Dict]:
        """
        تنفيذ استعلام آمن مع معالجة الأخطاء.
        
        Args:
            query: استعلام SQL
            params: معاملات الاستعلام
            
        Returns:
            قائمة النتائج
        """
        try:
            self.cursor.execute(query, params)
            return [dict(row) for row in self.cursor.fetchall()]
        except sqlite3.Error as e:
            raise sqlite3.Error(f"Database error: {e}") from e
    
    def get_parents(self, person_id: int) -> List[Dict]:
        """استرجاع الآباء/الأمهات للشخص."""
        self.cursor.execute("""
            SELECT p.* FROM people p
            JOIN relationships r ON p.id = r.person1_id
            WHERE r.person2_id = ? AND r.relationship_type = 'parent'
        """, (person_id,))
        return [dict(row) for row in self.cursor.fetchall()]
    
    def get_children(self, person_id: int) -> List[Dict]:
        """استرجاع الأبناء/البنات للشخص."""
        self.cursor.execute("""
            SELECT p.* FROM people p
            JOIN relationships r ON p.id = r.person2_id
            WHERE r.person1_id = ? AND r.relationship_type = 'parent'
        """, (person_id,))
        return [dict(row) for row in self.cursor.fetchall()]
    
    def get_spouses(self, person_id: int) -> List[Dict]:
        """استرجاع الأزواج/الزوجات للشخص."""
        self.cursor.execute("""
            SELECT p.* FROM people p
            JOIN relationships r ON (p.id = r.person1_id OR p.id = r.person2_id)
            WHERE (r.person1_id = ? OR r.person2_id = ?) 
            AND r.relationship_type = 'spouse'
            AND p.id != ?
        """, (person_id, person_id, person_id))
        return [dict(row) for row in self.cursor.fetchall()]
    
    def get_siblings(self, person_id: int) -> List[Dict]:
        """استرجاع الإخوة/الأخوات للشخص (نفس الأبوان)."""
        # أولاً، استرجاع الآباء
        parents = self.get_parents(person_id)
        parent_ids = [p['id'] for p in parents]
        
        if not parent_ids:
            return []
        
        # البحث عن أشخاص لهم نفس الآباء
        siblings = []
        for parent_id in parent_ids:
            children = self.get_children(parent_id)
            for child in children:
                if child['id'] != person_id and child not in siblings:
                    siblings.append(child)
        
        return siblings
    
    def get_step_parents(self, person_id: int) -> List[Dict]:
        """استرجاع الآباء بالضرورة (غير البيولوجيين)."""
        parents = self.get_parents(person_id)
        parent_ids = [p['id'] for p in parents]
        
        if not parent_ids:
            return []
        
        step_parents = []
        for parent_id in parent_ids:
            spouses = self.get_spouses(parent_id)
            for spouse in spouses:
                if spouse['id'] not in parent_ids:
                    step_parents.append(spouse)
        
        return step_parents
    
    def get_step_siblings(self, person_id: int) -> List[Dict]:
        """استرجاع الإخوة بالضرورة (نفس الأب أو الأم فقط)."""
        parents = self.get_parents(person_id)
        step_siblings = []
        
        for parent in parents:
            parent_children = self.get_children(parent['id'])
            for child in parent_children:
                if child['id'] != person_id:
                    child_parents = self.get_parents(child['id'])
                    child_parent_ids = [p['id'] for p in child_parents]
                    shared_parents = [p['id'] for p in parents if p['id'] in child_parent_ids]
                    if len(shared_parents) == 1:  # يشتركان في والد واحد فقط
                        step_siblings.append(child)
        
        return step_siblings
    
    def get_half_siblings(self, person_id: int) -> List[Dict]:
        """استرجاع الإخوة/الأخوات النصفيين."""
        return self.get_step_siblings(person_id)
    
    def get_ancestors(self, person_id: int, max_depth: int = 10) -> List[Tuple[Dict, int]]:
        """
        استرجاع جميع الأجداد مع مستوى كل منهم.
        
        Args:
            person_id: معرف الشخص
            max_depth: الحد الأقصى للعمق
            
        Returns:
            قائمة من tuple: (شخص, مستوى المسافة)
        """
        ancestors = []
        visited = {person_id}
        queue = deque([(person_id, 0)])
        
        while queue:
            current_id, depth = queue.popleft()
            
            if depth >= max_depth:
                continue
            
            parents = self.get_parents(current_id)
            for parent in parents:
                if parent['id'] not in visited:
                    visited.add(parent['id'])
                    ancestors.append((parent, depth + 1))
                    queue.append((parent['id'], depth + 1))
        
        return ancestors
    
    def get_descendants(self, person_id: int, max_depth: int = 10) -> List[Tuple[Dict, int]]:
        """
        استرجاع جميع الأحفاد مع مستوى كل منهم.
        
        Args:
            person_id: معرف الشخص
            max_depth: الحد الأقصى للعمق
            
        Returns:
            قائمة من tuple: (شخص, مستوى المسافة)
        """
        descendants = []
        visited = {person_id}
        queue = deque([(person_id, 0)])
        
        while queue:
            current_id, depth = queue.popleft()
            
            if depth >= max_depth:
                continue
            
            children = self.get_children(current_id)
            for child in children:
                if child['id'] not in visited:
                    visited.add(child['id'])
                    descendants.append((child, depth + 1))
                    queue.append((child['id'], depth + 1))
        
        return descendants
    
    def calculate_kinship(self, person1_id: int, person2_id: int) -> Optional[Dict]:
        """
        حساب درجة القرابة بين شخصين باستخدام BFS.
        
        Args:
            person1_id: معرف الشخص الأول
            person2_id: معرف الشخص الثاني
            
        Returns:
            قاموس يحتوي على:
            - relationship: وصف العلاقة
            - degree: درجة القرابة (1 = الأقرب)
            - type: نوع العلاقة
            - common_ancestors: الأجداد المشتركون
            - path: المسار بين الشخصين
        """
        # التحقق من وجود الشخصين
        if not self.person_exists(person1_id):
            raise ValueError(f"الشخص الأول غير موجود: {person1_id}")
        if not self.person_exists(person2_id):
            raise ValueError(f"الشخص الثاني غير موجود: {person2_id}")
        
        # نفس الشخص
        if person1_id == person2_id:
            return {
                "relationship": "نفس الشخص",
                "degree": 0,
                "type": "self",
                "common_ancestors": [],
                "path": []
            }
        
        # 1. فحص الزوج/الزوجة
        spouses1 = self.get_spouses(person1_id)
        if any(s['id'] == person2_id for s in spouses1):
            return {
                "relationship": "زوج/زوجة",
                "degree": 1,
                "type": "spouse",
                "path": [{"from": person1_id, "to": person2_id, "type": "marriage"}]
            }
        
        # 2. فحص الأب/الأم - الابن/الابنة
        parents1 = self.get_parents(person1_id)
        if any(p['id'] == person2_id for p in parents1):
            return {
                "relationship": "أب/أم",
                "degree": 1,
                "type": "parent",
                "path": [{"from": person1_id, "to": person2_id, "type": "parent_child"}]
            }
        
        children1 = self.get_children(person1_id)
        if any(c['id'] == person2_id for c in children1):
            return {
                "relationship": "ابن/ابنة",
                "degree": 1,
                "type": "child",
                "path": [{"from": person1_id, "to": person2_id, "type": "parent_child"}]
            }
        
        # 3. فحص الأخ/الأخت
        siblings1 = self.get_siblings(person1_id)
        if any(s['id'] == person2_id for s in siblings1):
            return {
                "relationship": "أخ/أخت",
                "degree": 1,
                "type": "sibling",
                "path": [{"from": person1_id, "to": person2_id, "type": "sibling"}]
            }
        
        # 4. فحص الأجداد/الأحفاد
        ancestors1 = self.get_ancestors(person1_id)
        for ancestor, depth in ancestors1:
            if ancestor['id'] == person2_id:
                relationship = self._get_ancestor_relationship(depth)
                path = self._build_ancestor_path(person1_id, person2_id, depth)
                return {
                    "relationship": relationship,
                    "degree": depth,
                    "type": "ancestor",
                    "path": path
                }
        
        descendants1 = self.get_descendants(person1_id)
        for descendant, depth in descendants1:
            if descendant['id'] == person2_id:
                relationship = self._get_descendant_relationship(depth)
                path = self._build_descendant_path(person1_id, person2_id, depth)
                return {
                    "relationship": relationship,
                    "degree": depth,
                    "type": "descendant",
                    "path": path
                }
        
        # 5. فحص أبناء العم/العمة
        cousins = self._find_cousins(person1_id, person2_id)
        if cousins:
            return cousins
        
        # لم يتم العثور على علاقة
        return None
    
    def _get_ancestor_relationship(self, depth: int) -> str:
        """تحديد اسم العلاقة بناءً على العمق."""
        relationships = {
            1: "أب/أم",
            2: "جد/جدة",
            3: "جَدّ الأكبر",
            4: "جَدّ الأكبر الأكبر",
            5: "جَدّ الأكبر الأكبر الأكبر",
        }
        return relationships.get(depth, f"أجداد بعيدون (الجيل {depth})")
    
    def _get_descendant_relationship(self, depth: int) -> str:
        """تحديد اسم العلاقة بناءً على العمق للأحفاد."""
        relationships = {
            1: "ابن/ابنة",
            2: "حفيد/حفيدة",
            3: "حفيد بعيد",
            4: "جيل بعيد",
            5: "جيل بعيد جداً",
        }
        return relationships.get(depth, f"أحفاد بعيدون (الجيل {depth})")
    
    def _find_cousins(self, person1_id: int, person2_id: int) -> Optional[Dict]:
        """البحث عن أبناء العم/العمة."""
        ancestors1 = {a['id']: d for a, d in self.get_ancestors(person1_id, 4)}
        ancestors2 = {a['id']: d for a, d in self.get_ancestors(person2_id, 4)}
        
        common_ancestors = set(ancestors1.keys()) & set(ancestors2.keys())
        
        if not common_ancestors:
            return None
        
        nearest_common = None
        min_depth = float('inf')
        for ancestor_id in common_ancestors:
            depth1 = ancestors1.get(ancestor_id, 0)
            depth2 = ancestors2.get(ancestor_id, 0)
            total_depth = depth1 + depth2
            if total_depth < min_depth:
                min_depth = total_depth
                nearest_common = ancestor_id
        
        if nearest_common:
            degree = min_depth
            if degree == 2:
                cousin_type = "ابن/ابنة العم/العمة"
            elif degree == 3:
                cousin_type = "ابن/ابنة العم/العمة من الدرجة الثانية"
            elif degree == 4:
                cousin_type = "ابن/ابنة العم/العمة من الدرجة الثالثة"
            else:
                cousin_type = f" قريب بعيد ({degree} أجيال)"
            
            return {
                "relationship": cousin_type,
                "degree": degree,
                "type": "cousin",
                "common_ancestor_id": nearest_common,
                "path": []
            }
        
        return None
    
    def _build_ancestor_path(self, person1_id: int, person2_id: int, depth: int) -> List[Dict]:
        """بناء مسار الأب للشخص باستخدام BFS."""
        path = []
        visited = {person1_id}
        queue = deque([(person1_id, [])])
        
        while queue:
            current, current_path = queue.popleft()
            
            if current == person2_id:
                return current_path
            
            parents = self.get_parents(current)
            for parent in parents:
                if parent['id'] not in visited:
                    visited.add(parent['id'])
                    new_path = current_path + [{"from": current, "to": parent['id'], "type": "parent_child"}]
                    if parent['id'] == person2_id:
                        return new_path
                    queue.append((parent['id'], new_path))
        
        return path
    
    def _build_descendant_path(self, person1_id: int, person2_id: int, depth: int) -> List[Dict]:
        """بناء مسار الابن للشخص باستخدام BFS."""
        path = []
        visited = {person1_id}
        queue = deque([(person1_id, [])])
        
        while queue:
            current, current_path = queue.popleft()
            
            if current == person2_id:
                return current_path
            
            children = self.get_children(current)
            for child in children:
                if child['id'] not in visited:
                    visited.add(child['id'])
                    new_path = current_path + [{"from": current, "to": child['id'], "type": "parent_child"}]
                    if child['id'] == person2_id:
                        return new_path
                    queue.append((child['id'], new_path))
        
        return path
    
    def get_all_relationships(self, person_id: int) -> Dict[str, List[Dict]]:
        """استرجاع جميع علاقات شخص معين."""
        ancestors_list = self.get_ancestors(person_id)
        descendants_list = self.get_descendants(person_id)
        return {
            "parents": self.get_parents(person_id),
            "children": self.get_children(person_id),
            "siblings": self.get_siblings(person_id),
            "spouses": self.get_spouses(person_id),
            "step_parents": self.get_step_parents(person_id),
            "step_siblings": self.get_step_siblings(person_id),
            "ancestors": [{"person": p, "generation": d} for p, d in ancestors_list],
            "descendants": [{"person": p, "generation": d} for p, d in descendants_list]
        }
    
    def validate_relationship(self, person1_id: int, person2_id: int, 
                            relationship_type: str) -> Tuple[bool, str]:
        """
        التحقق من صحة العلاقة المراد إضافتها.
        
        Args:
            person1_id: معرف الشخص الأول
            person2_id: معرف الشخص الثاني
            relationship_type: نوع العلاقة ('parent', 'spouse', 'sibling')
            
        Returns:
            (صالح, رسالة الخطأ)
        """
        # منع العلاقة مع النفس
        if person1_id == person2_id:
            return False, "لا يمكن للشخص أن يكون علاقته بنفسه"
        
        # التحقق من عدم وجود حلقة دائرية
        if relationship_type == "parent":
            descendants = {d['id'] for d, _ in self.get_descendants(person2_id)}
            if person1_id in descendants:
                return False, "لا يمكن للشخص أن يكون أباً لأحد هو نفسه حفيد له"
        
        # التحقق من عدم تعدد الأزواج
        if relationship_type == "spouse":
            spouses = self.get_spouses(person1_id)
            existing_spouse_ids = [s['id'] for s in spouses]
            if person2_id in existing_spouse_ids:
                return False, "هؤلاء Persons هم بالفعل زوجان"
        
        # التحقق من منطقية الآباء
        if relationship_type == "parent":
            parents = self.get_parents(person1_id)
            if any(p['id'] == person2_id for p in parents):
                return False, "لا يمكن أن يكون الشخص ابناً وأباً للشخص نفسه"
        
        return True, ""
    
    def suggest_relationships(self, person_id: int) -> List[Dict]:
        """
        اقتراح علاقات محتملة بناءً على البيانات الموجودة.
        
        Args:
            person_id: معرف الشخص
            
        Returns:
            قائمة بالعلاقات المقترحة
        """
        suggestions = []
        
        # اقتراح إضافة والد/والدة
        parents = self.get_parents(person_id)
        if len(parents) < 2:
            suggestions.append({
                "type": "parent",
                "message": "لم يُضف الوالد الثاني بعد",
                "priority": "high"
            })
        
        # اقتراح إضافة زوج/زوجة
        spouses = self.get_spouses(person_id)
        if len(spouses) == 0:
            suggestions.append({
                "type": "spouse",
                "message": "لم يُضف الزوج/الزوجة بعد",
                "priority": "medium"
            })
        
        # اقتراح إضافة أبناء
        children = self.get_children(person_id)
        if len(children) == 0:
            suggestions.append({
                "type": "child",
                "message": "لم يُضف أبناء بعد",
                "priority": "medium"
            })
        
        return suggestions
    
    def get_uncles_aunts(self, person_id: int) -> List[Dict]:
        """استرجاع الأعمام والعمات (إخوة الوالدين)."""
        parents = self.get_parents(person_id)
        uncles_aunts = []
        
        for parent in parents:
            siblings = self.get_siblings(parent['id'])
            uncles_aunts.extend(siblings)
        
        return uncles_aunts
    
    def get_nephews_nieces(self, person_id: int) -> List[Dict]:
        """استرجاع أبناء الأخوات والأخوة."""
        children = self.get_children(person_id)
        nephews_nieces = []
        
        for child in children:
            child_siblings = self.get_siblings(child['id'])
            nephews_nieces.extend(child_siblings)
        
        return nephews_nieces
    
    def get_cousins(self, person_id: int) -> List[Dict]:
        """استرجاع أبناء العم والعمة."""
        uncles_aunts = self.get_uncles_aunts(person_id)
        cousins = []
        
        for uncle_aunt in uncles_aunts:
            children = self.get_children(uncle_aunt['id'])
            cousins.extend(children)
        
        return cousins
    
    def detect_circular_relationship(self, person_id: int) -> bool:
        """
        كشف العلاقات الدائرية المحتملة.
        
        Args:
            person_id: معرف الشخص
            
        Returns:
            True إذا تم اكتشاف حلقة
        """
        visited = {person_id}
        queue = deque([(person_id, [])])
        
        while queue:
            current, path = queue.popleft()
            
            # فحص إذا كان الشخص في المسار الحالي (حلقة)
            if current in path:
                return True
            
            # التحقق من الآباء
            parents = self.get_parents(current)
            for parent in parents:
                if parent['id'] not in visited:
                    visited.add(parent['id'])
                    queue.append((parent['id'], path + [current]))
            
            # التحقق من الأبناء
            children = self.get_children(current)
            for child in children:
                if child['id'] not in visited:
                    visited.add(child['id'])
                    queue.append((child['id'], path + [current]))
        
        return False
