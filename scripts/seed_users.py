import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.db.models import UserRow
from app.security import hash_password


def seed_users(session: Session, passwords: dict[str, str]) -> tuple[list[str], list[str]]:
    for role in ("admin", "viewer"):
        password = passwords.get(role, "")
        if len(password) < 12 or len(password) > 1024 or not password.strip() or password.startswith("replace-locally-"):
            raise ValueError(f"Set a local DEMO_{role.upper()}_PASSWORD with 12 to 1024 characters.")
    inserted: list[str] = []
    skipped: list[str] = []
    for role in ("admin", "viewer"):
        if session.scalar(select(UserRow).where(UserRow.username == role)) is not None:
            skipped.append(role)
            continue
        session.add(UserRow(username=role, hashed_password=hash_password(passwords[role]), role=role, is_active=True))
        inserted.append(role)
    return inserted, skipped


def main() -> None:
    passwords = {role: os.environ.get(f"DEMO_{role.upper()}_PASSWORD", "") for role in ("admin", "viewer")}
    try:
        with SessionLocal.begin() as session:
            inserted, skipped = seed_users(session, passwords)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print(f"Inserted: {len(inserted)}; users: {', '.join(inserted) or 'none'}")
    print(f"Skipped: {len(skipped)}; users: {', '.join(skipped) or 'none'}")


if __name__ == "__main__":
    main()