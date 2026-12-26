select
    region,
    source,
    hour_start_utc,
    version_number,
    previous_load_mw,
    load_mw,
    load_mw - previous_load_mw as change_mw,
    fetched_at_utc as revision_fetched_at_utc,
    raw_path,
    raw_sha256
from {{ ref('int_load_version') }}
where version_number > 1
