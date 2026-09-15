# 05. 補講: 高度なモデル

**出題領域1のうち、本教材で扱っていない項目をカバーします。**

> ⚠️ この章の機能は **dbt Fusion（v2）では未対応**のため、手元で実行できません。
> 「動かして覚える」ができない領域なので、**知識問題として暗記**してください。

---

## 5.1 microbatch incremental 戦略

### 何を解決するのか

大規模な時系列データを、**時間で区切った独立したバッチ**として処理します。
`is_incremental()` による条件分岐を書かずに済むのが最大の利点です。

```
従来の incremental        microbatch
─────────────────        ─────────────────
1回の巨大なクエリ          日次などの小さなバッチに分割
is_incremental() で分岐    event_time で自動フィルタ
失敗したら全部やり直し      失敗したバッチだけ再実行
バックフィルは自作ロジック   --event-time-start/end で指定
```

### 必須の config

| config | 内容 | 必須 |
| --- | --- | --- |
| **`event_time`** | 行が発生した時刻を示す列 | ✅ |
| **`batch_size`** | バッチの粒度。`hour` / `day` / `month` / `year` | ✅ |
| **`begin`** | 初回・フルリフレッシュ時の開始地点 | ✅ |
| `lookback` | 最新バッチより前の何バッチを再処理するか（遅延到着データ対策） | 任意（既定 1） |

```sql
{{ config(
    materialized='incremental',
    incremental_strategy='microbatch',
    event_time='transaction_date',
    begin='2023-01-01',
    batch_size='day',
    lookback=3,
    unique_key='sales_id',
    full_refresh=false
) }}

select * from {{ source('sales', 'transactions') }}
-- ← is_incremental() は不要。dbt が自動でフィルタする
```

> ⚠️ **アダプタごとの追加必須 config**
> - dbt-postgres → `unique_key`
> - dbt-spark / dbt-bigquery → `partition_by`

### 動作の特徴

| 特徴 | 内容 |
| --- | --- |
| **自動フィルタ** | `event_time` が設定された**上流モデルも**バッチの時間範囲で自動的に絞られる |
| **独立性** | 各バッチは独立した原子的なクエリとして実行される |
| **冪等性** | 同じバッチを何度処理しても同じ結果になる |
| **プラットフォーム最適化** | Postgres→`merge` / Redshift・Snowflake→`delete+insert` / BigQuery・Spark→`insert_overwrite` / Databricks→`replace_where` |

### バックフィル

```bash
# 期間を指定して再処理（両方が必須。片方だけはエラー）
dbt run --event-time-start "2024-09-01" --event-time-end "2024-09-04"

# フルリフレッシュ + 期間指定
dbt run --full-refresh --event-time-start "2024-01-01" --event-time-end "2024-02-01"

# 失敗したバッチだけ再実行
dbt retry
```

> ⚠️ **すべての時刻は UTC** で扱われます。
> `--event-time-start` と `--event-time-end` は**両方セットで指定**する必要があります。

---

## 5.2 Python モデル

### 基本形

`models/` 配下に **`.py` ファイル**を置きます。
**`model(dbt, session)` という名前と引数の関数**が必須です。

```python
# models/my_python_model.py
def model(dbt, session):
    dbt.config(
        materialized="table",
        packages=["pandas"]
    )

    orders_df = dbt.ref("stg_orders")          # 他モデルの参照
    # raw = dbt.source("source_name", "table") # ソースの参照

    result_df = orders_df.filter(orders_df["amount"] > 100)

    return result_df                            # DataFrame を1つ返す
```

| 要素 | 内容 |
| --- | --- |
| `dbt` 引数 | dbt がモデルごとに生成するクラス。`ref` / `source` / `config` / `this` を持つ |
| `session` 引数 | データプラットフォームへの接続（SnowparkSession / SparkSession など） |
| **戻り値** | **DataFrame を1つ**返さなければならない |

### SQL からの参照

```sql
select * from {{ ref('my_python_model') }}   -- Jinja の ref() で普通に参照できる
```

### 設定の3通り

