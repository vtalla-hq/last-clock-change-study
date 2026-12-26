select
    station,
    cast(climate_id as varchar) as climate_id,
    upper(region) as region,
    cast(hour_utc as timestamp) as hour_utc,
    cast(temp_c as double) as temp_c,
    cast(dew_point_c as double) as dew_point_c,
    cast(fetched_at_utc as timestamp) as fetched_at_utc,
    raw_path,
    raw_sha256
from {{ source('staged', 'weather') }}
