from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth import get_current_user, require_admin
from app.dependencies import get_device_service
from app.db.database import get_session
from app.netpulse_models import AlertResponse, DeviceAnalytics, DeviceCreate, DeviceResponse, DeviceStatus, DeviceSummary, DeviceType, ProbeResponse, StatusUpdate
from app.repositories.analytics_repository import AnalyticsRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter(dependencies=[Depends(get_current_user)])
public_router = APIRouter()


@router.get("/analytics/devices", response_model=DeviceAnalytics)
def device_analytics(session: Session = Depends(get_session, scope="function")) -> DeviceAnalytics:
    return AnalyticsRepository(session).device_analytics()


@router.post(
    "/devices", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Device ID already exists"}},
    dependencies=[Depends(require_admin)],
)
def register_device(device: DeviceCreate, service: DeviceService = Depends(get_device_service)) -> DeviceResponse:
    return service.register(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(
    status: DeviceStatus | None = None, device_type: DeviceType | None = None,
    search: str | None = None, limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
    return service.list(status, device_type, search, limit, offset)


@router.get("/devices/summary", response_model=DeviceSummary)
def device_summary(service: DeviceService = Depends(get_device_service)) -> DeviceSummary:
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}", response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
)
def get_device(device_id: str, service: DeviceService = Depends(get_device_service)) -> DeviceResponse:
    return service.get(device_id)


@router.get(
    "/devices/{device_id}/probe", response_model=ProbeResponse,
    responses={404: {"description": "Device not found"}},
)
async def probe_device(device_id: str, service: DeviceService = Depends(get_device_service)) -> dict[str, str | bool]:
    await run_in_threadpool(service.get, device_id)
    return await simulate_device_probe(device_id)


@router.patch(
    "/devices/{device_id}/status", response_model=DeviceResponse,
    responses={404: {"description": "Device not found"}},
    dependencies=[Depends(require_admin)],
)
def update_device_status(device_id: str, update: StatusUpdate, service: DeviceService = Depends(get_device_service)) -> DeviceResponse:
    return service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(service: DeviceService = Depends(get_device_service)) -> list[AlertResponse]:
    return service.list_alerts()


@public_router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}