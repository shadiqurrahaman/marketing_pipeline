-- Data-gap signal (warn): two stage changes for one opportunity at the same
-- timestamp make the latest stage ambiguous. The model breaks the tie on the
-- highest stage_event_id. Known: OPP-020 (Proposal and Negotiation at 2026-08-04 09:30).

{{ config(severity = 'warn') }}

select
    opportunity_id,
    changed_at,
    string_agg(stage_name, ', ' order by stage_event_id) as stage_names
from {{ ref('stg_crm__opportunity_stage_history') }}
group by opportunity_id, changed_at
having count(*) > 1
