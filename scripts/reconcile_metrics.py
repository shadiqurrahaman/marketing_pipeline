"""Prove the dashboard KPIs equal the dbt semantic-layer (MetricFlow) metrics.

1. Queries every metric through MetricFlow (`mf query --csv`), overall and by team lead.
2. Computes the same KPIs the way the dashboard does (dashboard/metrics.py).
3. Fails (exit 1) on any difference.

Run from the project root after `dbt build`:
    python scripts/reconcile_metrics.py
"""
from __future__ import annotations

import csv
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))
from metrics import RATIO_METRICS, SIMPLE_METRICS, compute_kpis  # noqa: E402

METRICS = list(SIMPLE_METRICS) + list(RATIO_METRICS)


def mf_query(group_by: str | None = None) -> list[dict[str, str]]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "mf.csv"
        cmd = [sys.executable, str(ROOT / "scripts" / "mf_cli.py"), "query", "--metrics", ",".join(METRICS), "--csv", str(out)]
        if group_by:
            cmd += ["--group-by", group_by]
        env = {**os.environ, "DBT_PROFILES_DIR": str(ROOT), "PYTHONUTF8": "1"}
        subprocess.run(cmd, cwd=ROOT, env=env, check=True, capture_output=True)
        with out.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))


def close(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def to_float(v: str) -> float | None:
    return None if v in ("", "None", None) else float(v)


def compare(scope: str, mf_row: dict[str, str], dash: dict[str, float | None]) -> int:
    failures = 0
    for m in METRICS:
        mf_val, dash_val = to_float(mf_row.get(m, "")), dash.get(m)
        ok = close(mf_val, dash_val)
        failures += not ok
        print(f"  {'OK  ' if ok else 'FAIL'} {scope:<14} {m:<40} metricflow={mf_val!s:<12} dashboard={dash_val!s}")
    return failures


def main() -> int:
    failures = 0
    print("Overall:")
    failures += compare("all", mf_query()[0], compute_kpis())

    print("By team lead:")
    for row in mf_query("opportunity__team_lead"):
        lead = row["opportunity__team_lead"]
        if not lead:
            continue  # only ineligible rows (owner not found) have no team lead
        failures += compare(lead, row, compute_kpis([lead]))

    print(f"\nRESULT: {'PASS' if failures == 0 else 'FAIL'} ({failures} mismatches)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
