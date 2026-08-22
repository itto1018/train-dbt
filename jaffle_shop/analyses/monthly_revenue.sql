-- analyses/ は dbt run の対象外。dbt compile でSQLに展開だけされる。
-- アドホックな調査クエリを、ref() を使いつつ残しておきたいときに使う。

select
    order_month,
    count(*)      as orders,
    sum(amount)   as revenue,
    round(avg(amount), 2) as avg_order_value
from {{ ref('fct_orders') }}
where status not in ('returned', 'return_pending')
group by order_month
order by order_month
