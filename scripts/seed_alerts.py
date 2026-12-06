import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine
from app.db.models import AlertRow, DeviceRow


DEMO_MESSAGES = (
    "[NetPulse H7 DEMO 01] Interface connectivity interrupted",
    "[NetPulse H7 DEMO 02] Interface connectivity restored",
    "[NetPulse H7 DEMO 03] Elevated network utilization",
    "[NetPulse H7 DEMO 04] Device health check reported a warning",
)


def backup_database(database_path: Path) -> Path:
    database_path = database_path.resolve()
    if not database_path.is_file():
        raise FileNotFoundError(f"Database does not exist: {database_path}")
    backup_path = database_path.with_name(f"{database_path.name}.hands-on-7-{uuid4().hex}.bak")
    with sqlite3.connect(database_path.as_uri() + "?mode=ro", uri=True) as source:
        with sqlite3.connect(backup_path) as destination:
            source.backup(destination)
    return backup_path


def seed_alerts(session: Session) -> tuple[list[int], list[int]]:
    devices = session.scalars(select(DeviceRow.device_id).order_by(DeviceRow.device_type != "router", DeviceRow.device_id)).all()
    if not devices:
        raise ValueError("At least one existing device is required to seed demo alerts")
    existing = {row.message: row.id for row in session.scalars(select(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))}
    inserted: list[int] = []
    skipped: list[int] = []
    now = datetime.now(timezone.utc)
    for index, message in enumerate(DEMO_MESSAGES):
        if message in existing:
            skipped.append(existing[message])
            continue
        device_index = 0 if index < 2 else (index - 1) % len(devices)
        alert = AlertRow(device_id=devices[device_index], message=message, timestamp=now - timedelta(minutes=len(DEMO_MESSAGES) - index))
        session.add(alert)
        session.flush()
        inserted.append(alert.id)
    return inserted, skipped


def cleanup_alerts(session: Session) -> list[int]:
    alerts = session.scalars(select(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)).order_by(AlertRow.id)).all()
    ids = [alert.id for alert in alerts]
    for alert in alerts:
        session.delete(alert)
    return ids


def main() -> None:
    parser = argparse.ArgumentParser(description="Back up SQLite and manage Hands-on 7 demo alerts.")
    parser.add_argument("--cleanup", action="store_true", help="Remove only the four exact Hands-on 7 demo alert messages.")
    args = parser.parse_args()
    if engine.dialect.name != "sqlite" or not engine.url.database or engine.url.database == ":memory:":
        raise RuntimeError("An existing file-backed SQLite database is required")
    backup = backup_database(Path(engine.url.database))
    print(f"Backup: {backup}")
    with SessionLocal() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        try:
            if args.cleanup:
                removed = cleanup_alerts(session)
                session.commit()
                print(f"Removed: {len(removed)}; IDs: {removed}")
            else:
                inserted, skipped = seed_alerts(session)
                session.commit()
                print(f"Inserted: {len(inserted)}; IDs: {inserted}")
                print(f"Skipped: {len(skipped)}; IDs: {skipped}")
        except BaseException:
            session.rollback()
            raise


if __name__ == "__main__":
    main()