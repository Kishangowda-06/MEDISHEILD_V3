import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

_clean = lambda s: re.sub(r"\s+", " ", s).strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RegisterBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    phone: str = Field(default="", max_length=30)

    @field_validator("name")
    @classmethod
    def _n(cls, v):
        return _clean(v)


class PatientRegister(RegisterBase):
    dob: str = Field(default="", max_length=10)  # YYYY-MM-DD
    gender: str = Field(default="", max_length=20)
    blood_group: str = Field(default="", max_length=5)
    address: str = Field(default="", max_length=300)
    emergency_contact: str = Field(default="", max_length=100)


class DoctorRegister(RegisterBase):
    license_id: str = Field(min_length=3, max_length=40)  # medical council registration number
    specialty: str = Field(min_length=2, max_length=80)
    hospital: str = Field(default="", max_length=160)
    experience_years: int = Field(default=0, ge=0, le=70)
    languages: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=600)
    fee: int = Field(default=0, ge=0, le=100000)

    @field_validator("license_id")
    @classmethod
    def _l(cls, v):
        return re.sub(r"\s+", "", v).upper()


class StaffRegister(RegisterBase):
    staff_id: str = Field(min_length=3, max_length=40)  # employee / registration id
    org_name: str = Field(min_length=2, max_length=160)
    org_type: Literal["hospital", "laboratory", "diagnostic centre"] = "hospital"
    designation: str = Field(default="", max_length=80)

    @field_validator("staff_id")
    @classmethod
    def _s(cls, v):
        return re.sub(r"\s+", "", v).upper()


class AdminSetup(RegisterBase):
    setup_code: str = Field(min_length=6, max_length=100)


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    dob: str | None = Field(default=None, max_length=10)
    gender: str | None = Field(default=None, max_length=20)
    blood_group: str | None = Field(default=None, max_length=5)
    address: str | None = Field(default=None, max_length=300)
    emergency_contact: str | None = Field(default=None, max_length=100)
    hospital: str | None = Field(default=None, max_length=160)
    experience_years: int | None = Field(default=None, ge=0, le=70)
    languages: str | None = Field(default=None, max_length=120)
    bio: str | None = Field(default=None, max_length=600)
    fee: int | None = Field(default=None, ge=0, le=100000)
    designation: str | None = Field(default=None, max_length=80)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=200)


class Window(BaseModel):
    day: int = Field(ge=0, le=6)  # 0 = Monday
    start: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class AvailabilityIn(BaseModel):
    slot_minutes: int = Field(default=20, ge=10, le=120)
    windows: list[Window] = Field(default_factory=list, max_length=30)


class BookIn(BaseModel):
    doctor_id: str
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    reason: str = Field(default="", max_length=300)


class AppointmentStatus(BaseModel):
    status: Literal["confirmed", "declined", "completed"]
    note: str = Field(default="", max_length=300)


CATEGORIES = ["Lab report", "Prescription", "Imaging / Scan", "Discharge summary", "Medical history", "Vaccination", "Insurance", "Other"]


class AccessRequestIn(BaseModel):
    patient_id: str = Field(min_length=4, max_length=24)
    patient_name: str = Field(min_length=2, max_length=100)
    categories: list[str] = Field(default_factory=list, max_length=len(CATEGORIES))
    purpose: str = Field(min_length=5, max_length=300)
    duration_hours: int = Field(ge=1, le=720)


class UploadRequestIn(BaseModel):
    patient_id: str = Field(min_length=4, max_length=24)
    patient_name: str = Field(min_length=2, max_length=100)
    title: str = Field(min_length=3, max_length=200)
    category: str
    purpose: str = Field(min_length=5, max_length=300)


class ApproveIn(BaseModel):
    document_ids: list[int] = Field(default_factory=list, max_length=200)
    duration_hours: int = Field(ge=1, le=720)


class VerifyDecision(BaseModel):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=300)


class CompanionIn(BaseModel):
    message: str = Field(default="", max_length=500)
    lang: Literal["en", "hi", "kn"] = "en"
