select
    source,
    upper(region) as region,
    cast(hour_start_utc as timestamp) as hour_start_utc,
    local_label,
    cast(load_mw as double) as load_mw,
    cast(fetched_at_utc as timestamp) as fetched_at_utc,
    raw_path,
    raw_sha256
from {{ source('staged', 'load') }}
