{#
    セント（最小通貨単位）で保持している金額を通貨単位に変換するマクロ。
    同じ式を各モデルに散らばらせず、1か所にまとめるための例。

    使い方: {{ cents_to_dollars('amount') }}
#}
{% macro cents_to_dollars(column_name, scale=2) -%}
    round(cast({{ column_name }} as numeric) / 100, {{ scale }})
{%- endmacro %}
