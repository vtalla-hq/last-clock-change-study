-- The label printed in the file has to agree with the UTC hour the parser gave it. This is the
-- test that catches a source shifted by an hour, which would otherwise look like a real effect.
{% set label = "replace(load.local_label, '*', '')" %}
with timed as (
    select
        load.source,
        load.region,
        load.hour_start_utc,
        load.local_label,
        source.label_clock,
        case
            when source.label_clock = 'local_hour_ending' then
                cast(substring(load.local_label, 7, 4) || '-' || substring(load.local_label, 1, 2)
                    || '-' || substring(load.local_label, 4, 2) as date)
            else cast(replace(substring(load.local_label, 1, 10), '/', '-') as date)
        end as label_date,
        case
            when source.label_clock like 'utc%' then cast(substring(load.local_label, 12, 2) as integer)
            else cast(trim(right({{ label }}, 2)) as integer)
        end as label_hour,
        clock_at_end.utc_offset_hours > clock.utc_offset_hours as springs_forward,
        -- The start of the hour on whichever clock the source prints.
        case source.label_clock
            when 'local_hour_ending' then {{ to_local('load.hour_start_utc', 'clock') }}
            when 'est_hour_ending' then {{ dbt.dateadd('hour', -5, 'load.hour_start_utc') }}
            when 'utc_hour_ending' then {{ dbt.dateadd('hour', 1, 'load.hour_start_utc') }}
            else load.hour_start_utc
        end as printed_clock
    from {{ ref('stg_load') }} as load
    inner join {{ ref('load_source') }} as source on load.source = source.source
    inner join {{ ref('dim_region') }} as region on load.region = region.region
    inner join {{ ref('dim_clock_rule') }} as clock
        on {{ clock_join('clock', 'region.clock_region', 'load.hour_start_utc') }}
    inner join {{ ref('dim_clock_rule') }} as clock_at_end
        on {{ clock_join('clock_at_end', 'region.clock_region', dbt.dateadd('hour', 1, 'load.hour_start_utc')) }}
),

compared as (
    select
        *,
        -- 01 to 24 name the end of an hour, so 24 stays on the date it started.
        cast(extract(hour from printed_clock) as integer)
        + case when label_clock like 'utc%' then 0 else 1 end as expected_hour
    from timed
)

select source, region, hour_start_utc, local_label
from compared
where label_date is null
    or label_hour is null
    or label_date <> cast(printed_clock as date)
    or (
        label_hour <> expected_hour
        -- In spring the hour that jumps from 2:00 to 3:00 is printed as 2 or 3, depending on the file.
        and not (label_clock = 'local_hour_ending' and springs_forward and label_hour = expected_hour + 1)
    )
