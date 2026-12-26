-- Reference times from the astral 3.2 package, in local clock hours; two minutes allowed.
with reference as (
    select 'BC' as region, cast('2025-10-31' as date) as local_date, 7.997 as sunrise, 17.859 as sunset
    union all select 'BC', cast('2025-11-10' as date), 7.266, 16.604
    union all select 'BC', cast('2026-11-02' as date), 8.044, 17.811
    union all select 'AB', cast('2026-11-02' as date), 8.517, 18.131
    union all select 'ON_EX_NW', cast('2026-11-02' as date), 6.916, 17.110
)

select reference.region, reference.local_date, daylight.sunrise_local_hour, daylight.sunset_local_hour
from reference
left join {{ ref('int_daylight') }} as daylight
    on reference.region = daylight.region and reference.local_date = daylight.local_date
where daylight.region is null
    or abs(daylight.sunrise_local_hour - reference.sunrise) > 0.034
    or abs(daylight.sunset_local_hour - reference.sunset) > 0.034
