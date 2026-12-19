"""Test fixtures: isolated in-memory SQLite, seeded demo data, API client."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SECRET_KEY", "test-secret-key-not-for-production")
os.environ["DEMO_MODE"] = "true"
os.environ["LLM_PROVIDER"] = "none"
os.environ["LLM_API_KEY"] = ""
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AwsAccount, Recommendation  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    seed_demo_data(session, with_scan=True)
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def account(db) -> AwsAccount:
    return db.query(AwsAccount).first()


@pytest.fixture()
def admin_headers():
    token = create_access_token(settings.seed_admin_email, "admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def analyst_headers():
    token = create_access_token(settings.seed_analyst_email, "analyst")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def viewer_headers():
    token = create_access_token(settings.seed_viewer_email, "viewer")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def pending_recommendation(db) -> Recommendation:
    rec = (
        db.query(Recommendation)
        .filter(Recommendation.status == "pending_approval", Recommendation.action_type != "snapshot_and_delete")
        .order_by(Recommendation.estimated_monthly_savings.desc())
        .first()
    )
    assert rec is not None, "demo seed should produce pending recommendations"
    return rec
