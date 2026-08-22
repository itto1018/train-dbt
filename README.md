# train-dbt

dbt (data build tool) を学習するための練習用リポジトリです。
**サンプルデータとモデル一式を同梱済み**なので、環境構築後すぐに `dbt build` が動きます。

データウェアハウスには **DuckDB** を使います（ローカルファイル1つで完結。クラウドのアカウント・課金は不要）。

---

## リポジトリ構成

```
train-dbt/
├── README.md
├── train-dbt.code-workspace    # VS Code ワークスペース
├── .vscode/                    # 推奨拡張・設定・タスク
├── scripts/
│   └── generate_seed_data.py   # サンプルCSVの生成スクリプト（乱数シード固定）
└── jaffle_shop/                # ★ dbt プロジェクト本体
    ├── dbt_project.yml
    ├── profiles.yml
    ├── seeds/                  # サンプルデータ（CSV）
    ├── models/
    │   ├── staging/
    │   ├── intermediate/
    │   └── marts/
    ├── macros/
    ├── tests/
    └── analyses/
```

---

## 1. dbt とは

SQL で書いた `SELECT` 文を、依存関係を解決しながら
テーブル / ビューとしてデータウェアハウスに構築してくれるツールです。

| dbt が担当すること | 担当しないこと |
| --- | --- |
| SQL の依存解決・実行順序の決定（DAG） | データの抽出・ロード（EL部分） |
| モデルのマテリアライズ（table / view / incremental） | ジョブスケジューリング（Airflow等の役割） |
| テスト（not_null, unique など）・ドキュメント生成 | BIダッシュボード |
| Jinja によるSQLのモジュール化・再利用 | |

いわゆる ELT の **T（Transform）** を担うレイヤーです。

- **dbt Core**: OSS の CLI。ローカルで動く。本リポジトリで使うのはこちら。
- **dbt Cloud**: SaaS 版。Web IDE・スケジューラ・CI が付属。

---

## 2. 前提ツール

| ツール | 用途 | 確認コマンド |
| --- | --- | --- |
| Python 3.10〜3.12 | dbt 本体の実行 | `python3 --version` |
| uv | Python 環境・依存管理（推奨） | `uv --version` |
| git | バージョン管理 | `git --version` |

uv が未インストールの場合:

```bash
brew install uv
# または
curl -LsSf https://astral.sh/uv/install.sh | sh
```

> Python 3.13 以降はアダプタが未対応のことがあるため、まずは 3.12 が無難です。

---

## 3. 環境構築

### 3-1. 依存インストール

```bash
cd ~/Development/train-dbt

# uv プロジェクトを初期化（pyproject.toml と .venv を作成）
uv init --name train-dbt --python 3.12 --no-workspace

# dbt 本体 + DuckDB アダプタを追加
#（dbt-duckdb を入れると dbt-core も一緒に入る）
uv add dbt-duckdb

# 確認: Core と Plugins: duckdb の両方が出れば成功
uv run dbt --version
```

<details>
<summary>uv を使わず venv + pip で構築する場合</summary>

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install dbt-duckdb
dbt --version
```

以降のコマンドは `uv run` を外して実行してください。
</details>

### 3-2. 接続確認

dbt は接続情報を `profiles.yml` に持ちます。本来の既定の置き場所は `~/.dbt/profiles.yml` ですが、
学習用に分かりやすいよう `jaffle_shop/profiles.yml` へ同梱してあります。

```yaml
# jaffle_shop/profiles.yml
jaffle_shop:            # ← dbt_project.yml の profile: と一致させる必要がある
  target: dev
  outputs:
    dev:
      type: duckdb
      path: dev.duckdb  # このファイルが DWH の実体になる
      threads: 4
