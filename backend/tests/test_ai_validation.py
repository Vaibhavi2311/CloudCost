from decimal import Decimal

from app.models import Resource
from app.services.ai import engine, validator

RESOURCE = Resource(
    resource_type="ec2",
    resource_id="i-abc123def456",
    name="api",
    region="us-east-1",
    state="running",
    instance_type="m5.xlarge",
    monthly_cost=Decimal("140.16"),
    spec={},
    tags={},
)


def payload(**overrides) -> dict:
    base = {
        "explanation": "The instance uses little CPU and costs more than its workload needs.",
        "impact": "Downsizing saves about $70 per month.",
        "steps": ["Stop the instance.", "Change the type to m5.large.", "Start it again."],
    }
    base.update(overrides)
    return base


def test_valid_payload_passes():
    cleaned, notes = validator.validate_recommendation(
        payload(), action_type="modify", resource=RESOURCE, monthly_savings=70.0
    )
    assert cleaned is not None
    assert cleaned["steps"][0] == "Stop the instance."
    assert notes == []


def test_savings_above_resource_cost_is_rejected():
    cleaned, notes = validator.validate_recommendation(
        payload(), action_type="modify", resource=RESOURCE, monthly_savings=1000.0
    )
    assert cleaned is None
    assert any("exceed" in note.lower() for note in notes)


def test_unknown_instance_type_is_rejected():
    cleaned, notes = validator.validate_recommendation(
        payload(target_instance_type="z99.huge"),
        action_type="modify",
        resource=RESOURCE,
        monthly_savings=10.0,
    )
    assert cleaned is None
    assert any("price table" in note for note in notes)


def test_foreign_resource_reference_is_rejected():
    cleaned, notes = validator.validate_recommendation(
        payload(explanation="Also delete vol-ffffffffffffffff."),
        action_type="modify",
        resource=RESOURCE,
        monthly_savings=10.0,
    )
    assert cleaned is None
    assert any("unknown resources" in note for note in notes)


def test_unsafe_content_is_rejected():
    cleaned, notes = validator.validate_recommendation(
        payload(explanation="<script>alert(1)</script>"),
        action_type="modify",
        resource=RESOURCE,
        monthly_savings=10.0,
    )
    assert cleaned is None
    assert notes


def test_unsupported_action_type_is_rejected():
    ok, notes = validator.validate_plan(
        {"monthly_savings": 10, "target_config": {}}, action_type="terminate_everything", resource=RESOURCE
    )
    assert not ok
    assert notes


def test_no_llm_key_uses_heuristic_engine():
    result = engine.spend_summary(
        {
            "account": "Demo",
            "month_to_date": 1000.0,
            "previous_month": 900.0,
            "change_percent": 11.1,
            "top_services": [{"service": "EC2", "amount": 500.0}],
            "identified_monthly_waste": 120.0,
        }
    )
    assert result.provider == "heuristic"
    assert result.ai_generated is False
    assert "1,000" in result.explanation or "1000" in result.explanation
