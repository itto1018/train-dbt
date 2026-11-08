# 07. テスト ★

**dbt が他の SQL 実行ツールと決定的に違うのがここです。**
テストを書かない dbt プロジェクトは、ただの SQL 置き場になります。

---

## 7.1 テストの3分類

| 種類 | 検証するもの | 定義場所 | いつ実行 |
| --- | --- | --- | --- |
| **汎用テスト**（generic） | 実データの状態 | `*.yml` | 毎回 |
| **単数テスト**（singular） | 実データの複雑な条件 | `tests/*.sql` | 毎回 |
| **ユニットテスト**（unit） | **ロジックの正しさ** | `models/*.yml` | 毎回（build の最初） |

> 💡 **決定的な違い**
> 汎用/単数テストは「**今あるデータ**が正しいか」を見ます。
> ユニットテストは「**変換ロジック**が正しいか」を、固定の入力を与えて検証します。
> 前者はデータが変われば落ちますが、後者はコードを変えない限り結果が変わりません。

---

## 7.2 汎用テスト（組み込み4種）

これが基本です。**まずこの4つを主キーと外部キーに張る**ところから始めます。

```yaml
version: 2

models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests:
          - unique
          - not_null

      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: ['placed', 'shipped', 'completed', 'returned']

      - name: customer_id
        data_tests:
          - relationships:
              arguments:
                to: ref('stg_customers')
                field: customer_id
```

| テスト | 検証内容 | 典型的な用途 |
| --- | --- | --- |
| `unique` | 重複がない | 主キー |
| `not_null` | NULL がない | 主キー、必須項目 |
| `accepted_values` | 値が許可リスト内 | ステータス、区分コード |
| `relationships` | 参照先に存在する | 外部キー（参照整合性） |

### 短縮記法

引数を取らないテストはインラインで書けます。

```yaml
      - name: order_id
        data_tests: [unique, not_null]
```

