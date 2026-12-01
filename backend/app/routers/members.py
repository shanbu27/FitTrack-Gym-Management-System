from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Member, Package, Subscription, Trainer, User
from ..schemas import MemberIn, MemberUpdate
from ..security import hash_password, staff
from ..services import digits, latest_sub, member_out, next_code, temp_password

router = APIRouter(prefix="/members", tags=["Members"])


def get_member(db: Session, code: str) -> Member:
    m = db.scalar(select(Member).where(Member.code == code.upper()))
    if not m:
        raise HTTPException(404, "Member not found")
    return m


def need_package(db: Session, pid: int) -> Package:
    p = db.get(Package, pid)
    if not p:
        raise HTTPException(400, "Unknown package")
    return p


def check_trainer(db: Session, tid: int | None):
    if tid is None:
        return
    t = db.get(Trainer, tid)
    if not t or not t.user.active:
        raise HTTPException(400, "This trainer is not available")


def check_unique(db: Session, phone: str, email: str | None, me: Member | None = None):
    other = db.scalar(select(Member).where(Member.phone_digits == digits(phone)))
    if other and other is not me:
        raise HTTPException(409, "A member with this phone number already exists")
    if email:
        u = db.scalar(select(User).where(User.email == email.lower()))
        if u and (me is None or u.id != me.user_id):
            raise HTTPException(409, "Email already registered")


@router.get("")
def list_members(q: str = "", status: str = "", db: Session = Depends(get_db), _=Depends(staff)):
    rows = [member_out(m) for m in db.scalars(select(Member).order_by(Member.id.desc()))]
    q = q.lower().strip()
    if q:
        rows = [r for r in rows if q in (r["name"] + r["id"] + r["phone"]).lower()]
    if status:
        rows = [r for r in rows if r["status"] == status]
    return rows


@router.post("", status_code=201)
def create_member(d: MemberIn, db: Session = Depends(get_db), _=Depends(staff)):
    pkg = need_package(db, d.package_id)
    email = d.email.lower() if d.email else None
    check_unique(db, d.phone, email)
    check_trainer(db, d.trainer_id)
    start = d.start or date.today()
    temp = temp_password()
    user = User(name=d.name.strip(), email=email, password_hash=hash_password(temp),
                role="member", must_change_password=True)
    m = Member(user=user, code=next_code(db), phone=d.phone.strip(), phone_digits=digits(d.phone),
               gender=d.gender, package_id=pkg.id, start_date=start, status="active",
               trainer_id=d.trainer_id)
    db.add(m)
    db.flush()
    db.add(Subscription(member_id=m.id, package_id=pkg.id, start_date=start,
                        end_date=start + timedelta(days=pkg.days)))
    db.commit()
    db.refresh(m)
    # Shown once so the receptionist can hand it to the member. It is not stored in plain text.
    return {**member_out(m), "temp_password": temp}


@router.get("/{code}")
def read_member(code: str, db: Session = Depends(get_db), _=Depends(staff)):
    return member_out(get_member(db, code))


@router.put("/{code}")
def update_member(code: str, d: MemberUpdate, db: Session = Depends(get_db), _=Depends(staff)):
    m = get_member(db, code)
    sent = d.model_fields_set  # fields the page actually sent (so null can mean "clear")
    email = d.email.lower() if d.email else None
    check_unique(db, d.phone or m.phone, email, m)
    if "trainer_id" in sent:
        check_trainer(db, d.trainer_id)
        m.trainer_id = d.trainer_id
    if d.name:
        m.user.name = d.name.strip()
    if d.phone:
        m.phone, m.phone_digits = d.phone.strip(), digits(d.phone)
    if d.gender:
        m.gender = d.gender
    if "email" in sent:
        m.user.email = email
    pid = d.package_id or m.package_id
    if (d.package_id or d.start) and pid:
        pkg = need_package(db, pid)
        m.package_id = pkg.id
        m.start_date = d.start or m.start_date or date.today()
        if m.status != "pending":
            # Recompute the CURRENT membership in place (no duplicate subscriptions).
            end = m.start_date + timedelta(days=pkg.days)
            sub = latest_sub(m)
            if sub:
                sub.package_id, sub.start_date, sub.end_date = pkg.id, m.start_date, end
            else:
                db.add(Subscription(member_id=m.id, package_id=pkg.id,
                                    start_date=m.start_date, end_date=end))
    db.commit()
    db.refresh(m)
    return member_out(m)


@router.post("/{code}/activate")
def activate(code: str, db: Session = Depends(get_db), _=Depends(staff)):
    m = get_member(db, code)
    if m.status != "pending":
        raise HTTPException(400, "Only pending members can be activated")
    if not m.package_id:
        raise HTTPException(400, "Choose a package for this member first (edit the member)")
    pkg = db.get(Package, m.package_id)
    start = m.start_date or date.today()
    m.status = "active"
    db.add(Subscription(member_id=m.id, package_id=pkg.id, start_date=start,
                        end_date=start + timedelta(days=pkg.days)))
    db.commit()
    db.refresh(m)
    return member_out(m)


@router.post("/{code}/toggle")
def toggle(code: str, db: Session = Depends(get_db), _=Depends(staff)):
    m = get_member(db, code)
    if m.status == "pending":
        raise HTTPException(400, "Activate this member instead")
    m.status = "active" if m.status == "inactive" else "inactive"
    db.commit()
    db.refresh(m)
    return member_out(m)
