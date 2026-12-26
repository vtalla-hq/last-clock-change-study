select
    region,
    region_name,
    region_type,
    province,
    clock_region,
    panel_role,
    cast(plausible_min_mw as double) as plausible_min_mw,
    cast(plausible_max_mw as double) as plausible_max_mw,
    ref_city,
    cast(ref_latitude as double) as ref_latitude,
    cast(ref_longitude as double) as ref_longitude
from {{ ref('region') }}
