select
    clock_region,
    tz_name,
    cast(valid_from_utc as timestamp) as valid_from_utc,
    cast(valid_to_utc as timestamp) as valid_to_utc,
    cast(utc_offset_hours as integer) as utc_offset_hours,
    abbreviation,
    tzdata_release
from {{ ref('clock_rule') }}
