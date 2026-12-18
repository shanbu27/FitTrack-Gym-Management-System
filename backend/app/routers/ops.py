from calendar import monthrange
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Attendance, Member, Package, Payment, Setting, Trainer, Workout
from ..schemas import CheckInIn, SettingsIn, WorkoutIn
from ..security import admin_only, staff, staff_or_trainer
from ..services import member_out, member_status, payment_out, workout_out

router = APIRouter(tags=["Attendance, Workouts, Reports, Settings"])


# ---------------- Attendance ----------------
def find_by_code(db: Session, code: str):
    return db.scalar(select(Member).where(Member.code == code.strip().upper()))


@router.post("/attendance/check-in")
def check_in(d: CheckInIn, db: Session = Depends(get_db), _=Depends(staff)):
    """Result is one of: ok, unknown, denied, duplicate. The server enforces every rule."""
    m = find_by_code(db, d.code)
    if not m:
        return {"result": "unknown"}
    info = member_out(m)
    if info["status"] != "active":
        return {"result": "denied", "reason": info["status"], "member": info}
    try:
        db.add(Attendance(member_id=m.id, day=date.today(), check_in=datetime.now()))
        db.commit()
    except IntegrityError:  # unique (member, day): already inside today
        db.rollback()
        return {"result": "duplicate", "member": info}
    return {"result": "ok", "member": info, "time": datetime.now().strftime("%H:%M")}


@router.get("/attendance/today")
def attendance_today(db: Session = Depends(get_db), _=Depends(staff)):
    rows = db.scalars(select(Attendance).where(Attendance.day == date.today())
                      .order_by(Attendance.check_in.desc()))
    return [{"time": a.check_in.strftime("%H:%M"), "member_id": a.member.code,
             "name": a.member.user.name, "pkg": member_out(a.member)["pkg"]} for a in rows]


@router.get("/attendance")
def list_attendance(day: date | None = None, limit: int = 200,
                    db: Session = Depends(get_db), _=Depends(staff)):
    q = select(Attendance)
    if day:
        q = q.where(Attendance.day == day)
    rows = db.scalars(q.order_by(Attendance.day.desc(), Attendance.check_in.desc()).limit(min(limit, 500)))
    return [{"date": str(a.day), "time": a.check_in.strftime("%H:%M"),
             "member_id": a.member.code, "name": a.member.user.name,
             "pkg": member_out(a.member)["pkg"]} for a in rows]


# ---------------- Workouts ----------------
def apply_workout(db: Session, w: Workout, d: WorkoutIn):
    if d.trainer_id is not None and not db.get(Trainer, d.trainer_id):
        raise HTTPException(400, "Unknown trainer")
    w.name, w.category, w.level = d.name.strip(), d.category, d.level
    w.duration, w.description, w.trainer_id = d.duration, d.description.strip(), d.trainer_id
    codes = [c.upper() for c in d.members]
    w.members = list(db.scalars(select(Member).where(Member.code.in_(codes)))) if codes else []


@router.get("/workouts")
def list_workouts(db: Session = Depends(get_db), _=Depends(staff_or_trainer)):
    return [workout_out(w) for w in db.scalars(select(Workout).order_by(Workout.id.desc()))]


@router.post("/workouts", status_code=201)
def create_workout(d: WorkoutIn, db: Session = Depends(get_db), _=Depends(staff_or_trainer)):
    w = Workout(duration=d.duration, name=d.name, category=d.category, level=d.level)
    apply_workout(db, w, d)
    db.add(w)
    db.commit()
    db.refresh(w)
    return workout_out(w)


@router.put("/workouts/{wid}")
def update_workout(wid: int, d: WorkoutIn, db: Session = Depends(get_db), _=Depends(staff_or_trainer)):
    w = db.get(Workout, wid)
    if not w:
        raise HTTPException(404, "Workout not found")
    apply_workout(db, w, d)
    db.commit()
    return workout_out(w)