> ⚠️ **v1 との違い（最頻出のハマりどころ）**
> v2 ではテストの引数を **`arguments:` の下にネスト**する必要があります。
>
> ```yaml
> # ❌ v1 形式 → v2 では dbt1159 エラー
> - relationships:
>     to: ref('stg_customers')
>     field: customer_id
>
> # ✅ v2 形式
> - relationships:
>     arguments:
>       to: ref('stg_customers')
>       field: customer_id
> ```
>
> ネット上の記事・書籍は大半が v1 形式です。既存プロジェクトの一括変換には
> [dbt-autofix](https://github.com/dbt-labs/dbt-autofix) が使えます。

### テーブルレベルのテスト

列ではなくモデル全体にかけるテストは `models:` 直下に書きます。

```yaml
models:
  - name: fct_orders
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          arguments:
            combination_of_columns: [order_id, product_id]
    columns:
      - name: order_id
```

---

## 7.3 テストの設定（config）

```yaml
      - name: amount
        data_tests:
          - not_null:
              config:
                severity: warn          # error（既定） / warn
                error_if: ">10"         # 10行超で error
                warn_if: ">0"           # 1行でも warn
                limit: 100              # 失敗行の取得上限
                where: "status != 'placed'"   # 対象を絞る
                store_failures: true    # 失敗行をテーブルに残す
```

| オプション | 用途 |
| --- | --- |
| `severity` | `warn` にすると落ちても CI を止めない |
| `error_if` / `warn_if` | 「N件までは許容」という現実的な運用ができる |
| `where` | 既知の例外データを除外する |
| `limit` | 失敗行が大量に出るときの保護 |
| `store_failures` | 失敗行が `<schema>_dbt_test__audit` スキーマに保存される |

> 💡 **`severity: warn` の使いどころ**
> 生データ起因で直せない問題は `warn` にします。ただし**警告が常態化すると誰も見なくなる**ので、
> `error_if: ">100"` のように閾値を決めて、悪化したら気付ける形にするのが実務的です。

### 🖐 手を動かす

```bash
cd jaffle_shop
dbt test -s fct_orders --store-failures
dbt show --inline "select * from main_dbt_test__audit.not_null_fct_orders_amount limit 5"
```

---

## 7.4 単数テスト（singular）

**「1行でも返ってきたら失敗」** というルールの SQL を書きます。
汎用テストで表現できない、ビジネスルールの検証に使います。

`tests/assert_total_amount_is_positive.sql`:

```sql
-- 返品以外の注文で、金額がマイナスになっていないこと
select
    order_id,
    status,
    amount
from {{ ref('fct_orders') }}
where amount < 0
  and status != 'returned'
```

- ファイル名がテスト名になる
- `tests/` に置くだけで `dbt test` の対象になる
- **返ってきた行が違反データそのもの**なので、デバッグしやすい

> 💡 **命名は `assert_` で始めると意図が明確になります。**
> `assert_<何が成り立つべきか>` の形にしてください。

### 使いどころの例

```sql
-- 日次の売上が前日比で10倍以上に跳ねていないか（異常検知）
-- 親テーブルの合計と子テーブルの合計が一致するか（整合性）
-- 未来の日付が混入していないか
select * from {{ ref('fct_orders') }}
where order_date > current_date
```

---

## 7.5 カスタム汎用テスト

同じ単数テストを何度も書くくらいなら、**自分で汎用テストを作ります**。

`tests/generic/test_not_negative.sql`:

```sql
{% test not_negative(model, column_name) %}

select {{ column_name }}
from {{ model }}
where {{ column_name }} < 0

{% endtest %}
```

使う側:

```yaml
      - name: payment_count
        data_tests:
          - not_negative
```

**ルール:**

- `{% test <名前>(model, column_name) %}` 〜 `{% endtest %}` で囲む
- `model` と `column_name` は dbt が自動で渡す
- 追加の引数も定義できる

```sql
{% test value_in_range(model, column_name, min_value, max_value) %}

select {{ column_name }}
from {{ model }}
where {{ column_name }} < {{ min_value }}
   or {{ column_name }} > {{ max_value }}

{% endtest %}
```

```yaml
      - name: score
        data_tests:
          - value_in_range:
              arguments:
                min_value: 0
                max_value: 100
```

---

## 7.6 ユニットテスト ★

**固定の入力を与えて、変換ロジックの出力を検証**します。
データの状態ではなく「**SQL が意図通り書けているか**」を見る、唯一のテストです。

`models/staging/unit_tests.yml`:

```yaml
unit_tests:
  - name: test_stg_customers_full_name
    model: stg_customers
    given:
      - input: source('jaffle_shop', 'raw_customers')
        format: sql
        rows: |
          select 1 as id, 'Taro' as first_name, 'Yamada' as last_name
    expect:
      rows:
        - {customer_id: 1, full_name: 'Taro Yamada'}
```

```bash
dbt test -s test_type:unit
```

> 💡 **`format: sql` にしている理由**
> 入力は普通 `rows: [{id: 1, ...}]` の dict 形式で書きます（後述の境界値テストの例）。
> dict 形式では dbt が上流の列の型を DB に問い合わせますが、本リポジトリの注文系ソースは
> `read_parquet(...)` で読むファイルで、テーブルではないので問い合わせに失敗します。
> `format: sql` で入力を SELECT 文として渡せば、型の問い合わせが不要になります。

### 何が嬉しいのか

| 汎用テスト | ユニットテスト |
| --- | --- |
| 「重複が無い」ことは分かる | 「**計算式が正しい**」ことが分かる |
| データが変わると落ちる | データに依存しない |
| 実データが必要 | 実データ不要 |
| バグがあっても、データが偶然きれいなら通る | 境界値・異常値を**自分で作って**試せる |

### 境界値のテスト例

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
        - {customer_id: 1, customer_segment: 'new'}        # 1件 → new
        - {customer_id: 2, customer_segment: 'repeat'}     # 2件 → repeat
        - {customer_id: 3, customer_segment: 'no_purchase'} # 0件 → no_purchase
```

> 💡 **ユニットテストは「仕様書」になります。**
> `case when ... then 'loyal'` のような分類ロジックは、
> 半年後には誰も境界値を覚えていません。ユニットテストがあれば、
> **テストを読めば仕様が分かる**状態になります。

### 注意点

- ユニットテストは `dbt build` で**最初に**実行されます（失敗したら何も作らない）
- `given` に書かない列は NULL 扱いになります
- `expect` は指定した列だけ比較されます（全列書く必要はない）
- 上流のモデルが**実在している必要があります**（スキーマ取得のため）。`format: sql` の入力は例外

### 🖐 手を動かす

```bash
cd jaffle_shop

cat > models/staging/unit_tests.yml <<'YAML'
unit_tests:
  - name: test_stg_customers_full_name
    model: stg_customers
    given:
      - input: source('jaffle_shop', 'raw_customers')
        format: sql
        rows: |
          select 1 as id, 'Taro' as first_name, 'Yamada' as last_name
    expect:
      rows:
        - {customer_id: 1, full_name: 'Taro Yamada'}
YAML

dbt test -s test_type:unit

# わざと期待値を間違えて、失敗の出力を見てみる
```

---

## 7.7 テストの実行と絞り込み

```bash
dbt test                          # 全テスト
dbt test -s stg_orders            # 特定モデルのテスト
dbt test -s +fct_orders           # 上流も含めて
dbt test -s test_type:generic     # 汎用テストだけ
dbt test -s test_type:singular    # 単数テストだけ
dbt test -s test_type:unit        # ユニットテストだけ
dbt test -s source:raw            # ソースのテストだけ
dbt test --store-failures         # 失敗行を保存
```

### `dbt build` との関係

```bash
dbt build
```

`build` は **モデル単位で run → test を実行**します。

```
stg_orders を作る → stg_orders のテストを実行
   ├─ 通った → 下流の fct_orders を作る
   └─ 落ちた → 下流は Skipped（壊れたデータが伝播しない）
```

> 💡 **これが `dbt run && dbt test` より優れている理由です。**
> 日常的には `dbt build` を使ってください。

---

## 7.8 失敗したときの読み方

```
Failed [ 0.01s] test accepted_values_stg_orders_status__placed__completed (models/staging/schema.yml:31:13)

====================== Test Failures =======================
Test failed (1 failed row(s)): accepted_values_stg_orders_status__placed__completed
```

1. **テスト名から対象が分かる** — `<種別>_<モデル>_<列>__<引数>`
2. **YAML の行番号が出る** — `schema.yml:31:13`
3. **失敗行数が出る** — `1 failed row(s)`

### 違反データを特定する

テストの実体は SQL です。コンパイル済みのものを直接実行すれば、違反行が見られます。

```bash
# コンパイル済みテスト SQL の場所
ls target/compiled/jaffle_shop/target/generic_tests/

# 中身を読む
cat target/compiled/jaffle_shop/target/generic_tests/accepted_values_stg_orders_*.sql
```

```sql
-- 出力される SQL（これを DWH で実行すれば違反行が出る）
with all_values as (
    select status as value_field, count(*) as n_records
    from "dev"."main"."stg_orders"
    group by status
)
select * from all_values
where value_field not in ('placed','completed','return_pending','returned')
```

または `--store-failures` で失敗行をテーブルに残すのが確実です。

---

## 7.9 何をテストすべきか（実践指針）

**全部にテストを張るのは間違いです。** 維持コストで破綻します。

### 必ず張る

| 対象 | テスト |
| --- | --- |
| すべてのモデルの主キー | `unique` + `not_null` |
| 外部キー | `relationships` |
| 区分値の列 | `accepted_values` |

> 💡 **主キーの `unique` + `not_null` だけは例外なく全モデルに張ってください。**
> グレイン（粒度）が壊れているのに気付かないのが、dbt プロジェクトで最も多い事故です。

### 状況に応じて張る

| 対象 | テスト |
| --- | --- |
| 金額・数量などの重要指標 | カスタム汎用テスト（範囲チェック） |
| 複雑な分類ロジック | **ユニットテスト** |
| 上流と下流の合計値の一致 | 単数テスト |
| ソースの鮮度 | `dbt source freshness` |

### 張らなくてよい

- description を書くだけで足りる情報
- 上流で既に検証済みの内容（staging で検証したものを marts で再検証しない）
- 「なんとなく不安だから」で追加したテスト

---

## 7.10 パッケージのテストを使う

`dbt_utils` には便利なテストが揃っています（[09. YAML と設定](09-yaml-config.md#95-パッケージ)参照）。

```yaml
models:
  - name: fct_orders
    data_tests:
      - dbt_utils.unique_combination_of_columns:
          arguments:
            combination_of_columns: [customer_id, order_date]
    columns:
      - name: amount
        data_tests:
          - dbt_utils.accepted_range:
              arguments:
                min_value: 0
```

> ⚠️ パッケージが v2（Fusion）に対応しているかは
> [dbt package hub](https://hub.getdbt.com/) の v2 バッジで確認してください。

---

## 7.11 まとめ

- **汎用テスト**: 主キーに `unique` + `not_null`、外部キーに `relationships` は必須
- **単数テスト**: ビジネスルールの検証。`assert_` で始める
- **ユニットテスト**: ロジックの検証。複雑な分岐は必ず書く。仕様書になる
- v2 では引数は **`arguments:` の下**
- 日常は `dbt build`（テストが落ちたら下流を止めてくれる）
- 落ちたら `--store-failures` か `target/compiled/` で違反行を特定

**次へ**: [08. Jinja とマクロ](08-jinja-macros.md)
