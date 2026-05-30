from pydantic import BaseModel, ConfigDict, EmailStr
from typing import Optional, List, Literal
from datetime import datetime

# --- Token Schemas ---
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None


# --- User Schemas ---
class UserBase(BaseModel):
    email: EmailStr
    name: str

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    avatar: Optional[str] = None
    created_at: datetime


# --- FamilyTree Schemas ---
class FamilyTreeBase(BaseModel):
    name: str
    privacy: Optional[Literal["private", "public"]] = "private"

class FamilyTreeCreate(FamilyTreeBase):
    pass

class FamilyTreeUpdate(BaseModel):
    name: Optional[str] = None
    privacy: Optional[Literal["private", "public"]] = None

class FamilyTreeResponse(FamilyTreeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    created_at: datetime


class TreeAccessCreate(BaseModel):
    email: EmailStr
    access_level: Literal["read", "write", "admin"] = "read"


class TreeAccessUpdate(BaseModel):
    access_level: Literal["read", "write", "admin"]


class TreeAccessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tree_id: int
    user_id: int
    access_level: str
    created_at: datetime
    user: UserResponse


# --- Media Schemas ---
class MediaBase(BaseModel):
    media_type: Literal["image", "document"]
    title: Optional[str] = None

class MediaCreate(MediaBase):
    person_id: int
    file_url: str

class MediaResponse(MediaBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    person_id: int
    file_url: str
    created_at: datetime


# --- Person Schemas ---
class PersonBase(BaseModel):
    first_name: str
    last_name: str
    gender: Literal["male", "female"]
    birth_date: Optional[str] = None
    birth_place: Optional[str] = None
    death_date: Optional[str] = None
    death_place: Optional[str] = None
    occupation: Optional[str] = None
    education: Optional[str] = None
    biography: Optional[str] = None
    tribe: Optional[str] = None
    clan: Optional[str] = None
    big_family: Optional[str] = None
    small_family: Optional[str] = None
    marital_status: Optional[str] = None
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    spouses_names: Optional[str] = None

class PersonCreate(PersonBase):
    pass

class PersonUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    gender: Optional[Literal["male", "female"]] = None
    birth_date: Optional[str] = None
    birth_place: Optional[str] = None
    death_date: Optional[str] = None
    death_place: Optional[str] = None
    occupation: Optional[str] = None
    education: Optional[str] = None
    biography: Optional[str] = None
    avatar: Optional[str] = None
    tribe: Optional[str] = None
    clan: Optional[str] = None
    big_family: Optional[str] = None
    small_family: Optional[str] = None
    marital_status: Optional[str] = None
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    spouses_names: Optional[str] = None

class PersonResponse(PersonBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tree_id: int
    avatar: Optional[str] = None
    created_at: datetime


# --- Relationship Schemas ---
class RelationshipBase(BaseModel):
    person1_id: int
    person2_id: int
    relationship_type: Literal["spouse", "parent", "sibling", "other"]
    subtype: Optional[Literal["biological", "adoptive"]] = "biological"
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class RelationshipCreate(RelationshipBase):
    pass

class RelationshipUpdate(BaseModel):
    relationship_type: Optional[Literal["spouse", "parent", "sibling", "other"]] = None
    subtype: Optional[Literal["biological", "adoptive"]] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class RelationshipResponse(RelationshipBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


# --- Comprehensive Graph/Tree Schema ---
class GraphNode(BaseModel):
    id: int
    first_name: str
    last_name: str
    gender: str
    birth_date: Optional[str] = None
    death_date: Optional[str] = None
    avatar: Optional[str] = None
    occupation: Optional[str] = None
    tribe: Optional[str] = None
    clan: Optional[str] = None
    big_family: Optional[str] = None
    small_family: Optional[str] = None
    marital_status: Optional[str] = None
    father_name: Optional[str] = None
    mother_name: Optional[str] = None
    spouses_names: Optional[str] = None

class GraphEdge(BaseModel):
    id: int
    source: int  # person1_id
    target: int  # person2_id
    type: str    # "spouse", "parent", "sibling", "other"
    subtype: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class FamilyTreeGraphResponse(BaseModel):
    tree_id: int
    name: str
    nodes: List[GraphNode]
    edges: List[GraphEdge]


# --- Relationship Query Response ---
class RelationshipPathResponse(BaseModel):
    path_arabic: str
    path_english: str
    distance: int


# --- GEDCOM Schemas ---
class GEDCOMImportRequest(BaseModel):
    content: str


class GEDCOMImportResponse(BaseModel):
    success: bool
    imported_people: int
    imported_relationships: int
    errors: List[str] = []
    message: str


class GEDCOMExportResponse(BaseModel):
    content: str
    filename: str


class PeopleSearchResponse(BaseModel):
    results: List[PersonResponse]
    total: int
    query: str


class TreeQualityIssue(BaseModel):
    code: str
    severity: str
    message: str
    person_id: Optional[int] = None
    relationship_id: Optional[int] = None


class TreeQualityResponse(BaseModel):
    tree_id: int
    issues: List[TreeQualityIssue]
    summary: dict[str, int]