@router.delete("/workouts/{wid}", status_code=204)
def delete_workout(wid: int, db: Session = Depends(get_db), _=Depends(staff_or_trainer)):
    w = db.get(Workout, wid)
    if not w:
        raise HTTPException(404, "Workout not found")
    db.delete(w)
    db.commit()


# ---------------- Dashboard & reports ----------------
def revenue_between(db: Session, a: date, b: date) -> float:
    return float(sum(p.amount for p in db.scalars(
        select(Payment).where(Payment.paid_on >= a, Payment.paid_on <= b, Payment.status == "paid"))))


def attendance_count(db: Session, a: date, b: date) -> int:
    return len(db.scalars(select(Attendance.id).where(Attendance.day >= a, Attendance.day <= b)).all())


@router.get("/dashboard/summary")
def dashboard(db: Session = Depends(get_db), _=Depends(staff)):
    today = date.today()
    members = db.scalars(select(Member).order_by(Member.id.desc())).all()
    outs = [member_out(m) for m in members]
    states = [o["status"] for o in outs]
    recent = [
        {"id": o["id"], "name": o["name"], "pkg": o["pkg"], "joined": o["joined"],
         "status": o["status"], "days_left": o["days_left"]}
        for o in outs[:4]
    ]

    # 1. Last 12 months revenue (chronological)
    monthly_revenue_12, cur = [], today.replace(day=1)
    for _ in range(12):
        monthly_revenue_12.insert(0, {
            "label": cur.strftime("%b %y"),
            "value": revenue_between(db, *month_range(cur.year, cur.month)),
        })
        cur = (cur - timedelta(days=1)).replace(day=1)

    # 2. Membership expiry notifications (expired or expiring within 7 days)
    expiring_members = sorted(
        [
            {"id": o["id"], "name": o["name"], "pkg": o["pkg"],
             "expires": o["expires"], "days_left": o["days_left"], "status": o["status"]}
            for o in outs
            if o["expires"] and o["status"] != "inactive"
            and (o["status"] == "expired" or (o["days_left"] is not None and o["days_left"] <= 7))
        ],
        key=lambda o: o["days_left"] if o["days_left"] is not None else 9999,
    )

    # 3. Latest 8 payment transactions
    pays = db.scalars(select(Payment).order_by(Payment.paid_on.desc(), Payment.id.desc()).limit(8)).all()
    recent_payments = [{**payment_out(p), "status": "Paid"} for p in pays]

    # 4. Membership distribution by package
    pkgs = db.scalars(select(Package).order_by(Package.days.asc(), Package.id.asc())).all()
    pkg_counts: dict[str, int] = {}
    for o in outs:
        key = o["pkg"] or "Unassigned"
        pkg_counts[key] = pkg_counts.get(key, 0) + 1
    membership_distribution = [{"label": pk.name, "value": pkg_counts.pop(pk.name, 0)} for pk in pkgs]
    for extra_name, count in pkg_counts.items():
        if count > 0:
            membership_distribution.append({"label": extra_name, "value": count})

    t = attendance_count(db, today, today)
    y = attendance_count(db, today - timedelta(days=1), today - timedelta(days=1))
    return {
        "today_attendance": t,
        "vs_yesterday": t - y,
        "total_members": len(members),
        "active_members": states.count("active"),
        "expired_members": states.count("expired"),
        "monthly_revenue": revenue_between(db, today.replace(day=1), today),
        "today_payments": revenue_between(db, today, today),
        "recent": recent,
        "monthly_revenue_12": monthly_revenue_12,
        "expiring_members": expiring_members,
        "recent_payments": recent_payments,
        "membership_distribution": membership_distribution,
    }


def month_range(y: int, m: int):
    return date(y, m, 1), date(y, m, monthrange(y, m)[1])


