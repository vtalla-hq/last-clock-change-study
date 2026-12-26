-- The regression input in ANALYSIS_PLAN.md: one row per region, local date and local hour.
-- Date zero is left out, as the plan says. No other clock change falls inside a window.
with price as (
    select
        region, hour_start_utc, price_cad_mwh,
        row_number() over (partition by region, hour_start_utc order by fetched_at_utc desc, raw_path desc) as recency
    from {{ ref('stg_price') }}
),

windowed as (
    select
        load.*,
        change.event_year,
        change.january_31,
        {{ dbt.datediff('change.date_zero', 'load.local_date', 'day') }} as days_from_change
    from {{ ref('int_load_panel_region') }} as load
    inner join {{ ref('int_clock_change_date') }} as change
        on load.local_date >= {{ dbt.dateadd('day', -56, 'change.date_zero') }}
        and load.local_date < change.spring_change_date
        and load.local_date <> change.date_zero
    -- Quebec's data starts in January 2019, so its 2018 season would have an "after" and no "before".
    where not (load.region = 'QC' and change.event_year < 2019)
)

select
    windowed.region,
    region.panel_role,
    cast(windowed.event_year as integer) as year,
    windowed.local_date,
    cast(windowed.days_from_change as integer) as days_from_change,
    case
        when windowed.days_from_change < -28 then 'pre_check'
        when windowed.days_from_change < 0 then 'before'
        when windowed.days_from_change <= 28 then 'after_primary'
        when windowed.local_date <= windowed.january_31 then 'after_to_january'
        else 'after_to_march'
    end as plan_window,
    windowed.days_from_change > 0 as is_after,
    region.panel_role = 'treated' as is_treated_province,
    windowed.local_hour,
    windowed.hour_start_utc,
    windowed.load_mw,
    weather.temp_c,
    weather.heating_degrees_24h,
    weather.cooling_degrees_24h,
    holiday.holiday_date is not null as is_holiday,
    cast({{ weekday('windowed.local_date') }} as integer) as weekday,
    price.price_cad_mwh,
    cast(daylight.sunrise_local_hour as double) as descriptive_sunrise_local_hour,
    cast(daylight.sunset_local_hour as double) as descriptive_sunset_local_hour
from windowed
inner join {{ ref('dim_region') }} as region on windowed.region = region.region
left join {{ ref('dim_weather') }} as weather
    on region.province = weather.region and windowed.hour_start_utc = weather.hour_utc
left join {{ ref('holiday') }} as holiday
    on region.province = holiday.province and windowed.local_date = cast(holiday.holiday_date as date)
left join price
    on region.province = price.region and windowed.hour_start_utc = price.hour_start_utc and price.recency = 1
left join {{ ref('int_daylight') }} as daylight
    on windowed.region = daylight.region and windowed.local_date = daylight.local_date
