-- Data-quality signal (warn): day counts are negative when a stage change or task
-- activity happens after the reporting date (e.g. reporting_date set to the past).
-- The mart is a current-state view evaluated at reporting_date, not a historical
-- reconstruction, so such rows should be investigated.

{{ config(severity = 'warn') }}

select opportunity_id, days_in_current_stage, days_since_last_task_activity
from {{ ref('fct_sales_pipeline_health') }}
where days_in_current_stage < 0
   or days_since_last_task_activity < 0