@router.get("/reports/summary")
def reports(period: str = "month", db: Session = Depends(get_db), _=Depends(admin_only)):
    if period not in ("month", "last", "year"):
        raise HTTPException(400, "period must be month, last or year")
    today = date.today()
    if period == "year":
        a, b = date(today.year, 1, 1), date(today.year, 12, 31)
        att = [{"label": str(m), "value": attendance_count(db, *month_range(today.year, m))}
               for m in range(1, 13)]
        rev = [{"label": date(today.year, m, 1).strftime("%b"),
                "value": revenue_between(db, *month_range(today.year, m))} for m in range(1, 13)]
    else:
        first = today.replace(day=1)
        ref = first if period == "month" else (first - timedelta(days=1)).replace(day=1)
        a, b = month_range(ref.year, ref.month)
        att = [{"label": str(d), "value": attendance_count(db, date(ref.year, ref.month, d),
                                                           date(ref.year, ref.month, d))}
               for d in range(1, b.day + 1)]
        rev, cur = [], ref
        for _i in range(6):
            rev.insert(0, {"label": cur.strftime("%b"), "value": revenue_between(db, *month_range(cur.year, cur.month))})
            cur = (cur.replace(day=1) - timedelta(days=1)).replace(day=1)
    members = db.scalars(select(Member)).all()
    states = [member_status(m) for m in members]
    pays = db.scalars(select(Payment).order_by(Payment.paid_on.desc(), Payment.id.desc()).limit(5)).all()
    return {
        "members": len(members), "active": states.count("active"),
        "expired": states.count("expired"), "pending": states.count("pending"),
        "inactive": states.count("inactive"),
        "attendance": attendance_count(db, a, b), "revenue": revenue_between(db, a, b),
        "attendance_series": att, "revenue_series": rev,
        "recent_payments": [{"name": p.member.user.name, "plan": p.package.name if p.package else "",
                             "date": str(p.paid_on), "amount": float(p.amount)} for p in pays],
    }


# ---------------- Settings ----------------
DEFAULTS = {"gym_name": "FitTrack Gym", "gym_phone": "", "gym_email": "", "gym_address": "",
            "currency": "ETB", "language": "English",
            "email_notifications": "true", "payment_notifications": "true"}


def read_settings(db: Session) -> dict:
    vals = {**DEFAULTS, **{s.key: s.value for s in db.scalars(select(Setting))}}
    for k in ("email_notifications", "payment_notifications"):
        vals[k] = str(vals[k]).lower() == "true"
    return vals


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _=Depends(admin_only)):
    return read_settings(db)


@router.put("/settings")
def put_settings(d: SettingsIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    for k, v in d.model_dump(exclude_none=True).items():
        row = db.get(Setting, k) or Setting(key=k)
        row.value = str(v).lower() if isinstance(v, bool) else str(v)
        db.add(row)
    db.commit()
    return read_settings(db)


@router.get("/public/home")
def public_home(db: Session = Depends(get_db)):
    """Public landing-page data: packages, active trainers, and public gym contact info."""
    pkgs = db.scalars(select(Package).order_by(Package.days.asc(), Package.id.asc())).all()
    trainers = [
        {
            "id": t.id,
            "name": t.user.name,
            "spec": t.spec,
            "years": t.years,
            "schedule": t.schedule,
            "bio": t.bio,
            "phone": t.phone,
        }
        for t in db.scalars(select(Trainer).order_by(Trainer.id.asc()))
        if t.user.active
    ]
    s = read_settings(db)
    return {
        "packages": [{"id": p.id, "name": p.name, "days": p.days, "price": float(p.price)} for p in pkgs],
        "trainers": trainers,
        "gym": {
            "name": s["gym_name"] or "FitTrack Gym",
            "phone": s["gym_phone"] or "0911 000 000",
            "email": s["gym_email"] or "info@fittrack.local",
            "address": s["gym_address"] or "Wolkite, Ethiopia",
        },
    }