```

プロジェクト直下の profiles.yml を使うため、`--profiles-dir .` を付けて実行します。

```bash
cd jaffle_shop
uv run dbt debug --profiles-dir .
```

`All checks passed!` と出れば環境構築は完了です。

毎回オプションを打つのが面倒なら環境変数を設定してください（以降の例はこれを前提に `--profiles-dir` を省略します）。

```bash
export DBT_PROFILES_DIR=$(pwd)
```

### 3-3. 最初の実行

```bash
uv run dbt build
```

`dbt build` は **seed → run → test** を依存順に一括実行します。
成功すると `jaffle_shop/dev.duckdb` が生成され、以下が構築されます。

| レイヤ | 作られるもの | 実体 |
| --- | --- | --- |
| seeds | `raw_customers` / `raw_orders` / `raw_payments` | table |
| staging | `stg_customers` / `stg_orders` / `stg_payments` | view |
| intermediate | `int_payments_pivoted_to_orders` | （ephemeral = 実体なし） |
| marts | `dim_customers` / `fct_orders` | table |

ステップごとに動きを見たい場合はこちら。

```bash
uv run dbt seed    # CSV をテーブルとしてロード
uv run dbt run     # モデルを構築
uv run dbt test    # テストを実行
```

### 3-4. VS Code のセットアップ

リポジトリ直下の `train-dbt.code-workspace` を開くと、設定済みの状態で始められます。

```bash
code train-dbt.code-workspace
```

初回起動時に推奨拡張機能のインストールを促されるので、すべて入れてください。

| 拡張機能 | 役割 |
| --- | --- |
| **dbt Power User** (`innoverio.vscode-dbt-power-user`) | 中核。`ref()` から定義へジャンプ、DAG可視化、モデル単体のプレビュー実行、コンパイル済みSQLの並列表示 |
| Python (`ms-python.python`) | dbt Power User が依存。`.venv` の選択に使う |
| YAML (`redhat.vscode-yaml`) | `schema.yml` / `dbt_project.yml` のキー補完とtypo検出 |

拡張機能を入れたら、コマンドパレット（`Cmd+Shift+P`）→ **Python: Select Interpreter** で
`./.venv/bin/python` を選択してください。dbt Power User はここから dbt 本体を見つけます。

`.vscode/settings.json` で設定していること:

- 統合ターミナルに `DBT_PROFILES_DIR` を自動で通す → **`--profiles-dir .` が不要になる**
- `models/**/*.sql` を `jinja-sql` として扱う → `{{ ref() }}` が正しくハイライトされる
- `dbt_project.yml` / `schema.yml` に dbt公式のJSON Schemaを適用 → キー補完が効く
- `target/` `logs/` `.venv/` を検索対象から除外

#### タスク

`Cmd+Shift+P` → **Tasks: Run Task** から、ターミナルにコマンドを打たずに実行できます。

| タスク | 内容 |
| --- | --- |
| **dbt: build** | `Cmd+Shift+B` で一発実行（既定のビルドタスク） |
| dbt: run / test / seed / compile / debug | 個別実行 |
| **dbt: 選択モデルとその下流を実行** | 編集中のファイルから `dbt build -s <model>+` を実行。開発中の主力 |
| dbt: docs serve | DAGをブラウザ表示（http://localhost:8080） |
| data: サンプルデータを再生成 | `scripts/generate_seed_data.py` を実行 |

`.vscode/launch.json` にはデータ生成スクリプトのデバッグ構成も入れてあります（`F5` で起動）。

---

### 3-5. 結果を確認する

DuckDB CLI が無くても Python から確認できます。

```bash
uv run python -c "
import duckdb
con = duckdb.connect('dev.duckdb', read_only=True)
print(con.sql('show all tables'))
print(con.sql('select * from dim_customers order by lifetime_value desc limit 10'))
"
```

DuckDB CLI を入れておくと対話的に触れて便利です。

```bash
brew install duckdb
duckdb dev.duckdb -c "select customer_segment, count(*), sum(lifetime_value) from dim_customers group by 1"
```

---

## 4. 同梱のサンプルデータ

`jaffle_shop/seeds/` にある架空のカフェ「jaffle shop」の EC データです。
`scripts/generate_seed_data.py` で生成しており、乱数シードを固定しているため誰が何度実行しても同じ内容になります。

### raw_customers.csv — 100行

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 顧客ID（主キー） |
| `first_name` | string | 名 |
| `last_name` | string | 姓 |

### raw_orders.csv — 200行（2026-01-01 〜 2026-08-20）

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 注文ID（主キー） |
| `user_id` | integer | 顧客ID（→ raw_customers.id） |
| `order_date` | date | 注文日 |
| `status` | string | `completed` 109 / `shipped` 49 / `placed` 26 / `returned` 8 / `return_pending` 8 |

### raw_payments.csv — 211行

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 決済ID（主キー） |
| `order_id` | integer | 注文ID（→ raw_orders.id） |
| `payment_method` | string | `credit_card` 106 / `bank_transfer` 51 / `gift_card` 29 / `coupon` 25 |
| `amount` | integer | **セント単位**の金額。マクロで通貨単位に変換する |

### データに仕込んである学習ポイント

意図的に「きれいすぎない」構造にしてあります。

| 仕込み | 件数 | これで学べること |
| --- | --- | --- |
| 注文が1件も無い顧客 | 24人 | `LEFT JOIN` + `coalesce` を使わないと顧客が消える |
| 決済レコードが無い注文 | 11件 | 同上。`fct_orders.is_unpaid` で表現している |
| 1注文に複数の決済（分割払い） | 22件 | 素直に JOIN すると注文が重複し金額が二重計上される |
| 返品によるマイナス金額 | 8件 | 単純な `sum()` が意図とズレる。テストで守る対象 |
| 金額がセント単位 | 全件 | マクロ（`cents_to_dollars`）でロジックを1か所に集約する |

### データを作り直す・増やす

```bash
# 件数を変えたい場合は scripts/generate_seed_data.py の N_CUSTOMERS / N_ORDERS を編集
python3 scripts/generate_seed_data.py
cd jaffle_shop && uv run dbt seed --full-refresh
```

---

## 5. 同梱モデルの構成

```
seeds (CSV)
  raw_customers ──┐
  raw_orders ─────┤
  raw_payments ───┘
        │
        ▼  staging: 命名統一・型変換のみ（view）
  stg_customers   stg_orders   stg_payments
        │              │             │
        │              │             ▼  intermediate: 中間加工（ephemeral）
        │              │    int_payments_pivoted_to_orders
        │              │             │
        │              └──────┬──────┘
        │                     ▼  marts: 分析用の最終形（table）
        │                 fct_orders
        └──────────────────────┼
                               ▼
                          dim_customers
