# 03. モデル

モデルは **1ファイル = 1つの SELECT 文 = 1つのテーブル/ビュー** です。

---

## 3.1 最小のモデル

`models/staging/stg_customers.sql`:

```sql
select
    id as customer_id,
    first_name,
    last_name
from {{ source('jaffle_shop', 'raw_customers') }}
```

これだけで `dbt run` すると `create view stg_customers as (...)` が実行されます。

- **ファイル名がモデル名**になる（`stg_customers.sql` → `stg_customers`）
- セミコロンは**付けない**（dbt が CREATE 文で包むため）
- `CREATE TABLE` は**書かない**（materialized 設定で制御する）

---

## 3.2 `ref()` — dbt の心臓部

```sql
select * from {{ ref('stg_orders') }}
```

コンパイルすると `"dev"."main"."stg_orders"` のような完全修飾名に置き換わります。

**テーブル名を直接書いてはいけません。** `ref()` を使うことで dbt が得るものは:

| 効果 | 内容 |
| --- | --- |
| **依存解決** | DAG が自動構築され、実行順序が決まる |
| **環境切り替え** | dev / prod でスキーマが自動的に切り替わる |
| **影響範囲の特定** | `dbt ls -s <model>+` で下流を洗い出せる |
| **リネージ図** | ドキュメントの DAG に線が引かれる |

> 💡 **これが dbt を使う最大の理由です。**
> `ref()` を使わずに直書きすると、dbt はただの「SQL 実行ツール」に成り下がります。

### 別プロジェクト（パッケージ）のモデルを参照

```sql
{{ ref('package_name', 'model_name') }}
```

---

## 3.3 `source()` — 生データへの参照

dbt が作っていない、外部から取り込まれたテーブルを参照するときに使います。

```sql
select * from {{ source('raw', 'orders') }}
```

定義は YAML 側に書きます。詳細は [05. ソース](05-sources.md)。

> 💡 **`ref()` と `source()` の使い分け**
> - `source()` … dbt の**外**から来たテーブル（EL ツールが入れた生データ）
> - `ref()` … dbt が**作った**もの（モデル、シード、スナップショット）
>
> 本リポジトリでも staging 層の入口（`stg_*`）だけが `source()` で、それ以外はすべて `ref()` です。
> 例外は seed で、アンケートデータ（`raw_survey_*`）は seed なので `ref()` で参照します。

---

## 3.4 CTE で読みやすく書く

dbt のモデルは長くなりがちなので、CTE で段階を分けるのが定石です。

```sql
with source as (

    select * from {{ source('jaffle_shop', 'raw_orders') }}

),

renamed as (

    select
        id       as order_id,
        user_id  as customer_id,
        order_date,
        status
    from source

)

select * from renamed
```

**推奨される型:**

1. 先頭で `ref()` / `source()` を CTE として「import」する
2. 途中の CTE で加工する
3. 最後は `select * from <最終CTE>` で終える

こうすると、どのモデルに依存しているかがファイル冒頭で一目で分かります。

---

## 3.5 設定（config）の書き方と優先順位

モデルの設定は **3か所**に書けます。

### ① モデルファイル内（最優先）

```sql
{{ config(
    materialized='table',
    tags=['daily'],
    schema='marts'
) }}

select ...
```

### ② YAML ファイル

```yaml
models:
  - name: fct_orders
    config:
      materialized: table
      tags: ['daily']
```

### ③ `dbt_project.yml`（最も弱い。デフォルト値として使う）

```yaml
models:
  jaffle_shop:
    staging:
      +materialized: view     # staging/ 配下すべてのデフォルト
    marts:
      +materialized: table
```

### 優先順位

```
モデルファイル内の config()  >  YAML の config:  >  dbt_project.yml
（より具体的な指定が勝つ）
```

`dbt_project.yml` では **ディレクトリ階層が深いほど優先**されます。

> 💡 **使い分けの指針**
> - ディレクトリ全体の方針 → `dbt_project.yml`（例: staging は全部 view）
> - 個別モデルの例外 → モデルファイル内の `config()`
>
> 本リポジトリは前者でレイヤごとのデフォルトを決め、例外だけ個別指定しています。

### 🖐 手を動かす

```bash
cd jaffle_shop
cat dbt_project.yml | grep -A 10 "^models:"
```

`staging: +materialized: view` と `marts: +materialized: table` が
ディレクトリ単位で効いていることを確認してください。

---

## 3.6 主な config オプション

| オプション | 内容 |
| --- | --- |
| `materialized` | view / table / incremental / ephemeral |
| `schema` | 出力先スキーマ（デフォルトのスキーマに追記される） |
| `alias` | テーブル名をモデル名と変える |
| `tags` | セレクタ用のタグ |
| `enabled` | `false` にするとビルド対象から外れる |
| `pre_hook` / `post_hook` | 実行前後に走らせる SQL |
| `persist_docs` | description を DWH のコメントとして反映 |

```sql
{{ config(
    materialized='table',
    post_hook="create index on {{ this }} (order_id)"
) }}
```

`{{ this }}` は「今作っているモデル自身」を指します。

---

## 3.7 命名規則

命名は**チームの資産**です。最初に決めて、機械的に従ってください。

| プレフィックス | 層 | 意味 |
| --- | --- | --- |
| `stg_` | staging | ソースと 1:1。クレンジングのみ |
| `int_` | intermediate | 中間加工。他モデルから使われる前提 |
| `fct_` | marts | ファクト（出来事・トランザクション） |
| `dim_` | marts | ディメンション（マスタ・属性） |

**列の命名:**

- 主キーは `<エンティティ>_id`（`order_id`, `customer_id`）
- 真偽値は `is_` / `has_` で始める（`is_unpaid`）
- 日付は `_date`、日時は `_at`（`order_date`, `created_at`）
- 金額は単位を名前か description に明記する

> 💡 `id` という列名は使わないでください。JOIN したとき何の id か分からなくなります。
> staging 層で `id` → `order_id` にリネームするのが定石です。

---

## 3.8 まとめ

- モデルは SELECT 文。`CREATE` もセミコロンも書かない
- **参照は必ず `ref()` / `source()`**
- 設定は3か所に書けて、具体的な指定が勝つ
- 命名規則は最初に決めて機械的に従う

**次へ**: [04. マテリアライゼーション](04-materializations.md)
