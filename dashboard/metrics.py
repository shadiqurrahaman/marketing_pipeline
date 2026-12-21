"""Dashboard KPI definitions.

Every KPI here mirrors exactly one dbt semantic metric defined in
models/marts/fct_sales_pipeline_health.yml: same aggregation, same filter.
They only read the flags already computed in fct_sales_pipeline_health, so no
business rule (eligibility, staleness, follow-up) is re-implemented here.
scripts/reconcile_metrics.py proves these values equal the MetricFlow output.
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DUCKDB_PATH = Path(os.environ.get("DUCKDB_PATH", PROJECT_ROOT / "sales_pipeline.duckdb"))
MART = "marts.fct_sales_pipeline_health"

# metric name -> (SQL aggregation over the mart). Filters match the semantic metrics.
SIMPLE_METRICS: dict[str, str] = {
    # filter: is_eligible_active = true
    "eligible_active_pipeline_amount": "coalesce(sum(amount) filter (where is_eligible_active), 0)",
    "eligible_active_opportunity_count": "count(distinct opportunity_id) filter (where is_eligible_active)",
    # filter: is_stale = true
    "stale_pipeline_amount": "coalesce(sum(amount) filter (where is_stale), 0)",
    "stale_opportunity_count": "count(distinct opportunity_id) filter (where is_stale)",
    # filter: requires_follow_up = true
    "follow_up_required_pipeline_amount": "coalesce(sum(amount) filter (where requires_follow_up), 0)",
    "follow_up_required_opportunity_count": "count(distinct opportunity_id) filter (where requires_follow_up)",
    # filter: is_eligible_active = true and has_overdue_tasks = true
    "overdue_task_opportunity_count": "count(distinct opportunity_id) filter (where is_eligible_active and has_overdue_tasks)",
    # filter: is_excluded_open_pipeline = true (data gap: open deals outside the queue)
    "excluded_open_pipeline_amount": "coalesce(sum(amount) filter (where is_excluded_open_pipeline), 0)",
    "excluded_open_pipeline_count": "count(distinct opportunity_id) filter (where is_excluded_open_pipeline)",
}

# Ratio metrics are computed after aggregation, exactly like MetricFlow ratio metrics.
RATIO_METRICS: dict[str, tuple[str, str]] = {
    "stale_pipeline_rate": ("stale_pipeline_amount", "eligible_active_pipeline_amount"),
}


def connect() -> duckdb.DuckDBPyConnection:
    """Short-lived read-only connection so a running dashboard never blocks `dbt build`."""
    return duckdb.connect(str(DUCKDB_PATH), read_only=True)


def where_team_leads(team_leads: list[str] | None) -> tuple[str, list]:
    if not team_leads:
        return "", []
    placeholders = ", ".join("?" for _ in team_leads)
    return f"where team_lead in ({placeholders})", list(team_leads)


def compute_kpis(team_leads: list[str] | None = None) -> dict[str, float | None]:
    where, params = where_team_leads(team_leads)
    select_list = ",\n    ".join(f"{sql} as {name}" for name, sql in SIMPLE_METRICS.items())
    sql = f"select\n    {select_list}\nfrom {MART}\n{where}"
    with connect() as con:
        row = con.execute(sql, params).fetchone()
        columns = [d[0] for d in con.description]
    values: dict[str, float | None] = {c: (float(v) if v is not None else None) for c, v in zip(columns, row)}
    for name, (numerator, denominator) in RATIO_METRICS.items():
        den = values.get(denominator)
        values[name] = (values[numerator] / den) if den else None
    return values
