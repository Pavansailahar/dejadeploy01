"""Run the offline accuracy benchmark and optionally fail on low metrics.

Usage:
    python -m app.scripts.eval_accuracy
    python -m app.scripts.eval_accuracy --min-precision 0.9 --min-recall 0.9
"""

from __future__ import annotations

import argparse
import json
import sys

from app.services.eval_harness import run_eval


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate DéjàDeploy offline accuracy on golden PR cases.")
    parser.add_argument("--min-precision", type=float, default=0.0)
    parser.add_argument("--min-recall", type=float, default=0.0)
    args = parser.parse_args()

    report = run_eval()
    print(json.dumps(report, indent=2))

    metrics = report["metrics"]
    failed = False
    for name in ("incident_retrieval", "active_warning"):
        if metrics[name]["precision"] < args.min_precision:
            failed = True
        if metrics[name]["recall"] < args.min_recall:
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
