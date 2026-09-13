# 04. マテリアライゼーション

**同じ SELECT 文を、どういう物理形態で DWH に落とすか**の指定です。
dbt を実務で使ううえで、最も費用対効果に直結する設定です。

---

## 4.1 4つの基本形

| 種類 | 生成されるもの | ビルド時間 | クエリ速度 | 使いどころ |
| --- | --- | --- | --- | --- |
| `view` | ビュー | 速い | 遅い | staging 層、軽い変換 |
| `table` | テーブル（毎回作り直し） | 遅い | 速い | marts 層、参照頻度が高いもの |
| `incremental` | テーブル（差分更新） | 速い | 速い | 大規模ログ、日次追記 |
| `ephemeral` | なし（CTE に展開） | — | — | 他モデル専用の中間処理 |

```sql
{{ config(materialized='table') }}
```

### 判断フローチャート

```
そのモデルは他モデルからしか使われない？
  └ Yes → ephemeral（ただし複数箇所から使うなら view/table を検討）
  └ No
      データ量は大きい？（数千万行〜）
        └ No  → 変換は軽い？
                  └ Yes → view
                  └ No  → table
        └ Yes → 追記型のデータ？（過去分が変わらない）
                  └ Yes → incremental
                  └ No  → table
```

> 💡 **迷ったら `view` から始めてください。**
> 遅くなってから `table` に変え、それでも重いなら `incremental` にする。
> 最初から incremental にすると、複雑さだけ増えて何も得られないことが多いです。

---

## 4.2 view

```sql
{{ config(materialized='view') }}
```

- 実データを持たない。クエリのたびに元テーブルを読む
- ビルドは一瞬。ストレージも消費しない
- **参照されるたびに計算が走る**ので、重い変換や多段の view は遅くなる

**staging 層のデフォルト**にするのが定石です（本リポジトリもそうしています）。

---

## 4.3 table

```sql
{{ config(materialized='table') }}
```

- 毎回 `create table as select ...` で**全件作り直す**
- クエリは速い。BI から叩かれる marts 層はこれ
- データ量が増えるとビルド時間が線形に伸びる

---

## 4.4 ephemeral

```sql
{{ config(materialized='ephemeral') }}
```

- DWH には**何も作られない**
- このモデルを `ref()` した先で、**CTE として埋め込まれる**

本リポジトリの `int_payments_pivoted_to_orders` がこれです。

### 🖐 手を動かす

```bash
cd jaffle_shop
dbt compile -s fct_orders
cat target/compiled/jaffle_shop/models/marts/fct_orders.sql
```

`int_payments_pivoted_to_orders` の中身が、`fct_orders` の SQL の中に
**CTE として展開されている**ことを確認してください。

**注意点:**

- `dbt run` のログでは `no-op`（何もしない）と表示されるのが正常
- 実体が無いので **SELECT して中身を確認できない**（デバッグしづらい）
- 多くのモデルから参照されると、その分だけ SQL が重複して展開される

> 💡 ephemeral が向くのは「1〜2箇所からしか使われない、短い中間処理」です。
> 3箇所以上から使われるなら view か table にしたほうが、デバッグも性能も楽になります。

---

## 4.5 incremental — 差分更新

大規模データの要。**新しい行だけを追加/更新**します。

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id'
) }}

select *
from {{ ref('stg_orders') }}

{% if is_incremental() %}

  -- 初回フルビルド時はこのブロックは無視される
  where order_date > (select coalesce(max(order_date), '1900-01-01') from {{ this }})

{% endif %}
```

### 仕組み

| 実行 | 挙動 |
| --- | --- |
| **初回**（テーブルが無い） | `is_incremental()` が false。全件を `create table as` |
| **2回目以降** | `is_incremental()` が true。`where` が効いて差分だけ取得し、既存テーブルに反映 |
| **`--full-refresh`** | `is_incremental()` が false。全件作り直し |

### 重要な部品

| 部品 | 役割 |
| --- | --- |
| `is_incremental()` | 差分実行かどうかの判定。**これが無いと初回ビルドが失敗する** |
| `{{ this }}` | 今作っているテーブル自身への参照 |
| `unique_key` | これが一致する行は INSERT ではなく UPDATE（重複を防ぐ） |

### incremental_strategy

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge'
) }}
```

| 戦略 | 挙動 |
| --- | --- |
| `append` | ひたすら追加。重複排除しない。最速 |
| `merge` | `unique_key` で突き合わせて UPDATE or INSERT |
| `delete+insert` | 該当キーを削除してから挿入 |

使える戦略は DWH（アダプタ）によって異なります。

### 🖐 手を動かす

```bash
cd jaffle_shop

# 1. incremental モデルを作る
cat > models/marts/fct_orders_incremental.sql <<'SQL'
{{ config(materialized='incremental', unique_key='order_id') }}

select * from {{ ref('fct_orders') }}

{% if is_incremental() %}
where order_date > (select coalesce(max(order_date), '1900-01-01') from {{ this }})
{% endif %}
SQL

dbt run -s fct_orders_incremental          # 初回: 全件
dbt run -s fct_orders_incremental          # 2回目: 差分ゼロ（速い）
dbt run -s fct_orders_incremental --full-refresh   # 作り直し

# コンパイル結果の差を見る
cat target/compiled/jaffle_shop/models/marts/fct_orders_incremental.sql
```

2回目の実行で `where` 句が生成されていることを確認してください。

### incremental の落とし穴

| 罠 | 対策 |
| --- | --- |
| 過去データが後から更新される | `unique_key` + `merge` にする。それでも取りこぼすなら定期 full-refresh |
| 遅れて届くデータ（late arriving） | `where` の境界に余裕を持たせる（例: `max(date) - interval 3 day`） |
| ロジックを変えたのに反映されない | **`--full-refresh` が必要**。これを忘れて「バグった」と騒ぐのが最頻出事故 |
| 初回ビルドが失敗する | `is_incremental()` の外に `{{ this }}` を書いていないか確認 |

> 💡 **incremental は「最適化」であって「設計」ではありません。**
> まず table で正しく動くものを作り、遅くなってから incremental 化してください。

---

## 4.6 その他のマテリアライゼーション

`materialized view` / `dynamic table` / `microbatch` / カスタムマテリアライゼーションなどは
DWH やエンジンのバージョンによって対応状況が異なります。
dbt Fusion (v2) では **table / view / incremental / ephemeral** と、
snapshot・seed・test が使う内部マテリアライゼーションが対応済みです。

---

## 4.7 まとめ

- staging は `view`、marts は `table` から始める
- `ephemeral` はデバッグしづらいので使いどころを絞る
- `incremental` は `is_incremental()` + `{{ this }}` + `unique_key` の3点セット
- **ロジックを変えたら `--full-refresh`**

**次へ**: [05. ソース](05-sources.md)
