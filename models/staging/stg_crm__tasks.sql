with source as (

    select * from {{ source('crm', 'src_crm_tasks') }}

)

select
    trim(task_id)                                           as task_id,
    nullif(trim(opportunity_id), '')                        as opportunity_id,
    trim(task_status)                                       as task_status,
    cast(created_at as timestamp)                           as created_at,
    cast(nullif(trim(due_date), '') as date)                as due_date,
    cast(nullif(trim(completed_at), '') as timestamp)       as completed_at,
    -- Business definition: a task is open when task_status is not Completed.
    coalesce(trim(task_status), '') = 'Completed'           as is_completed,
    coalesce(trim(task_status), '') <> 'Completed'          as is_open
from source
