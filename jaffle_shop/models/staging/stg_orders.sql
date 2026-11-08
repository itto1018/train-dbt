with source as (

    select * from {{ source('jaffle_shop', 'raw_orders') }}

),

renamed as (

    select
        id           as order_id,
        user_id      as customer_id,
        order_date,
        status,

        -- 集計しやすいように月初日を持たせておく
        date_trunc('month', order_date)::date as order_month

    from source

)

select * from renamed
