-- Each region's rules must meet end to start and cover 2001 to 2027.
with ordered as (
    select
        *,
        lead(valid_from_utc) over (partition by clock_region order by valid_from_utc) as next_from,
        lag(valid_to_utc) over (partition by clock_region order by valid_from_utc) as previous_to
    from {{ ref('dim_clock_rule') }}
)

select clock_region, valid_from_utc
from ordered
where (previous_to is null and valid_from_utc > cast('2001-01-01' as timestamp))
    or (next_from is null and valid_to_utc < cast('2028-01-01 08:00:00' as timestamp))
    or (next_from is not null and next_from <> valid_to_utc)
