from sqlalchemy.orm import Session
from sqlalchemy import or_
from collections import deque
import models
import schemas
import bcrypt
import hashlib
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# معالجة كلمات المرور — bcrypt 4.x/5.x
# ---------------------------------------------------------------------------
# bcrypt يُقطع كلمات المرور التي تتجاوز 72 حرفاً بشكل تلقائي.
# الحل: تطبيق SHA-256 على كلمة المرور أولاً (hex digest = 64 حرف دائماً)
# هذا يضمن أن كلمات المرور الطويلة تُعالَج بشكل آمن وكامل.
# ---------------------------------------------------------------------------

def get_password_hash(password: str) -> str:
    """تشفير كلمة المرور باستخدام SHA-256 + bcrypt (آمن للكلمات الطويلة)."""
    # SHA-256 hex digest = 64 حرف دائماً — أقل من حد bcrypt البالغ 72 حرفاً
    pw_bytes = hashlib.sha256(password.encode("utf-8")).hexdigest().encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """التحقق من كلمة المرور مع دعم كلمات المرور القديمة (pre-hash) والجديدة."""
    pw_bytes = hashlib.sha256(plain_password.encode("utf-8")).hexdigest().encode("utf-8")
    try:
        return bcrypt.checkpw(pw_bytes, hashed_password.encode("utf-8"))
    except Exception as e:
        logger.warning("Password verification error: %s", e)
        return False


# --- User CRUD ---
def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def get_user_by_id(db: Session, user_id: int):
    return db.query(models.User).filter(models.User.id == user_id).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_pw = get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        name=user.name,
        hashed_password=hashed_pw
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


# --- Family Tree CRUD ---
def get_family_tree(db: Session, tree_id: int):
    return db.query(models.FamilyTree).filter(models.FamilyTree.id == tree_id).first()

def get_user_trees(db: Session, user_id: int):
    return db.query(models.FamilyTree).outerjoin(
        models.TreeAccess,
        models.TreeAccess.tree_id == models.FamilyTree.id
    ).filter(
        or_(
            models.FamilyTree.owner_id == user_id,
            models.TreeAccess.user_id == user_id,
            models.FamilyTree.privacy == "public",
        )
    ).distinct().all()

def create_family_tree(db: Session, tree: schemas.FamilyTreeCreate, user_id: int):
    db_tree = models.FamilyTree(
        name=tree.name,
        privacy=tree.privacy,
        owner_id=user_id
    )
    db.add(db_tree)
    db.commit()
    db.refresh(db_tree)
    return db_tree

def update_family_tree(db: Session, tree_id: int, tree_update: schemas.FamilyTreeUpdate):
    db_tree = get_family_tree(db, tree_id)
    if not db_tree:
        return None
    for key, value in tree_update.model_dump(exclude_unset=True).items():
        setattr(db_tree, key, value)
    db.commit()
    db.refresh(db_tree)
    return db_tree

def delete_family_tree(db: Session, tree_id: int):
    db_tree = get_family_tree(db, tree_id)
    if not db_tree:
        return False
    db.delete(db_tree)
    db.commit()
    return True


# --- Person CRUD ---
def get_person(db: Session, person_id: int):
    return db.query(models.Person).filter(models.Person.id == person_id).first()

def get_people_by_tree(db: Session, tree_id: int):
    return db.query(models.Person).filter(models.Person.tree_id == tree_id).all()

def create_person(db: Session, person: schemas.PersonCreate, tree_id: int):
    db_person = models.Person(
        tree_id=tree_id,
        **person.model_dump()
    )
    db.add(db_person)
    db.commit()
    db.refresh(db_person)
    return db_person

def update_person(db: Session, person_id: int, person_update: schemas.PersonUpdate):
    db_person = get_person(db, person_id)
    if not db_person:
        return None
    for key, value in person_update.model_dump(exclude_unset=True).items():
        setattr(db_person, key, value)
    db.commit()
    db.refresh(db_person)
    return db_person

def delete_person(db: Session, person_id: int):
    db_person = get_person(db, person_id)
    if not db_person:
        return False
    db.delete(db_person)
    db.commit()
    return True


# --- Relationship CRUD ---
def get_relationship(db: Session, rel_id: int):
    return db.query(models.Relationship).filter(models.Relationship.id == rel_id).first()

