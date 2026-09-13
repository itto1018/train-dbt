# 11. データモデリング実践 ★

ここが**自走できるかどうかの分かれ目**です。
dbt の操作を覚えても、モデルの設計ができなければ何も作れません。

---

## 11.1 層構造（レイヤリング）

dbt プロジェクトは**3層**で構成します。これは業界の事実上の標準です。

```
sources / seeds  （生データ。触らない）
      │
      ▼
┌─────────────────────────────────────────────┐
│ staging      1ソース = 1モデル               │
│              リネーム・型変換・軽いクレンジング │
│              集約も JOIN も【しない】          │
│              materialized: view              │
└─────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────┐
│ intermediate  複数 staging を組み合わせる     │
│              再利用される中間加工             │
│              marts から使われる前提           │
│              materialized: ephemeral / view  │
└─────────────────────────────────────────────┘
      │
      ▼
┌─────────────────────────────────────────────┐
│ marts        分析・BI が直接使う最終形        │
│              fct_ / dim_                     │
│              materialized: table             │
└─────────────────────────────────────────────┘
```

### なぜ層を分けるのか

| 分けない場合 | 分けた場合 |
| --- | --- |
| 1つのモデルが 500 行になる | 各モデルが 30 行程度 |
| 同じクレンジングを何度も書く | staging で1度だけ |
| どこでバグったか分からない | 層ごとに切り分けられる |
| ソースのスキーマ変更で全部壊れる | staging だけ直せば済む |

> 💡 **staging 層は「緩衝材」です。**
> 外部システムの都合（変な列名、型、NULL 表現）を staging で吸収し、
> 下流は「きれいなデータ」だけを前提にできる状態を作ります。

### 各層のルール

#### staging 層

```sql
-- models/staging/stg_orders.sql
with source as (
    select * from {{ source('raw', 'orders') }}
),
renamed as (
    select
        id          as order_id,        -- リネーム
        user_id     as customer_id,
        cast(order_date as date) as order_date,   -- 型変換
        lower(trim(status)) as status,  -- 正規化
        amount_cents                     -- 単位変換は必要なら
    from source
)
select * from renamed
```

**やること:**
- リネーム（`id` → `order_id`）
- 型変換
- 文字列の正規化（trim, lower）
- NULL 表現の統一（`''` → `null`）

**やらないこと:**
- ❌ JOIN
- ❌ 集約（`group by`）
- ❌ フィルタ（`where`）※ 論理削除の除外など、明らかに不要なものを除く
- ❌ ビジネスロジック

> 💡 **staging を「1ソース1モデル・変換は最小限」に保つことが、後の全てを楽にします。**
> ここにロジックを入れ始めると、どこに何があるか分からなくなります。

#### intermediate 層

```sql
-- 複数の staging を組み合わせる、再利用される加工
-- 例: 決済を注文単位に畳み込む
```

**判断基準:** 「同じ加工を2つ以上の marts から使うか？」
- Yes → intermediate に切り出す
- No → marts の中に CTE として書く

> ⚠️ **intermediate を作りすぎないでください。**
> 「とりあえず中間層」は DAG を無意味に複雑にします。
> **再利用されるもの**だけを置く場所です。

#### marts 層

BI やアナリストが直接使う最終形。ここでビジネスロジックを表現します。

---

## 11.2 グレイン（粒度）— 最重要概念

**グレイン = 1行が何を表すか**

モデルを作るとき、**最初に決めるのはグレインです。** SQL を書き始める前に決めます。

```
❌ 「注文テーブルを作ろう」
✅ 「1行 = 1注文 のテーブルを作ろう」
✅ 「1行 = 1注文明細（注文 × 商品）のテーブルを作ろう」
```

この2つは全く違うテーブルです。

### グレインが定まっていないと何が起きるか

```sql
-- 注文(200件) と 決済(211件、分割払いあり) を素直に JOIN すると…
select o.order_id, o.amount
from orders o
join payments p on o.order_id = p.order_id
-- → 分割払いの注文が2行になり、sum(amount) が二重計上される
```

本リポジトリのサンプルデータには**分割払いが22件**仕込んであります。
これが「グレインの罠」を体験するための仕掛けです。

### グレインを守る作法

1. **グレインを description に明記する**
   ```yaml
   description: "注文ファクト。1行 = 1注文。"
   ```

