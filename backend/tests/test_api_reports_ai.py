def test_csv_report(client, admin_headers, account):
    response = client.get(f"/api/reports/{account.id}/csv", headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    text = response.content.decode("utf-8")
    assert "AI Cloud Cost Intelligence" in text
    assert "resource_id,resource_type" in text


def test_pdf_report(client, admin_headers, account):
    response = client.get(f"/api/reports/{account.id}/pdf", headers=admin_headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert len(response.content) > 2000


def test_spend_summary_uses_heuristic_without_key(client, admin_headers, account):
    response = client.post(f"/api/ai/spend-summary?account_id={account.id}", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "heuristic"
    assert body["ai_generated"] is False
    assert len(body["explanation"]) > 40


def test_cost_spike_explains_biggest_service(client, admin_headers, account):
    response = client.post(f"/api/ai/cost-spike?account_id={account.id}&window_days=7", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["steps"]
    assert body["data"]["biggest"]["service"]


def test_report_narrative_is_logged(client, admin_headers, db, account):
    from app.models import AuditLog

    response = client.post(f"/api/reports/{account.id}/narrative", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["explanation"]
    logged = db.query(AuditLog).filter(AuditLog.action == "report.narrative").count()
    assert logged >= 1


def test_ai_cannot_change_cloud_state(client, admin_headers, account, db):
    """AI endpoints are read-only: no ActionRequest or resource change occurs."""
    from app.models import ActionRequest

    before_actions = db.query(ActionRequest).count()
    before_states = {r.resource_id: r.state for r in db.query(__import__("app.models", fromlist=["Resource"]).Resource)}
    client.post(f"/api/ai/spend-summary?account_id={account.id}", headers=admin_headers)
    client.post(f"/api/reports/{account.id}/narrative", headers=admin_headers)
    db.expire_all()
    assert db.query(ActionRequest).count() == before_actions
    from app.models import Resource

    assert {r.resource_id: r.state for r in db.query(Resource)} == before_states
