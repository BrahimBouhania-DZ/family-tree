from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import UTC, datetime
from database import Base


def utc_now():
    return datetime.now(UTC)

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    avatar = Column(String, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    trees = relationship("FamilyTree", back_populates="owner", cascade="all, delete-orphan")


class FamilyTree(Base):
    __tablename__ = "family_trees"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    privacy = Column(String, default="private")  # "private", "public"
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    owner = relationship("User", back_populates="trees")
    people = relationship("Person", back_populates="tree", cascade="all, delete-orphan")
    access_grants = relationship("TreeAccess", back_populates="tree", cascade="all, delete-orphan")


class TreeAccess(Base):
    __tablename__ = "tree_access"

    id = Column(Integer, primary_key=True, index=True)
    tree_id = Column(Integer, ForeignKey("family_trees.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    access_level = Column(String, default="read", nullable=False)  # "read", "write", "admin"
    created_at = Column(DateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint("tree_id", "user_id", name="uix_tree_user_access"),
    )

    tree = relationship("FamilyTree", back_populates="access_grants")
    user = relationship("User")


class Person(Base):
    __tablename__ = "people"

    id = Column(Integer, primary_key=True, index=True)
    tree_id = Column(Integer, ForeignKey("family_trees.id", ondelete="CASCADE"), nullable=False, index=True)
    first_name = Column(String, nullable=False, index=True)
    last_name = Column(String, nullable=False, index=True)
    gender = Column(String, nullable=False)  # "male", "female"
    birth_date = Column(String, nullable=True)  # Supports text like "1950", "1980-05-12", "Approx. 1940"
    birth_place = Column(String, nullable=True)
    death_date = Column(String, nullable=True)
    death_place = Column(String, nullable=True)
    occupation = Column(String, nullable=True)
    education = Column(String, nullable=True)
    avatar = Column(String, nullable=True)
    biography = Column(Text, nullable=True)
    tribe = Column(String, nullable=True, index=True)  # القبيلة
    clan = Column(String, nullable=True)  # العرش / الفخذ
    big_family = Column(String, nullable=True, index=True)  # العائلة الكبيرة
    small_family = Column(String, nullable=True)  # العائلة الصغيرة / الأسرة
    marital_status = Column(String, nullable=True)  # الحالة الاجتماعية
    father_name = Column(String, nullable=True)  # اسم الأب المرجعي
    mother_name = Column(String, nullable=True)  # اسم الأم المرجعي
    spouses_names = Column(String, nullable=True)  # أسماء الزوجات/الأزواج
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    tree = relationship("FamilyTree", back_populates="people")
    media = relationship("Media", back_populates="person", cascade="all, delete-orphan")
    
    # We will access relationships directly through queries in CRUD, but we can set up cascade deletes here
    # to delete relationship rows if the person is deleted.
    # To do that, we can use ForeignKey ondelete="CASCADE" in the Relationship table.


class Relationship(Base):
    __tablename__ = "relationships"

    id = Column(Integer, primary_key=True, index=True)
    person1_id = Column(Integer, ForeignKey("people.id", ondelete="CASCADE"), nullable=False, index=True)
    person2_id = Column(Integer, ForeignKey("people.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type = Column(String, nullable=False, index=True)  # "spouse", "parent" (person1 is parent of person2)
    subtype = Column(String, default="biological")  # "biological", "adoptive" (mainly for parent relationship)
    start_date = Column(String, nullable=True)  # Marriage date, etc.
    end_date = Column(String, nullable=True)  # Divorce date, etc.


class Media(Base):
    __tablename__ = "media"

    id = Column(Integer, primary_key=True, index=True)
    person_id = Column(Integer, ForeignKey("people.id", ondelete="CASCADE"), nullable=False)
    media_type = Column(String, nullable=False)  # "image", "document"
    file_url = Column(String, nullable=False)
    title = Column(String, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    # Relationships
    person = relationship("Person", back_populates="media")
