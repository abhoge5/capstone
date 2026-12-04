from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory() as directory:
        engine = create_engine(f"sqlite:///{Path(directory) / 'crud-demo.db'}")
        try:
            Base.metadata.create_all(engine)
            with Session(engine) as session:
                device = DeviceRow(
                    device_id="DEMO-101", name="Demo Router", device_type="router",
                    ip_address="192.168.10.1", status="online",
                )
                session.add(device)
                session.commit()
                print(f"Create: registered {device.device_id}")

                device = session.scalar(select(DeviceRow).where(DeviceRow.device_id == "DEMO-101"))
                print(f"Read: {device.device_id} is {device.status}")

                device.status = "offline"
                session.commit()
                print(f"Update: {device.device_id} is {device.status}")

                session.delete(device)
                session.commit()
                assert session.get(DeviceRow, "DEMO-101") is None
                print("Delete: DEMO-101 removed from the temporary database")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()