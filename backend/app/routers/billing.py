from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Member, Package, Payment, Subscription
from ..schemas import PackageIn, PaymentIn, SubscriptionIn
from ..security import admin_only, get_current_user, staff
from ..services import days_left, payment_out

router = APIRouter(tags=["Packages, Subscriptions & Payments"])


def pkg_out(p: Package) -> dict:
    return {"id": p.id, "name": p.name, "days": p.days, "price": float(p.price)}


def find_member(db: Session, code: str) -> Member:
    m = db.scalar(select(Member).where(Member.code == code.upper()))
    if not m:
        raise HTTPException(404, "Member not found")
    return m


# ---------------- Packages ----------------
@router.get("/packages")
def list_packages(db: Session = Depends(get_db), _=Depends(get_current_user)):
    return [pkg_out(p) for p in db.scalars(select(Package).order_by(Package.days))]


@router.post("/packages", status_code=201)
def create_package(d: PackageIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    if db.scalar(select(Package).where(Package.name == d.name.strip())):
        raise HTTPException(409, "A package with this name already exists")
    p = Package(name=d.name.strip(), days=d.days, price=d.price)
    db.add(p)
    db.commit()
    return pkg_out(p)


@router.put("/packages/{pid}")
def update_package(pid: int, d: PackageIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    p = db.get(Package, pid)
    if not p:
        raise HTTPException(404, "Package not found")
    p.name, p.days, p.price = d.name.strip(), d.days, d.price
    db.commit()
    return pkg_out(p)


@router.delete("/packages/{pid}", status_code=204)
def delete_package(pid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    p = db.get(Package, pid)
    if not p:
        raise HTTPException(404, "Package not found")
    if db.scalar(select(Subscription.id).where(Subscription.package_id == pid).limit(1)):
        raise HTTPException(409, "Cannot delete: members are subscribed to this package")
    db.delete(p)
    db.commit()


# ---------------- Subscriptions ----------------
def sub_out(s: Subscription) -> dict:
    left = days_left(s.end_date)
    return {"id": s.id, "member_id": s.member.code, "member": s.member.user.name,
            "pkg": s.package.name, "start": str(s.start_date), "end": str(s.end_date),
            "days_left": left, "status": "expired" if left < 0 else "active"}


@router.get("/subscriptions")
def list_subscriptions(db: Session = Depends(get_db), _=Depends(staff)):
    return [sub_out(s) for s in db.scalars(select(Subscription).order_by(Subscription.id.desc()))]


@router.post("/subscriptions", status_code=201)
def assign_subscription(d: SubscriptionIn, db: Session = Depends(get_db), _=Depends(staff)):
    m = find_member(db, d.member_id)
    pkg = db.get(Package, d.package_id)
    if not pkg:
        raise HTTPException(400, "Unknown package")
    start = d.start or date.today()
    s = Subscription(member_id=m.id, package_id=pkg.id, start_date=start,
                     end_date=start + timedelta(days=pkg.days))
    m.package_id, m.start_date = pkg.id, start
    if m.status == "pending":
        m.status = "active"
    db.add(s)
    db.commit()
    db.refresh(s)
    return sub_out(s)


# ---------------- Payments ----------------
@router.get("/payments")
def list_payments(db: Session = Depends(get_db), _=Depends(staff)):
    rows = db.scalars(select(Payment).order_by(Payment.paid_on.desc(), Payment.id.desc()).limit(1000))
    return [payment_out(p) for p in rows]


@router.post("/payments", status_code=201)
def record_payment(d: PaymentIn, db: Session = Depends(get_db), _=Depends(staff)):
    m = find_member(db, d.member_id)
    if d.package_id and not db.get(Package, d.package_id):
        raise HTTPException(400, "Unknown package")
    p = Payment(member_id=m.id, package_id=d.package_id, method=d.method, amount=d.amount,
                paid_on=date.today())
    db.add(p)
    db.flush()
    p.receipt_no = f"R-{p.id:04d}"
    db.commit()
    db.refresh(p)
    return payment_out(p)
