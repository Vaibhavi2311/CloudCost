from app.models import AuditLog, Recommendation, Resource


def test_accounts_and_scan(client, admin_headers, account):
    accounts = client.get("/api/accounts", headers=admin_headers).json()
    assert len(accounts) == 1
    assert accounts[0]["is_demo"] is True

    response = client.post(f"/api/accounts/{account.id}/scan", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "demo"
    assert body["ec2_scanned"] > 0
    assert body["ebs_scanned"] > 0
    assert body["billing_rows"] > 0


def test_dashboard_overview(client, admin_headers, account):
    body = client.get(f"/api/dashboard/overview?account_id={account.id}", headers=admin_headers).json()
    assert body["spend"]["month_to_date"] > 0
    assert body["inventory"]["ec2"] > 0
    assert body["findings"]["by_rule"]
    assert body["forecast"]["annual_total"] > 0
    assert body["ai"]["enabled"] is False


def test_resources_pagination_and_filter(client, admin_headers, account):
    body = client.get(f"/api/resources?account_id={account.id}&resource_type=ebs&page_size=5", headers=admin_headers).json()
    assert body["total"] > 5
    assert len(body["items"]) <= 5
    assert all(item["resource_type"] == "ebs" for item in body["items"])


def test_approval_queue_lists_pending(client, admin_headers, account):
    body = client.get(f"/api/approvals?account_id={account.id}", headers=admin_headers).json()
    assert body["count"] > 0
    assert body["total_monthly_savings"] > 0


def test_approve_then_dry_run_then_execute(client, admin_headers, db, pending_recommendation):
    rec_id = pending_recommendation.id

    approve = client.post(
        f"/api/approvals/{rec_id}/approve",
        headers=admin_headers,
        json={"reason": "Checked with the owning team."},
    )
    assert approve.status_code == 200
    assert approve.json()["recommendation"]["status"] == "approved"

    dry = client.post(
        f"/api/approvals/{rec_id}/execute",
        headers=admin_headers,
        json={"dry_run": True},
    )
    assert dry.status_code == 200
    assert dry.json()["executed"] is False
    assert dry.json()["mode"] == "dry_run"

    run = client.post(
        f"/api/approvals/{rec_id}/execute",
        headers=admin_headers,
        json={"dry_run": False},
    )
    assert run.status_code == 200
    body = run.json()
    assert body["executed"] is True
    assert body["mode"] == "simulated"

    db.expire_all()
    rec = db.get(Recommendation, rec_id)
    assert rec.status == "executed"
    assert rec.finding.status == "resolved"

    actions = {entry.action for entry in db.query(AuditLog).all()}
    assert {"approval.approved", "action.dry_run", "action.executed"} <= actions


def test_execute_twice_is_rejected(client, admin_headers, db, pending_recommendation):
    rec_id = pending_recommendation.id
    client.post(f"/api/approvals/{rec_id}/approve", headers=admin_headers, json={"reason": "ok"})
    first = client.post(f"/api/approvals/{rec_id}/execute", headers=admin_headers, json={"dry_run": False})
    assert first.status_code == 200
    second = client.post(f"/api/approvals/{rec_id}/execute", headers=admin_headers, json={"dry_run": False})
    assert second.status_code == 409


def test_execute_before_approval_is_rejected(client, admin_headers, pending_recommendation):
    response = client.post(
        f"/api/approvals/{pending_recommendation.id}/execute",
        headers=admin_headers,
        json={"dry_run": False},
    )
    assert response.status_code == 409


def test_reject_needs_reason(client, admin_headers, pending_recommendation):
    response = client.post(
        f"/api/approvals/{pending_recommendation.id}/reject",
        headers=admin_headers,
        json={"reason": ""},
    )
    assert response.status_code == 400

    ok = client.post(
        f"/api/approvals/{pending_recommendation.id}/reject",
        headers=admin_headers,
        json={"reason": "Workload is still needed."},
    )
    assert ok.status_code == 200
    assert ok.json()["recommendation"]["status"] == "rejected"


def test_delete_action_requires_confirmation(client, admin_headers, db, account):
    rec = (
        db.query(Recommendation)
        .filter(Recommendation.action_type == "snapshot_and_delete", Recommendation.status == "pending_approval")
        .first()
    )
    assert rec is not None
    client.post(f"/api/approvals/{rec.id}/approve", headers=admin_headers, json={"reason": "cleanup"})
    blocked = client.post(f"/api/approvals/{rec.id}/execute", headers=admin_headers, json={"dry_run": False})
    assert blocked.status_code == 400
    assert "DELETE" in blocked.json()["detail"]

    allowed = client.post(
        f"/api/approvals/{rec.id}/execute",
        headers=admin_headers,
        json={"dry_run": False, "confirmation": "DELETE"},
    )
    assert allowed.status_code == 200
    resource = db.get(Resource, rec.finding.resource_pk)
    db.refresh(resource)
    assert resource.state == "deleted"


def test_audit_log_endpoint_returns_entries(client, admin_headers):
    body = client.get("/api/audit-logs?limit=20", headers=admin_headers).json()
    assert body["total"] > 0
    assert body["items"][0]["action"]
