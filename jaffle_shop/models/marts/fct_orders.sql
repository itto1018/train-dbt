-- marts 層: 分析でそのまま使える最終形。fct_ = ファクト（イベント/トランザクション）。

with orders as (

    select * from {{ ref('stg_orders') }}

),

order_payments as (

    select * from {{ ref('int_payments_pivoted_to_orders') }}

),

final as (

    select
        orders.order_id,
        orders.customer_id,
        orders.order_date,
        orders.order_month,
        orders.status,

        {% for payment_method in ['credit_card', 'bank_transfer', 'coupon', 'gift_card'] -%}
        coalesce(order_payments.{{ payment_method }}_amount, 0) as {{ payment_method }}_amount,
        {% endfor -%}

        coalesce(order_payments.total_amount, 0)   as amount,
        coalesce(order_payments.payment_count, 0)  as payment_count,

        -- 決済レコードが1件も無い注文（未確定分）のフラグ
        order_payments.order_id is null as is_unpaid

    from orders
    left join order_payments
        on orders.order_id = order_payments.order_id

)

select * from final
