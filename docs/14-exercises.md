# 14. 演習問題 ★

**ここを解答を見ずに解けたら、自走できる状態です。**

すべて `jaffle_shop/` プロジェクトで実際に動かせます。
作業前にブランチを切っておくと、安心して壊せます。

```bash
cd jaffle_shop
git checkout -b practice
dbt build          # まず全部グリーンであることを確認
```

---

## Level 1 — 操作に慣れる

### Q1. セレクタ

次を実行する前に、**何が対象になるか予想**してから `dbt ls` で答え合わせしてください。

```bash
dbt ls -s stg_orders+
dbt ls -s +dim_customers
dbt ls -s marts.*
dbt ls -s test_type:singular
dbt ls -s "stg_orders+,marts.*"
```

<details>
<summary>解答のポイント</summary>

- `stg_orders+` … `stg_orders` とその下流（`fct_orders`, `dim_customers` とそれらのテスト）
- `+dim_customers` … `dim_customers` の上流すべて（source まで遡る）
- `marts.*` … marts ディレクトリ配下（**テストも含まれる**）
- `test_type:singular` … `assert_total_amount_is_positive` のみ
- カンマは **AND**。「`stg_orders` の下流」かつ「marts 配下」のもの

セレクタはモデル以外（テスト、seed、snapshot）も拾うことを意識してください。
</details>

---

### Q2. コンパイル結果を読む

`int_payments_pivoted_to_orders` は ephemeral です。
`fct_orders` のコンパイル結果の中で、これがどう展開されているか確認してください。

```bash
dbt compile -s fct_orders
cat target/compiled/jaffle_shop/models/marts/fct_orders.sql
```

<details>
<summary>確認ポイント</summary>

- ephemeral モデルは **CTE として埋め込まれる**（別テーブルは作られない）
- Jinja の `for` ループが 4 つの `sum(case when ...)` に展開されている
- `{{ ref() }}` が `"dev"."main"."stg_payments"` に置き換わっている
</details>

---

## Level 2 — モデルを編集する

### Q3. staging に列を追加して下流まで反映する

`stg_orders` に「注文が週末かどうか」を示す `is_weekend` 列を追加し、
`fct_orders` にも引き継いでください。

<details>
<summary>解答</summary>

`models/staging/stg_orders.sql` の `renamed` CTE に追加:

```sql
        date_trunc('month', order_date)::date as order_month,
        dayofweek(order_date) in (0, 6) as is_weekend
```

`models/marts/fct_orders.sql` の `final` に追加:

```sql
        orders.order_month,
        orders.is_weekend,
        orders.status,
```

```bash
dbt build -s stg_orders+
dbt show --inline "select is_weekend, count(*) from fct_orders group by 1"
```

> 💡 `-s stg_orders+` で**下流まで一括ビルド**するのがポイントです。
> `dbt build` で全部回す必要はありません。
</details>

---

### Q4. テストを追加する

`dim_customers` の `lifetime_value` に、次の条件のテストを追加してください。

1. NULL でないこと
2. マイナスでないこと（既存のカスタムテスト `not_negative` を使う）

<details>
<summary>解答</summary>

`models/marts/schema.yml`:

```yaml
      - name: lifetime_value
        description: "累計購入金額（LTV）"
        data_tests:
          - not_null
```

`not_negative` は本リポジトリには未実装なので、Q6 で作ります。
まずは `not_null` だけ追加して `dbt test -s dim_customers` で確認してください。
</details>

---

## Level 3 — テストを書く

### Q5. 単数テストを書く

**「`dim_customers` の `number_of_orders` が 0 の顧客は、`lifetime_value` も 0 でなければならない」**
を検証する単数テストを書いてください。

<details>
<summary>解答</summary>

`tests/assert_no_orders_means_no_value.sql`:

```sql
-- 注文が0件なのに購入金額がある顧客は存在しないはず
select
    customer_id,
    number_of_orders,
    lifetime_value
from {{ ref('dim_customers') }}
where number_of_orders = 0
  and lifetime_value != 0
```

```bash
dbt test -s test_type:singular
```

**ポイント:**
- 単数テストは「**1行でも返ったら失敗**」
- ファイル名がテスト名になる
- `assert_` で始めると意図が明確
</details>

---

### Q6. カスタム汎用テストを作る

「指定した列がマイナスでないこと」を検証する汎用テスト `not_negative` を作り、
`fct_orders.payment_count` と `dim_customers.number_of_orders` に適用してください。

<details>
<summary>解答</summary>

`tests/generic/test_not_negative.sql`:

```sql
{% test not_negative(model, column_name) %}

select {{ column_name }}
from {{ model }}
where {{ column_name }} < 0

{% endtest %}
```

