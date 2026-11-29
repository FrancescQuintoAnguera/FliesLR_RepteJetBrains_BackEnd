import argparse
import uuid

from sqlalchemy import select

from app.core.database import SessionLocal, create_database
from app.core.security import hash_password
from app.models.domain import User, UserRole


def seed_admin(email: str, full_name: str, password: str) -> bool:
    create_database()
    normalized_email = email.lower().strip()
    with SessionLocal() as database:
        existing = database.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            if existing.role != UserRole.ADMIN:
                raise ValueError(
                    f"User {normalized_email!r} already exists with a non-administrator role."
                )
            return False

        database.add(
            User(
                id=str(uuid.uuid4()),
                email=normalized_email,
                full_name=full_name.strip(),
                password_hash=hash_password(password),
                role=UserRole.ADMIN,
            )
        )
        database.commit()
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Create the initial administrator account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--password", required=True)
    arguments = parser.parse_args()

    try:
        created = seed_admin(arguments.email, arguments.full_name, arguments.password)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1

    print("Administrator created." if created else "Administrator already exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
