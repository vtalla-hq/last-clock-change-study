-- Every panel day except the newest has local hours 0 to 23 once each, unless a gap is on record.
with days as (
    select region, local_date, count(distinct local_hour) as hours, min(hour_start_utc) as first_hour
    from {{ ref('mart_analysis_panel') }}
    group by region, local_date
),

newest as (select region, min(local_date) as first_date, max(local_date) as last_date from days group by region)

select days.region, days.local_date
from days
inner join newest on days.region = newest.region
left join {{ ref('known_load_issue') }} as issue
    on (days.region = issue.region or (days.region = 'ON_EX_NW' and issue.region in ('ON', 'ON_NORTHWEST')))
    and issue.kind = 'missing'
    and issue.from_utc < {{ dbt.dateadd('hour', 24, 'days.first_hour') }}
    and issue.to_utc >= days.first_hour
where days.hours <> 24
    and days.local_date > newest.first_date and days.local_date < newest.last_date
    and issue.region is null