`models/marts/schema.yml`:

```yaml
  - name: fct_orders
    columns:
      - name: payment_count
        data_tests: [not_negative]

  - name: dim_customers
    columns:
      - name: number_of_orders
        data_tests: [not_null, not_negative]
```

```bash
dbt test -s fct_orders dim_customers
```

**ポイント:**
- `{% test <名前>(model, column_name) %}` 〜 `{% endtest %}`
- `model` と `column_name` は dbt が自動で渡す
- 引数を取らないので `arguments:` は不要
</details>

---

### Q7. ユニットテストを書く

`dim_customers` の `customer_segment` の分類ロジックを検証するユニットテストを書いてください。

境界値: 0件 → `no_purchase` / 1件 → `new` / 2〜3件 → `repeat` / 4件以上 → `loyal`

<details>
<summary>解答</summary>

`models/marts/unit_tests.yml`:

```yaml
unit_tests:
  - name: test_customer_segment_boundaries
    model: dim_customers
    given:
      - input: ref('stg_customers')
        rows:
          - {customer_id: 1, first_name: 'A', last_name: 'A', full_name: 'A A'}
          - {customer_id: 2, first_name: 'B', last_name: 'B', full_name: 'B B'}
          - {customer_id: 3, first_name: 'C', last_name: 'C', full_name: 'C C'}
      - input: ref('fct_orders')
        rows:
          - {customer_id: 1, order_id: 1, amount: 10, status: 'completed', order_date: '2026-01-01'}
          - {customer_id: 2, order_id: 2, amount: 10, status: 'completed', order_date: '2026-01-01'}
          - {customer_id: 2, order_id: 3, amount: 10, status: 'completed', order_date: '2026-01-02'}
    expect:
      rows:
        - {customer_id: 1, customer_segment: 'new'}
        - {customer_id: 2, customer_segment: 'repeat'}
        - {customer_id: 3, customer_segment: 'no_purchase'}
```

```bash
dbt test -s test_type:unit
```

**ポイント:**
- `given` に書かない列は NULL になる
- `expect` は指定した列だけ比較される（全列書かなくてよい）
- **境界値（1件と2件の境目）を必ず含める**
- 4件以上（`loyal`）のケースも追加してみてください

> 💡 このテストは**仕様書**になります。
> 半年後、`case when` の境界を変えたくなったとき、
> このテストを読めば現在の仕様が分かります。
</details>

---

## Level 4 — 設計する ★

### Q8. 新しいマートを設計・実装する

**要件:** 「月ごとの売上推移を知りたい。返品は売上から除外し、返品件数も把握したい」

[11.4 モデルを設計する手順](11-data-modeling.md#114-モデルを設計する手順) に従って、
**SQL を書く前にグレインと列を決めてから**実装してください。

<details>
<summary>解答</summary>

**① 問い**: 月ごとの売上はいくらか。返品はどれくらいあるか

**② グレイン**: 1行 = 1月

**③ 列**:
- キー: `order_month`
- メジャー: `number_of_orders`, `number_of_customers`, `revenue`, `number_of_returns`

**④ ソース**: `fct_orders`（既存）

**⑤〜⑥**: 新しい staging も intermediate も不要

**⑦ marts**: `models/marts/fct_monthly_revenue.sql`

```sql
with orders as (
    select * from {{ ref('fct_orders') }}
),

final as (
    select
        order_month,

        count(*)                    as number_of_orders,
        count(distinct customer_id) as number_of_customers,

        -- 返品・返品手続き中を除いた確定売上
        sum(case when status not in ('returned', 'return_pending')
                 then amount else 0 end)   as revenue,

        sum(case when status = 'returned' then 1 else 0 end) as number_of_returns

    from orders
    group by order_month
)

select * from final
```

**⑧ テスト**: `models/marts/schema.yml` に追加

```yaml
  - name: fct_monthly_revenue
    description: "月次売上ファクト。1行 = 1月。revenue は返品・返品手続き中を除外。"
    columns:
      - name: order_month
        description: "月初日（主キー）"
        data_tests: [unique, not_null]
      - name: revenue
        data_tests: [not_null]
```

**⑨ 検証**:

```bash
dbt build -s fct_monthly_revenue

# 上流との整合性を確認
dbt show --inline "
  select
    (select round(sum(revenue),2) from fct_monthly_revenue) as monthly,
    (select round(sum(amount),2) from fct_orders
      where status not in ('returned','return_pending')) as fct
"
# → 両方 3373.75 で一致すれば OK
```

**⚠️ よくある間違い**

```sql
-- ❌ WHERE で返品を除外してしまう
    from orders
    where status not in ('returned', 'return_pending')
    group by order_month
```

こうすると `number_of_returns` が**常に 0** になります。
「除外したいもの」と「数えたいもの」が両方あるときは、
WHERE ではなく **条件付き集計（`case when`）** を使ってください。

これは実務で頻出する設計ミスです。
</details>

---

### Q9. incremental 化する

`fct_orders` を incremental モデルとして作り直した `fct_orders_incremental` を作り、
差分更新の挙動を観察してください。

<details>
<summary>解答</summary>

`models/marts/fct_orders_incremental.sql`:

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id'
) }}

