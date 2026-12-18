from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Member, Receptionist, Trainer, User, Workout
from ..schemas import AssignIn, ReceptionistIn, TrainerIn
from ..security import admin_only, get_current_user, hash_password
from ..services import temp_password, trainer_out

router = APIRouter(tags=["Trainers & Receptionists"])


def email_free(db: Session, email: str, owner_user: User | None = None):
    u = db.scalar(select(User).where(User.email == email.lower()))
    if u and u is not owner_user:
        raise HTTPException(409, "This email is already used by another account")


# ---------------- Trainers ----------------
@router.get("/trainers")
def list_trainers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = [trainer_out(t) for t in db.scalars(select(Trainer).order_by(Trainer.id))]
    if user.role == "member":  # members only see trainers they can choose
        rows = [r for r in rows if r["active"]]
        for r in rows:
            r.pop("email", None)
            r.pop("members", None)
    return rows


def get_trainer(db: Session, tid: int) -> Trainer:
    t = db.get(Trainer, tid)
    if not t:
        raise HTTPException(404, "Trainer not found")
    return t


@router.post("/trainers", status_code=201)
def create_trainer(d: TrainerIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    email_free(db, d.email)
    temp = temp_password()
    user = User(name=d.name.strip(), email=d.email.lower(), password_hash=hash_password(temp),
                role="trainer", must_change_password=True)
    t = Trainer(user=user, phone=d.phone.strip(), spec=d.spec, years=d.years,
                schedule=d.schedule.strip(), bio=d.bio.strip())
    db.add(t)
    db.commit()
    db.refresh(t)
    return {**trainer_out(t), "temp_password": temp}


@router.put("/trainers/{tid}")
def update_trainer(tid: int, d: TrainerIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    t = get_trainer(db, tid)
    email_free(db, d.email, t.user)
    t.user.name, t.user.email = d.name.strip(), d.email.lower()
    t.phone, t.spec, t.years = d.phone.strip(), d.spec, d.years
    t.schedule, t.bio = d.schedule.strip(), d.bio.strip()
    db.commit()
    return trainer_out(t)


@router.post("/trainers/{tid}/toggle")
def toggle_trainer(tid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    t = get_trainer(db, tid)
    t.user.active = not t.user.active
    db.commit()
    return trainer_out(t)


@router.delete("/trainers/{tid}", status_code=204)
def delete_trainer(tid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    t = get_trainer(db, tid)
    db.execute(update(Member).where(Member.trainer_id == t.id).values(trainer_id=None))
    db.execute(update(Workout).where(Workout.trainer_id == t.id).values(trainer_id=None))
    user = t.user
    db.delete(t)
    db.flush()
    db.delete(user)
    db.commit()


@router.post("/trainers/{tid}/assign")
def assign_members(tid: int, d: AssignIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    t = get_trainer(db, tid)
    db.execute(update(Member).where(Member.trainer_id == t.id).values(trainer_id=None))
    codes = [c.upper() for c in d.member_ids]
    for m in db.scalars(select(Member).where(Member.code.in_(codes))):
        m.trainer_id = t.id
    db.commit()
    db.refresh(t)
    return trainer_out(t)


# ---------------- Receptionists ----------------
def rec_out(r: Receptionist) -> dict:
    return {"id": r.id, "name": r.user.name, "email": r.user.email, "phone": r.phone,
            "shift": r.shift, "active": r.user.active}


def get_rec(db: Session, rid: int) -> Receptionist:
    r = db.get(Receptionist, rid)
    if not r:
        raise HTTPException(404, "Receptionist not found")
    return r


@router.get("/receptionists")
def list_receptionists(db: Session = Depends(get_db), _=Depends(admin_only)):
    return [rec_out(r) for r in db.scalars(select(Receptionist).order_by(Receptionist.id))]


@router.post("/receptionists", status_code=201)
def create_receptionist(d: ReceptionistIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    email_free(db, d.email)
    temp = temp_password()
    user = User(name=d.name.strip(), email=d.email.lower(), password_hash=hash_password(temp),
                role="receptionist", must_change_password=True)
    r = Receptionist(user=user, phone=d.phone.strip(), shift=d.shift)
    db.add(r)
    db.commit()
    db.refresh(r)
    return {**rec_out(r), "temp_password": temp}


@router.put("/receptionists/{rid}")
def update_receptionist(rid: int, d: ReceptionistIn, db: Session = Depends(get_db), _=Depends(admin_only)):
    r = get_rec(db, rid)
    email_free(db, d.email, r.user)
    r.user.name, r.user.email = d.name.strip(), d.email.lower()
    r.phone, r.shift = d.phone.strip(), d.shift
    db.commit()
    return rec_out(r)


@router.post("/receptionists/{rid}/toggle")
def toggle_receptionist(rid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    r = get_rec(db, rid)
    r.user.active = not r.user.active
    db.commit()
    return rec_out(r)


@router.delete("/receptionists/{rid}", status_code=204)
def delete_receptionist(rid: int, db: Session = Depends(get_db), _=Depends(admin_only)):
    r = get_rec(db, rid)
    user = r.user
    db.delete(r)
    db.flush()
    db.delete(user)
    db.commit()
