-- Dates from ANALYSIS_PLAN.md and past calendars, against the calculated ones.
with known as (
    select 2007 as event_year, cast('2007-11-04' as date) as date_zero, cast('2008-03-09' as date) as spring
    union all select 2015, cast('2015-11-01' as date), cast('2016-03-13' as date)
    union all select 2025, cast('2025-11-02' as date), cast('2026-03-08' as date)
    union all select 2026, cast('2026-11-01' as date), cast('2027-03-14' as date)
)

select known.event_year
from known
left join {{ ref('int_clock_change_date') }} as calculated on known.event_year = calculated.event_year
where calculated.event_year is null
    or calculated.date_zero <> known.date_zero
    or calculated.spring_change_date <> known.spring
