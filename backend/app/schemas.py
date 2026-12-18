from datetime import date
from typing import Literal
from pydantic import BaseModel, EmailStr, Field, field_validator

Gender = Literal["Female", "Male"]
Method = Literal["cash", "telebirr", "cbe", "bank"]


def _blank_to_none(v):
    return None if isinstance(v, str) and not v.strip() else v


class LoginIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=120)  # email, member ID (FT-0412) or phone
    password: str = Field(min_length=1, max_length=72)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class ProfileUpdateIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=30)


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=8, max_length=72)
    gender: Gender = "Female"
    email: EmailStr | None = None
    package_id: int | None = None
    _e = field_validator("email", mode="before")(_blank_to_none)


class MemberIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    gender: Gender = "Female"
    email: EmailStr | None = None
    package_id: int
    start: date | None = None
    trainer_id: int | None = None
    _e = field_validator("email", mode="before")(_blank_to_none)


class MemberUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    gender: Gender | None = None
    email: EmailStr | None = None
    package_id: int | None = None
    start: date | None = None
    trainer_id: int | None = None
    _e = field_validator("email", mode="before")(_blank_to_none)


class PackageIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    days: int = Field(ge=1, le=3650)
    price: float = Field(ge=0)


class SubscriptionIn(BaseModel):
    member_id: str  # member code, e.g. FT-0412
    package_id: int
    start: date | None = None


class PaymentIn(BaseModel):
    member_id: str
    package_id: int | None = None
    method: Method = "cash"
    amount: float = Field(gt=0)


class CashPaymentIn(BaseModel):
    member_id: str
    package_id: int | None = None
    amount: float = Field(gt=0)
    activate_membership: bool = True


class CorrectionIn(BaseModel):
    requested_amount: float = Field(gt=0)
    reason: str = Field(min_length=5, max_length=300)


class CorrectionReviewIn(BaseModel):
    action: Literal["approve", "reject"]


class TrainerIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    email: EmailStr
    spec: str = Field(min_length=1, max_length=60)
    years: int = Field(ge=0, le=60)
    schedule: str = Field(min_length=1, max_length=80)
    bio: str = Field(default="", max_length=600)


class AssignIn(BaseModel):
    member_ids: list[str]


class ReceptionistIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    email: EmailStr
    shift: str = Field(min_length=1, max_length=60)


class CheckInIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)


class WorkoutIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=1, max_length=40)
    level: Literal["Beginner", "Intermediate", "Advanced"]
    duration: int = Field(ge=1, le=52)
    description: str = Field(default="", max_length=1000)
    trainer_id: int | None = None
    members: list[str] = []


class TrainerChoice(BaseModel):
    trainer_id: int


class SettingsIn(BaseModel):
    gym_name: str | None = None
    gym_phone: str | None = None
    gym_email: str | None = None
    gym_address: str | None = None
    currency: Literal["ETB", "USD"] | None = None
    language: Literal["English", "Amharic"] | None = None
    email_notifications: bool | None = None
    payment_notifications: bool | None = None
