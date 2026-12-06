import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.db.database import Base
from app.db.models import AlertRow
from app.netpulse_models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.repositories.analytics_repository import AnalyticsRepository
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError, DeviceService
from scripts.seed_devices import seed_devices
from scripts.seed_alerts import cleanup_alerts, seed_alerts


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


def test_seed_is_idempotent_and_preserves_existing_devices(session_factory):
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(DeviceCreate(
            device_id="original", name="Original", device_type="router", ip_address="192.168.1.1",
        ))
        assert seed_devices(session) == (15, 0)
    with session_factory.begin() as session:
        assert seed_devices(session) == (0, 15)
        devices = DeviceService(SQLAlchemyDeviceRepository(session)).list()
        assert len(devices) == 16
        assert next(device for device in devices if device.device_id == "original").name == "Original"
        assert sum(device.status == "offline" for device in devices) == 4


def test_analytics_grouping_joins_and_latest_ties(session_factory):
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        for device_id, device_type, status in (("router", "router", "online"), ("switch", "switch", "offline"), ("server", "server", "online")):
            service.register(DeviceCreate(device_id=device_id, name=device_id.title(), device_type=device_type, ip_address="192.168.1.1", status=status))
        session.add_all([
            AlertRow(device_id="router", message="first", timestamp=datetime(2026, 1, 1)),
            AlertRow(device_id="router", message="latest", timestamp=datetime(2026, 1, 2)),
            AlertRow(device_id="router", message="tie winner", timestamp=datetime(2026, 1, 2)),
            AlertRow(device_id="switch", message="switch alert", timestamp=datetime(2026, 1, 1)),
            AlertRow(device_id="missing", message="orphan", timestamp=datetime(2026, 1, 3)),
        ])
        session.flush()
        result = AnalyticsRepository(session).device_analytics()
        assert (result.total_devices, result.online_devices, result.offline_devices, result.total_alerts) == (3, 2, 1, 5)
        assert {item.device_type: (item.online, item.offline) for item in result.by_type} == {"router": (1, 0), "switch": (0, 1), "server": (1, 0)}
        assert {item.device_id: item.alert_count for item in result.alerts_per_device} == {"router": 3, "switch": 1, "server": 0}
        assert [(item.device_id, item.alert_count) for item in result.repeated_alert_devices] == [("router", 3)]
        assert [(item.device_id, item.message) for item in result.latest_alerts] == [("router", "tie winner"), ("switch", "switch alert")]


def test_demo_alert_seed_repeat_and_cleanup_preserve_data(session_factory):
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(DeviceCreate(device_id="original", name="Original", device_type="router", ip_address="192.168.1.1"))
        session.add(AlertRow(device_id="original", message="existing alert", timestamp=datetime(2026, 1, 1)))
        session.flush()
        inserted, skipped = seed_alerts(session)
        assert len(inserted) == 4 and skipped == []
        assert seed_alerts(session) == ([], inserted)
        analytics = AnalyticsRepository(session).device_analytics()
        assert analytics.total_alerts == 5 and analytics.repeated_alert_devices[0].alert_count == 5
        assert cleanup_alerts(session) == inserted
        session.flush()
        assert AnalyticsRepository(session).device_analytics().total_alerts == 1
        assert service.get("original").name == "Original"
        assert cleanup_alerts(session) == []


def test_demo_alert_seed_requires_existing_device(session_factory):
    with session_factory.begin() as session:
        with pytest.raises(ValueError, match="At least one"):
            seed_alerts(session)