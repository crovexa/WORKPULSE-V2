"""Seed the database with a holder account + one demo organization."""
import datetime as dt

from app.database import Base, SessionLocal, engine
from app.models import Device, Employee, Organization, User
from app.security import hash_password


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.role == "holder").first():
            print("Seed: holder already exists, skipping.")
            return
        # Holder (platform owner)
        db.add(User(email="holder@workpulse.com",
                    password_hash=hash_password("Holder@123"),
                    role="holder", name="Platform Holder", status="active"))
        # Demo organization + HR admin
        org = Organization(name="Demo Corp", plan="trial", seat_limit=10)
        db.add(org)
        db.flush()
        db.add(User(organization_id=org.organization_id,
                    email="hr@demo.com",
                    password_hash=hash_password("Hr@123"),
                    role="hr", name="Demo HR", status="active"))
        # A couple of employees + a device so the dashboard isn't empty
        e1 = Employee(organization_id=org.organization_id, name="Ravi", team="Ops")
        e2 = Employee(organization_id=org.organization_id, name="Kumar", team="Dev")
        db.add_all([e1, e2])
        db.flush()
        db.add(Device(organization_id=org.organization_id, employee_id=e1.employee_id,
                      identity="RAVI@DESKTOP-01", platform="windows",
                      os_name="Windows 11", agent_version="2.0.0", status="online",
                      last_seen=dt.datetime.now(dt.timezone.utc)))
        db.commit()
        print("Seed complete:")
        print("  Holder : holder@workpulse.com / Holder@123")
        print("  HR     : hr@demo.com / Hr@123")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
