# Sales Pipeline Follow-up Dashboard: dbt project and summary

This project builds a governed dbt dataset and semantic metrics that show Sales Operations team leads which **active opportunities need follow-up, and why**. A one-page dashboard sits on top of it.

![Dashboard](docs/img/dashboard.png)

**Deliverables:**
- dbt project (this folder)
- Dashboard: [docs/img/dashboard.png](docs/img/dashboard.png), [docs/img/dashboard.pdf](docs/img/dashboard.pdf), live app in [dashboard/app.py](dashboard/app.py)
- Validation logs: [docs/validation/](docs/validation/)
- **Install and check manual:** [docs/INSTALL_AND_CHECK.md](docs/INSTALL_AND_CHECK.md)
- **Presentation:** [docs/presentation/presentation.pdf](docs/presentation/presentation.pdf). To present in a browser, open [docs/presentation/index.html](docs/presentation/index.html) and use ← → to move and F for full screen.

---

## 1. How to run (Windows, no Docker)

**Stack:** dbt-core 1.12.8 + dbt-duckdb (DuckDB is a single local file, so there's no server) · MetricFlow 0.214 (`dbt-metricflow`) · Streamlit + Plotly.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
$env:DBT_PROFILES_DIR = "."          # profiles.yml is in the project root
$env:PYTHONUTF8 = "1"                # MetricFlow prints emoji; avoids cp1252 errors

.\.venv\Scripts\python scripts\dbt_cli.py build                  # seeds, models, tests, unit tests
.\.venv\Scripts\python scripts\mf_cli.py validate-configs        # semantic layer validation
.\.venv\Scripts\python scripts\reconcile_metrics.py              # dashboard == semantic metrics
.\.venv\Scripts\python -m streamlit run dashboard\app.py         # http://localhost:8501
.\.venv\Scripts\python scripts\capture_dashboard.py              # PNG + PDF (needs Chrome)
```

`scripts/dbt_cli.py` and `scripts/mf_cli.py` do exactly what `dbt` and `mf` do. They exist because application control on the build machine blocked the `.exe` launchers in `.venv\Scripts`. Where those launchers work, `dbt build` and `mf validate-configs` behave identically.

**Change the reporting date:** `scripts\dbt_cli.py build --vars '{"reporting_date": "2026-08-21"}'`

---

## 2. Model design and final grain

```
sources (CSV read in place)        staging (views)                      intermediate (views)               mart (table)
src_crm_opportunities ───────────► stg_crm__opportunities ───────────────────────────────────────────┐
src_sales_people ────────────────► stg_crm__sales_people ────────────────────────────────────────────┤
src_opportunity_stage_history ───► stg_crm__opportunity_stage_history ─► int_opportunity_latest_stage ├─► fct_sales_pipeline_health ─► semantic model + metrics ─► exposure (dashboard)
src_crm_tasks ───────────────────► stg_crm__tasks ─────────────────────► int_opportunity_task_activity┤
seed: stage_pipeline_category ───────────────────────────────────────────────────────────────────────┘
```

### Entity-relationship diagram

The four CRM sources, the stage-mapping seed, and the final mart (key columns only). The PNG version is in [docs/img/er_diagram.png](docs/img/er_diagram.png); the source is [docs/er_diagram.mmd](docs/er_diagram.mmd).

```mermaid
erDiagram
    SALES_PEOPLE |o--o{ CRM_OPPORTUNITIES : "owns (owner_id)"
    CRM_OPPORTUNITIES ||--o{ OPPORTUNITY_STAGE_HISTORY : "moves through"
    CRM_OPPORTUNITIES |o--o{ CRM_TASKS : "has"
    STAGE_PIPELINE_CATEGORY |o--o{ OPPORTUNITY_STAGE_HISTORY : "categorises (stage_name)"
    CRM_OPPORTUNITIES ||--|| FCT_SALES_PIPELINE_HEALTH : "exactly one row each"

    SALES_PEOPLE {
        string employee_id PK
        string employee_name
        string role
        string team_lead
        boolean is_active
    }
    CRM_OPPORTUNITIES {
        string opportunity_id PK
        string opportunity_name
        string owner_id FK
        decimal amount
        timestamp created_at
        boolean is_test_record
    }
    OPPORTUNITY_STAGE_HISTORY {
        int stage_event_id PK
        string opportunity_id FK
        string stage_name FK
        timestamp changed_at
    }
    CRM_TASKS {
        string task_id PK
        string opportunity_id FK "null for T025, T026"
        string task_status
        timestamp created_at
        date due_date
        timestamp completed_at
    }
    STAGE_PIPELINE_CATEGORY {
        string stage_name PK "seed"
        string pipeline_category
        int stage_sort_order
    }
    FCT_SALES_PIPELINE_HEALTH {
        string opportunity_id PK "grain: 1 row per opportunity"
        string owner_name
        string team_lead
        string latest_stage
        string pipeline_category
        decimal amount
        int days_in_current_stage
        boolean is_eligible_active
        boolean is_stale
        int open_task_count
        int overdue_task_count
        boolean has_recent_follow_up
        boolean requires_follow_up
        string follow_up_reason
        boolean is_excluded_open_pipeline
        date reporting_date
    }
```

| Relationship | Cardinality | What it means in this data |
|---|---|---|
| Sales people → opportunities | 0..1 owner : 0..many deals | Every deal should have an owner, but OPP-013's owner `E404` doesn't exist |
| Opportunities → stage history | 1 : 0..many | Each deal has a history of stage changes; the mart keeps only the latest |
| Opportunities → tasks | 0..1 : 0..many | A deal can have many tasks; T025 and T026 have no deal |
| Stage mapping (seed) → stage history | 0..1 : 0..many | Every stage should map to a pipeline category; "Discovery" doesn't |
| Opportunities → **mart** | **exactly 1 : 1** | **The grain: one mart row per opportunity, all 20** |

**How the grain is kept:** the mart starts from the opportunities table, and stage history and tasks are reduced to one row per opportunity first (latest stage; task roll-up). Every join is a left join on a unique key, so no row is added or dropped. `unique` + `not_null` on `opportunity_id`, plus `assert_mart_has_one_row_per_source_opportunity`, prove exactly one row per source opportunity.

| Layer | What it does |
|---|---|
| **Sources** | The four CSVs, read in place by DuckDB (`read_csv`, all text). Source tests cover keys and relationships. |
| **Staging** | Explicit type casts, trimming, booleans, plus `is_open` / `is_completed` on tasks. No business rules. |
| **Seed** `stage_pipeline_category` | The governed stage → pipeline category mapping. It's the only place that mapping lives. |
| `int_opportunity_latest_stage` | Latest stage per opportunity. Ties on `changed_at` go to the highest `stage_event_id`. |
| `int_opportunity_task_activity` | Per-opportunity task roll-up: open, overdue, completed, latest completion, latest creation. |
| **`fct_sales_pipeline_health`** | **One row per opportunity (all 20, eligible or not)**, so totals reconcile to the source. Every follow-up rule is applied here, once. |

**Business rules are defined once:**
- Thresholds are dbt vars: `reporting_date`, `stale_threshold_days`, `recent_follow_up_window_days`, `eligible_owner_roles`.
- The category mapping is a seed.
- Definitions are doc blocks ([models/docs/business_definitions.md](models/docs/business_definitions.md)), reused in every column description.
- The dashboard only reads flags computed by the mart.

Columns beyond the brief's minimum, added so the dashboard can explain *why*:
- `ineligibility_reason` (test_record / owner_not_found / owner_inactive / owner_role_not_eligible / pipeline_not_active)
- `follow_up_reason` (`Stale in stage; Overdue tasks; No recent follow-up`)
- `follow_up_status`
- `latest_task_activity_type`
- `reporting_date`

---

## 3. Semantic model and metrics

The semantic model uses the **dbt 1.12 (v2) semantic YAML**, declared on the model itself in [fct_sales_pipeline_health.yml](models/marts/fct_sales_pipeline_health.yml).

- **Primary entity:** `opportunity` (`opportunity_id`)
- **Default time dimension:** `reporting_date`. The mart is a point-in-time snapshot, so every metric is "as of" the reporting date. This stays correct if daily snapshots are added later. `created_date` is also available for cohort analysis.
- **Dimensions:**
  - team lead, owner name and role
  - owner active status
  - latest stage, pipeline category
  - eligibility and ineligibility reason
  - stale, overdue, recent follow-up
  - follow-up required, reason and status

| Metric | Type | Business meaning and filter |
|---|---|---|
| `eligible_active_pipeline_amount` | simple, sum(amount) | Value of the active pipeline that counts. Filter: `is_eligible_active` (not test; owner exists and is active; role Sales Representative/Manager; category active). |
| `stale_pipeline_amount` | simple, sum(amount) | Eligible value with > 14 days since the last stage change. Filter: `is_stale`. |
| `stale_opportunity_count` | simple, count distinct | Same filter as above, counted. |
| `stale_pipeline_rate` | ratio | `stale_pipeline_amount / eligible_active_pipeline_amount`. **Amount-based**, because Sales Ops prioritises by value at risk. |
| **`follow_up_required_pipeline_amount`** (chosen task metric) | simple, sum(amount) | Eligible value that is stale, OR has ≥ 1 overdue task, OR has no recent follow-up. Filter: `requires_follow_up`. |
| supporting: `eligible_active_opportunity_count`, `follow_up_required_opportunity_count`, `overdue_task_opportunity_count` | simple | Used in KPI card subtitles. |
| data gap: `excluded_open_pipeline_amount`, `excluded_open_pipeline_count` | simple | Real deals in an open stage (category active or unknown) that fail an eligibility rule, so they never reach the follow-up queue. Filter: `is_excluded_open_pipeline`. On Hold, won and lost are not counted. Shown in the dashboard's data-gap panel, broken down by `excluded_open_pipeline_reason`. |

**Exposure:** `sales_pipeline_follow_up_dashboard` (type dashboard, owner Sales Operations Analytics). It depends on the mart, the five required metrics and the two data-gap metrics ([_exposures.yml](models/marts/_exposures.yml)).

---

## 4. Results as of 2026-08-20 and observations

| Eligible active pipeline | Stale pipeline | Stale rate | Stale opps | Pipeline requiring follow-up |
|---|---|---|---|---|
| $1,070,000 (10 opps) | $739,000 | 69.1% | 6 | $849,000 (7 opps, 4 with overdue tasks) |

- **Pattern / risk: late-stage deals are stalling.**
  - Proposal and Negotiation hold $804K (75% of eligible pipeline), at an average of 32 days in stage.
  - The two largest deals, Wide World Importers ($300K, 51 days) and Fabrikam ($210K, 50 days), are both stale *and* have overdue tasks.
  - Separately, **$567K of open pipeline (6 opportunities) is invisible to the follow-up queue.** $435K (5 deals) sits with inactive, missing or non-quota owners, and $132K is in the unmapped "Discovery" stage. The dashboard's data-gap panel lists them.
- **Recommended action:** Sales Ops should reassign the 5 opportunities with ownership gaps to active Sales Representatives, and run a weekly late-stage deal review. In that review, every Proposal/Negotiation deal older than 14 days needs a next step with a due date, starting with the stale deals that have overdue tasks.

---

## 5. Validation performed

Full output is in [docs/validation/](docs/validation/). Every run starts from a clean `target/` and an empty DuckDB file.

| Command | Result |
|---|---|
| `dbt debug` | All checks passed |
| `dbt parse` | OK, no deprecation warnings |
| `dbt build` | **PASS=73 WARN=8 ERROR=0** (1 seed, 8 models, 68 data tests, 4 unit tests, 1 exposure) |
| `mf validate-configs --show-all` | Semantic + warehouse validation: **0 errors, 0 warnings** |
| `mf query --metrics …` (overall and by team lead) | Matches the table in section 4 |
| `python scripts/reconcile_metrics.py` | **PASS, 0 mismatches.** Dashboard KPIs equal the MetricFlow output overall and for each team lead (40 checks). |
| `dbt docs generate` | Catalog written |

**What the tests cover:**
- **Grain:** `unique` + `not_null` on `opportunity_id`, plus a singular test that the mart has exactly one row per source opportunity (no fan-out, nothing dropped).
- **Accepted values:**
  - `pipeline_category`
  - `follow_up_status`
  - `ineligibility_reason`
  - `latest_task_activity_type`
  - task status
  - seed categories
- **Business-rule invariants:**
  - stale ⇒ eligible
  - follow-up ⇒ eligible
  - eligible ⇒ category active
  - overdue ≤ open ≤ total
  - `requires_follow_up` equals its definition
  - a reason is present if and only if follow-up is required
- **Unit tests (dbt 1.8+):**
  - tie-break on equal timestamps
  - overdue rules (a null due date, or a due date equal to the reporting date, is not overdue)
  - orphan tasks excluded
  - each eligibility rule on its own, plus unknown stage and missing history
  - **14 vs 15-day stale boundary**
  - recent-follow-up window boundary (inclusive at 14 days)
  - the completed-task fallback rule
- **Golden test:** the mart's KPIs, follow-up opportunity list and data-gap opportunity list are checked against values calculated independently in plain Python from the raw CSVs.
- **Warn-level data-quality tests (the 8 warnings, all expected):**
  - 2 tasks without an opportunity (T025, T026)
  - owner `E404` not found (OPP-013)
  - unmapped stage "Discovery" (OPP-019)
  - blank amount (OPP-010)
  - 6 open deals outside the follow-up queue, $567K (`warn_open_pipeline_outside_follow_up`)
  - 1 open task with no due date, so it can never be overdue (T014, `warn_open_tasks_without_due_date`)
  - 1 pair of stage changes at the same timestamp (OPP-020, `warn_stage_events_with_same_timestamp`)
  - 9 stage jumps that skip a funnel stage, e.g. New → Negotiation (`warn_skipped_pipeline_stages`)
- **Date-order check (passes, 0 rows):** task completed or due before it was created, task status vs `completed_at` mismatch, task or stage change before the opportunity was created (`warn_task_and_stage_dates_out_of_order`).

---

## 6. Notable assumptions

1. **Reporting date = 2026-08-20.** This is the last activity date in the data, and it's a var. `current_date` would make everything stale. Results are sensitive to it: at 2026-08-21, stale goes from 6 to 7 and the rate from 69% to 79%.
2. **Day counts are whole calendar days** (`reporting_date − event date`). Stale means **> 14** (14 is not stale). Recent follow-up means **0–14 days inclusive**. Overdue means `due_date < reporting_date`.
3. **Recent follow-up uses the latest completion date.** It falls back to the latest task creation date **only when no task was ever completed**. So OPP-011, which has an old completed task and a newer open one, has *no* recent follow-up. An opportunity with no tasks has no recent follow-up.
4. **`latest_task_activity_at` follows the same rule**, so "days since last activity" always agrees with the flag.
5. **Ties on stage timestamp** go to the highest `stage_event_id` (OPP-020 → Negotiation).
6. **Missing or unknown data fails safe:**
   - An owner id with no employee record, or a missing `is_active` flag, makes the opportunity ineligible.
   - A missing test flag counts as not a test record.
   - "Discovery" is not in the business mapping, so it is `unknown` and not eligible, as the spec says.
7. **Null amount (OPP-010):** the opportunity stays eligible and counts in opportunity counts, but adds $0 to amount metrics. It is shown as "(Blank)".
8. **Stale pipeline rate is amount-based.** The count-based rate (60%) can be derived from the count metrics.
9. **Orphan tasks** (no `opportunity_id`) can't be attributed to an opportunity, so they are excluded and flagged by a warn-level test.
10. **Timestamps are treated as one local timezone**, because none is given.

## 7. Limitations and recommended follow-up

- **Current state only.** Role, active status and team lead have no history, so the mart is not a historical reconstruction. Recommendation: dbt snapshots of sales people, plus a daily snapshot of the mart, to trend stale rate over time. `reporting_date` is already the default time dimension, ready for that.
- **Team lead is a free-text name with no key.** Recommendation: add `team_lead_id` in the CRM.
- **Confirm with Sales Ops:**
  - whether "Discovery" should map to `active` ($132K currently excluded)
  - whether On Hold deals need their own follow-up rule
  - whether the 14-day thresholds should vary by stage
- **Data-quality fixes at source:** owner `E404`, orphan tasks, the missing amount, inactive owners holding open deals, and open tasks with no due date.
- **Dashboard serving.** The dashboard reads the mart with the same filters as the semantic metrics (proved by `reconcile_metrics.py`) instead of querying the Semantic Layer API. In dbt Cloud it could query the Semantic Layer directly.
- **Production setup:** add CI (`dbt build` + `mf validate-configs` on every PR) and schedule the build daily.

### Two open questions for Sales Ops

The data can't answer these two questions; the business has to decide. I followed the brief as written and flagged both.

**1. Should Account Executives count as eligible owners?**
- The brief allows only Sales Representatives and Sales Managers to own eligible deals.
- OPP-009, Woodgrove migration ($175K, Proposal), is owned by an active **Account Executive**, so it is excluded and never reaches the follow-up queue.
- In most sales teams Account Executives carry quota, so this may be an oversight in the rule rather than a deliberate choice.
- **If yes:** add the role to `eligible_owner_roles` in `dbt_project.yml`. **If no:** reassign the deal to an eligible owner.

**2. Are the 9 skipped stages normal practice, or is stage history missing?**
- The funnel is New → Qualified → Proposal → Negotiation, but there are 9 changes that skip a step, e.g. OPP-003 goes New → Negotiation (`warn_skipped_pipeline_stages`).
- **If normal practice:** reps move a deal straight to its real stage, and nothing needs to change.
- **If history is missing:** the CRM is not recording every change. Current numbers are not affected, because staleness only uses the latest stage change. But stage-duration and conversion analysis couldn't be trusted.

---

## Project structure

```
dbt_project.yml, profiles.yml, requirements.txt
sales_pipeline_candidate_data/   source CSVs (copied unchanged)
seeds/                           stage_pipeline_category (governed mapping)
macros/                          reporting_date(), generate_schema_name
models/staging/                  sources + stg_ models
models/intermediate/             int_ models + unit tests
models/marts/                    fct_sales_pipeline_health (+ semantic model, metrics, unit tests), exposure
models/utilities/                metricflow_time_spine
models/docs/                     business definition doc blocks
tests/business_logic/            grain, invariants, golden KPI tests
tests/data_quality/              warn-level data-quality checks
dashboard/                       Streamlit app (Power BI style) + metrics.py
scripts/                         dbt/mf wrappers, reconcile_metrics.py, capture_dashboard.py, render_presentation.py, render_er_diagram.py
docs/INSTALL_AND_CHECK.md        step-by-step install and verification manual
docs/presentation/               slide deck (index.html + presentation.pdf)
docs/er_diagram.mmd              ER diagram source (Mermaid)
docs/img, docs/validation        dashboard screenshot/PDF, ER diagram PNG, command outputs
```
