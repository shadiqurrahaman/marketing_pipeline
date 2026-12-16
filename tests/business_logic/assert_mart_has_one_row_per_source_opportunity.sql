-- Grain check: the mart has exactly one row for every source opportunity
-- (no fan-out from joins, no opportunity dropped by joins).
-- Returns any opportunity that is missing from either side or duplicated.

with source_opportunities as (

    select opportunity_id from {{ ref('stg_crm__opportunities') }}

),

mart as (

    select opportunity_id, count(*) as row_count
    from {{ ref('fct_sales_pipeline_health') }}
    group by opportunity_id

)

select
    coalesce(source_opportunities.opportunity_id, mart.opportunity_id) as opportunity_id,
    mart.row_count
from source_opportunities
full outer join mart
    on source_opportunities.opportunity_id = mart.opportunity_id
where mart.opportunity_id is null
   or source_opportunities.opportunity_id is null
   or mart.row_count <> 1
