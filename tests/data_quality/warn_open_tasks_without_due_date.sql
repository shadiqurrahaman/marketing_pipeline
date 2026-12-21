-- Data-gap signal (warn): open tasks with no due date can never become overdue,
-- so they never trigger follow-up on their own. Known: T014 (OPP-011).

{{ config(severity = 'warn') }}

select task_id, opportunity_id, task_status, created_at
from {{ ref('stg_crm__tasks') }}
where is_open
  and due_date is null
