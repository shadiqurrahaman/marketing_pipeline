-- One row per opportunity that has at least one task: task counts and activity dates.
-- Tasks without an opportunity_id cannot be attributed and are excluded here
-- (flagged by a warn-level source test).

with tasks as (

    select * from {{ ref('stg_crm__tasks') }}
    where opportunity_id is not null

)

select
    opportunity_id,
    count(*)                                                        as task_count,
    count(case when is_open then 1 end)                             as open_task_count,
    count(case when is_open
                and due_date is not null
                and due_date < {{ reporting_date() }}
               then 1 end)                                          as overdue_task_count,
    count(case when is_completed then 1 end)                        as completed_task_count,
    max(case when is_completed then completed_at end)               as latest_completed_at,
    max(created_at)                                                 as latest_task_created_at
from tasks
group by opportunity_id
