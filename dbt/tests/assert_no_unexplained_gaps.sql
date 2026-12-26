-- Every hour between a region's first and last must be loaded, unless seeds/known_load_issue.csv
-- names the hole and says why.
select expected.region, expected.hour_start_utc
from {{ ref('int_expected_load_hour') }} as expected
left join {{ ref('fct_load_hour') }} as loaded
    on expected.region = loaded.region and expected.hour_start_utc = loaded.hour_start_utc
left join {{ ref('known_load_issue') }} as issue
    on expected.region = issue.region and issue.kind = 'missing'
    and expected.hour_start_utc >= issue.from_utc
    and expected.hour_start_utc < issue.to_utc
where loaded.region is null and issue.region is null
