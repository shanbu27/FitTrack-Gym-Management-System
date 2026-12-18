from datetime import date, datetime
from sqlalchemy import (Boolean, Column, Date, DateTime, ForeignKey, Numeric, String,
                        Table, Text, UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base

workout_members = Table(
    "workout_members", Base.metadata,
    Column("workout_id", ForeignKey("workouts.id", ondelete="CASCADE"), primary_key=True),
    Column("member_id", ForeignKey("members.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="member")  # admin|receptionist|trainer|member
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Package(Base):
    __tablename__ = "packages"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    days: Mapped[int]
    price: Mapped[float] = mapped_column(Numeric(10, 2))


class Trainer(Base):
    __tablename__ = "trainers"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    phone: Mapped[str] = mapped_column(String(30))
    spec: Mapped[str] = mapped_column(String(60))
    years: Mapped[int] = mapped_column(default=0)
    schedule: Mapped[str] = mapped_column(String(80), default="")
    bio: Mapped[str] = mapped_column(Text, default="")

    user: Mapped[User] = relationship()
    members: Mapped[list["Member"]] = relationship(back_populates="trainer")


class Receptionist(Base):
    __tablename__ = "receptionists"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    phone: Mapped[str] = mapped_column(String(30))
    shift: Mapped[str] = mapped_column(String(60))

    user: Mapped[User] = relationship()


class Member(Base):
    __tablename__ = "members"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    code: Mapped[str] = mapped_column(String(12), unique=True, index=True)  # FT-0412 (QR value)
    phone: Mapped[str] = mapped_column(String(30))
    phone_digits: Mapped[str] = mapped_column(String(30), unique=True)
    gender: Mapped[str] = mapped_column(String(10), default="Female")
    package_id: Mapped[int | None] = mapped_column(ForeignKey("packages.id"))
    start_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|active|inactive
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey("trainers.id"))
    joined: Mapped[date] = mapped_column(Date, default=date.today)

    user: Mapped[User] = relationship()
    package: Mapped[Package | None] = relationship()
    trainer: Mapped[Trainer | None] = relationship(back_populates="members")
    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="member")


class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)

    member: Mapped[Member] = relationship(back_populates="subscriptions")
    package: Mapped[Package] = relationship()


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_no: Mapped[str | None] = mapped_column(String(20), unique=True)
    tx_ref: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    chapa_ref: Mapped[str | None] = mapped_column(String(64))
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    package_id: Mapped[int | None] = mapped_column(ForeignKey("packages.id"))
    method: Mapped[str] = mapped_column(String(20))  # cash|telebirr|cbe|bank|chapa
    amount: Mapped[float] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(10), default="ETB")
    status: Mapped[str] = mapped_column(String(20), default="paid")  # pending|paid|failed|cancelled
    paid_on: Mapped[date] = mapped_column(Date, default=date.today)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    gateway_response: Mapped[str | None] = mapped_column(Text)
    recorded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    activated_sub_id: Mapped[int | None] = mapped_column(ForeignKey("subscriptions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    member: Mapped[Member] = relationship()
    package: Mapped[Package | None] = relationship()
    recorded_by: Mapped[User | None] = relationship(foreign_keys=[recorded_by_id])


class PaymentCorrection(Base):
    __tablename__ = "payment_corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"))
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    requested_amount: Mapped[float] = mapped_column(Numeric(10, 2))
    reason: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|rejected
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)

    payment: Mapped[Payment] = relationship()
    requested_by: Mapped[User] = relationship(foreign_keys=[requested_by_id])
    approved_by: Mapped[User | None] = relationship(foreign_keys=[approved_by_id])


class PaymentAuditLog(Base):
    __tablename__ = "payment_audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(40))
    details: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("member_id", "day", name="one_checkin_per_day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"))
    day: Mapped[date] = mapped_column(Date, default=date.today)
    check_in: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    member: Mapped[Member] = relationship()


class Workout(Base):
    __tablename__ = "workouts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    level: Mapped[str] = mapped_column(String(20))
    duration: Mapped[int]  # weeks
    description: Mapped[str] = mapped_column(Text, default="")
    trainer_id: Mapped[int | None] = mapped_column(ForeignKey("trainers.id"))

    trainer: Mapped[Trainer | None] = relationship()
    members: Mapped[list[Member]] = relationship(secondary=workout_members)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
