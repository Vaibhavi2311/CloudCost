from app.core.config import settings


def test_login_success_returns_token(client):
    response = client.post(
        "/api/auth/login",
        json={"email": settings.seed_admin_email, "password": settings.seed_admin_password},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["user"]["role"] == "admin"


def test_login_failure_is_401(client):
    response = client.post(
        "/api/auth/login",
        json={"email": settings.seed_admin_email, "password": "wrong-password-123"},
    )
    assert response.status_code == 401


def test_login_is_audited(client, db):
    from app.models import AuditLog

    client.post(
        "/api/auth/login",
        json={"email": settings.seed_analyst_email, "password": settings.seed_analyst_password},
    )
    entries = db.query(AuditLog).filter(AuditLog.action == "auth.login").all()
    assert entries
    assert entries[-1].actor_email == settings.seed_analyst_email


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_returns_current_user(client, admin_headers):
    response = client.get("/api/auth/me", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["email"] == settings.seed_admin_email


def test_viewer_cannot_list_accounts_without_token(client):
    assert client.get("/api/accounts").status_code == 401


def test_viewer_cannot_create_account(client, viewer_headers):
    response = client.post(
        "/api/accounts",
        headers=viewer_headers,
        json={"name": "Nope", "connection_type": "demo"},
    )
    assert response.status_code == 403


def test_viewer_cannot_read_audit_logs(client, viewer_headers):
    assert client.get("/api/audit-logs", headers=viewer_headers).status_code == 403


def test_analyst_can_request_but_not_approve(client, analyst_headers, pending_recommendation):
    response = client.post(
        f"/api/approvals/{pending_recommendation.id}/approve",
        headers=analyst_headers,
        json={"reason": "try"},
    )
    assert response.status_code == 403


def test_admin_creates_user(client, admin_headers):
    response = client.post(
        "/api/auth/users",
        headers=admin_headers,
        json={"email": "new.user@example.com", "password": "StrongPass#1", "role": "analyst"},
    )
    assert response.status_code == 201
    assert response.json()["role"] == "analyst"


def test_meta_endpoint_is_public(client):
    body = client.get("/api/meta").json()
    assert body["demo_mode"] is True
    assert body["rules"]
    assert body["thresholds"]["idle_cpu_percent"] == settings.idle_cpu_threshold