select * from {{ ref('fct_orders') }}

{% if is_incremental() %}
where order_date > (select coalesce(max(order_date), '1900-01-01') from {{ this }})
{% endif %}
```

```bash
dbt run -s fct_orders_incremental                  # 初回: 全件
dbt run -s fct_orders_incremental                  # 2回目: 差分ゼロ
dbt run -s fct_orders_incremental --full-refresh   # 作り直し

# 2回目の実行でどんな SQL になったか
cat target/compiled/jaffle_shop/models/marts/fct_orders_incremental.sql
```

**確認ポイント:**
- 初回は `is_incremental()` が false なので `where` が消えている
- 2回目は `where order_date > (select max(...) from ...)` が出ている
- `--full-refresh` を付けると再び全件になる

**ハマりどころ:** ロジックを変えても `--full-refresh` しないと反映されません。
</details>

---

## Level 5 — 総合演習

### Q10. ゼロから設計する

**要件:**

> 「顧客ごとの**初回購入からの経過日数**と、**直近の購入からの経過日数**を知りたい。
> リピートしていない顧客（休眠顧客）を洗い出したい」

設計から実装、テストまでを自力で行ってください。**解答は見ないで挑戦してください。**

<details>
<summary>ヒント（詰まったら）</summary>

- `dim_customers` には既に `first_order_date` と `most_recent_order_date` があります
- グレインは変わりません（1行 = 1顧客）
- 新しいモデルを作るべきか、既存の `dim_customers` に列を足すべきか考えてください
  → **ディメンションの属性なので `dim_customers` に足すのが正解**です
- 「休眠」の定義（何日以上空いたら休眠か）はビジネスロジック。marts 層に置きます
</details>

<details>
<summary>解答</summary>

`models/marts/dim_customers.sql` の `final` に追加:

```sql
        coalesce(customer_orders.number_of_returns, 0) as number_of_returns,

        -- 経過日数
        date_diff('day', customer_orders.first_order_date, current_date)
            as days_since_first_order,
        date_diff('day', customer_orders.most_recent_order_date, current_date)
            as days_since_last_order,

        -- 休眠判定（90日以上購入が無い）
        case
            when customer_orders.most_recent_order_date is null then 'never_purchased'
            when date_diff('day', customer_orders.most_recent_order_date, current_date) > 90
                then 'dormant'
            else 'active'
        end as activity_status,
```

`models/marts/schema.yml`:

```yaml
      - name: activity_status
        description: "顧客の活動状態。90日以上購入が無い場合は dormant。"
        data_tests:
          - not_null
          - accepted_values:
              arguments:
                values: ['active', 'dormant', 'never_purchased']
```

ユニットテストも書けるとなお良いです。

```bash
dbt build -s dim_customers
dbt show --inline "select activity_status, count(*) from dim_customers group by 1"
```

**設計判断のポイント:**

| 判断 | 理由 |
| --- | --- |
| 新モデルではなく `dim_customers` に追加 | グレインが同じ（1行=1顧客）。分ける理由がない |
| 休眠判定を marts 層に置く | ビジネスロジックだから。staging には置かない |
| `accepted_values` テストを張る | 分類ロジックの typo・漏れを機械的に防ぐ |
| `never_purchased` を別扱い | NULL と「90日以上経過」を混同しないため |
</details>

---

## 仕上げ

```bash
# 全部グリーンか確認
dbt build

# ドキュメントと DAG を確認
dbt docs generate && dbt docs serve

# 練習用ブランチを捨てる
git checkout main && git branch -D practice
```

---

## 自走できているかのチェックリスト

- [ ] `dbt build -s <model>+` を無意識に打てる
- [ ] 新しいモデルを作るとき、**SQL より先にグレインを決めている**
- [ ] 主キーに `unique` + `not_null` を張るのが習慣になっている
- [ ] 「数字が合わない」とき、まず行数とグレインを疑える
- [ ] ファクトとディメンションを区別して命名できる
- [ ] `target/compiled/` を見てデバッグできる
- [ ] 複雑な分岐ロジックにユニットテストを書ける
- [ ] staging にビジネスロジックを書かない理由を説明できる

**全部チェックが付いたら、実務のプロジェクトに入って大丈夫です。**
