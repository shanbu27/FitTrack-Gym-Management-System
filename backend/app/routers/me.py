from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Attendance, Member, Payment, Trainer, Workout, workout_members
from ..schemas import TrainerChoice
from ..security import current_member
from ..services import member_out, payment_out, trainer_out, workout_out

router = APIRouter(prefix="/me", tags=["Member (my own data)"])
# Every query below is filtered by the logged-in member, so nobody can read another member's data.


@router.get("/profile")
def profile(m: Member = Depends(current_member)):
    out = member_out(m)
    t = m.trainer
    out["trainer"] = ({k: v for k, v in trainer_out(t).items() if k not in ("email", "members")}
                      if t else None)
    return out


@router.get("/payments")
def my_payments(m: Member = Depends(current_member), db: Session = Depends(get_db)):
    rows = db.scalars(select(Payment).where(Payment.member_id == m.id)
                      .order_by(Payment.paid_on.desc(), Payment.id.desc()))
    return [payment_out(p) for p in rows]


@router.get("/attendance")
def my_attendance(m: Member = Depends(current_member), db: Session = Depends(get_db)):
    rows = db.scalars(select(Attendance).where(Attendance.member_id == m.id)
                      .order_by(Attendance.check_in.desc()))
    return [{"date": str(a.day), "time": a.check_in.strftime("%H:%M")} for a in rows]


@router.get("/workouts")
def my_workouts(m: Member = Depends(current_member), db: Session = Depends(get_db)):
    rows = db.scalars(select(Workout).join(workout_members, workout_members.c.workout_id == Workout.id)
                      .where(workout_members.c.member_id == m.id).order_by(Workout.id.desc()))
    # A member sees the plan, never the list of other members who share it.
    return [{k: v for k, v in workout_out(w).items() if k != "members"} for w in rows]


@router.put("/trainer")
def choose_trainer(d: TrainerChoice, m: Member = Depends(current_member), db: Session = Depends(get_db)):
    t = db.get(Trainer, d.trainer_id)
    if not t or not t.user.active:
        raise HTTPException(400, "This trainer is no longer available")
    m.trainer_id = t.id
    db.commit()
    return profile(m)


@router.delete("/trainer")
def leave_trainer(m: Member = Depends(current_member), db: Session = Depends(get_db)):
    m.trainer_id = None
    db.commit()
    return profile(m)
