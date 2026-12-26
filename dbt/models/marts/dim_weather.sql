-- Province-hour weather: station readings weighted by the 2021 population of their metro area.
with latest as (
    select
        *,
        row_number() over (partition by station, hour_utc order by fetched_at_utc desc, climate_id desc, raw_path desc) as recency
    from {{ ref('stg_weather') }}
),

province_hour as (
    select
        station.province,
        latest.hour_utc,
        count(latest.temp_c) as station_count,
        sum(case when latest.temp_c is not null then station.population_2021 end) as population_reporting,
        sum(latest.temp_c * station.population_2021) as temp_sum,
        sum(latest.dew_point_c * station.population_2021) as dew_sum,
        sum(case when latest.dew_point_c is not null then station.population_2021 end) as dew_population
    from latest
    inner join {{ ref('weather_station') }} as station on latest.station = station.station
    where latest.recency = 1
    group by station.province, latest.hour_utc
),

total as (
    select province, sum(population_2021) as population from {{ ref('weather_station') }} group by province
),

weighted as (
    select
        province_hour.province as region,
        province_hour.hour_utc,
        cast(province_hour.station_count as integer) as station_count,
        coalesce(province_hour.population_reporting, 0) * 1.0 / total.population as weight_coverage,
        -- Below 40% of the weight, the average says more about which station is missing.
        case when province_hour.population_reporting >= 0.4 * total.population
            then province_hour.temp_sum / province_hour.population_reporting end as temp_c,
        case when province_hour.dew_population >= 0.4 * total.population
            then province_hour.dew_sum / province_hour.dew_population end as dew_point_c
    from province_hour
    inner join total on province_hour.province = total.province
),

-- A trailing window of real hours, so the clock change can't alter which hours are averaged.
rolling as (
    select
        *,
        count(temp_c) over last_24h as hours_observed_24h,
        avg(greatest({{ var('degree_base_c') }} - temp_c, 0)) over last_24h as heating_24h,
        avg(greatest(temp_c - {{ var('degree_base_c') }}, 0)) over last_24h as cooling_24h
    from weighted
    window last_24h as (
        partition by region order by hour_utc
        range between interval '23 hours' preceding and current row
    )
)

select
    region,
    hour_utc,
    cast(temp_c as double) as temp_c,
    cast(dew_point_c as double) as dew_point_c,
    station_count,
    cast(weight_coverage as double) as weight_coverage,
    cast(hours_observed_24h as integer) as hours_observed_24h,
    cast(case when hours_observed_24h >= 18 then heating_24h end as double) as heating_degrees_24h,
    cast(case when hours_observed_24h >= 18 then cooling_24h end as double) as cooling_degrees_24h
from rolling
