-- staging 層: ソースを 1:1 で受けて、命名と型だけを整える。
-- 集約やビジネスロジックはここでは書かない。

with source as (

    select * from {{ source('jaffle_shop', 'raw_customers') }}

),

renamed as (

    select
        id           as customer_id,
        first_name,
        last_name,
        first_name || ' ' || last_name as full_name

    from source

)

select * from renamed
