"""Deterministic pricing.

No network calls, no LLM. Prices are approximate on-demand USD values for the
listed region multiplier, kept in one place so every number in the product can be
explained. Replace with the AWS Price List API if exact invoices are required.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

HOURS_PER_MONTH = Decimal(730)
REGION_MULTIPLIER: dict[str, Decimal] = {
    "us-east-1": Decimal("1.00"),
    "us-east-2": Decimal("1.00"),
    "us-west-1": Decimal("1.06"),
    "us-west-2": Decimal("1.00"),
    "eu-west-1": Decimal("1.08"),
    "eu-central-1": Decimal("1.10"),
    "ap-southeast-1": Decimal("1.12"),
    "ap-northeast-1": Decimal("1.14"),
    "ap-south-1": Decimal("0.96"),
}

# hourly on-demand price, us-east-1
INSTANCE_HOURLY: dict[str, Decimal] = {
    "t2.nano": Decimal("0.0058"),
    "t2.micro": Decimal("0.0116"),
    "t2.small": Decimal("0.0230"),
    "t2.medium": Decimal("0.0464"),
    "t3.nano": Decimal("0.0052"),
    "t3.micro": Decimal("0.0104"),
    "t3.small": Decimal("0.0208"),
    "t3.medium": Decimal("0.0416"),
    "t3.large": Decimal("0.0832"),
    "t3.xlarge": Decimal("0.1664"),
    "t3.2xlarge": Decimal("0.3328"),
    "m4.large": Decimal("0.1000"),
    "m4.xlarge": Decimal("0.2000"),
    "m4.2xlarge": Decimal("0.4000"),
    "m5.large": Decimal("0.0960"),
    "m5.xlarge": Decimal("0.1920"),
    "m5.2xlarge": Decimal("0.3840"),
    "m5.4xlarge": Decimal("0.7680"),
    "m5.8xlarge": Decimal("1.5360"),
    "m6i.large": Decimal("0.0960"),
    "m6i.xlarge": Decimal("0.1920"),
    "m6i.2xlarge": Decimal("0.3840"),
    "m6i.4xlarge": Decimal("0.7680"),
    "c5.large": Decimal("0.0850"),
    "c5.xlarge": Decimal("0.1700"),
    "c5.2xlarge": Decimal("0.3400"),
    "c5.4xlarge": Decimal("0.6800"),
    "c5.9xlarge": Decimal("1.5300"),
    "c6i.large": Decimal("0.0850"),
    "c6i.xlarge": Decimal("0.1700"),
    "c6i.2xlarge": Decimal("0.3400"),
    "r4.large": Decimal("0.1200"),
    "r4.xlarge": Decimal("0.2400"),
    "r5.large": Decimal("0.1260"),
    "r5.xlarge": Decimal("0.2520"),
    "r5.2xlarge": Decimal("0.5040"),
    "r6i.large": Decimal("0.1260"),
    "r6i.xlarge": Decimal("0.2520"),
    "r6i.2xlarge": Decimal("0.5040"),
    "g4dn.xlarge": Decimal("0.5260"),
}

VOLUME_GB_MONTH: dict[str, Decimal] = {
    "gp2": Decimal("0.10"),
    "gp3": Decimal("0.08"),
    "io1": Decimal("0.125"),
    "io2": Decimal("0.125"),
    "st1": Decimal("0.045"),
    "sc1": Decimal("0.015"),
    "standard": Decimal("0.050"),
}

# next smaller size inside a family
SIZE_LADDER = ["nano", "micro", "small", "medium", "large", "xlarge", "2xlarge", "4xlarge", "8xlarge", "9xlarge", "12xlarge", "16xlarge"]

PREVIOUS_GENERATION = {
    "m4": "m6i",
    "m5": "m6i",
    "c4": "c6i",
    "c5": "c6i",
    "r4": "r6i",
    "r5": "r6i",
    "t2": "t3",
}


def _money(value: Decimal | float | int) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def region_multiplier(region: str) -> Decimal:
    return REGION_MULTIPLIER.get(region, Decimal("1.10"))


def hourly_price(instance_type: str) -> Decimal | None:
    return INSTANCE_HOURLY.get(instance_type)


def monthly_instance_cost(instance_type: str, region: str) -> Decimal:
    price = hourly_price(instance_type)
    if price is None:
        return Decimal("0.00")
    return _money(price * HOURS_PER_MONTH * region_multiplier(region))


def monthly_volume_cost(size_gb: float, volume_type: str, region: str) -> Decimal:
    per_gb = VOLUME_GB_MONTH.get(volume_type, VOLUME_GB_MONTH["gp3"])
    return _money(per_gb * Decimal(str(size_gb)) * region_multiplier(region))


def _split_type(instance_type: str) -> tuple[str, str]:
    family, _, size = instance_type.partition(".")
    return family, size


def downsize_target(instance_type: str) -> str | None:
    """Next smaller instance type in the same family, if one exists."""
    family, size = _split_type(instance_type)
    if size not in SIZE_LADDER:
        return None
    index = SIZE_LADDER.index(size)
    if index == 0:
        return None
    candidate = f"{family}.{SIZE_LADDER[index - 1]}"
    return candidate if candidate in INSTANCE_HOURLY else None


def modern_generation_target(instance_type: str) -> str | None:
    """Same size in the current generation family, when one is known."""
    family, size = _split_type(instance_type)
    current = PREVIOUS_GENERATION.get(family)
    if not current:
        return None
    candidate = f"{current}.{size}"
    return candidate if candidate in INSTANCE_HOURLY else None


def monthly_cost_delta(current: str, target: str, region: str) -> Decimal:
    return monthly_instance_cost(current, region) - monthly_instance_cost(target, region)


def annualize(monthly: Decimal) -> Decimal:
    return _money(monthly * Decimal(12))


def volume_type_savings(size_gb: float, volume_type: str, region: str) -> Decimal:
    """Saving from moving a volume type to gp3 when that is cheaper."""
    current = monthly_volume_cost(size_gb, volume_type, region)
    gp3 = monthly_volume_cost(size_gb, "gp3", region)
    return max(Decimal("0.00"), current - gp3)


def brand_new_instance_types() -> list[str]:
    return sorted(INSTANCE_HOURLY)