```

| ファイル | 役割 |
| --- | --- |
| `models/staging/stg_*.sql` | ソースと 1:1。リネーム・型変換・軽い派生列のみ |
| `models/intermediate/int_payments_pivoted_to_orders.sql` | 決済を注文ごと1行に畳み込む。Jinja の `for` で支払方法ごとの列を生成 |
| `models/marts/fct_orders.sql` | 注文ファクト。1行 = 1注文 |
| `models/marts/dim_customers.sql` | 顧客ディメンション。LTV・セグメントを付与 |
| `macros/cents_to_dollars.sql` | セント→通貨単位の変換マクロ |
| `tests/assert_total_amount_is_positive.sql` | カスタムテスト（1行でも返れば失敗） |
| `analyses/monthly_revenue.sql` | `dbt run` の対象外。`dbt compile` でSQLに展開されるだけ |
| `*/schema.yml` | 説明文とテスト（unique / not_null / accepted_values / relationships） |

---

## 6. 覚えるべきコアな書き方

### モデル参照は必ず `ref()` / `source()`

```sql
select * from {{ ref('stg_orders') }}      -- 他のモデル・seed を参照
select * from {{ source('raw', 'users') }} -- 外部の生テーブルを参照
```

テーブル名を直書きせず `ref()` を使うことで、dbt が **依存関係（DAG）を自動構築** し、
実行順序の決定・環境ごとのスキーマ切り替え・影響範囲の特定が可能になります。dbt の最重要ポイントです。

### マテリアライゼーション

| 種類 | 挙動 | 使いどころ |
| --- | --- | --- |
| `view` | ビューを作る | staging 層、軽い変換 |
| `table` | 毎回作り直す | marts 層、参照頻度が高いもの |
| `incremental` | 差分だけ追加/更新 | 大規模ログ、日次追記データ |
| `ephemeral` | CTEとして埋め込む | 他モデルからのみ使う中間処理 |

指定方法は2通り。本リポジトリでは `dbt_project.yml` でディレクトリ単位に指定しています。

```sql
-- モデルファイルの先頭で個別指定
{{ config(materialized='table') }}
```

```yaml
# dbt_project.yml でディレクトリ単位に指定
models:
  jaffle_shop:
    staging:
      +materialized: view