2. **主キーに `unique` + `not_null` テストを張る**
   ```yaml
   - name: order_id
     data_tests: [unique, not_null]
   ```
   これが**グレインの機械的な保証**になります。

3. **JOIN の前に、相手を必ずグレインに合わせる**
   ```sql
   -- 決済を「注文ごと1行」に畳んでから JOIN する
   with order_payments as (
       select order_id, sum(amount) as amount
       from {{ ref('stg_payments') }}
       group by order_id
   )
   select ...
   from orders
   left join order_payments using (order_id)
   ```

> 💡 **「JOIN したら行数が増えた」は設計ミスのサインです。**
> JOIN の前後で行数が変わらないことを常に意識してください。

---

## 11.3 ファクトとディメンション

marts 層は **ファクト**と**ディメンション**に分けます（ディメンショナルモデリング）。

| | ファクト（`fct_`） | ディメンション（`dim_`） |
| --- | --- | --- |
| 表すもの | **出来事・トランザクション** | **モノ・属性** |
| 例 | 注文、支払い、クリック、在庫移動 | 顧客、商品、店舗、日付 |
| 行数 | 多い（増え続ける） | 少ない（比較的安定） |
| 中身 | 数値（金額、数量）+ 外部キー | 属性（名前、カテゴリ、区分） |
| 時間軸 | **ある**（いつ起きたか） | 基本的に無い（現在の姿） |

### 見分け方

> **「〜した」と言えるなら fct、「〜である」ならdim。**
>
> - 「顧客が注文**した**」 → `fct_orders`
> - 「顧客**である**」 → `dim_customers`

### ファクトの設計

```sql
-- fct_orders: 1行 = 1注文
select
    -- 主キー
    order_id,

    -- 外部キー（ディメンションへの参照）
    customer_id,
    order_date,

    -- 数値（メジャー）
    amount,
    payment_count,

    -- 区分
    status
from ...
```

**原則:**
- 数値と外部キーだけを持つ
- 顧客名などの**属性は持たない**（`dim_customers` を JOIN して取る）
- 粒度を混ぜない（注文レベルと明細レベルを1つにしない）

### ディメンションの設計

```sql
-- dim_customers: 1行 = 1顧客
select
    customer_id,          -- 主キー
    full_name,            -- 属性
    first_order_date,     -- 集計済み属性
    number_of_orders,
    lifetime_value,
    customer_segment      -- 分類
from ...
```

**原則:**
- 1行 = 1エンティティ
- 分析でよく使う集計値は**あらかじめ持たせてよい**（LTV、注文回数など）
- 実績が無いエンティティも残す（LEFT JOIN + coalesce）

> 💡 **本リポジトリの `dim_customers` は注文ゼロの顧客24人を含んでいます。**
> INNER JOIN で作ると、この24人が消えて「顧客数が合わない」事故になります。

---

## 11.4 モデルを設計する手順

新しい要件が来たときの、実際の思考順序です。

```
① 何が知りたいのか（ビジネスの問い）を1文で書く
      ↓
② その問いに答えるテーブルのグレインを決める
      ↓
③ 必要な列を洗い出す（メジャーとディメンション属性に分類）
      ↓
④ 必要なソースを特定する
      ↓
⑤ 各ソースを staging 層に用意する（無ければ作る）
      ↓
⑥ グレインを揃えるための中間加工を考える
      ↓
⑦ marts を書く
      ↓
⑧ 主キーに unique + not_null を張る ← グレインの保証
      ↓
⑨ 行数・合計値が想定と合うか確認する
```

### 実例: 「月次の商品カテゴリ別売上を知りたい」

```
① 問い: 月ごと・商品カテゴリごとの売上はいくらか

② グレイン: 1行 = 1月 × 1カテゴリ

③ 列:
   - キー: order_month, category
   - メジャー: revenue, order_count, unique_customers

④ ソース: orders, order_items, products

⑤ staging: stg_orders, stg_order_items, stg_products

⑥ 中間加工:
   - 注文明細に商品カテゴリを付与する必要がある
   - → int_order_items_with_category（再利用されそうなら切り出す）

⑦ marts: fct_monthly_category_revenue

⑧ テスト:
   - unique: [order_month, category] の組み合わせ
     → dbt_utils.unique_combination_of_columns
   - not_null: order_month, category, revenue

⑨ 検証:
   - sum(revenue) が fct_orders の合計と一致するか
   → 一致しなければ、どこかで行が増減している
```

