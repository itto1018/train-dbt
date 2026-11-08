# 08. Jinja とマクロ

dbt の SQL は **Jinja テンプレート**です。これが「SQL では書けないこと」を可能にします。

---

## 8.1 Jinja の3つの記法

| 記法 | 名前 | 用途 |
| --- | --- | --- |
| `{{ ... }}` | 式 | **出力される**。`ref()`、変数、マクロ呼び出し |
| `{% ... %}` | 文 | **出力されない**。if / for / set などの制御 |
| `{# ... #}` | コメント | 出力されない |

```sql
{# これはコメント。コンパイル結果に残らない #}
{% set limit_rows = 100 %}          {# 出力されない #}
select * from {{ ref('stg_orders') }} limit {{ limit_rows }}   {# 出力される #}
```

---

## 8.2 変数と制御構文

### set

```sql
{% set payment_methods = ['credit_card', 'bank_transfer', 'coupon'] %}
{% set threshold = 1000 %}
```

### for ループ

本リポジトリの `int_payments_pivoted_to_orders` が実例です。

```sql
{% set payment_methods = ['credit_card', 'bank_transfer', 'coupon', 'gift_card'] %}

select
    order_id,
    {% for payment_method in payment_methods -%}
    sum(case when payment_method = '{{ payment_method }}' then amount else 0 end)
        as {{ payment_method }}_amount,
    {% endfor -%}
    sum(amount) as total_amount
from {{ ref('stg_payments') }}
group by order_id
```

**支払方法が増えてもリストに1行足すだけ**で、列が自動的に増えます。

### if 分岐

```sql
select *
from {{ ref('stg_orders') }}
{% if target.name == 'dev' %}
where order_date >= current_date - interval 7 day   {# 開発中は直近1週間だけ #}
{% endif %}
```

### ホワイトスペース制御

`{%-` と `-%}` は前後の空白・改行を削ります。

```sql
{% for x in list -%}      {# 後ろの改行を削る #}
{%- endfor %}             {# 前の改行を削る #}
```

生成される SQL の見た目が汚くてもエラーにはなりませんが、
デバッグ時に読みづらいので付けておく習慣を推奨します。

### 🖐 手を動かす

```bash
cd jaffle_shop
cat models/intermediate/int_payments_pivoted_to_orders.sql   # Jinja 側
dbt compile -s fct_orders
cat target/compiled/jaffle_shop/models/marts/fct_orders.sql  # 展開後
```

for ループが 4 つの `sum(case when ...)` に展開されていることを確認してください。

---

## 8.3 マクロ

**SQL の関数**です。同じ式を複数のモデルで使うときに切り出します。

`macros/cents_to_dollars.sql`:

```sql
{% macro cents_to_dollars(column_name, scale=2) -%}
    round(cast({{ column_name }} as numeric) / 100, {{ scale }})
{%- endmacro %}
```

使う側:

```sql
select
    {{ cents_to_dollars('amount') }} as amount,
    {{ cents_to_dollars('tax', 0) }} as tax
from {{ source('jaffle_shop', 'raw_payments') }}
```

- `macros/` 配下に置けば自動的に読み込まれる
- ファイル名とマクロ名は一致していなくてもよい（が、揃えるべき）
- デフォルト引数が使える

### 実務で効くマクロの例

```sql
{# 日付の共通処理 #}
{% macro to_jst(column_name) -%}
    {{ column_name }} + interval 9 hour
{%- endmacro %}

{# NULL 安全な除算 #}
{% macro safe_divide(numerator, denominator) -%}
    case when {{ denominator }} = 0 then null
         else cast({{ numerator }} as numeric) / {{ denominator }} end
{%- endmacro %}
```

> 💡 **マクロを作る基準**
> 「同じ式を3箇所以上で書いている」または「計算式にビジネス上の意味がある」場合。
> 1〜2箇所なら直接書いたほうが読みやすいことが多いです。**過剰な抽象化は可読性を下げます。**

