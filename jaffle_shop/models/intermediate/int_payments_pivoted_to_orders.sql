-- intermediate 層: 複数モデルから使い回す中間加工を置く。
-- ephemeral なので実体は作られず、参照側の CTE として展開される。
-- 決済（注文ごとに複数行）を、注文ごと1行に畳み込む。

{% set payment_methods = ['credit_card', 'bank_transfer', 'coupon', 'gift_card'] %}

with payments as (

    select * from {{ ref('stg_payments') }}

),

pivoted as (

    select
        order_id,

        -- Jinja の for ループで支払方法ごとの列を生成する。
        -- 支払方法が増えても上の payment_methods に足すだけでよい。
        {% for payment_method in payment_methods -%}
        sum(case when payment_method = '{{ payment_method }}' then amount else 0 end)
            as {{ payment_method }}_amount,
        {% endfor -%}

        sum(amount)   as total_amount,
        count(*)      as payment_count

    from payments
    group by order_id

)

select * from pivoted
