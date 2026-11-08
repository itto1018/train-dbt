with source as (

    select * from {{ source('jaffle_shop', 'raw_payments') }}

),

renamed as (

    select
        id           as payment_id,
        order_id,
        payment_method,

        -- 生データはセント単位。マクロで通貨単位に変換する。
        {{ cents_to_dollars('amount') }} as amount

    from source

)

select * from renamed