---

## 11.5 よくあるアンチパターン

### ❌ 1. staging でビジネスロジックを書く

```sql
-- models/staging/stg_orders.sql
select ...,
    case when amount > 10000 then 'large' else 'small' end as order_size  -- ❌
```

「大口注文の定義」はビジネスロジックです。marts 層に置いてください。
staging に入れると、定義が変わったときに全下流の再ビルドが必要になります。

### ❌ 2. marts から marts を延々と参照する

```
fct_orders → fct_orders_daily → fct_orders_daily_by_region → ...
```

DAG が縦に伸びると、1箇所の変更で全体が再ビルドされます。
**共通部分は intermediate に切り出して、marts は横に並べてください。**

### ❌ 3. select * のまま下流に流す

```sql
select * from {{ ref('stg_orders') }}    -- ❌ 何が必要か分からない
```

上流に列が増えたとき、意図せず下流に伝播します。必要な列を明示してください。
（staging の中の CTE で `select *` を使うのは OK）

### ❌ 4. 同じ集計を複数のモデルで書く

```sql
-- fct_a.sql と fct_b.sql の両方に同じ sum(amount) group by customer_id がある
```

→ intermediate に切り出します。

### ❌ 5. グレインを混ぜる

```sql
-- 1行 = 1注文 のはずなのに、明細レベルの列が混ざっている
select order_id, order_amount, product_name    -- ❌ product_name は明細レベル
```

### ❌ 6. テーブル名を直書きする

```sql
select * from main.stg_orders     -- ❌ ref() を使う
```

DAG から消えるため、実行順序が保証されません。

---

## 11.6 命名規則（再掲・拡張）

| 対象 | 規則 | 例 |
| --- | --- | --- |
| staging | `stg_<ソース>_<テーブル>` | `stg_shopify_orders` |
| intermediate | `int_<動詞句>` | `int_payments_pivoted_to_orders` |
| ファクト | `fct_<複数形の名詞>` | `fct_orders` |
| ディメンション | `dim_<単数形の名詞>` | `dim_customer` |
| 主キー | `<エンティティ>_id` | `order_id` |
| 外部キー | 参照先の主キーと同名 | `customer_id` |
| 真偽値 | `is_` / `has_` | `is_unpaid` |
| 日付 | `_date` | `order_date` |
| 日時 | `_at` | `created_at` |
| 件数 | `number_of_` / `_count` | `number_of_orders` |

> 💡 **命名は「議論する価値のない領域」です。**
> 何を選んでもよいので、最初に決めて全員が機械的に従ってください。
> 迷ったら dbt Labs の慣習（上記）に従うのが無難です。

---

## 11.7 本リポジトリの設計を読む

### 🖐 手を動かす

```bash
cd jaffle_shop
dbt docs generate && dbt docs serve
```

DAG を見ながら、次を確認してください。

| 確認項目 | 答え |
| --- | --- |
| `stg_*` は何をしているか | リネームと軽い派生列のみ。JOIN も集約も無い |
| `int_payments_pivoted_to_orders` はなぜ必要か | 決済（注文ごと複数行）を注文グレインに畳むため |
| `fct_orders` のグレインは | 1行 = 1注文。`order_id` に unique テストあり |
| `dim_customers` が LEFT JOIN な理由 | 注文ゼロの顧客24人を残すため |
| `is_unpaid` 列の意味 | 決済レコードが無い注文11件を識別するため |

```bash
# グレインが守られているか確認
dbt show --inline "select count(*), count(distinct order_id) from fct_orders"
# → 両方 200 なら 1行=1注文 が守られている

# 二重計上が起きていないか
dbt show --inline "
  select
    (select sum(amount) from fct_orders) as fct_total,
    (select sum(amount) from stg_payments) as stg_total
"
# → 一致するはず
```

---

## 11.8 まとめ

- **staging / intermediate / marts** の3層。staging にロジックを入れない
- **グレインを最初に決める。** description に書き、主キーに unique を張る
- **fct（出来事）と dim（モノ）**を分ける
- JOIN の前にグレインを揃える。行数が変わったら設計ミス
- 命名規則は最初に決めて機械的に従う

**次へ**: [12. 開発ワークフロー](12-workflow.md)
