"""First-time setup.
   python seed.py          -> default packages + your admin account
   python seed.py --demo   -> also adds demo trainers, members, payments, workouts
"""
import getpass
import sys
from datetime import date, timedelta

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import (Attendance, Member, Package, Payment, Subscription, Trainer, User, Workout)
from app.security import hash_password
from app.services import digits

Base.metadata.create_all(bind=engine)
db = SessionLocal()

if not db.scalar(select(Package.id).limit(1)):
    db.add_all([Package(name="Monthly", days=30, price=1500),
                Package(name="3 Months", days=90, price=4000),
                Package(name="Yearly", days=365, price=14000)])
    db.commit()
    print("Default packages created.")

if not db.scalar(select(User).where(User.role == "admin")):
    name = input("Admin name: ")
    email = input("Admin email: ").strip().lower()
    pw = getpass.getpass("Admin password (min 8 chars): ")
    db.add(User(name=name, email=email, password_hash=hash_password(pw), role="admin"))
    db.commit()
    print("Admin created.")

if "--demo" in sys.argv and not db.scalar(select(Trainer.id).limit(1)):
    pw = hash_password("Demo12345")
    pk = {p.name: p for p in db.scalars(select(Package))}
    tr = []
    for n, e, ph, sp, yrs, sc, bio, act in [
        ("Biruk Tadesse", "biruk@fittrack.local", "0911 555 120", "Strength Training", 5, "Monday - Friday", "I help members build strength and learn proper technique.", True),
        ("Liya Assefa", "liya@fittrack.local", "0922 640 118", "Cardio", 4, "Monday - Saturday", "I help members improve endurance and overall fitness.", True),
        ("Samuel Worku", "samuel@fittrack.local", "0933 220 874", "Boxing", 6, "Tuesday - Saturday", "I teach boxing fundamentals and coordination.", False)]:
        u = User(name=n, email=e, password_hash=pw, role="trainer", active=act)
        t = Trainer(user=u, phone=ph, spec=sp, years=yrs, schedule=sc, bio=bio)
        db.add(t); tr.append(t)
    db.flush()
    today = date.today()
    mem = []
    for i, (n, ph, g, p, off, st, ti) in enumerate([
        ("Hana Tesfaye", "0911 234 567", "Female", "Monthly", 3, "active", 0),
        ("Abel Mekonnen", "0911 402 311", "Male", "3 Months", 4, "active", 0),
        ("Selam Bekele", "0922 508 410", "Female", "Monthly", 29, "active", 1),
        ("Yonas Girma", "0922 111 908", "Male", "Monthly", 48, "active", None),
        ("Kidus Abebe", "0944 872 330", "Male", "3 Months", 270, "inactive", None)]):
        start = today - timedelta(days=off)
        u = User(name=n, password_hash=pw, role="member")
        m = Member(user=u, code=f"FT-{400 + i:04d}", phone=ph, phone_digits=digits(ph), gender=g,
                   package=pk[p], start_date=start, status=st,
                   trainer=tr[ti] if ti is not None else None, joined=start)
        db.add(m); db.flush()
        db.add(Subscription(member_id=m.id, package_id=pk[p].id, start_date=start,
                            end_date=start + timedelta(days=pk[p].days)))
        db.add(Payment(member_id=m.id, package_id=pk[p].id, method="cash",
                       amount=pk[p].price, paid_on=start))
        mem.append(m)
    db.flush()
    for pay in db.scalars(select(Payment)):
        pay.receipt_no = f"R-{pay.id:04d}"
    db.add(Attendance(member_id=mem[0].id, day=today))
    w = Workout(name="Beginner Strength Program", category="Strength", level="Beginner",
                duration=4, description="Basic strength training for beginners.", trainer=tr[0])
    w.members = [mem[0], mem[1]]
    db.add(w)
    db.commit()
    print("Demo data added. Demo logins use password Demo12345 (member IDs FT-0400 .. FT-0404, trainers by email).")
