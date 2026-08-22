-- カスタムテスト（singular test）の例。
-- 「1行でも返ってきたら失敗」というルールで評価される。
--
-- 返品（returned）以外の注文で、決済金額がマイナスになっていないことを検証する。

select
    order_id,
    status,
    amount
from {{ ref('fct_orders') }}
where amount < 0
  and status != 'returned'
