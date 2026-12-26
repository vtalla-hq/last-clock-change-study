-- Hand-written facts, so an outdated timezone file can't agree with itself.
-- 1 November 2026 is the day under study: 24 hours in BC and Alberta, 25 in Ontario and Quebec.
with known as (
    {% for date, hours in [
        ('2019-03-10', {'BC': 23, 'AB': 23, 'ON': 23, 'QC': 23}),
        ('2019-11-03', {'BC': 25, 'AB': 25, 'ON': 25, 'QC': 25}),
        ('2025-03-09', {'BC': 23, 'AB': 23, 'ON': 23, 'QC': 23}),
        ('2025-11-02', {'BC': 25, 'AB': 25, 'ON': 25, 'QC': 25, 'ON_NORTHWEST': 25}),
        ('2026-03-08', {'BC': 23, 'AB': 23, 'ON': 23, 'QC': 23, 'ON_NORTHWEST': 23}),
        ('2026-11-01', {'BC': 24, 'AB': 24, 'ON': 25, 'QC': 25, 'ON_NORTHWEST': 24}),
        ('2026-11-02', {'BC': 24, 'AB': 24, 'ON': 24, 'QC': 24, 'ON_NORTHWEST': 24}),
        ('2027-03-14', {'BC': 24, 'AB': 24, 'ON': 23, 'QC': 23, 'ON_NORTHWEST': 24}),
    ] %}{% set outer = loop %}{% for region, n in hours.items() %}
    select '{{ region }}' as region, cast('{{ date }}' as date) as local_date, {{ n }} as hours
    {% if not (outer.last and loop.last) %}union all{% endif %}
    {% endfor %}{% endfor %}
),

-- What the clock rules say, whether or not any data is loaded for the day.
hours_around as (
    select
        known.*,
        {{ dbt.dateadd('hour', 'numbered.n', 'cast(known.local_date as timestamp)') }} as hour_start_utc
    from known
    cross join ({{ numbers(48) }}) as numbered
),

by_rule as (
    select hours_around.region, hours_around.local_date, count(*) as hours
    from hours_around
    inner join {{ ref('dim_clock_rule') }} as clock
        on {{ clock_join('clock', 'hours_around.region', 'hours_around.hour_start_utc') }}
    where cast({{ to_local('hours_around.hour_start_utc', 'clock') }} as date) = hours_around.local_date
    group by hours_around.region, hours_around.local_date
),

loaded as (
    select region, local_date, count(*) as hours
    from {{ ref('fct_load_hour') }}
    group by region, local_date
),

-- Hours of the day already on record as missing from the source.
documented as (
    select expected.region, expected.local_date, count(*) as hours
    from {{ ref('int_expected_load_hour') }} as expected
    inner join {{ ref('known_load_issue') }} as issue
        on expected.region = issue.region and issue.kind = 'missing'
        and expected.hour_start_utc >= issue.from_utc and expected.hour_start_utc < issue.to_utc
    left join {{ ref('fct_load_hour') }} as load
        on expected.region = load.region and expected.hour_start_utc = load.hour_start_utc
    where load.region is null
    group by expected.region, expected.local_date
),

-- A region's first and last days are allowed to be partial.
span as (
    select region, min(local_date) as first_date, max(local_date) as last_date
    from {{ ref('fct_load_hour') }}
    group by region
)

select known.region, known.local_date, known.hours, by_rule.hours as rule_hours, loaded.hours as loaded_hours
from known
left join by_rule on known.region = by_rule.region and known.local_date = by_rule.local_date
left join loaded on known.region = loaded.region and known.local_date = loaded.local_date
left join documented on known.region = documented.region and known.local_date = documented.local_date
left join span on known.region = span.region
where by_rule.hours is null
    or by_rule.hours <> known.hours
    or (
        known.local_date > span.first_date and known.local_date < span.last_date
        and coalesce(loaded.hours, 0) + coalesce(documented.hours, 0) <> known.hours
    )
