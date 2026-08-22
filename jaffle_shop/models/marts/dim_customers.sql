-- marts 層: dim_ = ディメンション（マスタ + 集計済み属性）。

with customers as (

    select * from {{ ref('stg_customers') }}

),

orders as (

    select * from {{ ref('fct_orders') }}

),

customer_orders as (

    select
        customer_id,
        min(order_date)                                    as first_order_date,
        max(order_date)                                    as most_recent_order_date,
        count(*)                                           as number_of_orders,
        sum(amount)                                        as lifetime_value,
        sum(case when status = 'returned' then 1 else 0 end) as number_of_returns

    from orders
    group by customer_id

),

final as (

    select
        customers.customer_id,
        customers.first_name,
        customers.last_name,
        customers.full_name,

        customer_orders.first_order_date,
        customer_orders.most_recent_order_date,

        -- 注文実績のない顧客も残すため LEFT JOIN + coalesce
        coalesce(customer_orders.number_of_orders, 0)  as number_of_orders,
        coalesce(customer_orders.lifetime_value, 0)    as lifetime_value,
        coalesce(customer_orders.number_of_returns, 0) as number_of_returns,

        case
            when customer_orders.number_of_orders is null then 'no_purchase'
            when customer_orders.number_of_orders = 1     then 'new'
            when customer_orders.number_of_orders <= 3    then 'repeat'
            else 'loyal'
        end as customer_segment

    from customers
    left join customer_orders
        on customers.customer_id = customer_orders.customer_id

)

select * from final
