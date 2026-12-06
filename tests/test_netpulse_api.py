import asyncio
import json
from datetime import datetime
from urllib.parse import urlsplit

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow
from app.netpulse_main import app


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    monkeypatch.setattr(database, "SessionLocal", session_factory)
    yield session_factory
    engine.dispose()


def request(method, path, body=None):
    async def send_request():
        url = urlsplit(path)
        content = json.dumps(body).encode() if body is not None else b""
        messages = []
        received = False

        async def receive():
            nonlocal received
            if not received:
                received = True
                return {"type": "http.request", "body": content, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": method, "scheme": "http",
            "path": url.path, "raw_path": url.path.encode(), "query_string": url.query.encode(),
            "root_path": "", "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 12345), "server": ("localhost", 80),
        }
        await app(scope, receive, send)
        status = next(message["status"] for message in messages if message["type"] == "http.response.start")
        response_body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        return status, json.loads(response_body)

    return asyncio.run(send_request())


def test_list_filters_pagination_and_validation():
    for index in range(25, 0, -1):
        device = {
            "device_id": f"DEV-{index:02}", "name": f"Cisco {index}" if index % 2 else f"Other {index}",
            "device_type": "router" if index % 2 else "switch", "ip_address": f"192.168.1.{index}",
            "status": "offline" if index % 2 else "online",
        }
        assert request("POST", "/devices", device)[0] == 201

    assert len(request("GET", "/devices")[1]) == 25
    assert [device["device_id"] for device in request("GET", "/devices?limit=2&offset=1")[1]] == ["DEV-02", "DEV-03"]
    assert len(request("GET", "/devices?offset=0")[1]) == 20
    filtered = request("GET", "/devices?status=offline&device_type=router&search=cIsCo")[1]
    assert len(filtered) == 13 and all(device["status"] == "offline" and device["device_type"] == "router" for device in filtered)
    for query in ("limit=0", "limit=101", "offset=-1"):
        assert request("GET", f"/devices?{query}")[0] == 422


def test_search_and_each_filter_value():
    for index, device_type in enumerate(("router", "switch", "server"), 1):
        assert request("POST", "/devices", {
            "device_id": f"DEV-{index}", "name": f"Chennai {device_type}",
            "device_type": device_type, "ip_address": f"192.168.80.{index}",
            "status": "offline" if index == 2 else "online",
        })[0] == 201
    for device_type in ("router", "switch", "server"):
        result = request("GET", f"/devices?device_type={device_type}")[1]
        assert len(result) == 1 and result[0]["device_type"] == device_type
    for status, expected in (("online", 2), ("offline", 1)):
        result = request("GET", f"/devices?status={status}")[1]
        assert len(result) == expected and all(device["status"] == status for device in result)
    result = request("GET", "/devices?search=chennai&status=online&device_type=router")[1]
    assert len(result) == 1 and result[0]["device_id"] == "DEV-1"
    assert request("GET", "/devices?search=NoSuchDevice") == (200, [])


def test_original_endpoints_and_transition():
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    assert request("GET", "/health") == (200, {"status": "ok"})
    assert request("POST", "/devices", device) == (201, device)
    assert request("POST", "/devices", device) == (409, {"detail": "Device ID already exists"})
    assert request("GET", "/devices") == (200, [device])
    assert request("GET", "/devices/RTR-101") == (200, device)
    for _ in range(2):
        status, result = request("PATCH", "/devices/RTR-101/status", {"status": "offline"})
        assert status == 200 and result["status"] == "offline"
    status, alerts = request("GET", "/alerts")
    assert status == 200 and len(alerts) == 1 and alerts[0]["device_id"] == "RTR-101"
    assert request("GET", "/devices/missing") == (404, {"detail": "Device not found"})
    assert request("PATCH", "/devices/missing/status", {"status": "offline"})[0] == 404


