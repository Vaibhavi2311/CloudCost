"""Synthetic AWS account data for demo mode.

Deterministic: the same seed always produces the same estate, so screenshots,
tests and demos are stable. Costs are calculated with the real pricing module, so
savings figures in demo mode follow the same code path as a live scan.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from app.services import pricing

SEED = 20240419
DAYS_OF_BILLING = 120

_DETAILED_INSTANCES: list[dict[str, Any]] = [
    {
        "resource_id": "i-0a11b2c3d4e5f6001",
        "name": "prod-api-01",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "t2.micro",
        "cpu_avg": 0.6,
        "cpu_p95": 1.4,
        "network_gb": 3.2,
        "age_days": 412,
        "tags": {"team": "platform", "env": "prod", "cost-center": "cc-100"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6002",
        "name": "prod-web-01",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "m5.xlarge",
        "cpu_avg": 9.8,
        "cpu_p95": 17.2,
        "network_gb": 1840.0,
        "age_days": 240,
        "tags": {"team": "web", "env": "prod", "cost-center": "cc-200"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6003",
        "name": "prod-web-02",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "m5.xlarge",
        "cpu_avg": 34.5,
        "cpu_p95": 61.0,
        "network_gb": 2210.0,
        "age_days": 240,
        "tags": {"team": "web", "env": "prod", "cost-center": "cc-200"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6004",
        "name": "batch-worker-03",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "c5.2xlarge",
        "cpu_avg": 2.9,
        "cpu_p95": 7.1,
        "network_gb": 46.0,
        "age_days": 96,
        "tags": {"team": "data", "env": "prod", "cost-center": "cc-300"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6005",
        "name": "staging-app",
        "region": "us-east-1",
        "state": "stopped",
        "instance_type": "t3.large",
        "cpu_avg": 0.0,
        "cpu_p95": 0.0,
        "network_gb": 0.0,
        "age_days": 180,
        "tags": {"team": "web", "env": "staging", "cost-center": "cc-200"},
        "attached_volumes": [{"volume_id": "vol-0b21c3d4e5f60701", "size_gb": 100, "volume_type": "gp2"}],
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6006",
        "name": "dev-sandbox",
        "region": "us-west-2",
        "state": "running",
        "instance_type": "m4.large",
        "cpu_avg": 1.1,
        "cpu_p95": 3.4,
        "network_gb": 8.0,
        "age_days": 388,
        "tags": {"team": "platform", "env": "dev", "cost-center": "cc-100"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6007",
        "name": "ml-trainer-01",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "g4dn.xlarge",
        "cpu_avg": 58.3,
        "cpu_p95": 92.0,
        "network_gb": 640.0,
        "age_days": 60,
        "tags": {"team": "ml", "env": "prod", "cost-center": "cc-400"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6008",
        "name": "api-gateway-node",
        "region": "eu-west-1",
        "state": "running",
        "instance_type": "m6i.large",
        "cpu_avg": 14.0,
        "cpu_p95": 22.5,
        "network_gb": 910.0,
        "age_days": 74,
        "tags": {"team": "platform", "env": "prod", "cost-center": "cc-100"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6009",
        "name": "legacy-reporting",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "m4.2xlarge",
        "cpu_avg": 38.0,
        "cpu_p95": 70.0,
        "network_gb": 320.0,
        "age_days": 640,
        "tags": {"team": "finance", "env": "prod", "cost-center": "cc-500"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6010",
        "name": "queue-consumer-1",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "t3.medium",
        "cpu_avg": 3.2,
        "cpu_p95": 6.8,
        "network_gb": 22.0,
        "age_days": 150,
        "tags": {"team": "data", "env": "prod", "cost-center": "cc-300"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6011",
        "name": "jenkins-build",
        "region": "us-west-2",
        "state": "running",
        "instance_type": "c5.4xlarge",
        "cpu_avg": 7.4,
        "cpu_p95": 78.0,
        "network_gb": 120.0,
        "age_days": 120,
        "tags": {"team": "platform", "env": "ci", "cost-center": "cc-100"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6012",
        "name": "staging-db-replica",
        "region": "us-west-2",
        "state": "stopped",
        "instance_type": "r5.large",
        "cpu_avg": 0.0,
        "cpu_p95": 0.0,
        "network_gb": 0.0,
        "age_days": 210,
        "tags": {"team": "data", "env": "staging", "cost-center": "cc-300"},
        "attached_volumes": [{"volume_id": "vol-0b21c3d4e5f60702", "size_gb": 200, "volume_type": "gp3"}],
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6013",
        "name": "search-indexer",
        "region": "eu-west-1",
        "state": "running",
        "instance_type": "r5.xlarge",
        "cpu_avg": 21.0,
        "cpu_p95": 48.0,
        "network_gb": 260.0,
        "age_days": 132,
        "tags": {"team": "search", "env": "prod", "cost-center": "cc-600"},
    },
    {
        "resource_id": "i-0a11b2c3d4e5f6014",
        "name": "frontend-ssr",
        "region": "us-east-1",
        "state": "running",
        "instance_type": "t3.small",
        "cpu_avg": 27.0,
        "cpu_p95": 55.0,
        "network_gb": 410.0,
        "age_days": 88,
        "tags": {"team": "web", "env": "prod", "cost-center": "cc-200"},
    },
]

_NAMES = [
    "analytics-worker", "cache-node", "cron-runner", "docs-preview", "edge-proxy",
    "etl-runner", "grafana-host", "kafka-broker", "logging-node", "notify-worker",
    "payments-api", "prometheus-host",
]
_TYPES = ["t3.small", "t3.medium", "m5.large", "m6i.large", "c5.xlarge", "c6i.large", "r6i.large", "m4.xlarge"]
_REGIONS = ["us-east-1", "us-west-2", "eu-west-1"]
_ENVS = ["prod", "staging", "dev"]
_TEAMS = ["platform", "web", "data", "ml", "search"]


def _extra_instances() -> list[dict[str, Any]]:
    rng = random.Random(SEED)
    items: list[dict[str, Any]] = []
    for index, name in enumerate(_NAMES):
        running = index % 6 != 5
        cpu_avg = round(rng.uniform(1.0, 55.0), 1) if running else 0.0
        cpu_p95 = round(min(99.0, cpu_avg * rng.uniform(1.4, 2.6)), 1) if running else 0.0
        items.append(
            {
                "resource_id": f"i-0a11b2c3d4e5f61{index + 20:02d}",
                "name": f"{name}-{index + 1}",
                "region": _REGIONS[index % len(_REGIONS)],
                "state": "running" if running else "stopped",
                "instance_type": _TYPES[index % len(_TYPES)],
                "cpu_avg": cpu_avg,
                "cpu_p95": cpu_p95,
                "network_gb": round(rng.uniform(5.0, 900.0), 1) if running else 0.0,
                "age_days": rng.randint(20, 500),
                "tags": {
                    "team": _TEAMS[index % len(_TEAMS)],
                    "env": _ENVS[index % len(_ENVS)],
                    "cost-center": f"cc-{200 + (index % 5) * 100}",
                },
            }
        )
    return items


_VOLUME_TEMPLATES: list[dict[str, Any]] = [
    {"suffix": "0703", "name": "unused-etl-scratch", "size_gb": 500, "volume_type": "gp2", "attached": False, "region": "us-east-1"},
    {"suffix": "0704", "name": "orphan-snapshot-volume", "size_gb": 250, "volume_type": "gp2", "attached": False, "region": "us-east-1"},
    {"suffix": "0705", "name": "dev-build-cache", "size_gb": 80, "volume_type": "gp3", "attached": False, "region": "us-west-2"},
    {"suffix": "0706", "name": "prod-api-data", "size_gb": 100, "volume_type": "gp2", "attached": True, "region": "us-east-1"},
    {"suffix": "0707", "name": "prod-web-data", "size_gb": 60, "volume_type": "gp2", "attached": True, "region": "us-east-1"},
    {"suffix": "0708", "name": "legacy-reporting-data", "size_gb": 1000, "volume_type": "io1", "attached": True, "region": "us-east-1"},
    {"suffix": "0709", "name": "search-index-data", "size_gb": 400, "volume_type": "gp3", "attached": True, "region": "eu-west-1"},
    {"suffix": "0710", "name": "old-analytics-vol", "size_gb": 300, "volume_type": "gp2", "attached": False, "region": "us-west-2"},
    {"suffix": "0711", "name": "ml-dataset", "size_gb": 750, "volume_type": "st1", "attached": True, "region": "us-east-1"},
    {"suffix": "0712", "name": "tmp-scratch-a", "size_gb": 40, "volume_type": "gp2", "attached": True, "region": "us-east-1"},
    {"suffix": "0713", "name": "tmp-scratch-b", "size_gb": 40, "volume_type": "gp2", "attached": True, "region": "us-east-1"},
    {"suffix": "0714", "name": "queue-data", "size_gb": 120, "volume_type": "gp3", "attached": True, "region": "us-east-1"},
    {"suffix": "0715", "name": "docs-preview-vol", "size_gb": 30, "volume_type": "gp2", "attached": False, "region": "eu-west-1"},
    {"suffix": "0716", "name": "edge-proxy-vol", "size_gb": 50, "volume_type": "gp2", "attached": True, "region": "us-west-2"},
    {"suffix": "0717", "name": "etl-runner-vol", "size_gb": 200, "volume_type": "gp2", "attached": True, "region": "us-east-1"},
]


def _extra_volumes() -> list[dict[str, Any]]:
    rng = random.Random(SEED + 7)
    items: list[dict[str, Any]] = []
    for index in range(19):
        attached = index % 4 != 0
        items.append(
            {
                "suffix": f"08{index:02d}",
                "name": f"volume-{index + 1}",
                "size_gb": rng.choice([20, 50, 100, 200, 500]),
                "volume_type": rng.choice(["gp2", "gp3", "gp2", "io2"]),
                "attached": attached,
                "region": _REGIONS[index % len(_REGIONS)],
            }
        )
    return items


def demo_resources() -> dict[str, list[dict[str, Any]]]:
    """Normalised resources, ready for the scanner to persist."""
    ec2: list[dict[str, Any]] = []
    for item in _DETAILED_INSTANCES + _extra_instances():
        data = dict(item)
        attached = data.pop("attached_volumes", [])
        compute_cost = pricing.monthly_instance_cost(data["instance_type"], data["region"])
        volume_cost = sum(
            (pricing.monthly_volume_cost(v["size_gb"], v["volume_type"], data["region"]) for v in attached),
            Decimal("0.00"),
        )
        data["monthly_cost"] = compute_cost if data["state"] == "running" else Decimal("0.00")
        data["attached"] = True
        data["volume_cost"] = str(volume_cost)
        data["spec"] = {
            "vpc_id": "vpc-0demo",
            "subnet_id": "subnet-0demo",
            "launch_time": f"{data['age_days']} days ago",
            "attached_volumes": attached,
            "attached_volume_monthly_cost": str(volume_cost),
            "tenancy": "default",
        }
        data["tags"] = {**data["tags"], "Name": data["name"]}
        ec2.append(data)

    ebs: list[dict[str, Any]] = []
    for item in _VOLUME_TEMPLATES + _extra_volumes():
        volume_type = item["volume_type"]
        ebs.append(
            {
                "resource_id": f"vol-0b21c3d4e5f6{item['suffix']}",
                "name": item["name"],
                "region": item["region"],
                "state": "available" if not item["attached"] else "in-use",
                "volume_type": volume_type,
                "size_gb": float(item["size_gb"]),
                "attached": item["attached"],
                "age_days": 30 + (int(item["suffix"]) % 300),
                "monthly_cost": pricing.monthly_volume_cost(item["size_gb"], volume_type, item["region"]),
                "tags": {"Name": item["name"], "env": "prod"},
                "spec": {"iops": 3000 if volume_type == "gp3" else 0, "encrypted": True},
            }
        )
    return {"ec2": ec2, "ebs": ebs}


_SERVICES = [
    ("Amazon Elastic Compute Cloud - Compute", 0.46, "USD"),
    ("Amazon Elastic Block Store", 0.14, "GB-Mo"),
    ("Amazon Relational Database Service", 0.18, "USD"),
    ("Amazon Simple Storage Service", 0.07, "GB-Mo"),
    ("AWS Data Transfer", 0.05, "GB"),
    ("Amazon Elastic Container Service", 0.05, "USD"),
    ("Amazon CloudWatch", 0.03, "USD"),
    ("AWS Lambda", 0.02, "Requests"),
]

# a real-looking spike: EBS grew sharply around 12 days ago
_SPIKES = {
    "Amazon Elastic Block Store": (11, 1.9),
    "AWS Data Transfer": (5, 1.55),
}


def demo_billing(today: date | None = None, days: int = DAYS_OF_BILLING) -> list[dict[str, Any]]:
    """Daily service-level spend with trend, weekly seasonality and two spikes."""
    end = today or date.today()
    rng = random.Random(SEED + 3)
    records: list[dict[str, Any]] = []
    base_total = 412.0
    for offset in range(days - 1, -1, -1):
        day = end - timedelta(days=offset)
        trend = 1.0 + (days - offset) * 0.0015
        weekday = 0.72 if day.weekday() >= 5 else 1.0
        noise = rng.uniform(0.94, 1.06)
        for service, share, unit in _SERVICES:
            amount = base_total * share * trend * weekday * noise
            spike = _SPIKES.get(service)
            if spike and (days - offset) <= days and (days - offset) > spike[0] and (days - offset) - spike[0] <= 3:
                amount *= spike[1]
            records.append(
                {
                    "usage_date": day,
                    "service": service,
                    "amount": round(amount, 2),
                    "usage_units": round(amount * 10, 1),
                    "usage_unit": unit,
                    "synthetic": True,
                }
            )
    return records
