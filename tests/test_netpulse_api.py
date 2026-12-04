import asyncio
import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.database import Base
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
            "path": path, "raw_path": path.encode(), "query_string": b"",
            "root_path": "", "headers": [(b"content-type", b"application/json")],
            "client": ("127.0.0.1", 12345), "server": ("localhost", 80),
        }
        await app(scope, receive, send)
        status = next(message["status"] for message in messages if message["type"] == "http.response.start")
        response_body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        return status, json.loads(response_body)

    return asyncio.run(send_request())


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
])
def test_invalid_device_is_rejected(field, value):
    device = {
        "device_id": "RTR-101", "name": "Branch Router", "device_type": "router",
        "ip_address": "192.168.10.1", "status": "online",
    }
    device[field] = value
    assert request("POST", "/devices", device)[0] == 422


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
    assert status == 200 and sum(len(methods) for methods in paths.values()) == 8
    assert "409" in paths["/devices"]["post"]["responses"]
    assert "404" in paths["/devices/{device_id}"]["get"]["responses"]
    assert "404" in paths["/devices/{device_id}/status"]["patch"]["responses"]
    assert "/devices/summary" in paths and "/devices/{device_id}/probe" in paths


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