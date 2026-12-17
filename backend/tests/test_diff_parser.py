"""Tests for unified diff parser."""

from app.services.data_loader import load_demo_pr
from app.services.diff_parser import parse_unified_diff


def test_parse_pr_412_extracts_db_pool_max_and_payments_service() -> None:
    pr = load_demo_pr(412)
    assert pr is not None
    parsed = parse_unified_diff(pr.unified_diff, default_service=pr.service)
    assert "config/payments.yaml" in parsed.files_changed
    assert "internal/db/pool.go" in parsed.files_changed
    assert "payments-service" in parsed.services_touched
    assert "DB_POOL_MAX" in parsed.config_keys_changed
    assert parsed.pgbouncer_changed is False


def test_parse_multi_service_diff_and_truncation() -> None:
    diff = (
        "diff --git a/config/payments.yaml b/config/payments.yaml\n"
        "--- a/config/payments.yaml\n"
        "+++ b/config/payments.yaml\n"
        "+  DB_POOL_MAX: 200\n"
        "diff --git a/config/notifications.json b/config/notifications.json\n"
        "--- a/config/notifications.json\n"
        "+++ b/config/notifications.json\n"
        "+  \"KAFKA_CONSUMER_CONCURRENCY\": 32\n"
    ) + ("\n+  # filler\n" * 2000)

    parsed = parse_unified_diff(diff, max_chars=500)
    assert "payments-service" in parsed.services_touched
    assert "notification-service" in parsed.services_touched
    assert "DB_POOL_MAX" in parsed.config_keys_changed
    assert "KAFKA_CONSUMER_CONCURRENCY" in parsed.config_keys_changed
    assert parsed.was_truncated is True
    assert len(parsed.truncated_diff) <= 500
