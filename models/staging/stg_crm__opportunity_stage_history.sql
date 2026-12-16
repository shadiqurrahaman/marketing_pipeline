with source as (

    select * from {{ source('crm', 'src_opportunity_stage_history') }}

)

select
    cast(stage_event_id as integer)     as stage_event_id,
    trim(opportunity_id)                as opportunity_id,
    trim(stage_name)                    as stage_name,
    cast(changed_at as timestamp)       as changed_at
from source
