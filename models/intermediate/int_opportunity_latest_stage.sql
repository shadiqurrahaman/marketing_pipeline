-- One row per opportunity that has stage history: its latest stage.
-- Tie-break: when two events share changed_at, the highest stage_event_id wins
-- (e.g. OPP-020 Proposal and Negotiation at the same timestamp -> Negotiation).

with stage_history as (

    select * from {{ ref('stg_crm__opportunity_stage_history') }}

),

ranked as (

    select
        opportunity_id,
        stage_event_id,
        stage_name,
        changed_at,
        count(*) over (partition by opportunity_id) as stage_change_count,
        row_number() over (
            partition by opportunity_id
            order by changed_at desc, stage_event_id desc
        ) as recency_rank
    from stage_history

)

select
    opportunity_id,
    stage_name          as latest_stage,
    changed_at          as latest_stage_changed_at,
    stage_event_id      as latest_stage_event_id,
    stage_change_count
from ranked
where recency_rank = 1