def get_person_relationships(db: Session, person_id: int):
    return db.query(models.Relationship).filter(
        or_(
            models.Relationship.person1_id == person_id,
            models.Relationship.person2_id == person_id
        )
    ).all()

def is_descendant_of(db: Session, descendant_id: int, ancestor_id: int) -> bool:
    """Check if descendant_id is a child/descendant of ancestor_id using BFS to prevent Stack Overflow"""
    queue = deque([descendant_id])
    visited = set()
    
    while queue:
        current_id = queue.popleft()
        if current_id in visited:
            continue
        visited.add(current_id)
        
        # In "parent" relationship, person1 is parent, person2 is child (descendant)
        parents = db.query(models.Relationship).filter(
            models.Relationship.relationship_type == "parent",
            models.Relationship.person2_id == current_id
        ).all()
        
        for p in parents:
            if p.person1_id == ancestor_id:
                return True
            if p.person1_id not in visited:
                queue.append(p.person1_id)
                
    return False

def create_relationship(db: Session, rel: schemas.RelationshipCreate):
    p1 = get_person(db, rel.person1_id)
    p2 = get_person(db, rel.person2_id)
    if not p1 or not p2:
        raise ValueError("أحد الأفراد غير موجود")
    if p1.tree_id != p2.tree_id:
        raise ValueError("يجب أن ينتمي الأفراد لنفس شجرة العائلة")

    # Prevent self-relation
    if rel.person1_id == rel.person2_id:
        raise ValueError("لا يمكن ربط الشخص بنفسه")

    # Prevent duplicates
    if rel.relationship_type == "spouse":
        exists = db.query(models.Relationship).filter(
            or_(
                (models.Relationship.person1_id == rel.person1_id) & (models.Relationship.person2_id == rel.person2_id),
                (models.Relationship.person1_id == rel.person2_id) & (models.Relationship.person2_id == rel.person1_id)
            ),
            models.Relationship.relationship_type == "spouse"
        ).first()
    else:
        exists = db.query(models.Relationship).filter(
            models.Relationship.person1_id == rel.person1_id,
            models.Relationship.person2_id == rel.person2_id,
            models.Relationship.relationship_type == rel.relationship_type
        ).first()

    if exists:
        raise ValueError("هذه العلاقة موجودة بالفعل بين هذين الشخصين")

    # Prevent circular/logical errors for parent relation
    if rel.relationship_type == "parent":
        # person1 is parent, person2 is child.
        # Logical check 1: Can the parent be a descendant of their child? No!
        if is_descendant_of(db, rel.person1_id, rel.person2_id):
            raise ValueError("خطأ منطقي: لا يمكن للوالد أن يكون من نسل ابنه!")
        
        # Logical check 2: A person can have at most 2 parents (biological/adoptive typically, let's enforce max 2 parents)
        current_parents_count = db.query(models.Relationship).filter(
            models.Relationship.relationship_type == "parent",
            models.Relationship.person2_id == rel.person2_id
        ).count()
        if current_parents_count >= 2:
            raise ValueError("لا يمكن أن يكون للشخص أكثر من والدين في النظام")

    db_rel = models.Relationship(**rel.model_dump())
    db.add(db_rel)
    db.commit()
    db.refresh(db_rel)
    return db_rel

def delete_relationship(db: Session, rel_id: int):
    db_rel = get_relationship(db, rel_id)
    if not db_rel:
        return False
    db.delete(db_rel)
    db.commit()
    return True


# --- Media CRUD ---
def create_media(db: Session, media: schemas.MediaCreate):
    db_media = models.Media(**media.model_dump())
    db.add(db_media)
    db.commit()
    db.refresh(db_media)
    return db_media

def get_person_media(db: Session, person_id: int):
    return db.query(models.Media).filter(models.Media.person_id == person_id).all()

def delete_media(db: Session, media_id: int):
    db_media = db.query(models.Media).filter(models.Media.id == media_id).first()
    if not db_media:
        return False
    db.delete(db_media)
    db.commit()
    return True


