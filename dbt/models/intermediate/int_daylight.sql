-- Descriptive only: sunrise and sunset by the local clock at each region's reference city, from the
-- Astronomical Almanac's low-precision solar position. Never an input to the model (ANALYSIS_PLAN.md).
{% set rad = '(acos(-1) / 180)' %}
with days as (
    select distinct
        load.region,
        load.local_date,
        region.clock_region,
        region.ref_latitude * {{ rad }} as latitude,
        region.ref_longitude as longitude,
        -- Days since noon UTC on 1 January 2000, taken near local noon.
        {{ dbt.datediff("cast('2000-01-01' as date)", 'load.local_date', 'day') }} + 0.3 as n
    from {{ ref('int_load_panel_region') }} as load
    inner join {{ ref('dim_region') }} as region on load.region = region.region
),

anomaly as (
    select *, (357.528 + 0.9856003 * n) * {{ rad }} as g from days
),

ecliptic as (
    select
        *,
        (280.460 + 0.9856474 * n + 1.915 * sin(g) + 0.020 * sin(2 * g)) * {{ rad }} as sun_longitude
    from anomaly
),

sun as (
    select
        *,
        asin(sin(23.439 * {{ rad }}) * sin(sun_longitude)) as declination,
        4 * (-1.915 * sin(g) - 0.020 * sin(2 * g) + 2.466 * sin(2 * sun_longitude) - 0.053 * sin(4 * sun_longitude))
            as equation_of_time_minutes
    from ecliptic
),

angles as (
    select
        *,
        -- 90.833 degrees from overhead: the sun's upper edge on the horizon, with refraction.
        acos(
            cos(90.833 * {{ rad }}) / (cos(latitude) * cos(declination)) - tan(latitude) * tan(declination)
        ) / {{ rad }} as hour_angle
    from sun
)

select
    angles.region,
    angles.local_date,
    (720 - 4 * (longitude + hour_angle) - equation_of_time_minutes) / 60
    + clock.utc_offset_hours as sunrise_local_hour,
    (720 - 4 * (longitude - hour_angle) - equation_of_time_minutes) / 60
    + clock.utc_offset_hours as sunset_local_hour
from angles
-- 18:00 UTC is daytime in all four provinces, after any clock change that date.
inner join {{ ref('dim_clock_rule') }} as clock
    on {{ clock_join('clock', 'angles.clock_region', dbt.dateadd('hour', 18, 'cast(angles.local_date as timestamp)')) }}
