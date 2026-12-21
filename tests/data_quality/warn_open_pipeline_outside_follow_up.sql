-- Data-gap signal (warn): open deals that fail an eligibility rule, so they never
-- reach the follow-up queue (owner missing/inactive/not eligible, or unknown stage).
-- Known at 2026-08-20: OPP-007, OPP-008, OPP-009, OPP-012, OPP-013, OPP-019 ($567K).

{{ config(severity = 'warn') }}

select opportunity_id, latest_stage, owner_id, owner_role, amount, excluded_open_pipeline_reason
from {{ ref('fct_sales_pipeline_health') }}
where is_excluded_open_pipeline
