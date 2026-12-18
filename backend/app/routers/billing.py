from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Member, Package, Payment, PaymentAuditLog, PaymentCorrection, Subscription, User
from ..schemas import CashPaymentIn, CorrectionIn, CorrectionReviewIn, PackageIn, PaymentIn, SubscriptionIn
from ..security import admin_only, current_member, get_current_user, staff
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
    if db.scalar(select(Package).where(func.lower(Package.name) == d.name.strip().lower())):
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
    clash = db.scalar(select(Package).where(func.lower(Package.name) == d.name.strip().lower(), Package.id != pid))
    if clash:
        raise HTTPException(409, "A package with this name already exists")
    p.name, p.days, p.price = d.name.strip(), d.days, d.price
    db.commit()
    return pkg_out(p)


@router.delete("/packages/{pid}", status_code=204)
def delete_package(pid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    p = db.get(Package, pid)
    if not p:
        raise HTTPException(404, "Package not found")
    in_use = (db.scalar(select(Subscription.id).where(Subscription.package_id == pid).limit(1))
              or db.scalar(select(Member.id).where(Member.package_id == pid).limit(1))
              or db.scalar(select(Payment.id).where(Payment.package_id == pid).limit(1)))
    if in_use:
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
def _audit(db: Session, action: str, payment_id: int | None = None, actor_id: int | None = None, details: str = ""):
    db.add(PaymentAuditLog(payment_id=payment_id, actor_id=actor_id, action=action, details=details))


def _activate_for_payment(db: Session, p: Payment):
    if p.activated_sub_id or not p.package_id:
        return
    pkg = db.get(Package, p.package_id)
    if not pkg:
        return
    m = p.member
    start = date.today()
    sub = Subscription(member_id=m.id, package_id=pkg.id, start_date=start,
                       end_date=start + timedelta(days=pkg.days))
    m.package_id, m.start_date, m.status = pkg.id, start, "active"
    db.add(sub)
    db.flush()
    p.activated_sub_id = sub.id


@router.get("/payments/history")
def my_payment_history(m: Member = Depends(current_member), db: Session = Depends(get_db)):
    rows = db.scalars(select(Payment).where(Payment.member_id == m.id)
                      .order_by(Payment.id.desc()))
    return [payment_out(p) for p in rows]


@router.get("/payments/summary")
def payment_summary(db: Session = Depends(get_db), _=Depends(staff)):
    today = date.today()
    month_start = today.replace(day=1)
    all_pays = db.scalars(select(Payment)).all()
    paid = [p for p in all_pays if (p.status or "paid") == "paid"]
    return {
        "total_revenue": float(sum(p.amount for p in paid)),
        "today_revenue": float(sum(p.amount for p in paid if p.paid_on == today)),
        "monthly_revenue": float(sum(p.amount for p in paid if p.paid_on >= month_start)),
        "total_online": float(sum(p.amount for p in paid if p.method == "chapa")),
        "total_cash": float(sum(p.amount for p in paid if p.method != "chapa")),
        "pending_count": sum(1 for p in all_pays if p.status == "pending"),
        "failed_count": sum(1 for p in all_pays if p.status in ("failed", "cancelled")),
    }


@router.get("/payments/all")
@router.get("/payments")
def list_payments(db: Session = Depends(get_db), _=Depends(staff)):
    rows = db.scalars(select(Payment).order_by(Payment.paid_on.desc(), Payment.id.desc()).limit(1000))
    return [payment_out(p) for p in rows]


@router.post("/payments/cash", status_code=201)
def record_cash_payment(d: CashPaymentIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    m = find_member(db, d.member_id)
    if d.package_id and not db.get(Package, d.package_id):
        raise HTTPException(400, "Unknown package")
    p = Payment(
        member_id=m.id,
        package_id=d.package_id,
        method="cash",
        amount=d.amount,
        currency="ETB",
        status="paid",
        paid_on=date.today(),
        recorded_by_id=user.id,
        verified_at=datetime.now(),
    )
    db.add(p)
    db.flush()
    p.receipt_no = f"R-{p.id:04d}"
    p.tx_ref = f"CASH-{p.id:04d}"
    if d.activate_membership and d.package_id:
        _activate_for_payment(db, p)
    _audit(db, "cash_recorded", p.id, user.id, f"member={m.code} amount={d.amount}")
    db.commit()
    db.refresh(p)
    return payment_out(p)


@router.post("/payments", status_code=201)
def record_payment(d: PaymentIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    m = find_member(db, d.member_id)
    if d.package_id and not db.get(Package, d.package_id):
        raise HTTPException(400, "Unknown package")
    p = Payment(
        member_id=m.id,
        package_id=d.package_id,
        method=d.method,
        amount=d.amount,
        currency="ETB",
        status="paid",
        paid_on=date.today(),
        recorded_by_id=user.id,
        verified_at=datetime.now(),
    )
    db.add(p)
    db.flush()
    p.receipt_no = f"R-{p.id:04d}"
    p.tx_ref = f"{d.method.upper()}-{p.id:04d}"
    _audit(db, "staff_payment_recorded", p.id, user.id, f"method={d.method} amount={d.amount}")
    db.commit()
    db.refresh(p)
    return payment_out(p)


@router.get("/payments/corrections")
def list_corrections(db: Session = Depends(get_db), _=Depends(staff)):
    rows = db.scalars(select(PaymentCorrection).order_by(PaymentCorrection.id.desc())).all()
    return [
        {
            "id": c.id,
            "payment_id": c.payment_id,
            "tx_ref": c.payment.tx_ref or c.payment.receipt_no,
            "member": c.payment.member.user.name,
            "member_id": c.payment.member.code,
            "current_amount": float(c.payment.amount),
            "requested_amount": float(c.requested_amount),
            "reason": c.reason,
            "status": c.status,
            "requested_by": c.requested_by.name,
            "approved_by": c.approved_by.name if c.approved_by else None,
            "created_at": c.created_at.isoformat(timespec="seconds") if c.created_at else None,
        }
        for c in rows
    ]


@router.post("/payments/{payment_id}/corrections", status_code=201)
def request_correction(payment_id: int, d: CorrectionIn, user: User = Depends(staff),
                       db: Session = Depends(get_db)):
    p = db.get(Payment, payment_id)
    if not p:
        raise HTTPException(404, "Payment not found")
    c = PaymentCorrection(
        payment_id=p.id,
        requested_by_id=user.id,
        requested_amount=d.requested_amount,
        reason=d.reason.strip(),
        status="pending",
    )
    db.add(c)
    _audit(db, "correction_requested", p.id, user.id, f"requested={d.requested_amount} reason={d.reason}")
    db.commit()
    return {"id": c.id, "status": c.status}


@router.post("/payments/corrections/{cid}/review")
def review_correction(cid: int, d: CorrectionReviewIn, admin: User = Depends(admin_only),
                      db: Session = Depends(get_db)):
    c = db.get(PaymentCorrection, cid)
    if not c:
        raise HTTPException(404, "Correction request not found")
    if c.status != "pending":
        raise HTTPException(400, "Correction request already reviewed")
    c.approved_by_id = admin.id
    c.reviewed_at = datetime.now()
    if d.action == "approve":
        c.status = "approved"
        c.payment.amount = c.requested_amount
        _audit(db, "correction_approved", c.payment_id, admin.id, f"new_amount={c.requested_amount}")
    else:
        c.status = "rejected"
        _audit(db, "correction_rejected", c.payment_id, admin.id, f"reason={c.reason}")
    db.commit()
    return {"id": c.id, "status": c.status}


@router.get("/payments/{payment_id}")
def get_payment_detail(payment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(Payment, payment_id)
    if not p:
        raise HTTPException(404, "Payment not found")
    if user.role == "member":
        if p.member.user_id != user.id:
            raise HTTPException(403, "Not allowed to view another member's payment")
    elif user.role not in ("admin", "receptionist"):
        raise HTTPException(403, "Not allowed for your role")
    return payment_out(p)