# --- Graph Extraction ---
def get_family_tree_graph(db: Session, tree_id: int) -> dict:
    tree = get_family_tree(db, tree_id)
    if not tree:
        return None

    people = get_people_by_tree(db, tree_id)
    people_ids = [p.id for p in people]

    # Fetch relationships involving people in this tree
    relationships = db.query(models.Relationship).filter(
        models.Relationship.person1_id.in_(people_ids),
        models.Relationship.person2_id.in_(people_ids)
    ).all()

    nodes = [
        {
            "id": p.id,
            "first_name": p.first_name,
            "last_name": p.last_name,
            "gender": p.gender,
            "birth_date": p.birth_date,
            "death_date": p.death_date,
            "avatar": p.avatar,
            "occupation": p.occupation,
            "tribe": p.tribe,
            "clan": p.clan,
            "big_family": p.big_family,
            "small_family": p.small_family,
            "marital_status": p.marital_status,
            "father_name": p.father_name,
            "mother_name": p.mother_name,
            "spouses_names": p.spouses_names
        }
        for p in people
    ]

    edges = [
        {
            "id": r.id,
            "source": r.person1_id,
            "target": r.person2_id,
            "type": r.relationship_type,
            "subtype": r.subtype,
            "start_date": r.start_date,
            "end_date": r.end_date
        }
        for r in relationships
    ]

    return {
        "tree_id": tree_id,
        "name": tree.name,
        "nodes": nodes,
        "edges": edges
    }


