{# Whole numbers from 0 to limit - 1, up to a million, in SQL every warehouse accepts. #}
{% macro numbers(limit) %}
    select n from (
        select {% for p in range(6) %}d{{ p }}.d * {{ 10 ** p }}{{ ' + ' if not loop.last }}{% endfor %} as n
        from {% for p in range(6) %}(
            {%- for d in range(10) %}select {{ d }} as d{{ ' union all ' if not loop.last }}{% endfor -%}
        ) as d{{ p }}{{ ' cross join ' if not loop.last }}{% endfor %}
    ) as digits
    where n < {{ limit }}
{% endmacro %}

{# 1 = Monday to 7 = Sunday, whatever the warehouse's own week setting. 1 January 2001 was a Monday. #}
{% macro weekday(date) -%}
    (mod({{ dbt.datediff("cast('2001-01-01' as date)", date, 'day') }}, 7) + 1)
{%- endmacro %}

{% macro first_sunday_on_or_after(date) -%}
    cast({{ dbt.dateadd('day', '7 - ' ~ weekday(date), date) }} as date)
{%- endmacro %}

{# The only way models turn UTC into local time: the offset comes from dim_clock_rule. #}
{% macro to_local(utc, clock) -%}
    {{ dbt.dateadd('hour', clock ~ '.utc_offset_hours', utc) }}
{%- endmacro %}

{% macro clock_join(clock, clock_region, utc) -%}
    {{ clock }}.clock_region = {{ clock_region }}
    and {{ utc }} >= {{ clock }}.valid_from_utc
    and {{ utc }} < {{ clock }}.valid_to_utc
{%- endmacro %}
