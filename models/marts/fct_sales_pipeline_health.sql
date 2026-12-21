-- Grain: one row per opportunity (every opportunity in the CRM, eligible or not).
-- All follow-up business rules are applied here, once. Thresholds come from vars
-- in dbt_project.yml; the stage -> category mapping comes from the seed.

{%- set stale_threshold_days = var('stale_threshold_days') %}
{%- set recent_window_days = var('recent_follow_up_window_days') %}
{%- set eligible_roles = var('eligible_owner_roles') %}

with opportunities as (

    select * from {{ ref('stg_crm__opportunities') }}

),

sales_people as (

    select * from {{ ref('stg_crm__sales_people') }}

),

latest_stage as (

    select * from {{ ref('int_opportunity_latest_stage') }}

),

stage_categories as (

    select * from {{ ref('stage_pipeline_category') }}

),

task_activity as (

    select * from {{ ref('int_opportunity_task_activity') }}

),

joined as (

    select
        opportunities.opportunity_id,
        opportunities.opportunity_name,
        opportunities.owner_id,
        sales_people.employee_name                                  as owner_name,
        sales_people.role                                           as owner_role,
        sales_people.is_active                                      as is_owner_active,
        sales_people.team_lead,
        sales_people.employee_id is not null                        as is_owner_found,

        latest_stage.latest_stage,
        coalesce(stage_categories.pipeline_category, 'unknown')     as pipeline_category,
        stage_categories.stage_sort_order,
        opportunities.amount,
        opportunities.created_at,
        opportunities.created_date,
        opportunities.is_test_record,

        latest_stage.latest_stage_changed_at,
        date_diff(
            'day',
            cast(latest_stage.latest_stage_changed_at as date),
            {{ reporting_date() }}
        )                                                           as days_in_current_stage,

        coalesce(task_activity.task_count, 0)                       as task_count,
        coalesce(task_activity.open_task_count, 0)                  as open_task_count,
        coalesce(task_activity.overdue_task_count, 0)               as overdue_task_count,
        -- Recency basis: latest completion; fall back to latest task creation
        -- ONLY when the opportunity has no completed tasks.
        coalesce(
            task_activity.latest_completed_at,
            task_activity.latest_task_created_at
        )                                                           as latest_task_activity_at,
        case
            when task_activity.latest_completed_at is not null then 'task_completed'
            when task_activity.latest_task_created_at is not null then 'task_created'
            else 'no_tasks'
        end                                                         as latest_task_activity_type,

        {{ reporting_date() }}                                      as reporting_date

    from opportunities
    left join sales_people
        on opportunities.owner_id = sales_people.employee_id
    left join latest_stage
        on opportunities.opportunity_id = latest_stage.opportunity_id
    left join stage_categories
        on latest_stage.latest_stage = stage_categories.stage_name
    left join task_activity
        on opportunities.opportunity_id = task_activity.opportunity_id

),

eligibility as (

    select
        *,
        case
            when is_test_record                                     then 'test_record'
            when not is_owner_found                                 then 'owner_not_found'
            when not is_owner_active                                then 'owner_inactive'
            when owner_role not in (
                {%- for role in eligible_roles %}
                '{{ role }}'{{ "," if not loop.last }}
                {%- endfor %}
            ) or owner_role is null                                 then 'owner_role_not_eligible'
            when pipeline_category <> 'active'                      then 'pipeline_not_active'
        end                                                         as ineligibility_reason,
        date_diff(
            'day',
            cast(latest_task_activity_at as date),
            reporting_date
        )                                                           as days_since_last_task_activity
    from joined

),

flags as (

    select
        *,
        ineligibility_reason is null                                as is_eligible_active,
        ineligibility_reason is null
            and coalesce(days_in_current_stage > {{ stale_threshold_days }}, false)
                                                                    as is_stale,
        coalesce(
            days_since_last_task_activity between 0 and {{ recent_window_days }},
            false
        )                                                           as has_recent_follow_up,
        overdue_task_count > 0                                      as has_overdue_tasks
    from eligibility

),

follow_up as (

    select
        *,
        is_eligible_active
            and (is_stale or has_overdue_tasks or not has_recent_follow_up)
                                                                    as requires_follow_up
    from flags

),

-- Open pipeline outside the follow-up queue: real (non-test) deals in an open
-- stage that fail an eligibility rule, so nobody is prompted to chase them.
-- On Hold, Closed Won and Closed Lost are excluded on purpose (not open work).
excluded_open_pipeline as (

    select
        *,
        case
            when not is_test_record
                and not is_eligible_active
                and pipeline_category in ('active', 'unknown')
            then case
                when ineligibility_reason = 'pipeline_not_active' then 'unknown_stage'
                else ineligibility_reason
            end
        end                                                         as excluded_open_pipeline_reason
    from follow_up

)

select
    -- identifiers
    opportunity_id,
    opportunity_name,

    -- ownership
    owner_id,
    owner_name,
    owner_role,
    is_owner_active,
    team_lead,

    -- stage and value
    latest_stage,
    pipeline_category,
    stage_sort_order,
    amount,
    created_at,
    created_date,
    is_test_record,
    latest_stage_changed_at,
    days_in_current_stage,

    -- eligibility and staleness
    is_eligible_active,
    ineligibility_reason,
    is_stale,

    -- task activity
    task_count,
    open_task_count,
    overdue_task_count,
    has_overdue_tasks,
    latest_task_activity_at,
    latest_task_activity_type,
    days_since_last_task_activity,
    has_recent_follow_up,

    -- follow-up outcome
    requires_follow_up,
    case
        when requires_follow_up then concat_ws('; ',
            case when is_stale then 'Stale in stage' end,
            case when has_overdue_tasks then 'Overdue tasks' end,
            case when not has_recent_follow_up then 'No recent follow-up' end
        )
    end                                                             as follow_up_reason,
    case
        when not is_eligible_active then 'not_eligible'
        when requires_follow_up then 'requires_follow_up'
        else 'on_track'
    end                                                             as follow_up_status,

    -- open pipeline outside the follow-up queue (data gap)
    excluded_open_pipeline_reason is not null                       as is_excluded_open_pipeline,
    excluded_open_pipeline_reason,

    reporting_date

from excluded_open_pipeline
