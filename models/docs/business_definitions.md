{% docs reporting_date %}
The "as of" date that every day-count and flag is measured against. Controlled by
the dbt var `reporting_date` (default `2026-08-20`, the last activity date in the
candidate data). All day counts are whole calendar days: `reporting_date - event date`.
{% enddocs %}

{% docs pipeline_category %}
Business category derived from the opportunity's **latest stage** using the
`stage_pipeline_category` seed:

| Category | Stages |
|---|---|
| active | New, Qualified, Proposal, Negotiation |
| on_hold | On Hold |
| won | Closed Won |
| lost | Closed Lost |
| unknown | Any other stage, or no stage-history record |
{% enddocs %}

{% docs latest_stage %}
The stage of the most recent stage-history event. When two events share the same
`changed_at`, the event with the highest `stage_event_id` wins (deterministic tie-break).
Null when the opportunity has no stage history.
{% enddocs %}

{% docs is_eligible_active %}
True when the opportunity belongs in the active pipeline. **All** must be true:
not a test record; owner exists and is active; owner role is Sales Representative
or Sales Manager (var `eligible_owner_roles`); pipeline category is `active`.
{% enddocs %}

{% docs ineligibility_reason %}
The first eligibility rule an opportunity fails, checked in this order:
`test_record`, `owner_not_found`, `owner_inactive`, `owner_role_not_eligible`,
`pipeline_not_active`. Null when the opportunity is eligible.
{% enddocs %}

{% docs days_in_current_stage %}
Whole days between the date of the latest stage change and the reporting date.
{% enddocs %}

{% docs is_stale %}
True when the opportunity is eligible for the active pipeline **and** its latest
stage change was **more than 14 days** (var `stale_threshold_days`) before the
reporting date, i.e. `days_in_current_stage > 14`. Exactly 14 days is not stale.
{% enddocs %}

{% docs open_task %}
A task is open when `task_status` is not `Completed`.
{% enddocs %}

{% docs overdue_task %}
A task is overdue when it is open, has a non-null `due_date`, and `due_date` is
before the reporting date. A task due on the reporting date is not overdue.
{% enddocs %}

{% docs latest_task_activity_at %}
The timestamp used to judge follow-up recency: the latest `completed_at` of the
opportunity's completed tasks; if it has **no completed tasks**, the latest task
`created_at`. Null when the opportunity has no tasks.
{% enddocs %}

{% docs has_recent_follow_up %}
True when the latest task activity (see `latest_task_activity_at`) falls within the
last 14 days (var `recent_follow_up_window_days`), i.e. `0 <= days_since_last_task_activity <= 14`.
Note: an opportunity with an old completed task and a newer open task has **no**
recent follow-up, because the creation-date fallback applies only when there are
no completed tasks. Opportunities with no tasks have no recent follow-up.
{% enddocs %}

{% docs requires_follow_up %}
True when the opportunity is eligible for the active pipeline and **at least one**
is true: it is stale; it has one or more overdue tasks; it has no recent follow-up.
{% enddocs %}

{% docs follow_up_reason %}
Human-readable list of the conditions that triggered follow-up, separated by `; `:
`Stale in stage`, `Overdue tasks`, `No recent follow-up`. Null when no follow-up is required.
{% enddocs %}

{% docs follow_up_status %}
Single status for slicing: `requires_follow_up`, `on_track` (eligible, nothing to do),
or `not_eligible` (outside the active pipeline).
{% enddocs %}

{% docs is_excluded_open_pipeline %}
True for a real (non-test) opportunity in an open stage (pipeline category
`active` or `unknown`) that fails an eligibility rule. These deals are not in
the eligible pipeline, so they never reach the follow-up queue. On Hold, won and
lost deals are never flagged. This is a data-gap signal, not a follow-up rule.
{% enddocs %}

{% docs excluded_open_pipeline_reason %}
Why an open opportunity is outside the follow-up queue: `owner_not_found`,
`owner_inactive`, `owner_role_not_eligible`, or `unknown_stage` (stage not in the
governed mapping, or no stage history). Null when `is_excluded_open_pipeline` is false.
{% enddocs %}
