from decimal import Decimal

from app.models import Resource
from app.services import pricing
from app.services.waste import detect_for_resource


def make_resource(**kwargs) -> Resource:
    data = {
        "resource_type": "ec2",
        "resource_id": "i-test0001",
        "name": "test",
        "region": "us-east-1",
        "state": "running",
        "monthly_cost": Decimal("70.08"),
        "spec": {},
        "tags": {},
    }
    data.update(kwargs)
    return Resource(**data)


def rules_for(resource: Resource) -> dict:
    return {finding.rule_id: finding for finding in detect_for_resource(resource)}


def test_unattached_volume_is_detected():
    resource = make_resource(
        resource_type="ebs",
        resource_id="vol-test01",
        state="available",
        attached=False,
        volume_type="gp3",
        size_gb=100,
        monthly_cost=pricing.monthly_volume_cost(100, "gp3", "us-east-1"),
    )
    findings = rules_for(resource)
    assert "EBS_UNATTACHED" in findings
    finding = findings["EBS_UNATTACHED"]
    assert finding.monthly_waste == Decimal("8.00")
    assert finding.action_type == "snapshot_and_delete"


def test_gp2_volume_gets_migration_finding():
    resource = make_resource(
        resource_type="ebs",
        resource_id="vol-test02",
        state="in-use",
        attached=True,
        volume_type="gp2",
        size_gb=200,
        monthly_cost=pricing.monthly_volume_cost(200, "gp2", "us-east-1"),
    )
    findings = rules_for(resource)
    assert "EBS_GP2_TO_GP3" in findings
    assert findings["EBS_GP2_TO_GP3"].monthly_waste == Decimal("4.00")
    assert findings["EBS_GP2_TO_GP3"].action_type == "migrate_volume_type"


def test_idle_instance_is_detected_and_not_downsized():
    resource = make_resource(instance_type="t3.large", cpu_avg=1.2, cpu_p95=2.0)
    findings = rules_for(resource)
    assert "EC2_IDLE" in findings
    assert findings["EC2_IDLE"].action_type == "stop"
    assert "EC2_OVERSIZED" not in findings


def test_busy_instance_has_no_findings():
    resource = make_resource(instance_type="m6i.large", cpu_avg=44.0, cpu_p95=78.0)
    assert detect_for_resource(resource) == []


def test_oversized_instance_targets_next_size():
    resource = make_resource(instance_type="m5.xlarge", cpu_avg=9.0, cpu_p95=17.0)
    findings = rules_for(resource)
    finding = findings["EC2_OVERSIZED"]
    assert finding.target_config["instance_type"] == "m5.large"
    assert finding.monthly_waste == Decimal("70.08")
    assert finding.action_type == "modify"


def test_stopped_instance_with_disks_is_detected():
    resource = make_resource(
        instance_type="t3.large",
        state="stopped",
        monthly_cost=Decimal("0.00"),
        spec={"attached_volume_monthly_cost": "18.50", "attached_volumes": [{"volume_id": "vol-x"}]},
    )
    findings = rules_for(resource)
    assert "EC2_STOPPED_WITH_DISK" in findings
    assert findings["EC2_STOPPED_WITH_DISK"].monthly_waste == Decimal("18.50")


def test_old_generation_family_is_detected():
    resource = make_resource(instance_type="m4.large", cpu_avg=40.0, cpu_p95=70.0)
    findings = rules_for(resource)
    assert "EC2_OLD_GENERATION" in findings
    assert findings["EC2_OLD_GENERATION"].target_config["instance_type"] == "m6i.large"
    assert findings["EC2_OLD_GENERATION"].monthly_waste == Decimal("2.92")


def test_stopped_instance_without_disks_is_clean():
    resource = make_resource(state="stopped", monthly_cost=Decimal("0.00"), spec={})
    assert detect_for_resource(resource) == []