---

## 8.4 変数（var）

`dbt_project.yml`:

```yaml
vars:
  start_date: '2026-01-01'
  target_region: 'JP'
```

モデル側:

```sql
select * from {{ ref('stg_orders') }}
where order_date >= '{{ var("start_date") }}'
```

デフォルト値付き:

```sql
{{ var('start_date', '1900-01-01') }}
```

コマンドラインから上書き:

```bash
dbt run --vars '{start_date: 2026-06-01}'
```

> ⚠️ 定義されていない変数を `var()` で参照すると、v2 では**パース時にエラー**になります。
> デフォルト値を付けるか、`dbt_project.yml` に必ず定義してください。

---

## 8.5 環境変数（env_var）

認証情報など、Git に載せたくない値に使います。

```yaml
# profiles.yml
outputs:
  prod:
    type: bigquery
    project: "{{ env_var('GCP_PROJECT') }}"
```

```sql
{{ env_var('MY_SETTING', 'default_value') }}
```

---

## 8.6 組み込み変数

| 変数 | 内容 |
| --- | --- |
| `{{ this }}` | 今作っているモデル自身の完全修飾名 |
| `{{ target.name }}` | 現在のターゲット名（dev / prod） |
| `{{ target.schema }}` | 出力先スキーマ |
| `{{ target.type }}` | アダプタ種別（duckdb / bigquery ...） |
| `{{ run_started_at }}` | 実行開始時刻 |
| `{{ invocation_id }}` | 実行ごとの一意ID |

### 環境による出し分け

```sql
{{ config(
    materialized='table' if target.name == 'prod' else 'view'
) }}
```

本番だけテーブル化して、開発ではビューで軽く回す、といった使い分けができます。

---

## 8.7 マクロの単体実行

```bash
dbt run-operation <macro_name> --args '{key: value}'
```

DDL を流したり、メンテナンス用の処理を実行するのに使います。

```sql
{% macro drop_old_schemas() %}
  {% set sql %}
    drop schema if exists dbt_old cascade
  {% endset %}
  {% do run_query(sql) %}
{% endmacro %}
```

```bash
dbt run-operation drop_old_schemas
```

---

## 8.8 hooks

モデルの前後や、実行全体の前後に SQL を差し込めます。

```sql
{{ config(
    post_hook="grant select on {{ this }} to role analyst"
) }}
```

`dbt_project.yml`:

```yaml
on-run-start:
  - "create schema if not exists {{ target.schema }}"
on-run-end:
  - "{{ log_run_results() }}"
```

| hook | タイミング |
| --- | --- |
| `pre_hook` | そのモデルの実行**直前** |
| `post_hook` | そのモデルの実行**直後** |
| `on-run-start` | `dbt run` 全体の開始時 |
| `on-run-end` | `dbt run` 全体の終了時 |

---

## 8.9 Jinja を使いすぎない

> ⚠️ **最重要の注意点**
>
> Jinja は強力すぎるので、やろうと思えば何でも書けてしまいます。
> しかし **Jinja が増えるほど、SQL は読めなくなります**。
>
> ```sql
> {% for col in get_columns() %}{% if col.name not in exclude %}...
> ```
>
> こうなったモデルは、半年後に誰も触れません。
>
> **判断基準:**
> - 列が動的に増減する → Jinja で正解
> - 同じ式の繰り返し → マクロで正解
> - 「かっこいいから」 → **べた書きのほうが良い**

---

## 8.10 まとめ

- `{{ }}` は出力、`{% %}` は制御、`{# #}` はコメント
- for ループは「列が動的に増える」ケースで威力を発揮する
- マクロは3箇所以上での重複か、ビジネス的意味がある式に限る
- 迷ったら `dbt compile` で展開結果を見る
- **Jinja は控えめに**

**次へ**: [09. YAML と設定](09-yaml-config.md)
