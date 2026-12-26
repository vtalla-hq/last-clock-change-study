-- Hourly load for the regions the plan compares. ON_EX_NW needs both parts, so an hour
-- missing either one is missing here too, never treated as zero.
select region, hour_start_utc, local_date, local_hour, load_mw
from {{ ref('fct_load_hour') }}
where region in ('BC', 'AB', 'QC')

union all

select
    'ON_EX_NW' as region,
    ontario.hour_start_utc,
    ontario.local_date,
    ontario.local_hour,
    ontario.load_mw - northwest.load_mw as load_mw
from {{ ref('fct_load_hour') }} as ontario
inner join {{ ref('fct_load_hour') }} as northwest
    on ontario.hour_start_utc = northwest.hour_start_utc
where ontario.region = 'ON' and northwest.region = 'ON_NORTHWEST'
