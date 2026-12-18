import re
import secrets
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Member

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no look-alike characters


def digits(s: str | None) -> str:
    return re.sub(r"\D", "", s or "")


def temp_password() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def next_code(db: Session) -> str:
    nums = [int(digits(c) or 0) for c in db.scalars(select(Member.code))]
    return f"FT-{max(nums, default=0) + 1:04d}"


def latest_sub(m: Member):
    return max(m.subscriptions, key=lambda s: (s.end_date, s.id), default=None)


def member_status(m: Member) -> str:
    if m.status in ("pending", "inactive"):
        return m.status
    sub = latest_sub(m)
    return "expired" if sub and sub.end_date < date.today() else "active"


def days_left(end: date | None):
    return (end - date.today()).days if end else None


def member_out(m: Member) -> dict:
    sub = latest_sub(m)
    pkg = sub.package if sub else m.package
    return {
        "id": m.code, "name": m.user.name, "phone": m.phone, "gender": m.gender,
        "email": m.user.email or "", "pkg": pkg.name if pkg else "",
        "package_id": pkg.id if pkg else None,
        "start": str(sub.start_date if sub else (m.start_date or "")) or None,
        "expires": str(sub.end_date) if sub else None,
        "days_left": days_left(sub.end_date) if sub else None,
        "status": member_status(m), "trainer_id": m.trainer_id,
        "joined": str(m.joined),
    }


def trainer_out(t) -> dict:
    return {
        "id": t.id, "name": t.user.name, "email": t.user.email, "phone": t.phone,
        "spec": t.spec, "years": t.years, "schedule": t.schedule, "bio": t.bio,
        "active": t.user.active, "members": len(t.members),
    }


def workout_out(w) -> dict:
    return {
        "id": w.id, "name": w.name, "category": w.category, "level": w.level,
        "duration": w.duration, "description": w.description,
        "trainer_id": w.trainer_id, "trainer": w.trainer.user.name if w.trainer else "",
        "members": [m.code for m in w.members],
    }


def payment_out(p) -> dict:
    return {
        "id": p.id,
        "no": p.receipt_no or p.tx_ref or f"P-{p.id:04d}",
        "tx_ref": p.tx_ref or p.receipt_no,
        "chapa_ref": p.chapa_ref,
        "date": str(p.paid_on),
        "member_id": p.member.code,
        "member": p.member.user.name,
        "pkg": p.package.name if p.package else "",
        "package_id": p.package_id,
        "method": p.method,
        "amt": float(p.amount),
        "currency": p.currency or "ETB",
        "status": p.status or "paid",
        "verified_at": p.verified_at.isoformat(timespec="seconds") if p.verified_at else None,
        "recorded_by": p.recorded_by.name if p.recorded_by else None,
    }
