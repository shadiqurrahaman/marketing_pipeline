with source as (

    select * from {{ source('crm', 'src_crm_opportunities') }}

)

select
    trim(opportunity_id)                                    as opportunity_id,
    trim(opportunity_name)                                  as opportunity_name,
    nullif(trim(owner_id), '')                              as owner_id,
    cast(nullif(trim(amount), '') as decimal(18, 2))        as amount,
    cast(created_at as timestamp)                           as created_at,
    cast(cast(created_at as timestamp) as date)             as created_date,
    -- A missing flag is treated as "not a test record".
    coalesce(lower(trim(is_test_record)) = 'true', false)   as is_test_record
from source
