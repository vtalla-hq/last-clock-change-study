-- A re-fetched file repeats every row, so a new version means the value changed, not that it
-- was fetched again. Sources are kept apart: two publishers disagreeing isn't a revision.
with fetched as (
    select
        *,
        lag(load_mw) over (
            partition by region, source, hour_start_utc order by fetched_at_utc, raw_path
        ) as previous_load_mw
    from {{ ref('stg_load') }}
),

changed as (
    select * from fetched
    where previous_load_mw is null or load_mw <> previous_load_mw
)

select
    region,
    source,
    hour_start_utc,
    row_number() over (
        partition by region, source, hour_start_utc order by fetched_at_utc, raw_path
    ) as version_number,
    count(*) over (partition by region, source, hour_start_utc) as version_count,
    load_mw,
    previous_load_mw,
    local_label,
    fetched_at_utc,
    raw_path,
    raw_sha256
from changed
