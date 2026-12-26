-- Wide plausibility limits from seeds/region.csv: catches zeros, wrong units and swapped regions.
-- Oddities already looked up are listed in seeds/known_load_issue.csv.
-- Returns only the region and hour, so a failure never prints a demand level.
select load.region, load.hour_start_utc
from {{ ref('fct_load_hour') }} as load
inner join {{ ref('dim_region') }} as region on load.region = region.region
left join {{ ref('known_load_issue') }} as issue
    on load.region = issue.region and issue.kind = 'odd_value'
    and load.hour_start_utc >= issue.from_utc and load.hour_start_utc < issue.to_utc
where (load.load_mw < region.plausible_min_mw or load.load_mw > region.plausible_max_mw)
    and issue.region is null
