-- One row per region and hour: the best source's latest version, with its local clock time.
with ranked as (
    select
        version.*,
        row_number() over (
            partition by version.region, version.hour_start_utc
            order by coalesce(source.priority, 99), version.source, version.version_number desc
        ) as choice
    from {{ ref('int_load_version') }} as version
    left join {{ ref('load_source') }} as source on version.source = source.source
),

-- Left joins, so a region or hour without a clock rule fails a test instead of vanishing.
localised as (
    select
        ranked.*,
        clock.utc_offset_hours,
        {{ to_local('ranked.hour_start_utc', 'clock') }} as hour_start_local
    from ranked
    left join {{ ref('dim_region') }} as region on ranked.region = region.region
    left join {{ ref('dim_clock_rule') }} as clock
        on {{ clock_join('clock', 'region.clock_region', 'ranked.hour_start_utc') }}
    where ranked.choice = 1
)

select
    region,
    hour_start_utc,
    cast(hour_start_local as date) as local_date,
    cast(extract(hour from hour_start_local) as integer) as local_hour,
    utc_offset_hours,
    load_mw,
    source,
    cast(version_count as integer) as version_count,
    fetched_at_utc as version_fetched_at_utc,
    raw_path,
    raw_sha256
from localised
