select
    upper(region) as region,
    cast(hour_start_utc as timestamp) as hour_start_utc,
    cast(price_cad_mwh as double) as price_cad_mwh,
    cast(fetched_at_utc as timestamp) as fetched_at_utc,
    raw_path,
    raw_sha256
from {{ source('staged', 'price') }}
