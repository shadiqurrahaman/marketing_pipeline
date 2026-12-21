-- Data-gap signal (warn): timestamps that contradict each other, or a task status
-- that disagrees with its completion date. Any row means the day counts that
-- drive stale / overdue / recent follow-up may be wrong for that opportunity.

{{ config(severity = 'warn') }}

with opportunities as (

    select opportunity_id, created_at from {{ ref('stg_crm__opportunities') }}

),

task_checks as (

    select
        tasks.opportunity_id,
        tasks.task_id as record_id,
        case
            when tasks.completed_at < tasks.created_at
                then 'task completed before it was created'
            when tasks.due_date < cast(tasks.created_at as date)
                then 'task due before it was created'
            when tasks.is_completed and tasks.completed_at is null
                then 'task Completed without completed_at'
            when tasks.is_open and tasks.completed_at is not null
                then 'open task has completed_at'
            when tasks.created_at < opportunities.created_at
                then 'task created before the opportunity'
        end as issue
    from {{ ref('stg_crm__tasks') }} as tasks
    left join opportunities
        on tasks.opportunity_id = opportunities.opportunity_id

),

stage_checks as (

    select
        history.opportunity_id,
        cast(history.stage_event_id as varchar) as record_id,
        'stage change before the opportunity was created' as issue
    from {{ ref('stg_crm__opportunity_stage_history') }} as history
    inner join opportunities
        on history.opportunity_id = opportunities.opportunity_id
    where history.changed_at < opportunities.created_at

)

select * from task_checks where issue is not null
union all
select * from stage_checks
