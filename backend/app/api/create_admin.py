
from getpass import getpass

from app.database.connection import SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole

db = SessionLocal()

try:
    full_name = input("Enter admin name: ").strip()
    email = input("Enter admin email: ").strip().lower()

    password = getpass("Create admin password: ")
    confirm_password = getpass("Confirm admin password: ")

    if not full_name or not email:
        raise ValueError("Name and email are required.")

    if password != confirm_password:
        raise ValueError("Passwords do not match.")

    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise ValueError("This email is already registered.")

    admin = User(
        full_name=full_name,
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.ADMIN,
        is_active=True
    )

    db.add(admin)
    db.commit()
    db.refresh(admin)

    print("\nAdmin account created successfully!")
    print("Admin ID:", admin.id)
    print("Admin role:", admin.role.value)
    print("Admin email:", admin.email)

except Exception as error:
    db.rollback()
    print("\nError:", error)

finally:
    db.close()
