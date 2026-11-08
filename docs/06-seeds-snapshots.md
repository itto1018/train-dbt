# 06. シードとスナップショット

---

# Part A. シード（seeds）

**CSV ファイルをそのままテーブルにする**機能です。

## 6.1 使いどころ

| 向いている | 向いていない |
| --- | --- |
| 国コード・都道府県などのマスタ | 実データ全般 |
| 部署コードと部署名の対応表 | 大きなファイル（数MB以上） |
| 分析用のカテゴリ分類テーブル | 頻繁に更新されるデータ |
| **学習・テスト用のサンプルデータ** | 機密情報（Git に載るため） |

> 💡 seeds は Git で管理されます。**「手で管理する小さな表」**が本来の用途です。
> 実データの投入に使うものではありません。

## 6.2 使い方

`seeds/country_codes.csv`:

```csv
country_code,country_name
JP,Japan
US,United States
```

```bash
dbt seed
```

これで `country_codes` テーブルができ、`{{ ref('country_codes') }}` で参照できます。

## 6.3 設定

`dbt_project.yml`:

```yaml
seeds:
  jaffle_shop:
    +schema: raw              # 出力先スキーマ
    raw_survey_choices:
      +column_types:          # 型推論に任せず明示する
        choice_value: integer
        is_missing: boolean
```

> 💡 **`column_types` は明示することを強く推奨します。**
> 型推論は「先頭数行を見て決める」ため、途中から値が変わると事故ります。
> 例: 郵便番号 `0120` が integer と推論されて `120` になる、など。

## 6.4 更新時の注意

```bash
dbt seed                  # 差分がなければ何もしない場合がある
dbt seed --full-refresh   # CSV を変更したらこちら
```

> ⚠️ **CSV を編集したのに反映されない**のは seeds の定番事故です。
> `--full-refresh` を付けてください。

## 6.5 seeds へのテスト

モデルと同じようにテストを書けます。

`seeds/schema.yml`:

```yaml
version: 2

seeds:
  - name: raw_survey_responses
    description: "アンケート回答の生データ"
    columns:
      - name: response_id
        data_tests: [unique, not_null]
```

### 🖐 手を動かす

本リポジトリの seed はアンケートデータ（`seeds/raw_survey_*.csv`）です。
まだ型設定もテストも書いていないので、自分で足してみましょう。

```bash
cd jaffle_shop
dbt seed --full-refresh
dbt show --inline "select * from {{ ref('raw_survey_responses') }} limit 5"

# 推論された型を確認する（customer_id や Q4_5 は何型になった？）
duckdb dev.duckdb -c "describe raw_survey_responses"
```

1. `dbt_project.yml` で `raw_survey_responses` の全列を `varchar` に固定する
   （生データの汚れを残したまま取り込み、型変換は staging 層で行うため）
2. `seeds/schema.yml` を作り、`response_id` に `unique` / `not_null` を張る
3. `dbt seed --full-refresh && dbt test -s raw_survey_responses` で確認する

---

# Part B. スナップショット（snapshots）

**変更履歴を保存する**機能です。ディメンションモデリングでいう **SCD Type 2** を実装します。

## 6.6 解決する問題

顧客マスタに「住所」列があるとします。生データは常に**最新の値**しか持ちません。

```
顧客ID 1 の住所: 東京都  ← 先月は大阪府だったが、上書きされて失われた
```

これでは「先月の売上を、当時の住所別に集計する」ができません。
スナップショットは、**変更を検知して履歴行として積む**ことでこれを解決します。

```
customer_id | address | dbt_valid_from | dbt_valid_to
1           | 大阪府   | 2026-01-01     | 2026-08-01    ← 過去の姿
1           | 東京都   | 2026-08-01     | null          ← 現在（null = 有効）
```

## 6.7 定義（YAML 形式）

`snapshots/snap_customers.yml`:

```yaml
snapshots:
  - name: snap_customers
    relation: ref('stg_customers')
    config:
      unique_key: customer_id
      strategy: check
      check_cols: [full_name]
```

```bash
dbt snapshot
```

> ⚠️ **v1 との違い**
> v1 では `snapshots/*.sql` に `{% snapshot %}` ブロックを書く形式でした。
> 現在は **YAML 形式が推奨**です。古い記事は `{% snapshot %}` 形式で書かれています。

## 6.8 2つの戦略

### timestamp 戦略（推奨）

更新日時の列がある場合はこちら。**確実で速い**。

```yaml
    config:
      unique_key: customer_id
      strategy: timestamp
      updated_at: updated_at_column
```

`updated_at` が前回より新しければ「変更あり」と判定します。

### check 戦略

更新日時が無い場合の代替。指定した列の**値を突き合わせて**変更を検知します。

```yaml
    config:
      unique_key: customer_id
      strategy: check
      check_cols: [full_name, address]     # 監視する列
      # check_cols: all                     # 全列を監視
```

> 💡 `check_cols: all` は列が増えるたびに履歴が積まれるので、
> 本当に履歴が必要な列だけを明示するほうが安全です。

## 6.9 自動的に付く列

| 列 | 意味 |
| --- | --- |
| `dbt_scd_id` | 履歴行のユニークID |
| `dbt_updated_at` | その行が記録された時刻 |
| `dbt_valid_from` | この値が有効になった時刻 |
| `dbt_valid_to` | この値が無効になった時刻（**null = 現在有効**） |

### 現在有効な行だけを取り出す

```sql
select * from {{ ref('snap_customers') }}
where dbt_valid_to is null
```

### ある時点の姿を復元する

```sql
select * from {{ ref('snap_customers') }}
where '2026-05-01' >= dbt_valid_from
  and ('2026-05-01' < dbt_valid_to or dbt_valid_to is null)
```

## 6.10 運用上の鉄則

> ⚠️ **スナップショットは「実行した時点」しか記録できません。**
> 1日1回実行しているなら、1日以内の変更は取りこぼします。
> 過去に遡って作り直すことは**できません**。
> 「履歴が必要かもしれない」テーブルは、**早い段階でスナップショットを仕掛けておく**のが鉄則です。

その他の注意点:

- スナップショットは **`dbt build` に含まれます**が、`dbt run` には含まれません
- 対象は**できるだけ生データに近い層**にする（加工後だと、加工ロジックの変更で履歴が汚れる）
- `unique_key` が重複していると履歴が壊れます。事前に `unique` テストを

### 🖐 手を動かす

```bash
cd jaffle_shop

cat > snapshots/snap_customers.yml <<'YAML'
snapshots:
  - name: snap_customers
    relation: ref('stg_customers')
    config:
      unique_key: customer_id
      strategy: check
      check_cols: [full_name]
YAML

dbt snapshot
dbt show --inline "select customer_id, full_name, dbt_valid_from, dbt_valid_to from snap_customers limit 5"

# 元データを変えてもう一度実行すると、履歴が2行になる様子を観察できる
```

確認したら削除しておいてください。

```bash
rm snapshots/snap_customers.yml
```

---

## 6.11 まとめ

| | seeds | snapshots |
| --- | --- | --- |
| 目的 | 小さなマスタを Git で管理 | 変更履歴の保存（SCD Type 2） |
| 入力 | CSV ファイル | 既存のモデル/ソース |
| 更新 | `dbt seed --full-refresh` | `dbt snapshot`（積み上げ） |
| 遡及 | いつでも作り直せる | **遡って作れない** |

**次へ**: [07. テスト](07-tests.md)
