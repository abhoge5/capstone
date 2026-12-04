import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.db.database import Base
from app.netpulse_models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def test_persistence_summary_and_alert_rule(session_factory):
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(DeviceCreate(device_id="RTR-101", name="Router", device_type="router", ip_address="192.168.10.1"))
        service.register(DeviceCreate(device_id="SW-102", name="Switch", device_type="switch", ip_address="192.168.10.2"))
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(DeviceCreate(device_id="RTR-101", name="Router", device_type="router", ip_address="192.168.10.1"))
        with pytest.raises(DeviceNotFoundError):
            service.get("missing")
        service.update_status("RTR-101", "offline")
        service.update_status("RTR-101", "offline")

    with session_factory() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "offline"
        assert service.get_device_summary().model_dump() == {
            "total_devices": 2, "online_count": 1, "offline_count": 1,
            "device_types": ["router", "switch"],
        }
        alerts = service.list_alerts()
        assert len(alerts) == 1 and alerts[0].device_id == "RTR-101"
        assert alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_unit_of_work_rolls_back_status_and_alert(session_factory, monkeypatch):
    with session_factory.begin() as session:
        DeviceService(SQLAlchemyDeviceRepository(session)).register(DeviceCreate(
            device_id="RTR-101", name="Router", device_type="router", ip_address="192.168.10.1",
        ))

    monkeypatch.setattr(database, "SessionLocal", session_factory)
    dependency = database.get_session()
    session = next(dependency)
    DeviceService(SQLAlchemyDeviceRepository(session)).update_status("RTR-101", "offline")
    session.flush()
    with pytest.raises(RuntimeError, match="test failure"):
        dependency.throw(RuntimeError("test failure"))

    with session_factory() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        assert service.get("RTR-101").status == "online"
        assert service.list_alerts() == []