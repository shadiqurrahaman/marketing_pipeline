-- Golden reconciliation test.
-- Expected values were calculated independently (hand-written Python over the raw
-- CSVs, not dbt) for reporting_date = 2026-08-20. The test only runs for that date.

{% if var('reporting_date') == '2026-08-20' %}

with actual as (

    select
        sum(case when is_eligible_active then amount else 0 end)        as eligible_active_pipeline_amount,
        count(case when is_eligible_active then 1 end)                  as eligible_active_opportunity_count,
        sum(case when is_stale then amount else 0 end)                  as stale_pipeline_amount,
        count(case when is_stale then 1 end)                            as stale_opportunity_count,
        sum(case when requires_follow_up then amount else 0 end)        as follow_up_required_pipeline_amount,
        count(case when requires_follow_up then 1 end)                  as follow_up_required_opportunity_count,
        string_agg(case when requires_follow_up then opportunity_id end, ',' order by opportunity_id)
                                                                        as follow_up_opportunity_ids,
        sum(case when is_excluded_open_pipeline then amount else 0 end) as excluded_open_pipeline_amount,
        string_agg(case when is_excluded_open_pipeline then opportunity_id end, ',' order by opportunity_id)
                                                                        as excluded_open_pipeline_ids
    from {{ ref('fct_sales_pipeline_health') }}

),

expected as (

    select
        1070000                                             as eligible_active_pipeline_amount,
        10                                                  as eligible_active_opportunity_count,
        739000                                              as stale_pipeline_amount,
        6                                                   as stale_opportunity_count,
        849000                                              as follow_up_required_pipeline_amount,
        7                                                   as follow_up_required_opportunity_count,
        'OPP-001,OPP-003,OPP-004,OPP-006,OPP-010,OPP-011,OPP-020' as follow_up_opportunity_ids,
        567000                                              as excluded_open_pipeline_amount,
        'OPP-007,OPP-008,OPP-009,OPP-012,OPP-013,OPP-019'   as excluded_open_pipeline_ids

)

select actual.*, 'actual' as side from actual
where not exists (
    select 1 from expected
    where expected.eligible_active_pipeline_amount      = actual.eligible_active_pipeline_amount
      and expected.eligible_active_opportunity_count    = actual.eligible_active_opportunity_count
      and expected.stale_pipeline_amount                = actual.stale_pipeline_amount
      and expected.stale_opportunity_count              = actual.stale_opportunity_count
      and expected.follow_up_required_pipeline_amount   = actual.follow_up_required_pipeline_amount
      and expected.follow_up_required_opportunity_count = actual.follow_up_required_opportunity_count
      and expected.follow_up_opportunity_ids            = actual.follow_up_opportunity_ids
      and expected.excluded_open_pipeline_amount        = actual.excluded_open_pipeline_amount
      and expected.excluded_open_pipeline_ids           = actual.excluded_open_pipeline_ids
)

{% else %}

-- Not the golden reporting date: nothing to compare.
select 1 as skipped where false

{% endif %}
