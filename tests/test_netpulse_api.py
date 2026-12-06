import asyncio
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import pytest
import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import database
from app.db.database import Base
from app.db.models import AlertRow, DeviceRow, UserRow
from app.config import get_jwt_secret
from app.netpulse_main import app
from app.security import create_access_token, hash_password


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

    with session_factory.begin() as session:
        session.add(UserRow(username="test-admin", hashed_password=hash_password("test-only-admin-password"), role="admin"))

    monkeypatch.setattr(database, "SessionLocal", session_factory)
    yield session_factory
    engine.dispose()


DEFAULT_TOKEN = object()


def request(method, path, body=None, token=DEFAULT_TOKEN, extra_headers=None, include_headers=False):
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

        headers = [(b"content-type", b"application/json")]
        actual_token = create_access_token("1") if token is DEFAULT_TOKEN else token
        if actual_token is not None:
            headers.append((b"authorization", f"Bearer {actual_token}".encode()))
        headers.extend((key.lower().encode(), value.encode()) for key, value in (extra_headers or {}).items())
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": method, "scheme": "http",
            "path": url.path, "raw_path": url.path.encode(), "query_string": url.query.encode(),
            "root_path": "", "headers": headers,
            "client": ("127.0.0.1", 12345), "server": ("localhost", 80),
        }
        await app(scope, receive, send)
        status = next(message["status"] for message in messages if message["type"] == "http.response.start")
        response_body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        parsed_body = json.loads(response_body) if response_body and response_body[:1] in (b"{", b"[") else response_body.decode()
        if include_headers:
            response_headers = dict(next(message["headers"] for message in messages if message["type"] == "http.response.start"))
            return status, parsed_body, response_headers
        return status, parsed_body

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
    assert status == 200 and sum(len(methods) for methods in paths.values()) == 11
    assert "409" in paths["/devices"]["post"]["responses"]
    assert "404" in paths["/devices/{device_id}"]["get"]["responses"]
    assert "404" in paths["/devices/{device_id}/status"]["patch"]["responses"]
    assert "/devices/summary" in paths and "/devices/{device_id}/probe" in paths
    assert paths["/devices"]["get"]["security"] and paths["/devices"]["post"]["security"]
    assert "security" not in paths["/health"]["get"] and "security" not in paths["/auth/login"]["post"]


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


def test_login_profile_and_generic_failures(fresh_database, caplog):
    status, result = request("POST", "/auth/login", {"username": "test-admin", "password": "test-only-admin-password"}, token=None)
    assert status == 200 and result["token_type"] == "bearer"
    token = result["access_token"]
    status, profile = request("GET", "/auth/me", token=token)
    assert status == 200 and profile["username"] == "test-admin" and profile["role"] == "admin"
    assert "hashed_password" not in profile and "password" not in profile
    invalid = request("POST", "/auth/login", {"username": "test-admin", "password": "incorrect-test-password"}, token=None, include_headers=True)
    missing = request("POST", "/auth/login", {"username": "unknown-user", "password": "incorrect-test-password"}, token=None, include_headers=True)
    assert invalid[:2] == missing[:2] == (401, {"detail": "Invalid authentication credentials"})
    assert request("POST", "/auth/login", {"username": "' OR 1=1 --", "password": "incorrect-test-password"}, token=None) == invalid[:2]
    assert invalid[2][b"www-authenticate"] == b"Bearer"
    malformed = request("POST", "/auth/login", {"username": "test-admin", "password": ["sensitive-test-value"]}, token=None)
    assert malformed == (422, {"detail": "Invalid login request"})
    assert "incorrect-test-password" not in caplog.text and "sensitive-test-value" not in str(malformed)
    with fresh_database.begin() as session:
        session.get(UserRow, 1).hashed_password = "invalid-hash"
    assert request("POST", "/auth/login", {"username": "test-admin", "password": "test-only-admin-password"}, token=None)[0] == 401


def test_unknown_user_performs_dummy_hash_verification(monkeypatch):
    import app.routes.auth as auth_route

    calls = []
    original = auth_route.verify_password

    def verify(password, hashed_password):
        calls.append(hashed_password == auth_route.DUMMY_HASH)
        return original(password, hashed_password)

    monkeypatch.setattr(auth_route, "verify_password", verify)
    assert request("POST", "/auth/login", {"username": "unknown-user", "password": "test-only-password"}, token=None)[0] == 401
    assert calls == [True]