```

### テストとドキュメント（schema.yml）

```yaml
version: 2

models:
  - name: stg_orders
    description: "注文のステージングモデル"
    columns:
      - name: order_id
        description: "注文ID（主キー）"
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              values: ['placed', 'shipped', 'completed', 'return_pending', 'returned']
      - name: customer_id
        data_tests:
          - relationships:
              to: ref('stg_customers')
              field: customer_id
```

組み込みテストは `unique` / `not_null` / `accepted_values` / `relationships` の4つ。
まずはこれを主キーと外部キーに付けるだけで、データ品質はかなり守れます。

> **注意**: `data_tests:` は dbt 1.8 以降のキー名です。`Invalid key: data_tests` と怒られたら
> dbt が古いので、`tests:` に置換してください（`sed -i '' 's/data_tests:/tests:/' **/schema.yml`）。

---

## 7. よく使うコマンド

```bash
uv run dbt debug                    # 接続確認
uv run dbt compile                  # Jinjaを展開したSQLを target/ に出力（デバッグの起点）
uv run dbt build                    # seed/run/test/snapshot を依存順に一括
uv run dbt run                      # 全モデル実行
uv run dbt test                     # テストのみ実行
uv run dbt seed --full-refresh      # CSVを作り直してロード
uv run dbt docs generate && uv run dbt docs serve   # DAG・カタログをブラウザで閲覧
uv run dbt deps                     # packages.yml の依存パッケージ取得
```

### `-s`（`--select`）は必ず覚える

```bash
uv run dbt run -s stg_orders        # そのモデルだけ
uv run dbt run -s stg_orders+       # そのモデルと下流すべて
uv run dbt run -s +fct_orders       # そのモデルと上流すべて
uv run dbt run -s +fct_orders+      # 上流も下流も
uv run dbt run -s staging           # staging ディレクトリ配下すべて
uv run dbt run -s marts.*           # marts 配下すべて
uv run dbt build -s state:modified+ # 変更したモデルと下流だけ（CIで多用）
uv run dbt test -s dim_customers    # 特定モデルのテストだけ
```

開発中に毎回フル実行するのは時間の無駄なので、この記法で範囲を絞るのが基本です。

---

## 8. 学習ロードマップ

- [ ] **Step 1**: 環境構築。`dbt debug` → `dbt build` が全部グリーンになる
- [ ] **Step 2**: `dbt docs serve` で DAG を眺め、`ref()` と矢印の対応を確認する
- [ ] **Step 3**: `target/compiled/` を開き、Jinja が展開された実SQLを読む
- [ ] **Step 4**: `stg_orders` に列を1つ足して `dbt run -s stg_orders+` で下流まで反映させる
- [ ] **Step 5**: わざとテストを壊す（例: `accepted_values` から `shipped` を消す）→ 失敗ログの読み方を覚える
- [ ] **Step 6**: 自分でモデルを1本追加する（例: `fct_monthly_revenue`。`analyses/monthly_revenue.sql` が下敷きになる）
- [ ] **Step 7**: `packages.yml` で dbt_utils を導入し、`dbt_utils.unique_combination_of_columns` などを試す
- [ ] **Step 8**: `fct_orders` を `incremental` に変え、`is_incremental()` の分岐を書く
- [ ] **Step 9**: `snapshots/` で SCD Type2（履歴保持）を試す
- [ ] **Step 10**: BigQuery や Snowflake のアダプタに差し替え、同じモデルが動くことを確認する

### dbt_utils の導入（Step 7）

`jaffle_shop/packages.yml` を作成:

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]
```

