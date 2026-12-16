with source as (

    select * from {{ source('crm', 'src_sales_people') }}

)

select
    trim(employee_id)                                   as employee_id,
    trim(employee_name)                                 as employee_name,
    trim(role)                                          as role,
    nullif(trim(team_lead), '')                         as team_lead,
    -- A missing flag is treated as "not active" (fails safe for eligibility).
    coalesce(lower(trim(is_active)) = 'true', false)    as is_active
from source
