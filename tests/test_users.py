import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from dotenv import dotenv_values

from app.db.database import Base
from app.db.models import UserRow
from app.schemas import LoginRequest, UserResponse
from app.config import get_jwt_secret
from app.security import verify_password
from scripts.seed_users import seed_users
from scripts import setup_local_secret


@pytest.fixture
def user_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'users.db'}")
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def test_usernames_are_unique_and_roles_are_constrained(user_sessions):
    with user_sessions.begin() as session:
        session.add(UserRow(username="admin", hashed_password="hash", role="admin"))
    with pytest.raises(IntegrityError), user_sessions.begin() as session:
        session.add(UserRow(username="admin", hashed_password="other", role="viewer"))
    with pytest.raises(IntegrityError), user_sessions.begin() as session:
        session.add(UserRow(username="other", hashed_password="hash", role="owner"))


def test_user_response_and_login_repr_do_not_expose_secrets(user_sessions):
    with user_sessions.begin() as session:
        user = UserRow(username="viewer", hashed_password="not-for-output", role="viewer")
        session.add(user)
        session.flush()
        result = UserResponse.model_validate(user).model_dump()
        assert result["username"] == "viewer" and "hashed_password" not in result
        assert result["created_at"].utcoffset().total_seconds() == 0
    assert "not-for-output" not in repr(LoginRequest(username="viewer", password="not-for-output"))


def test_missing_or_weak_signing_secret_is_rejected(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        get_jwt_secret()
    monkeypatch.setenv("JWT_SECRET_KEY", "weak")
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        get_jwt_secret()


def test_demo_user_seed_is_idempotent_and_does_not_overwrite(user_sessions):
    passwords = {"admin": "test-only-admin-password", "viewer": "test-only-viewer-password"}
    with user_sessions.begin() as session:
        assert seed_users(session, passwords) == (["admin", "viewer"], [])
    with user_sessions.begin() as session:
        assert seed_users(session, {"admin": "different-test-password", "viewer": "different-test-password"}) == ([], ["admin", "viewer"])
        users = session.query(UserRow).order_by(UserRow.username).all()
        assert [(user.username, user.role, user.is_active) for user in users] == [("admin", "admin", True), ("viewer", "viewer", True)]
        assert all(verify_password(passwords[user.username], user.hashed_password) for user in users)


@pytest.mark.parametrize("passwords", [
    {}, {"admin": "short", "viewer": "test-only-viewer-password"},
    {"admin": "replace-locally-with-a-strong-password", "viewer": "test-only-viewer-password"},
])
def test_demo_user_seed_rejects_missing_or_weak_passwords(user_sessions, passwords):
    with user_sessions.begin() as session:
        with pytest.raises(ValueError):
            seed_users(session, passwords)
        assert session.query(UserRow).count() == 0


def test_local_signing_secret_is_generated_once_without_printing(tmp_path, monkeypatch, capsys):
    env_path = tmp_path / ".env"
    monkeypatch.setattr(setup_local_secret, "ENV_PATH", env_path)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    setup_local_secret.main()
    secret = dotenv_values(env_path)["JWT_SECRET_KEY"]
    assert secret and len(secret) >= 32
    assert secret not in capsys.readouterr().out
    setup_local_secret.main()
    assert dotenv_values(env_path)["JWT_SECRET_KEY"] == secret
    assert secret not in capsys.readouterr().out