-- Data-gap signal (warn): consecutive stage changes inside the active funnel
-- (New -> Qualified -> Proposal -> Negotiation) that jump over a stage, e.g.
-- New -> Negotiation. Either stages are skipped in practice or history is
-- incomplete; confirm with Sales Ops. Jumps to On Hold or Closed are not flagged.

{{ config(severity = 'warn') }}

with history as (

    select
        history.opportunity_id,
        history.stage_name,
        history.changed_at,
        mapping.pipeline_category,
        mapping.stage_sort_order,
        lag(history.stage_name) over w          as previous_stage,
        lag(mapping.pipeline_category) over w   as previous_category,
        lag(mapping.stage_sort_order) over w    as previous_sort_order
    from {{ ref('stg_crm__opportunity_stage_history') }} as history
    left join {{ ref('stage_pipeline_category') }} as mapping
        on history.stage_name = mapping.stage_name
    window w as (partition by history.opportunity_id order by history.changed_at, history.stage_event_id)

)

select opportunity_id, previous_stage, stage_name, changed_at
from history
where pipeline_category = 'active'
  and previous_category = 'active'
  and stage_sort_order > previous_sort_order + 1
