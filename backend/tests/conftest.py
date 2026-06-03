"""Test configuration.

Sets a SQLite database and forces the deterministic stub embedder BEFORE any app module
imports the settings singleton, then builds the schema and seeds roles + an admin.
"""

from __future__ import annotations

import base64
import os
import tempfile

# --- Must run before importing anything under `app` ---
_DB_FD, _DB_PATH = tempfile.mkstemp(suffix=".db")
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=f"sqlite+pysqlite:///{_DB_PATH}",
    USE_STUB_EMBEDDER="true",
    ENCRYPTION_MASTER_KEY=base64.b64encode(b"0" * 32).decode(),
    JWT_SECRET="test-secret-test-secret-test-secret-0123456789",
    SEED_ADMIN_EMAIL="admin@example.com",
    SEED_ADMIN_PASSWORD="AdminPass!2026",
    RATE_LIMIT_LOGIN="1000/minute",
    RATE_LIMIT_DEFAULT="10000/minute",
    CRS_MEDIA_ROOT=tempfile.mkdtemp(),
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401  registers tables
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.role import RoleName  # noqa: E402
from app.seed import ensure_admin, ensure_roles  # noqa: E402

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "AdminPass!2026"


@pytest.fixture(scope="session", autouse=True)
def _schema() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        roles = ensure_roles(db)
        ensure_admin(db, roles[RoleName.ADMIN.value])
        db.commit()
    yield
    Base.metadata.drop_all(bind=engine)
    os.close(_DB_FD)
    os.unlink(_DB_PATH)


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest.fixture
def admin_token(client: TestClient) -> str:
    return _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


@pytest.fixture
def auth(admin_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def staff_token(client: TestClient, auth: dict[str, str]) -> str:
    client.post(
        "/api/v1/admin/users",
        headers=auth,
        json={
            "email": "staff@example.com",
            "full_name": "Staff One",
            "password": "StaffPass!2026",
            "role": "staff",
        },
    )
    return _login(client, "staff@example.com", "StaffPass!2026")
