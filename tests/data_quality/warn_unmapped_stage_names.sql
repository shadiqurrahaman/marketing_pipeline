-- Data-quality signal (warn): stage names in the CRM that are not in the governed
-- stage -> pipeline category mapping. These opportunities fall into `unknown`
-- and are excluded from the active pipeline. Known: "Discovery" (OPP-019).

{{ config(severity = 'warn') }}

select distinct
    history.stage_name,
    history.opportunity_id
from {{ ref('stg_crm__opportunity_stage_history') }} as history
left join {{ ref('stage_pipeline_category') }} as mapping
    on history.stage_name = mapping.stage_name
where mapping.stage_name is null
