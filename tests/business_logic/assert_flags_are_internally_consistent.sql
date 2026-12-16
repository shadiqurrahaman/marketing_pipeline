-- Business-rule invariants. Any returned row breaks a rule.

select
    opportunity_id,
    case
        when is_stale and not is_eligible_active
            then 'stale but not eligible'
        when requires_follow_up and not is_eligible_active
            then 'requires follow-up but not eligible'
        when is_eligible_active and pipeline_category <> 'active'
            then 'eligible but pipeline category not active'
        when overdue_task_count > open_task_count
            then 'more overdue tasks than open tasks'
        when open_task_count > task_count
            then 'more open tasks than tasks'
        when requires_follow_up <> (is_eligible_active and (is_stale or has_overdue_tasks or not has_recent_follow_up))
            then 'requires_follow_up does not match its definition'
        when requires_follow_up and follow_up_reason is null
            then 'requires follow-up without a reason'
        when not requires_follow_up and follow_up_reason is not null
            then 'reason present but follow-up not required'
        when is_eligible_active <> (ineligibility_reason is null)
            then 'eligibility flag and reason disagree'
    end as failed_rule
from {{ ref('fct_sales_pipeline_health') }}
where failed_rule is not null
