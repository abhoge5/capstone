from __future__ import annotations

from app.events import create_offline_alert
from app.netpulse_models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus, DeviceSummary, DeviceType
from app.repositories.contracts import DeviceRepository


DEFAULT_PAGE_SIZE = 20


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        return self._repository.add_device(device)

    def list(
        self, status: DeviceStatus | None = None, device_type: DeviceType | None = None,
        search: str | None = None, limit: int | None = None, offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = self._repository.list_devices()
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [device for device in devices if device.device_type == device_type]
        if search is not None:
            query = search.casefold()
            devices = [device for device in devices if query in device.name.casefold()]
        devices.sort(key=lambda device: device.device_id)
        if offset is not None and limit is None:
            limit = DEFAULT_PAGE_SIZE
        start = offset or 0
        return devices[start:start + limit] if limit is not None else devices[start:]

    def get_device_summary(self) -> DeviceSummary:
        devices = self._repository.list_devices()
        counts = {
            "online": sum(device.status == "online" for device in devices),
            "offline": sum(device.status == "offline" for device in devices),
        }
        return DeviceSummary(
            total_devices=len(devices),
            online_count=counts["online"],
            offline_count=counts["offline"],
            device_types=sorted({device.device_type for device in devices}),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> DeviceResponse:
        previous = self.get(device_id)
        updated = self._repository.update_status(device_id, status)
        if previous.status == "online" and status == "offline":
            create_offline_alert(self._repository, device_id)
        return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()