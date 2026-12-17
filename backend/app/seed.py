import os
import sys

from sqlalchemy import select

from .database import SessionLocal
from .models import User
from .security import hash_password


def seed_admin():
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or len(password) < 8:
        sys.exit("Set ADMIN_EMAIL and ADMIN_PASSWORD (min 8 characters) in .env first.")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            print("Admin already exists. Nothing to do.")
            return
        db.add(User(email=email, password_hash=hash_password(password),
                    full_name="Platform Admin", role="admin"))
        db.commit()
        print(f"Admin created: {email}")


if __name__ == "__main__":
    seed_admin()