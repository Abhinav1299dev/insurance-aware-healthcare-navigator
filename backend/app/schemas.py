from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.engine.catalog import PROCEDURES, ROOM_CATEGORIES


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    age: int | None = Field(None, ge=0, le=120)
    city: str | None = None


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    age: int | None
    city: str | None
    active: bool
    hospital_id: str | None = None
    insurer: str | None = None
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a password
    user: UserOut


class ClauseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    title: str
    category: str
    page: int
    text: str


class PolicyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    insurer: str
    filename: str
    status: str
    pages: int
    ocr_pages: int
    coverage: dict
    confidence: dict
    extracted_by: str
    error: str | None
    created_at: datetime


class PolicyDetail(PolicyOut):
    clauses: list[ClauseOut]


class CoverageUpdate(BaseModel):
    insurer: str | None = None
    plan_name: str | None = None
    policy_start: date | None = None
    sum_insured: int | None = Field(None, ge=0)
    si_used: int | None = Field(None, ge=0)
    room_rent_pct: float | None = Field(None, ge=0, le=1)
    copay_pct: float | None = Field(None, ge=0, le=1)
    copay_min_age: int | None = None
    deductible: int | None = Field(None, ge=0)
    initial_wait_days: int | None = Field(None, ge=0)
    ped_wait_months: int | None = Field(None, ge=0)
    specific_waits: dict[str, int] | None = None
    exclusions: list[str] | None = None
    sub_limits: dict[str, int] | None = None


class RecommendIn(BaseModel):
    policy_id: int
    procedure: str
    admission: date
    age: int = Field(ge=0, le=120)
    area: str = "Kothrud"
    room_category: str = "twin"
    budget: int = Field(100000, ge=0)
    declared_ped: list[str] = []
    ped_related: bool = False
    accident: bool = False
    max_distance_km: float = Field(25, gt=0, le=100)
    nabh_only: bool = False

    @field_validator("procedure")
    @classmethod
    def known_proc(cls, v):
        if v not in PROCEDURES:
            raise ValueError("unknown procedure")
        return v

    @field_validator("room_category")
    @classmethod
    def known_room(cls, v):
        if v not in ROOM_CATEGORIES:
            raise ValueError("unknown room category")
        return v


class FeedbackIn(BaseModel):
    hospital_id: str
    helpful: bool
    comment: str = Field("", max_length=1000)


class HospitalIn(BaseModel):
    id: str = Field(pattern=r"^[A-Z0-9-]{2,20}$")
    name: str
    area: str
    city: str = "Pune"
    lat: float
    lon: float
    nabh: bool = False
    beds: int = 100
    rating: float = Field(4.0, ge=0, le=5)
    phone: str = ""
    specialties: dict[str, float] = {}
    rooms: dict[str, int] = {}
    packages: dict[str, dict] = {}
    networks: list[str] = []


class HospitalOut(HospitalIn):
    model_config = ConfigDict(from_attributes=True)


class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(patient|staff|insurer|admin)$")
    active: bool = True
    # Organisation: the hospital of a desk user, the company of a claims officer. Kept if omitted.
    hospital_id: str | None = Field(None, max_length=20)
    insurer: str | None = Field(None, max_length=120)