1. `.py` 内の `dbt.config(...)` — **リテラル値のみ**（文字列・真偽値・数値）
2. YAML の `config:` — 複雑な設定はこちら
3. `dbt_project.yml`

```python
dbt.this.schema          # 自身のスキーマ
dbt.this.identifier      # 自身のテーブル名
dbt.is_incremental       # 差分実行かどうか
dbt.config.get("key")    # 設定値の取得（先に YAML で定義が必要）
```

### 対応プラットフォーム

**Snowflake（Snowpark）/ BigQuery（Dataproc）/ Databricks（PySpark）** のみ。

### ⚠️ 制限（出題ポイント）

| 制限 | 内容 |
| --- | --- |
| **マテリアライゼーション** | **`table` と `incremental` のみ**。`view` / `ephemeral` は不可 |
| **ephemeral の参照** | **できない** |
| **contract** | **付けられない** |
| `print()` | dbt のログに出力**されない** |
| 性能・コスト | SQL モデルより**遅く高価**（汎用コンピュートが必要） |

> 💡 **Python モデルは「SQL で書けないこと」専用**です。
> 機械学習の前処理、API 的な複雑な変換、統計処理など。
> SQL で書けるものは SQL で書くのが原則です。

---

## 5.3 dry-run

**実際にデータを書き込まずに、SQL の妥当性を検証**する仕組みです。

```bash
dbt compile        # Jinja を展開して SQL を生成（DB には書き込まない）
```

| コマンド | DB への影響 |
| --- | --- |
| `dbt parse` | なし（YAML/Jinja のパースのみ） |
| `dbt compile` | なし（SQL を生成するだけ） |
| `dbt run` | **テーブル/ビューを作成する** |

> 💡 CI で「壊れた SQL がマージされないこと」を確認する最も軽い方法が
> `dbt parse` → `dbt compile` の2段構えです。
> 実行コストをかけずに、列名の typo や参照ミスを検出できます。

---

## 5.4 その他のマテリアライゼーション

出題範囲に含まれるが Fusion では未対応のものです。

| 種類 | 内容 |
| --- | --- |
| **materialized view** | DWH のマテリアライズドビュー機能を使う。DWH 側が自動更新する |
| **dynamic table**（Snowflake） | 同上。Snowflake 固有 |
| **カスタムマテリアライゼーション** | マクロで独自のマテリアライズ方法を定義する |

```sql
{{ config(materialized='materialized_view') }}
```

> 💡 materialized view は「**dbt が更新するのではなく、DWH が更新する**」点が
> `table` との決定的な違いです。

---

## 5.5 incremental の `on_schema_change`

contract や列の増減に関わる、頻出の設定です。

```sql
{{ config(
    materialized='incremental',
    on_schema_change='append_new_columns'
) }}
```

| 値 | 挙動 |
| --- | --- |
| `ignore`（既定） | スキーマ変更を無視する |
| `fail` | スキーマが変わったらエラーにする |
| `append_new_columns` | 新しい列を追加する（既存列は削除しない） |
| `sync_all_columns` | 列の追加・削除を完全に同期する |

> ⚠️ **contract を有効にした incremental モデルでは、
> `on_schema_change` が `append_new_columns` または `fail` である必要があります。**

---

## 5.6 この章の暗記事項

- [ ] microbatch の必須 config は **`event_time` / `batch_size` / `begin`** の3つ
- [ ] microbatch では **`is_incremental()` が不要**
- [ ] `--event-time-start` と `--event-time-end` は**両方必須**、時刻は **UTC**
- [ ] Python モデルの関数は **`model(dbt, session)`**、戻り値は **DataFrame 1つ**
- [ ] Python モデルは **`table` / `incremental` のみ**、**contract 不可**、**ephemeral 参照不可**
- [ ] Python モデルは **Snowflake / BigQuery / Databricks のみ**
- [ ] `dbt compile` は DB に書き込まない
- [ ] contract 付き incremental は `on_schema_change` が `append_new_columns` か `fail`

**次へ**: [06. 模擬問題](06-practice-questions.md)
