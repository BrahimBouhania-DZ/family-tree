import re
from sqlalchemy.orm import Session
from typing import Optional, List, Tuple

import models
import crud
import logging

logger = logging.getLogger(__name__)

def normalize_arabic_name(name: Optional[str]) -> str:
    """
    يقوم بتنظيف النص العربي لتوحيد عمليات البحث والمطابقة:
    - يزيل التشكيل
    - يوحد أشكال الألف (أ، إ، آ -> ا)
    - يوحد التاء المربوطة والهاء (ة -> ه)
    - يوحد الألف المقصورة والياء (ى -> ي)
    - يزيل المسافات الزائدة
    """
    if not name:
        return ""
    
    # إزالة التشكيل
    tashkeel = re.compile(r'[\u064B-\u0652]')
    name = tashkeel.sub('', name)
    
    # توحيد الألف
    alefs = re.compile(r'[أإآ]')
    name = alefs.sub('ا', name)
    
    # توحيد التاء المربوطة
    name = name.replace('ة', 'ه')
    
    # توحيد الألف المقصورة
    name = name.replace('ى', 'ي')
    
    # المسافات المزدوجة
    name = re.sub(r'\s+', ' ', name)
    
    return name.strip()


def find_person_by_name(people: List[models.Person], search_name: str, gender_filter: Optional[str] = None) -> Optional[models.Person]:
    """
    يبحث عن شخص يطابق الاسم ضمن قائمة من الأفراد.
    """
    if not search_name:
        return None
        
    norm_search = normalize_arabic_name(search_name)
    matches = []
    
    for p in people:
        if gender_filter and p.gender != gender_filter:
            continue
            
        first_name_norm = normalize_arabic_name(p.first_name)
        full_name_norm = normalize_arabic_name(f"{p.first_name} {p.last_name}")
        
        if norm_search == full_name_norm or norm_search == first_name_norm:
            matches.append(p)
            
    # إذا وجدنا تطابقاً وحيداً دقيقاً نرجعه لتجنب الخطأ العشوائي في حال تكرار الأسماء
    if len(matches) == 1:
        return matches[0]
        
    return None


def auto_link_tree(db: Session, tree_id: int) -> int:
    """
    يقوم بالمرور على جميع الأفراد في الشجرة ومحاولة إنشاء روابط القرابة
    المفقودة بناءً على الأسماء المدخلة (الأب، الأم، الأزواج).
    يرجع عدد العلاقات الجديدة التي تم إنشاؤها بنجاح.
    """
    people = db.query(models.Person).filter(models.Person.tree_id == tree_id).all()
    relationships = db.query(models.Relationship).join(
        models.Person, models.Relationship.person1_id == models.Person.id
    ).filter(models.Person.tree_id == tree_id).all()
    
    linked_count = 0
    
    for p in people:
        # 1. ربط الأب
        if p.father_name:
            # التأكد إذا كان لديه أب مسجل بالفعل
            has_father = any(
                r.relationship_type == "parent" and r.person2_id == p.id 
                and next((n.gender for n in people if n.id == r.person1_id), None) == "male"
                for r in relationships
            )
            
            if not has_father:
                father = find_person_by_name(people, p.father_name, "male")
                if father and father.id != p.id:
                    try:
                        from schemas import RelationshipCreate
                        rel_create = RelationshipCreate(
                            person1_id=father.id,
                            person2_id=p.id,
                            relationship_type="parent",
                            subtype="biological"
                        )
                        new_rel = crud.create_relationship(db, rel_create)
                        relationships.append(new_rel)
                        linked_count += 1
                    except Exception as e:
                        logger.warning(f"Auto-link father failed for {p.id}: {e}")

        # 2. ربط الأم
        if p.mother_name:
            has_mother = any(
                r.relationship_type == "parent" and r.person2_id == p.id 
                and next((n.gender for n in people if n.id == r.person1_id), None) == "female"
                for r in relationships
            )
            
            if not has_mother:
                mother = find_person_by_name(people, p.mother_name, "female")
                if mother and mother.id != p.id:
                    try:
                        from schemas import RelationshipCreate
                        rel_create = RelationshipCreate(
                            person1_id=mother.id,
                            person2_id=p.id,
                            relationship_type="parent",
                            subtype="biological"
                        )
                        new_rel = crud.create_relationship(db, rel_create)
                        relationships.append(new_rel)
                        linked_count += 1
                    except Exception as e:
                        logger.warning(f"Auto-link mother failed for {p.id}: {e}")

        # 3. ربط الأزواج
        if p.spouses_names:
            spouse_names = [s.strip() for s in re.split(r'[،,;]', p.spouses_names) if s.strip()]
            for s_name in spouse_names:
                already_spouse = any(
                    r.relationship_type == "spouse" and 
                    (
                        (r.person1_id == p.id and normalize_arabic_name(next((n.first_name for n in people if n.id == r.person2_id), "")) in [normalize_arabic_name(s_name)]) or
                        (r.person2_id == p.id and normalize_arabic_name(next((n.first_name for n in people if n.id == r.person1_id), "")) in [normalize_arabic_name(s_name)])
                    )
                    for r in relationships
                )
                
                # Check more thoroughly
                if not already_spouse:
                    for r in relationships:
                        if r.relationship_type == "spouse" and (r.person1_id == p.id or r.person2_id == p.id):
                            other_id = r.person2_id if r.person1_id == p.id else r.person1_id
                            other_p = next((n for n in people if n.id == other_id), None)
                            if other_p:
                                norm_s_name = normalize_arabic_name(s_name)
                                if normalize_arabic_name(other_p.first_name) == norm_s_name or normalize_arabic_name(f"{other_p.first_name} {other_p.last_name}") == norm_s_name:
                                    already_spouse = True
                                    break
                
                if not already_spouse:
                    opposite_gender = "female" if p.gender == "male" else "male"
                    spouse = find_person_by_name(people, s_name, opposite_gender)
                    if spouse and spouse.id != p.id:
                        try:
                            from schemas import RelationshipCreate
                            rel_create = RelationshipCreate(
                                person1_id=p.id,
                                person2_id=spouse.id,
                                relationship_type="spouse",
                                subtype="biological"
                            )
                            new_rel = crud.create_relationship(db, rel_create)
                            relationships.append(new_rel)
                            linked_count += 1
                        except Exception as e:
                            logger.warning(f"Auto-link spouse failed for {p.id}: {e}")

    return linked_count
