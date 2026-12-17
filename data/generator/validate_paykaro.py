"""Validation script asserting all PayKaro dataset artifacts and baked-in patterns exist."""

from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "paykaro"


def validate() -> dict:
    services = json.loads((DATA_DIR / "services.json").read_text(encoding="utf-8"))
    engineers = json.loads((DATA_DIR / "engineers.json").read_text(encoding="utf-8"))
    commits = json.loads((DATA_DIR / "commits.json").read_text(encoding="utf-8"))
    deploys = json.loads((DATA_DIR / "deploys.json").read_text(encoding="utf-8"))
    incidents = json.loads((DATA_DIR / "incidents.json").read_text(encoding="utf-8"))

    assert len(services) == 5, f"Expected 5 services, got {len(services)}"
    assert len(engineers) == 10, f"Expected 10 engineers, got {len(engineers)}"
    assert len(commits) == 300, f"Expected 300 commits, got {len(commits)}"
    assert len(deploys) == 180, f"Expected 180 deploys, got {len(deploys)}"
    assert len(incidents) == 25, f"Expected 25 incidents, got {len(incidents)}"

    # Hero incidents
    inc_ids = {i["incident_id"]: i for i in incidents}
    for hero in ("INC-1987", "INC-2041", "INC-2077", "INC-2103"):
        assert hero in inc_ids, f"Missing hero incident {hero}"
        pm = DATA_DIR / "postmortems" / f"{hero}.md"
        assert pm.exists() and pm.stat().st_size > 200, f"Missing postmortem {pm}"

    assert inc_ids["INC-1987"]["resolved_by"] == "ravi.k"
    assert inc_ids["INC-2041"]["resolved_by"] == "ravi.k"
    assert "DB_POOL_MAX" in inc_ids["INC-2041"]["config_keys"]
    assert "KAFKA_CONSUMER_CONCURRENCY" in inc_ids["INC-2077"]["config_keys"]
    assert "JWT_TTL" in inc_ids["INC-2103"]["config_keys"]

    # Pattern 1: Friday >= 17:00 payments-service deploys rollback rate >= 70%
    fri_pay = [
        d
        for d in deploys
        if d["service"] == "payments-service" and d["day_of_week"] == "Friday" and d["hour"] >= 17
    ]
    assert len(fri_pay) >= 4, f"Too few Friday evening payments deploys: {len(fri_pay)}"
    fri_rb = [d for d in fri_pay if d["outcome"] == "rolled_back"]
    rb_rate = len(fri_rb) / len(fri_pay)
    assert rb_rate >= 0.70, f"Friday evening payments rollback rate too low: {rb_rate:.2f}"

    # Last 4 Friday evening payments deploys -> 3 rolled back
    last_4_fri = sorted(fri_pay, key=lambda d: d["timestamp"])[-4:]
    last_4_rb = sum(1 for d in last_4_fri if d["outcome"] == "rolled_back")
    assert last_4_rb >= 3, f"Expected >=3 of last 4 Friday payments deploys rolled back, got {last_4_rb}"

    # Pattern 2: Config-key -> incident patterns
    db_pool_incs = [i for i in incidents if "DB_POOL_MAX" in i["config_keys"]]
    kafka_incs = [i for i in incidents if "KAFKA_CONSUMER_CONCURRENCY" in i["config_keys"]]
    jwt_incs = [i for i in incidents if "JWT_TTL" in i["config_keys"]]
    kyc_incs = [i for i in incidents if "VENDOR_TIMEOUT" in i["config_keys"]]
    assert len(db_pool_incs) >= 2
    assert len(kafka_incs) >= 2
    assert len(jwt_incs) >= 1
    assert len(kyc_incs) >= 2

    # Demo PRs 412-415
    prs = {}
    for num in (412, 413, 414, 415):
        p = DATA_DIR / "demo_prs" / f"pr_{num}.json"
        assert p.exists(), f"Missing {p}"
        prs[num] = json.loads(p.read_text(encoding="utf-8"))
    assert "DB_POOL_MAX" in prs[412]["unified_diff"]
    assert "KAFKA_CONSUMER_CONCURRENCY" in prs[413]["unified_diff"]

    return {
        "services": len(services),
        "engineers": len(engineers),
        "commits": len(commits),
        "deploys": len(deploys),
        "incidents": len(incidents),
        "friday_payments_deploys": len(fri_pay),
        "friday_payments_rollback_rate": round(rb_rate, 2),
        "last_4_friday_rollbacks": last_4_rb,
        "demo_prs": sorted(prs.keys()),
    }


if __name__ == "__main__":
    report = validate()
    print("Validation PASSED:", json.dumps(report, indent=2))
