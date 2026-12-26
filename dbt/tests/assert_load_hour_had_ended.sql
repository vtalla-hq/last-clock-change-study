-- AESO's yearly file can list hours that haven't happened yet. Those aren't measurements.
select region, hour_start_utc
from {{ ref('stg_load') }}
where {{ dbt.dateadd('hour', 1, 'hour_start_utc') }} > fetched_at_utc