@pytest.mark.parametrize("field,value", [
    ("ip_address", "2001:db8::1"), ("ip_address", "not-an-ip"),
    ("device_type", "desktop"), ("status", "unknown"),
    ("name", ""), ("name", "   "), ("device_id", ""), ("device_id", "   "),
])
def test_invalid_device_is_rejected(field, value):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    device[field] = value
    assert request("POST", "/devices", device)[0] == 422


def test_legacy_blank_name_remains_readable(fresh_database):
    with fresh_database.begin() as session:
        session.add(DeviceRow(device_id="legacy", name="", device_type="router", ip_address="192.168.1.1", status="online"))
    status, devices = request("GET", "/devices")
    assert status == 200 and devices[0]["device_id"] == "legacy" and devices[0]["name"] == ""


def test_summary_and_probe_do_not_mutate_devices_or_alerts():
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    assert request("GET", "/devices/summary") == (200, {
        "total_devices": 0, "online_count": 0, "offline_count": 0, "device_types": [],
    })
    assert request("POST", "/devices", device)[0] == 201
    assert request("GET", "/devices/summary") == (200, {
        "total_devices": 1, "online_count": 1, "offline_count": 0, "device_types": ["router"],
    })
    assert request("GET", "/devices/RTR-101/probe") == (200, {
        "device_id": "RTR-101", "reachable": True, "simulated": True,
    })
    assert request("GET", "/devices/missing/probe")[0] == 404
    assert request("GET", "/devices/RTR-101") == (200, device)
    assert request("GET", "/alerts") == (200, [])
    assert request("PATCH", "/devices/RTR-101/status", {"status": "invalid"})[0] == 422


def test_openapi_contract():
    status, schema = request("GET", "/openapi.json")
    paths = schema["paths"]
    assert status == 200 and sum(len(methods) for methods in paths.values()) == 9
    assert "409" in paths["/devices"]["post"]["responses"]
    assert "404" in paths["/devices/{device_id}"]["get"]["responses"]
    assert "404" in paths["/devices/{device_id}/status"]["patch"]["responses"]
    assert "/devices/summary" in paths and "/devices/{device_id}/probe" in paths


def test_empty_analytics_endpoint():
    assert request("GET", "/analytics/devices") == (200, {
        "total_devices": 0, "online_devices": 0, "offline_devices": 0,
        "by_type": [], "total_alerts": 0, "alerts_per_device": [],
        "repeated_alert_devices": [], "latest_alerts": [],
    })


def test_analytics_endpoint_returns_grouped_alert_data(fresh_database):
    with fresh_database.begin() as session:
        session.add_all([
            DeviceRow(device_id="one", name="One", device_type="router", ip_address="192.168.1.1", status="online"),
            DeviceRow(device_id="two", name="Two", device_type="router", ip_address="192.168.1.2", status="offline"),
            AlertRow(device_id="one", message="first", timestamp=datetime(2026, 1, 1)),
            AlertRow(device_id="one", message="latest", timestamp=datetime(2026, 1, 2)),
        ])
    status, result = request("GET", "/analytics/devices")
    assert status == 200 and result["by_type"] == [{"device_type": "router", "online": 1, "offline": 1}]
    assert result["total_alerts"] == 2 and result["repeated_alert_devices"][0]["alert_count"] == 2
    assert result["alerts_per_device"][1]["alert_count"] == 0
    assert result["latest_alerts"][0]["message"] == "latest"


def test_failed_request_commit_rolls_back_status_and_alert(fresh_database, monkeypatch):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    assert request("POST", "/devices", device)[0] == 201

    class FailingSession(Session):
        def commit(self):
            self.flush()
            raise RuntimeError("commit failed")

    monkeypatch.setattr(database, "SessionLocal", sessionmaker(
        bind=fresh_database.kw["bind"], class_=FailingSession, expire_on_commit=False,
    ))
    with pytest.raises(RuntimeError, match="commit failed"):
        request("PATCH", "/devices/RTR-101/status", {"status": "offline"})

    monkeypatch.setattr(database, "SessionLocal", fresh_database)
    assert request("GET", "/devices/RTR-101") == (200, device)
    assert request("GET", "/alerts") == (200, [])