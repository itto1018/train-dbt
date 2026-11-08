# 05. ソース

**ソース = dbt が作っていない、外部から取り込まれた生テーブル**への参照です。

---

## 5.1 なぜ source() が必要か

生テーブルを直接書くこともできます。

```sql
select * from raw.orders          -- ❌ 直書き
select * from {{ source('raw', 'orders') }}   -- ✅
```

`source()` を使うと得られるもの:

| 効果 | 内容 |
| --- | --- |
| **リネージの起点** | DAG に生データが現れ、どこから来たデータか追える |
| **一元管理** | スキーマ名が変わっても YAML 1箇所の修正で済む |
| **鮮度チェック** | `dbt source freshness` でデータの遅延を検知できる |
| **影響範囲** | `dbt ls -s source:raw+` で「この生テーブルを使っているモデル」が分かる |

---

## 5.2 定義

`models/staging/_sources.yml`:

```yaml
version: 2

sources:
  - name: raw                 # source() の第1引数
    description: "EL ツールが取り込んだ生データ"
    database: analytics       # 省略可
    schema: raw_data          # 省略時は name がスキーマ名として使われる
    tables:
      - name: orders          # source() の第2引数
        description: "注文の生データ"
        columns:
          - name: id
            description: "注文ID"
            data_tests: [unique, not_null]

      - name: customers
```

使う側:

```sql
select * from {{ source('raw', 'orders') }}
```

> 💡 **ソース定義は staging 層の入口だけで使います。**
> marts 層から直接 `source()` を呼ぶのは設計ミスです（層を飛ばしている）。
> 「1ソーステーブル = 1 staging モデル」を守ってください。

---

## 5.3 鮮度チェック（freshness）

「このテーブル、いつから更新されてないの？」を検知する仕組みです。

```yaml
version: 2

sources:
  - name: raw
    schema: main
    tables:
      - name: raw_orders
        config:
          loaded_at_field: created_at      # 更新時刻を示す列
          freshness:
            warn_after:  {count: 12, period: hour}
            error_after: {count: 24, period: hour}
```

```bash
dbt source freshness
```

- `warn_after` を超えたら警告
- `error_after` を超えたらエラー（CI を止められる）
- `period` は `minute` / `hour` / `day`

> ⚠️ **v1 との違い（重要）**
> v2 では `loaded_at_field` と `freshness` を **`config:` の下に置く**必要があります。
>
> ```yaml
> # ❌ v1 形式（v2 では "Ignored unexpected key" エラー）
> - name: raw_orders
>   loaded_at_field: created_at
>   freshness:
>     warn_after: {count: 12, period: hour}
>
> # ✅ v2 形式
> - name: raw_orders
>   config:
>     loaded_at_field: created_at
>     freshness:
>       warn_after: {count: 12, period: hour}
> ```

> ⚠️ **`loaded_at_field` は timestamp 型でなければなりません。**
> date 型の列を指定すると次のエラーになります。
> ```
> Source '...' loaded_at_field should have a timestamp type, but got Date32 type
> ```
> 日付しか無い場合は、鮮度チェックを諦めるか、EL 側で取り込み時刻の列を持たせてください。

### 階層的な設定

ソース全体にデフォルトを設定し、テーブル単位で上書きできます。

```yaml
sources:
  - name: raw
    config:
      freshness:
        warn_after: {count: 24, period: hour}   # raw 配下すべてのデフォルト
    tables:
      - name: orders
        config:
          freshness:
            warn_after: {count: 1, period: hour}  # orders だけ厳しく
      - name: countries
        config:
          freshness: null                          # マスタなのでチェックしない
```

---

## 5.4 ソースへのテスト

ソースにもテストを書けます。**生データの品質を入口で検知**できるので有効です。

```yaml
sources:
  - name: raw
    tables:
      - name: orders
        columns:
          - name: id
            data_tests: [unique, not_null]
          - name: customer_id
            data_tests:
              - relationships:
                  arguments:
                    to: source('raw', 'customers')
                    field: id
```

```bash
dbt test -s source:raw        # ソースのテストだけ実行
```

> 💡 **どこまでソースにテストを書くか**
> 生データは「直せない」ことが多いので、テストを厳しくしすぎると常時赤になります。
> 主キーの `unique` / `not_null` だけ張り、あとは staging 層で正規化してからテストするのが現実的です。

---

## 5.5 本リポジトリでの扱い

本リポジトリの注文系データは、アプリ DB から書き出した **Parquet ファイル**
（`jaffle_shop/data/*.parquet`）という想定です。DWH のテーブルではなくファイルなので、
`models/staging/sources.yml` で「このソースはファイルを読む」と指定しています。

```yaml
sources:
  - name: jaffle_shop
    config:
      meta:
        external_location: "read_parquet('data/{name}.parquet')"
    tables:
      - name: raw_orders
```

dbt-duckdb は `external_location` があると、`source()` をテーブル名の代わりに
この式へ展開します（`{name}` はテーブル名に置き換わる）。

```
【実務】  EL ツール → raw.orders (source) → stg_orders → ...
【本教材】 data/raw_orders.parquet → raw_orders (source) → stg_orders → ...
```

> 💡 **Parquet は型を持っている**
> CSV はただの文字列なので、型は読む側（seed の `column_types` など）が決めます。
> Parquet は列の型をファイル自体に保存しているため、`order_date` は最初から date 型です。

### 🖐 手を動かす

ソース定義を読み、`source()` がどう展開されるかを確認しましょう。

```bash
cd jaffle_shop

cat models/staging/sources.yml
dbt compile -s stg_orders
cat target/compiled/jaffle_shop/models/staging/stg_orders.sql   # read_parquet(...) になっている

dbt ls -s source:jaffle_shop+  # ソースの下流が一覧される
dbt test -s source:jaffle_shop # ソースに張ったテストだけ実行

# ファイルを直接のぞく（DuckDB CLI）
duckdb -c "describe select * from 'data/raw_orders.parquet'"
```

---

## 5.6 まとめ

- 生テーブルは必ず `source()` 経由で参照する
- ソース定義を使うのは **staging 層の入口だけ**
- 鮮度チェックは v2 では `config:` 配下に書く。`loaded_at_field` は timestamp 型
- ソースのテストは主キー中心に絞る

**次へ**: [06. シードとスナップショット](06-seeds-snapshots.md)
