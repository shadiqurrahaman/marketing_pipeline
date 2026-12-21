# Install and Check Manual

This guide installs the project on a clean machine and checks every deliverable step by step. Each step lists the command to run and the result you should see.

Total time is about 10 minutes, most of it the dependency install.

---

## 0. Prerequisites

| Need | Version | Notes |
|---|---|---|
| Python | 3.11 or 3.12 (tested on 3.12.7) | `python --version` |
| Git | any recent | to clone the repo |
| Google Chrome | optional | only for exporting the dashboard to PNG/PDF |

You don't need Docker, a database server or a cloud account. The warehouse is **DuckDB**, a single local file (`sales_pipeline.duckdb`) created by dbt.

---

## 1. Get the code

```bash
git clone https://github.com/shadiqurrahaman/marketing_pipeline.git
cd marketing_pipeline
```

**Check:** the folder contains `dbt_project.yml`, `models/`, `dashboard/` and `sales_pipeline_candidate_data/` (the four source CSVs).

---

## 2. Create a virtual environment and install

**Windows (PowerShell)**
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS / Linux**
```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

**Check:**
```powershell
.\.venv\Scripts\python -m pip show dbt-core dbt-duckdb dbt-metricflow | findstr /B "Name Version"
```
Expected: `dbt-core 1.12.8`, `dbt-duckdb 1.12.0`, `dbt-metricflow 0.16.0`.

---

## 3. Set two environment variables (every new terminal)

**Windows (PowerShell)**
```powershell
$env:DBT_PROFILES_DIR = "."     # profiles.yml lives in the project root
$env:PYTHONUTF8 = "1"           # MetricFlow prints emoji; avoids Windows console encoding errors
```

**macOS / Linux**
```bash
export DBT_PROFILES_DIR=.
export PYTHONUTF8=1
```

> **About the commands below.** They use `python scripts/dbt_cli.py …` and `python scripts/mf_cli.py …`, which do exactly what `dbt …` and `mf …` do. They exist because some corporate Windows machines block the `.exe` launchers inside `.venv\Scripts`. If `dbt --version` works on your machine, you can use `dbt` and `mf` directly.
>
> In the commands, `python` means the virtual environment's Python: `.\.venv\Scripts\python` on Windows, `.venv/bin/python` on macOS/Linux. You can also activate the venv first.

---

## 4. Check the dbt connection

```powershell
python scripts/dbt_cli.py debug
```
**Expected:** `Connection test: [OK connection ok]` and `All checks passed!`

---

## 5. Build and test everything (Deliverables 1 and 2)

```powershell
python scripts/dbt_cli.py build
```

`dbt build` loads the seed, builds every model, and runs all data tests and unit tests in dependency order.

**Expected final line:**
```
Done. PASS=73 WARN=8 ERROR=0 SKIP=0 NO-OP=1 REUSED=0 TOTAL=82
```

The **8 warnings are expected.** They are data-quality checks that surface known problems in the source data on purpose:

| Warning | Meaning |
|---|---|
| `source_not_null_crm_src_crm_tasks_opportunity_id` (2 rows) | Tasks T025, T026 have no opportunity, so they're excluded |
| `source_relationships_..._owner_id...` (1 row) | OPP-013's owner `E404` doesn't exist, so it's not eligible |
| `warn_unmapped_stage_names` (1 row) | Stage "Discovery" (OPP-019) isn't in the business mapping, so it's `unknown` |
| `not_null_fct_sales_pipeline_health_amount` (1 row) | OPP-010 has no amount; it counts as $0 in amount metrics |
| `warn_open_pipeline_outside_follow_up` (6 rows) | $567K of open deals fail an eligibility rule, so they never reach the follow-up queue |
| `warn_open_tasks_without_due_date` (1 row) | T014 (OPP-011) is open with no due date, so it can never be overdue |
| `warn_stage_events_with_same_timestamp` (1 row) | OPP-020 has two stage changes at the same time; the higher event id wins |
| `warn_skipped_pipeline_stages` (9 rows) | Stage jumps that skip a funnel stage, e.g. New → Negotiation |

**Key tests to look for in the output (all PASS):**
- `unique_fct_sales_pipeline_health_opportunity_id`, `not_null_..._opportunity_id`: grain
- `assert_mart_has_one_row_per_source_opportunity`: no fan-out, no dropped rows
- `accepted_values_..._pipeline_category__...`: only the 5 allowed categories
- `assert_flags_are_internally_consistent`: business-rule invariants
- `assert_golden_kpis_at_default_reporting_date`: KPIs equal independently calculated values
- `unit_test ... fct_stale_and_follow_up_boundaries`: 14 vs 15-day boundary and the fallback rule
- `unit_test ... fct_eligibility_rules`, `latest_stage_breaks_timestamp_ties...`, `task_activity_overdue_and_open_rules`

**Optional: look at the mart.**
```powershell
python -c "import duckdb; print(duckdb.connect('sales_pipeline.duckdb', read_only=True).sql('select opportunity_id, latest_stage, pipeline_category, is_eligible_active, is_stale, requires_follow_up, follow_up_reason from marts.fct_sales_pipeline_health order by 1'))"
```
Expected: 20 rows, one per opportunity.

---

## 6. Validate the semantic layer (Deliverable 3)

```powershell
python scripts/mf_cli.py validate-configs --show-all
```
**Expected:** every line ends in `(ERRORS: 0, FUTURE_ERRORS: 0, WARNINGS: 0)`. That covers the semantics of the manifest and the semantic models, dimensions, entities, measures and metrics against the warehouse.

> If you see `semantic_manifest.json not found`, run step 5 (or `python scripts/dbt_cli.py parse`) first.

---

## 7. Query the metrics

```powershell
python scripts/mf_cli.py query --metrics eligible_active_pipeline_amount,stale_pipeline_amount,stale_pipeline_rate,stale_opportunity_count,follow_up_required_pipeline_amount,excluded_open_pipeline_amount,excluded_open_pipeline_count
```
**Expected (reporting date 2026-08-20):**

| eligible_active_pipeline_amount | stale_pipeline_amount | stale_opportunity_count | stale_pipeline_rate | follow_up_required_pipeline_amount | excluded_open_pipeline_amount | excluded_open_pipeline_count |
|---|---|---|---|---|---|---|
| 1.07e+06 | 739000 | 6 | 0.690654 | 849000 | 567000 | 6 |

By team lead:
```powershell
python scripts/mf_cli.py query --metrics stale_pipeline_amount,stale_pipeline_rate,follow_up_required_pipeline_amount --group-by opportunity__team_lead --order opportunity__team_lead
```
**Expected:** Casey Nguyen 59000 / 0.349 / 169000 · Jordan Smith 345000 / 0.779 / 345000 · Morgan Lee 335000 / 0.731 / 335000.

---

## 8. Prove the dashboard uses the same definitions

```powershell
python scripts/reconcile_metrics.py
```
This queries every metric through MetricFlow, computes the same KPIs the way the dashboard does, and compares them overall and per team lead.

**Expected last line:** `RESULT: PASS (0 mismatches)` (40 checks).

---

## 9. Check the exposure (Deliverable 4)

```powershell
python scripts/dbt_cli.py ls --resource-type exposure
python scripts/dbt_cli.py ls --select +exposure:sales_pipeline_follow_up_dashboard --resource-type model
```
**Expected:** `exposure:sales_pipeline.sales_pipeline_follow_up_dashboard`, plus the upstream models the dashboard depends on (staging, intermediate, the mart).

**Optional: browse docs and lineage.**
```powershell
python scripts/dbt_cli.py docs generate
python scripts/dbt_cli.py docs serve --port 8080
```
Open http://localhost:8080 and look at the lineage graph from the sources, through the mart, to the exposure. Press Ctrl+C to stop.

---

## 10. Run the dashboard (Deliverable 5)

```powershell
python -m streamlit run dashboard/app.py
```
Open **http://localhost:8501**.

**Check:**
- The title bar shows *Data as of 20 Aug 2026*.
- KPI cards show **$1.07M · $739K · 69.1% · 6 · $849K**.
- Team-lead chart: Jordan Smith 77.9% stale, Morgan Lee 73.1%, Casey Nguyen 34.9%.
- Stage chart: Proposal is the biggest bar ($535K) and sits well above the 14-day line.
- Follow-up queue: 7 rows, $849,000 total, each with its reason tags.
- Observations: one **RISK** and one **ACTION**.
- Choosing a team lead in the slicer filters the KPIs, charts and queue.

Stop with Ctrl+C. The dashboard only opens short-lived read-only connections, so `dbt build` can run while it's open.

**Export to PNG and PDF** (with the dashboard running, in a second terminal):
```powershell
python scripts/capture_dashboard.py
```
Writes `docs/img/dashboard.png` and `docs/img/dashboard.pdf`. Without Google Chrome, run `python -m playwright install chromium` once first.

---

## 11. Optional: change the reporting date

All day counts are measured against the dbt var `reporting_date` (default `2026-08-20`).

```powershell
python scripts/dbt_cli.py build --vars "{reporting_date: '2026-08-21'}"
```
**Expected:** the build still passes. The golden test skips itself because it's pinned to 2026-08-20. Stale opportunities rise from **6 to 7**, because OPP-011 reaches 15 days in stage.

Rebuild with the default afterwards:
```powershell
python scripts/dbt_cli.py build
```

---

## 12. Acceptance checklist

| # | Deliverable | Check | Expected |
|---|---|---|---|
| 1 | dbt models | `dbt build` | `fct_sales_pipeline_health` built, 20 rows, one per opportunity |
| 2 | Tests and docs | `dbt build` | PASS=73, WARN=8 (known data issues), ERROR=0 |
| 3 | Semantic model and metrics | `mf validate-configs` | 0 errors, 0 warnings |
| 3 | Metric values | `mf query` | $1.07M · $739K · 69.1% · 6 · $849K |
| 4 | Exposure | `dbt ls --resource-type exposure` | `sales_pipeline_follow_up_dashboard` |
| 5 | Dashboard | `streamlit run dashboard/app.py` | Same numbers as `mf query`, a $567K data-gap panel, plus 2 observations |
| 5 | Same definitions | `reconcile_metrics.py` | `RESULT: PASS (0 mismatches)` |
| 6 | Validation evidence | `docs/validation/` | Saved output of every command |

---

## 13. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Access is denied` / `Permission denied` running `dbt.exe` | Application control blocks venv launchers | Use `python scripts/dbt_cli.py` and `python scripts/mf_cli.py` |
| `Exception found when parsing manifest … string pattern on a bytes-like object` | Windows console can't print MetricFlow's emoji | Set `PYTHONUTF8=1` (step 3) |
| `Could not find profile named 'sales_pipeline'` | dbt can't find `profiles.yml` | Set `DBT_PROFILES_DIR=.` and run from the project root |
| `IO Error: Could not set lock on file` | Another process holds DuckDB open for writing | Close other dbt runs or DuckDB sessions, then retry |
| `semantic_manifest.json not found` | `mf` ran before dbt | Run `python scripts/dbt_cli.py build` first |
| Dashboard says the table doesn't exist | dbt not built yet | Run step 5, then refresh the page |
| Port 8501 already in use | Another Streamlit app is running | Add `--server.port 8502` to the streamlit command |
| Blank PNG from the capture script | Dashboard not running | Start step 10 first, then run the capture script |
