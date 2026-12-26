-- Date zero for each year, and where that year's study window stops.
with years as (
    select n as event_year from ({{ numbers(2028) }}) as numbered where n >= 2007
),

anchors as (
    select
        event_year,
        cast(cast(event_year as varchar) || '-11-01' as date) as november_1,
        cast(cast(event_year + 1 as varchar) || '-03-08' as date) as march_8,
        cast(cast(event_year + 1 as varchar) || '-01-31' as date) as january_31
    from years
)

select
    event_year,
    {{ first_sunday_on_or_after('november_1') }} as date_zero,
    {{ first_sunday_on_or_after('march_8') }} as spring_change_date,
    january_31
from anchors