```bash
uv run dbt deps
```

---

## 9. 別のデータウェアハウスに繋ぐ場合

アダプタを入れ替えるだけで、モデルの SQL はほぼそのまま使えます。

```bash
uv add dbt-bigquery     # BigQuery
uv add dbt-snowflake    # Snowflake
uv add dbt-postgres     # PostgreSQL
```

BigQuery の `profiles.yml` 例:

```yaml
jaffle_shop:
  target: dev
  outputs:
    dev:
      type: bigquery
      method: oauth          # 事前に gcloud auth application-default login
      project: your-gcp-project-id
      dataset: dbt_yourname
      location: asia-northeast1
      threads: 4
```

このとき `profiles.yml` は認証情報を含みうるので、`.gitignore` の該当行のコメントアウトを外してください。

---

## 10. トラブルシューティング

| 症状 | 原因と対処 |
| --- | --- |
| `Could not find profile named 'jaffle_shop'` | `--profiles-dir .` を付け忘れ、または `DBT_PROFILES_DIR` 未設定 |
| `dbt: command not found` | 仮想環境が無効。`uv run dbt ...` を使うか `source .venv/bin/activate` |
| `Invalid key: data_tests` | dbt が 1.8 未満。schema.yml の `data_tests:` を `tests:` に置換する |
| `Compilation Error: ... depends on a node named ... which was not found` | `ref()` のモデル名タイポ、またはファイル未作成 |
| `Database Error: table does not exist` | `dbt seed` 未実行。`dbt build` なら seed から実行される |
| `Runtime Error: IO Error: Could not set lock on file` | 別プロセスが `dev.duckdb` を掴んでいる。DuckDB CLI やPythonのコネクションを閉じる |
| インストールが依存解決で失敗する | Python が新しすぎる可能性。3.12 で作り直す |
| dbt Power User が dbt を認識しない | `Cmd+Shift+P` → Python: Select Interpreter で `./.venv/bin/python` を選び、ウィンドウを再読み込みする |
| VS Code のタスクが `dbt: command not found` になる | `.venv` が未作成。タスク「setup: 依存インストール（uv sync）」を先に実行する |
| テストが落ちる理由が分からない | `target/compiled/jaffle_shop/models/.../<test名>.sql` に、失敗行を返すSQLがそのまま出ている |

デバッグの基本は **`target/compiled/` の実SQLを見る** ことです。Jinja 展開後の姿を確認すれば大半は解決します。
ログは `logs/dbt.log`。

---

## 11. 参考リンク

- dbt 公式ドキュメント: https://docs.getdbt.com/
- dbt Fundamentals（無料コース）: https://learn.getdbt.com/
- ベストプラクティスガイド: https://docs.getdbt.com/best-practices
- dbt-duckdb アダプタ: https://github.com/duckdb/dbt-duckdb
- dbt_utils パッケージ: https://hub.getdbt.com/dbt-labs/dbt_utils/latest/
- 本家 jaffle_shop（本リポジトリのモデルはこれを参考にしています）: https://github.com/dbt-labs/jaffle_shop
