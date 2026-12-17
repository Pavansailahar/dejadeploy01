"""Helpers to load the synthetic PayKaro dataset and demo PRs from disk.

Data is read from ``data/<DEJADEPLOY_ORG>/``. If an organization has not created
its own data directory yet, the bundled PayKaro demo dataset is used so the demo
UI remains functional (and a warning is logged once).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.config import settings
from app.models.deploy import CommitRecord, Deploy
from app.models.incident import Incident
from app.models.pull_request import PullRequest
from app.org_profile import current_org

logger = logging.getLogger(__name__)
_fallback_logged = False


def _data_dir() -> Path:
    global _fallback_logged
    org = current_org()
    org_dir = settings.repo_root / "data" / org
    if org_dir.exists():
        return org_dir
    fallback = settings.repo_root / "data" / "paykaro"
    if not _fallback_logged and org != "paykaro":
        logger.warning(
            "Dataset directory %s not found for org '%s'; falling back to bundled demo dataset at %s.",
            org_dir,
            org,
            fallback,
        )
        _fallback_logged = True
    return fallback


def _read_json(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def load_services() -> list[dict]:
    return _read_json(_data_dir() / "services.json")


def load_engineers() -> list[dict]:
    return _read_json(_data_dir() / "engineers.json")


def load_commits() -> list[CommitRecord]:
    return [CommitRecord(**c) for c in _read_json(_data_dir() / "commits.json")]


def load_deploys() -> list[Deploy]:
    return [Deploy(**d) for d in _read_json(_data_dir() / "deploys.json")]


def load_incidents() -> list[Incident]:
    return [Incident(**i) for i in _read_json(_data_dir() / "incidents.json")]


def load_postmortem_md(incident_id: str) -> str:
    pm_path = _data_dir() / "postmortems" / f"{incident_id}.md"
    if pm_path.exists():
        return pm_path.read_text(encoding="utf-8")
    return ""


def load_demo_prs() -> list[PullRequest]:
    pr_dir = _data_dir() / "demo_prs"
    if not pr_dir.exists():
        return []
    prs: list[PullRequest] = []
    for p in sorted(pr_dir.glob("pr_*.json")):
        prs.append(PullRequest(**json.loads(p.read_text(encoding="utf-8"))))
    prs.sort(key=lambda pr: pr.pr_number)
    return prs


def load_demo_pr(pr_number: int) -> PullRequest | None:
    p = _data_dir() / "demo_prs" / f"pr_{pr_number}.json"
    if not p.exists():
        return None
    return PullRequest(**json.loads(p.read_text(encoding="utf-8")))