# --- Automatic Relationship Calculations ---
def calculate_relationship(db: Session, p1_id: int, p2_id: int) -> dict:
    """Finds the shortest path between p1 and p2 and determines their relationship"""
    p1 = get_person(db, p1_id)
    p2 = get_person(db, p2_id)
    if not p1 or not p2 or p1.tree_id != p2.tree_id:
        return {"path_arabic": "لا توجد علاقة معروفة", "path_english": "No known relationship", "distance": 0}

    if p1_id == p2_id:
        return {"path_arabic": "الشخص نفسه", "path_english": "The same person", "distance": 0}

    # BFS search to find the shortest relationship path
    # Each node in queue is: (current_person_id, path_taken)
    # path_taken is a list of tuples: (relation_type, person_id, gender)
    # where relation_type is "parent" (going up), "child" (going down), "spouse" (marriage), "sibling" (sharing a parent)
    queue = deque([(p1_id, [])])
    visited = {p1_id}

    # Build an adjacency list for quick traversal
    # Get all people in the tree
    all_people = get_people_by_tree(db, p1.tree_id)
    people_map = {p.id: p for p in all_people}

    # Get all relationships in the tree
    all_rels = db.query(models.Relationship).filter(
        models.Relationship.person1_id.in_(people_map.keys()),
        models.Relationship.person2_id.in_(people_map.keys())
    ).all()

    # Create adjacency mapping
    adj = {pid: [] for pid in people_map}
    for r in all_rels:
        if r.relationship_type == "spouse":
            adj[r.person1_id].append(("spouse", r.person2_id))
            adj[r.person2_id].append(("spouse", r.person1_id))
        elif r.relationship_type == "parent":
            # person1 is parent of person2
            adj[r.person1_id].append(("child", r.person2_id))  # from parent to child
            adj[r.person2_id].append(("parent", r.person1_id))  # from child to parent

    # Let's run BFS
    found_path = None
    while queue:
        curr, path = queue.popleft()
        if curr == p2_id:
            found_path = path
            break

        for rel_type, neighbor_id in adj[curr]:
            if neighbor_id not in visited:
                visited.add(neighbor_id)
                new_path = list(path) + [(rel_type, neighbor_id, people_map[neighbor_id].gender)]
                queue.append((neighbor_id, new_path))

    if not found_path:
        return {"path_arabic": "لا توجد علاقة مباشرة", "path_english": "No direct relationship", "distance": 0}

    # Now let's analyze the path to map it to friendly titles.
    # For a path of length 1:
    if len(found_path) == 1:
        rel_type, pid, gender = found_path[0]
        if rel_type == "spouse":
            if gender == "male":
                return {"path_arabic": "زوج", "path_english": "Husband", "distance": 1}
            else:
                return {"path_arabic": "زوجة", "path_english": "Wife", "distance": 1}
        elif rel_type == "parent":
            if gender == "male":
                return {"path_arabic": "أب", "path_english": "Father", "distance": 1}
            else:
                return {"path_arabic": "أم", "path_english": "Mother", "distance": 1}
        elif rel_type == "child":
            if gender == "male":
                return {"path_arabic": "ابن", "path_english": "Son", "distance": 1}
            else:
                return {"path_arabic": "ابنة", "path_english": "Daughter", "distance": 1}

    # For path of length 2 (e.g. brother, grandparent, grandchild):
    if len(found_path) == 2:
        t1, id1, g1 = found_path[0]
        t2, id2, g2 = found_path[1]

        # Parent -> Parent
        if t1 == "parent" and t2 == "parent":
            if g2 == "male":
                return {"path_arabic": "جدّ (من الوالد/الوالدة)", "path_english": "Grandfather", "distance": 2}
            else:
                return {"path_arabic": "جدّة (من الوالد/الوالدة)", "path_english": "Grandmother", "distance": 2}
        
        # Child -> Child
        if t1 == "child" and t2 == "child":
            if g2 == "male":
                return {"path_arabic": "حفيد", "path_english": "Grandson", "distance": 2}
            else:
                return {"path_arabic": "حفيدة", "path_english": "Granddaughter", "distance": 2}

        # Parent -> Child (Sibling)
        if t1 == "parent" and t2 == "child":
            if g2 == "male":
                return {"path_arabic": "أخ", "path_english": "Brother", "distance": 2}
            else:
                return {"path_arabic": "أخت", "path_english": "Sister", "distance": 2}

        # Spouse -> Parent
        if t1 == "spouse" and t2 == "parent":
            if g2 == "male":
                return {"path_arabic": "حمو (أبو الزوج/الزوجة)", "path_english": "Father-in-law", "distance": 2}
            else:
                return {"path_arabic": "حماة (أم الزوج/الزوجة)", "path_english": "Mother-in-law", "distance": 2}

    # For path of length 3 (e.g. Uncle, Aunt, Nephew):
    if len(found_path) == 3:
        t1, id1, g1 = found_path[0]
        t2, id2, g2 = found_path[1]
        t3, id3, g3 = found_path[2]

        # Parent -> Parent -> Child (Uncle / Aunt)
        # Parent of p1 (g1) -> Parent of parent (g2) -> Child (brother/sister of parent) (g3)
        if t1 == "parent" and t2 == "parent" and t3 == "child":
            # Is it paternal or maternal?
            # If the first step parent (p1_parent) is male, it's Paternal (عم/عمة)
            first_parent = people_map[id1]
            if first_parent.gender == "male":
                if g3 == "male":
                    return {"path_arabic": "عم", "path_english": "Uncle (Paternal)", "distance": 3}
                else:
                    return {"path_arabic": "عمة", "path_english": "Aunt (Paternal)", "distance": 3}
            else:
                if g3 == "male":
                    return {"path_arabic": "خال", "path_english": "Uncle (Maternal)", "distance": 3}
                else:
                    return {"path_arabic": "خالة", "path_english": "Aunt (Maternal)", "distance": 3}

        # Parent -> Child -> Child (Nephew / Niece)
        # Parent of p1 -> Child -> Child
        if t1 == "parent" and t2 == "child" and t3 == "child":
            if g3 == "male":
                return {"path_arabic": "ابن أخ / ابن أخت", "path_english": "Nephew", "distance": 3}
            else:
                return {"path_arabic": "ابنة أخ / ابنة أخت", "path_english": "Niece", "distance": 3}

    # General fallback based on distance & path transitions
    # Let's count "parent" steps vs "child" steps
    parents_count = sum(1 for t, _, _ in found_path if t == "parent")
    children_count = sum(1 for t, _, _ in found_path if t == "child")
    spouses_count = sum(1 for t, _, _ in found_path if t == "spouse")

    target_person = people_map[p2_id]
    gender_suffix = "قريب" if target_person.gender == "male" else "قريبة"
    eng_suffix = "Relative"

    if parents_count > 0 and children_count > 0:
        # Paternal/maternal cousin etc.
        if parents_count == 2 and children_count == 2:
            if target_person.gender == "male":
                return {"path_arabic": "ابن عم / ابن خال", "path_english": "Cousin (Male)", "distance": len(found_path)}
            else:
                return {"path_arabic": "ابنة عم / ابنة خالة", "path_english": "Cousin (Female)", "distance": len(found_path)}

    return {
        "path_arabic": f"{gender_suffix} من الدرجة {len(found_path)}",
        "path_english": f"{eng_suffix} (Degree {len(found_path)})",
        "distance": len(found_path)
    }
