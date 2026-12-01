"""Set (or reset) the admin email and password.   python reset_admin.py"""
import getpass
import re
import sys

SHOW = "--show" in sys.argv  # python reset_admin.py --show  -> password is visible while typing
ask = input if SHOW else getpass.getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password

Base.metadata.create_all(bind=engine)

with SessionLocal() as db:
    admin = db.scalar(select(User).where(User.role == "admin").order_by(User.id))
    if admin is None:
        admin = User(name="Administrator", role="admin", password_hash="")
        db.add(admin)
        print("No admin found. Creating one.")
    print("Current admin email:", repr(admin.email or ""))

    while True:
        email = input("Admin email (type it, or press Enter to keep the current one): ").strip().lower()
        email = email or (admin.email or "")
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            break
        print("  That does not look like an email, for example admin@gmail.com")

    other = db.scalar(select(User).where(User.email == email, User.id != (admin.id or 0)))
    if other:
        raise SystemExit("That email already belongs to another account. Use a different one.")

    while True:
        pw = ask("New password (at least 8 characters): ")
        if len(pw) < 8:
            print("  Too short. Use at least 8 characters.")
            continue
        if pw != ask("Type the password again: "):
            print("  The two passwords are different. Try again.")
            continue
        break

    if not admin.name or admin.name.strip() == "":
        admin.name = "Administrator"
    admin.email = email
    admin.password_hash = hash_password(pw)
    admin.active = True
    admin.must_change_password = False
    db.commit()
    print("\nDone. Sign in on the Admin tab with:\n  email:", email)