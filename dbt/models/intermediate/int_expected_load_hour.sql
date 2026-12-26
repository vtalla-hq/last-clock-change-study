-- Every hour each region should have, from its first loaded hour to its last. Tests compare
-- fct_load_hour with this; the local date comes from the clock rules, not from the data.
{{ config(materialized='view') }}

with spans as (
    select region, min(hour_start_utc) as first_hour, max(hour_start_utc) as last_hour
    from {{ ref('fct_load_hour') }}
    group by region
),

hours as (
    select spans.region, {{ dbt.dateadd('hour', 'numbered.n', 'spans.first_hour') }} as hour_start_utc
    from spans
    inner join ({{ numbers(300000) }}) as numbered
        on numbered.n <= {{ dbt.datediff('spans.first_hour', 'spans.last_hour', 'hour') }}
)

select
    hours.region,
    hours.hour_start_utc,
    cast({{ to_local('hours.hour_start_utc', 'clock') }} as date) as local_date
from hours
inner join {{ ref('dim_region') }} as region on hours.region = region.region
inner join {{ ref('dim_clock_rule') }} as clock
    on {{ clock_join('clock', 'region.clock_region', 'hours.hour_start_utc') }}