@pytest.mark.parametrize("method,path", [
    ("GET", "/devices"), ("GET", "/devices/summary"), ("GET", "/devices/missing"),
    ("GET", "/devices/missing/probe"), ("GET", "/alerts"), ("GET", "/analytics/devices"),
    ("POST", "/devices"), ("PATCH", "/devices/missing/status"), ("GET", "/auth/me"),
])
def test_missing_token_is_rejected(method, path):
    status, _, headers = request(method, path, token=None, include_headers=True)
    assert status == 401 and headers[b"www-authenticate"] == b"Bearer"


def test_token_validation_and_current_user_state(fresh_database):
    now = datetime.now(timezone.utc)
    secret = get_jwt_secret()
    invalid_tokens = [
        "not-a-token", create_access_token("1") + "tampered",
        jwt.encode({"sub": "1", "iat": now - timedelta(minutes=60), "exp": now - timedelta(minutes=30)}, secret, algorithm="HS256"),
        jwt.encode({"sub": "1", "iat": now}, secret, algorithm="HS256"),
        jwt.encode({"sub": "1", "iat": now, "exp": now + timedelta(minutes=5)}, secret, algorithm="HS384"),
        create_access_token("9999999999999999999"), create_access_token("999"),
    ]
    for token in invalid_tokens:
        assert request("GET", "/devices", token=token)[0] == 401
    token = create_access_token("1")
    with fresh_database.begin() as session:
        session.get(UserRow, 1).is_active = False
    assert request("GET", "/devices", token=token)[0] == 401
    assert request("POST", "/auth/login", {"username": "test-admin", "password": "test-only-admin-password"}, token=None)[0] == 401
    with fresh_database.begin() as session:
        session.delete(session.get(UserRow, 1))
    assert request("GET", "/devices", token=token)[0] == 401


def test_viewer_reads_and_admin_writes(fresh_database):
    with fresh_database.begin() as session:
        session.add(UserRow(username="test-viewer", hashed_password=hash_password("test-only-viewer-password"), role="viewer"))
    status, login = request("POST", "/auth/login", {"username": "test-viewer", "password": "test-only-viewer-password"}, token=None)
    assert status == 200
    token = login["access_token"]
    for path in ("/devices", "/devices/summary", "/alerts", "/analytics/devices"):
        assert request("GET", path, token=token)[0] == 200
    device = {"device_id": "secure-1", "name": "Router", "device_type": "router", "ip_address": "192.168.1.1"}
    assert request("POST", "/devices", device, token=token)[0] == 403
    assert request("PATCH", "/devices/secure-1/status", {"status": "offline"}, token=token)[0] == 403
    assert request("POST", "/devices", device)[0] == 201
    assert request("PATCH", "/devices/secure-1/status", {"status": "offline"})[0] == 200
    assert request("GET", "/devices/secure-1/probe", token=token)[0] == 200
    with fresh_database.begin() as session:
        session.get(UserRow, 2).role = "admin"
    assert request("POST", "/devices", {**device, "device_id": "secure-2"}, token=token)[0] == 201


def test_public_health_cors_and_security_headers():
    status, _, headers = request("GET", "/health", token=None, include_headers=True)
    assert status == 200 and headers[b"x-content-type-options"] == b"nosniff"
    assert headers[b"x-frame-options"] == b"DENY" and headers[b"referrer-policy"] == b"strict-origin-when-cross-origin"
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        status, _, headers = request("OPTIONS", "/devices", token=None, extra_headers={"origin": origin, "access-control-request-method": "POST", "access-control-request-headers": "authorization,content-type"}, include_headers=True)
        assert status == 200 and headers[b"access-control-allow-origin"] == origin.encode()
    status, _, headers = request("OPTIONS", "/devices", token=None, extra_headers={"origin": "https://untrusted.example", "access-control-request-method": "POST"}, include_headers=True)
    assert status == 400 and b"access-control-allow-origin" not in headers