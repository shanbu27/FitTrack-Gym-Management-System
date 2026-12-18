from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Member, Package, Receptionist, User
from ..schemas import LoginIn, PasswordChange, ProfileUpdateIn, RegisterIn
from ..security import (create_access_token, get_current_user, hash_password, verify_password)
from ..services import digits, next_code

router = APIRouter(prefix="/auth", tags=["Auth"])


def user_out(u: User, db: Session) -> dict:
    out = {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
           "must_change_password": u.must_change_password}
    if u.role == "member":
        m = db.scalar(select(Member).where(Member.user_id == u.id))
        out["member_id"] = m.code if m else None
    elif u.role == "receptionist":
        r = db.scalar(select(Receptionist).where(Receptionist.user_id == u.id))
        if r:
            out["phone"] = r.phone
            out["shift"] = r.shift
    return out


def find_user(db: Session, ident: str) -> User | None:
    ident = ident.strip()
    if "@" in ident:
        return db.scalar(select(User).where(User.email == ident.lower()))
    if ident.upper().startswith("FT-"):
        m = db.scalar(select(Member).where(Member.code == ident.upper()))
    else:
        d = digits(ident)
        m = db.scalar(select(Member).where(Member.phone_digits == d)) if len(d) >= 7 else None
    return m.user if m else None


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = find_user(db, data.identifier)
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong ID or password")
    if not user.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is disabled. Ask the reception desk.")
    return {"access_token": create_access_token(user), "token_type": "bearer",
            "user": user_out(user, db)}


@router.post("/register", status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    """Public self-registration. Creates a PENDING member; staff activate after payment."""
    d = digits(data.phone)
    if db.scalar(select(Member).where(Member.phone_digits == d)):
        raise HTTPException(status.HTTP_409_CONFLICT, "A member with this phone number already exists")
    email = data.email.lower() if data.email else None
    if email and db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    if data.package_id and not db.get(Package, data.package_id):
        raise HTTPException(400, "Unknown package")
    user = User(name=data.name.strip(), email=email, password_hash=hash_password(data.password), role="member")
    m = Member(user=user, code=next_code(db), phone=data.phone.strip(), phone_digits=d,
               gender=data.gender, package_id=data.package_id, status="pending")
    db.add(m)
    db.commit()
    return {"member_id": m.code, "message": "Registered. Pay at the reception desk to activate your membership."}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(user, db)


@router.put("/me")
def update_me(data: ProfileUpdateIn, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    user.name = data.name.strip()
    if user.role == "receptionist" and data.phone:
        r = db.scalar(select(Receptionist).where(Receptionist.user_id == user.id))
        if r:
            r.phone = data.phone.strip()
    db.commit()
    return user_out(user, db)


@router.post("/change-password")
def change_password(data: PasswordChange, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "Current password is wrong")
    user.password_hash = hash_password(data.new_password)
    user.must_change_password = False
    db.commit()
    return {"ok": True}
