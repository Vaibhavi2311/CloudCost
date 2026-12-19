from decimal import Decimal

from app.core.security import (
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    verify_password,
)
from app.services import pricing


def test_instance_cost_matches_price_table():
    cost = pricing.monthly_instance_cost("m5.xlarge", "us-east-1")
    assert cost == Decimal("140.16")
    assert pricing.monthly_instance_cost("m5.xlarge", "eu-west-1") > cost


def test_unknown_instance_type_is_zero():
    assert pricing.monthly_instance_cost("zz9.mega", "us-east-1") == Decimal("0.00")


def test_downsize_target_walks_one_step():
    assert pricing.downsize_target("m5.2xlarge") == "m5.xlarge"
    assert pricing.downsize_target("t3.micro") == "t3.nano"
    assert pricing.downsize_target("t3.nano") is None


def test_modern_generation_target():
    assert pricing.modern_generation_target("m4.large") == "m6i.large"
    assert pricing.modern_generation_target("t2.micro") == "t3.micro"
    assert pricing.modern_generation_target("m6i.large") is None


def test_volume_cost_and_gp3_saving():
    gp2 = pricing.monthly_volume_cost(100, "gp2", "us-east-1")
    gp3 = pricing.monthly_volume_cost(100, "gp3", "us-east-1")
    assert gp2 == Decimal("10.00")
    assert gp3 == Decimal("8.00")
    assert pricing.volume_type_savings(100, "gp2", "us-east-1") == Decimal("2.00")
    assert pricing.volume_type_savings(100, "gp3", "us-east-1") == Decimal("0.00")


def test_password_hash_roundtrip():
    hashed = hash_password("Admin#12345")
    assert hashed != "Admin#12345"
    assert verify_password("Admin#12345", hashed)
    assert not verify_password("wrong-password", hashed)


def test_token_roundtrip():
    token = create_access_token("admin@example.com", "admin")
    payload = decode_access_token(token)
    assert payload["sub"] == "admin@example.com"
    assert payload["role"] == "admin"


def test_credential_encryption_roundtrip():
    encrypted = encrypt_secret("AKIAEXAMPLE")
    assert encrypted != "AKIAEXAMPLE"
    assert decrypt_secret(encrypted) == "AKIAEXAMPLE"
    assert decrypt_secret("not-a-token") is None
