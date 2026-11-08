# 09. YAML と設定

dbt の挙動は YAML で制御します。どこに何を書くかを整理します。

---

## 9.1 ファイルの役割

| ファイル | 役割 | Git |
| --- | --- | --- |
| `dbt_project.yml` | プロジェクト設定。**必須** | ✅ |
| `profiles.yml` | 接続情報 | ❌（認証情報を含むため） |
| `models/**/*.yml` | モデル/ソース/テストの定義 | ✅ |
| `packages.yml` | 依存パッケージ | ✅ |
| `selectors.yml` | 名前付きセレクタ | ✅ |

---

## 9.2 dbt_project.yml

```yaml
name: 'jaffle_shop'              # プロジェクト名（識別子）
version: '1.0.0'
config-version: 2

profile: 'jaffle_shop'           # profiles.yml のトップレベルキーと一致必須

# ディレクトリの場所（通常は変更しない）
model-paths: ["models"]
seed-paths: ["seeds"]
test-paths: ["tests"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]
analysis-paths: ["analyses"]

clean-targets:                   # dbt clean で消す対象
  - "target"
  - "dbt_packages"

# ---- リソースごとのデフォルト設定 ----
models:
  jaffle_shop:                   # ← プロジェクト名
    staging:                     # ← models/staging/ 配下
      +materialized: view
    marts:
      +materialized: table

seeds:
  jaffle_shop:
    raw_survey_choices:
      +column_types:
        choice_value: integer
        is_missing: boolean

vars:
  start_date: '2026-01-01'
```

> ⚠️ `profile:` の値と `profiles.yml` のトップレベルキーが一致していないと
> `Could not find profile named 'xxx'` になります。最頻出のセットアップエラーです。

### `+` 記号の意味

`+` が付いたキーは**設定**、付いていないキーは**ディレクトリ名**です。

```yaml
models:
  jaffle_shop:        # プロジェクト名
    marts:            # ディレクトリ名
      core:           # サブディレクトリ名
        +materialized: table    # 設定
        +tags: ['core']         # 設定
```

### 継承と優先順位

設定は**より深い階層・より具体的な指定が勝ちます**。

```
モデルファイルの {{ config() }}
    ↓ 勝つ
models/**/*.yml の config:
    ↓ 勝つ
dbt_project.yml の深い階層
    ↓ 勝つ
dbt_project.yml の浅い階層
```

### 🖐 手を動かす

```bash
cd jaffle_shop
cat dbt_project.yml

# staging は view、marts は table になっているか確認
dbt ls -s "config.materialized:view" --resource-types model
dbt ls -s "config.materialized:table" --resource-types model
```

---

## 9.3 プロパティファイル（models/**/*.yml）

モデル・ソース・テストの定義を書くファイルです。名前は自由ですが、慣習があります。

| 慣習的な名前 | 内容 |
| --- | --- |
| `schema.yml` | モデルの定義とテスト |
| `_sources.yml` | ソース定義（`_` 始まりで先頭に並ぶ） |
| `_models.yml` | モデル定義 |

### 全体構造

```yaml
version: 2

models:
  - name: stg_orders
    description: "注文のステージングモデル"
    config:
      materialized: view
      tags: ['staging']
    columns:
      - name: order_id
        description: "注文ID（主キー）"
        data_tests: [unique, not_null]

sources:
  - name: raw
    tables:
      - name: orders

seeds:
  - name: raw_survey_responses
    columns:
      - name: response_id
        data_tests: [unique]

snapshots:
  - name: snap_customers
    relation: ref('stg_customers')
    config:
      unique_key: customer_id
      strategy: check
      check_cols: [full_name]

unit_tests:
  - name: test_full_name
    model: stg_customers
    given: [...]
    expect: {...}

exposures:
  - name: sales_dashboard
    type: dashboard
    depends_on: [ref('fct_orders')]
    owner: {name: Data Team}
```

> ⚠️ **同じモデルを2つの YAML ファイルで定義するとエラーになります。**
> ```
> Found duplicate resource definitions for model named 'fct_orders'
> in ['models/marts/_extra.yml', 'models/marts/schema.yml']
> ```
> 1モデル = 1箇所の定義に統一してください。

---

## 9.4 YAML ファイルの分け方

プロジェクトが育つと `schema.yml` が肥大化します。推奨は次のどちらかです。

```
# A. ディレクトリごとに1ファイル（小〜中規模。本リポジトリはこれ）
models/staging/schema.yml
models/marts/schema.yml

# B. モデルごとに1ファイル（大規模）
models/marts/fct_orders.sql
models/marts/fct_orders.yml
models/marts/dim_customers.sql
models/marts/dim_customers.yml
```

> 💡 B は「SQL と定義が隣にある」ので保守しやすい反面、ファイル数が増えます。
> 10モデルを超えたあたりで B への移行を検討してください。

---

## 9.5 パッケージ

`packages.yml`:

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]

  # Git から直接
  - git: "https://github.com/org/repo.git"
    revision: v1.0.0

  # ローカル
  - local: ../shared_macros
```

```bash
dbt deps        # dbt_packages/ に取得される
```

### dbt_utils の代表的なもの

| マクロ/テスト | 用途 |
| --- | --- |
| `dbt_utils.star(from=ref('x'), except=['col'])` | 列の除外指定付き `select *` |
| `dbt_utils.date_spine(...)` | 日付テーブルの生成 |
| `dbt_utils.surrogate_key([...])` | 複合キーからサロゲートキー生成 |
| `dbt_utils.unique_combination_of_columns` | 複合主キーの一意性テスト |
| `dbt_utils.accepted_range` | 数値の範囲テスト |
| `dbt_utils.equality` | 2モデルの内容一致テスト |

> ⚠️ パッケージが **v2（Fusion）対応かどうか**は
> [dbt package hub](https://hub.getdbt.com/) の v2 バッジで確認してください。
> 未対応パッケージは Fusion では動作しません。

---

## 9.6 名前付きセレクタ

複雑なセレクタに名前を付けられます。

`selectors.yml`:

```yaml
selectors:
  - name: nightly
    description: 夜間バッチで回す対象
    definition:
      union:
        - method: tag
          value: nightly
        - method: path
          value: models/marts
```

```bash
dbt build --selector nightly
```

チーム内で「どれを回すか」の定義を共有したいときに有効です。

---

## 9.7 profiles.yml と環境

```yaml
jaffle_shop:
  target: dev                  # デフォルトのターゲット
  outputs:
    dev:
      type: duckdb
      path: dev.duckdb
      threads: 4
    prod:
      type: duckdb
      path: prod.duckdb
      threads: 8
```

```bash
dbt build                # dev（デフォルト）
dbt build --target prod  # prod
```

> ⚠️ **v2 では profiles.yml の探索順が「カレントディレクトリ → ホーム」**です。
> 環境変数で指定する場合、v2 のキー名は `DBT_PROFILES_DIR` ではなく
> **`DBT_ENGINE_PROFILES_DIR`** です。

環境の分け方の実践は [12. 開発ワークフロー](12-workflow.md) を参照してください。

---

## 9.8 まとめ

- `dbt_project.yml` の `profile:` と `profiles.yml` のキーを一致させる
- `+` 付きが設定、無しがディレクトリ名
- 設定は具体的なほうが勝つ
- 1モデルの定義は1つの YAML にまとめる
- パッケージは v2 対応バッジを確認してから使う

**次へ**: [10. ドキュメントとリネージ](10-docs-lineage.md)
