import asyncio

import pytest

from app.netpulse_models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def repository():
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository):
    return DeviceService(repository)


@pytest.fixture
def device():
    return DeviceCreate(
        device_id="RTR-101", name="Branch Router", device_type="router",
        ip_address="192.168.10.1",
    )


def test_registration(service, device):
    registered = service.register(device)
    assert registered.status == "online"
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_duplicate_registration(service, device):
    service.register(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)


def test_missing_device(service):
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")
    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_initial_offline_registration_has_no_alert(service, repository, device):
    service.register(device.model_copy(update={"status": "offline"}))
    assert repository.list_alerts() == []


def test_offline_transition_and_repeated_update(service, repository, device):
    service.register(device)
    assert service.update_status(device.device_id, "offline").status == "offline"
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].timestamp.utcoffset().total_seconds() == 0
    service.update_status(device.device_id, "offline")
    assert repository.list_alerts() == alerts
    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(repository.list_alerts()) == 2


def test_repository_returns_copies(service, repository, device):
    registered = service.register(device)
    registered.status = "offline"
    assert service.get(device.device_id).status == "online"
    service.update_status(device.device_id, "offline")
    alerts = repository.list_alerts()
    alerts[0].message = "changed"
    assert repository.list_alerts()[0].message != "changed"


def test_empty_summary(service):
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0, "online_count": 0, "offline_count": 0, "device_types": [],
    }


def test_populated_summary(service, device):
    service.register(device)
    service.register(DeviceCreate(
        device_id="SW-102", name="Switch", device_type="switch", ip_address="192.168.10.2",
    ))
    service.register(DeviceCreate(
        device_id="RTR-103", name="Router", device_type="router", ip_address="192.168.10.3",
    ))
    service.update_status("RTR-101", "offline")
    assert service.get_device_summary().model_dump() == {
        "total_devices": 3, "online_count": 2, "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_simulated_probe():
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101", "reachable": True, "simulated": True,
    }