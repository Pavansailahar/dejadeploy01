"""Tests for YAML-driven organization profiles (no hardcoded PayKaro routing)."""

from app import org_profile
from app.services.diff_parser import parse_unified_diff


def test_paykaro_profile_loaded_from_yaml() -> None:
    profile = org_profile.get_profile("paykaro")
    assert profile.display_name == "PayKaro"
    assert profile.default_service == "payments-service"
    assert "payments-service" in profile.services
    assert "kyc-service" in profile.services
    assert "DB_POOL_MAX" in profile.high_risk_keys
    assert org_profile.is_risky_window("payments-service", "Friday", 18)
    assert not org_profile.is_risky_window("payments-service", "Tuesday", 11)


def test_custom_org_profile_drives_routing_and_scoring(monkeypatch) -> None:
    profile = org_profile.get_profile("example")
    assert profile.org == "acme"
    assert "api" in profile.services

    monkeypatch.setattr(org_profile, "get_profile", lambda org=None: profile)

    parsed = parse_unified_diff(
        "diff --git a/api/handlers/orders.py b/api/handlers/orders.py\n"
        "--- a/api/handlers/orders.py\n"
        "+++ b/api/handlers/orders.py\n"
        "+MAX_CONNECTIONS: 500\n"
    )
    assert parsed.services_touched == ["api"]
    assert "MAX_CONNECTIONS" in parsed.config_keys_changed
    assert "migration" not in parsed.safeguards_detected
    assert org_profile.suggested_fix_for(parsed.config_keys_changed) is not None
    assert org_profile.is_risky_window("api", "Friday", 16)
    assert org_profile.default_service() == "api"


def test_unknown_org_falls_back_safely() -> None:
    profile = org_profile.get_profile("no-such-org")
    assert profile.org == "no-such-org"
    assert profile.default_service == "payments-service"
    assert "DB_POOL_MAX" in profile.high_risk_keys
