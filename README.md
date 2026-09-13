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

### 製品ラインナップ

かつては「dbt Core（OSS CLI）と dbt Cloud（SaaS）の二択」でしたが、現在は次の構成になっています。
dbt Cloud は **dbt Platform** に名称変更され、エンジン自体も Python から Rust へ刷新されました。

| | 位置づけ | 実体 |
| --- | --- | --- |
| **dbt Core** | 無償・OSSのCLIランタイム。ローカルで動く | dbt v2 では Rust製、Apache 2.0 |
| **dbt Fusion** | Core と同じRustエンジンの拡張ディストリビューション。既定のインストール対象 | SQL構文解析・列レベルリネージ・エディタ上での即時エラー検出などを追加。一部機能は無料アカウントのサインインや有償プランで解放される |
| **dbt Platform** | SaaS（旧 dbt Cloud） | スケジューラ・CI/CD・ドキュメントホスティング・監視/アラート。v1 と v2 の両方を実行できる |

### dbt v1 と dbt v2

| | dbt v1（従来） | dbt v2（現行） |
| --- | --- | --- |
| エンジン | Python | **Rust**（Fusion エンジン） |
| インストール | `pip install dbt-core dbt-<adapter>` | `brew install dbt-labs/dbt/dbt` など。**既定は Fusion** |
| アダプタ | データウェアハウスごとに pip で追加 | 主要なものはバイナリに同梱。DuckDB も**内蔵**（初回利用時にドライバを自動取得） |
| SQLの扱い | Jinjaを展開して文字列として渡すだけ（**SQLの中身は理解しない**） | SQLを構文解析して理解する。列レベルリネージや型チェックが可能 |

`ref()` やモデルの書き方といった**プロジェクトの書式は v1 と v2 で共通**なので、
本リポジトリで学ぶモデルの書き方はそのまま通用します。

> **本リポジトリは dbt Fusion（dbt v2）を使います。**
> Fusion エンジン自体の利用は無料です。DuckDB アダプタは v2 に内蔵されているため、
> Python も仮想環境もアダプタの追加インストールも不要で、バイナリ1本で完結します。
>
> なお VS Code 拡張の高度な機能（列レベルリネージ等）は、14日間の試用後に
> **無料の dbt Platform アカウントでのサインイン**が必要になります（無料のまま継続利用できます）。
> CLI での `dbt build` / `dbt test` はサインインなしで動きます。

---

## 2. 前提ツール

dbt v2 は単体バイナリなので、前提はほとんどありません。

| ツール | 用途 | 確認コマンド |
| --- | --- | --- |
| Homebrew | dbt のインストール（推奨。無くても curl で入る） | `brew --version` |
| git | バージョン管理 | `git --version` |
| Python 3 | サンプルデータ生成スクリプトの実行のみ。**dbt 本体には不要** | `python3 --version` |

> Python は macOS に標準で入っているもので十分です（生成スクリプトは標準ライブラリのみ使用）。
> dbt v1 と違い、仮想環境の作成やアダプタの pip インストールは必要ありません。

---

## 3. 環境構築

### 3-1. dbt のインストール

dbt v2（Fusion）は **Rust製の単体バイナリ**です。Python の仮想環境も、
データウェアハウスごとのアダプタの追加インストールも必要ありません。

```bash
# Homebrew（推奨）
brew tap dbt-labs/dbt
brew install dbt-labs/dbt/dbt
```

<details>
<summary>Homebrew を使わない場合</summary>

```bash
# インストーラスクリプト（~/.local/bin/dbt に入り、PATH も通る）
curl -fsSL https://public.cdn.getdbt.com/fs/install/install.sh | sh -s -- --update

# PATH を反映するためシェルを開き直す
exec $SHELL
```

アップデートは `dbt system update`（Homebrew なら `brew upgrade dbt`）で行います。
</details>

```bash
# 確認
dbt --version
```

> **既に dbt v1 が入っている場合**、`dbt` コマンドが競合することがあります。
> その場合 v2 は `dbtf` というエイリアスで呼び出せます。

### 3-2. 接続確認

> 動作確認済みバージョン: **dbt-fusion 2.0.0-preview.218**（macOS / DuckDB）

dbt は接続情報を `profiles.yml` に持ちます。本リポジトリでは `jaffle_shop/profiles.yml` に同梱済みです。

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

**dbt v2 は profiles.yml をカレントディレクトリ → ホームディレクトリの順に探す**ため、
プロジェクトディレクトリで実行するだけで見つかります。オプション指定は不要です。

```bash
cd jaffle_shop
dbt debug
```

`All checks passed!` と出れば環境構築は完了です。

<details>
<summary>profiles.yml を別の場所に置きたい場合</summary>

```bash
dbt debug --profiles-dir /path/to/dir
# または環境変数（v2 は DBT_PROFILES_DIR ではなくこちら）
export DBT_ENGINE_PROFILES_DIR=/path/to/dir
```
</details>

<details>
<summary>dbt v1（Python版）で動かしたい場合</summary>

DuckDB アダプタは v2 では Beta のため、`dbt-duckdb`（v1）にある一部機能は未対応です。
v1 を使いたい場合は次の手順になります。

```bash
cd ~/Development/train-dbt
uv init --name train-dbt --python 3.12 --no-workspace
uv add dbt-duckdb
cd jaffle_shop
uv run dbt debug --profiles-dir .
```

以降のコマンドはすべて `uv run` を前置し、`--profiles-dir .`（または `DBT_PROFILES_DIR`）を付けてください。
モデルや `schema.yml` の書式は v1 / v2 共通なので、プロジェクトのファイルは変更不要です。
</details>

### 3-3. 最初の実行

```bash
dbt build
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
dbt seed    # CSV をテーブルとしてロード
dbt run     # モデルを構築
dbt test    # テストを実行
```

### 3-4. VS Code のセットアップ

リポジトリ直下の `train-dbt.code-workspace` を開くと、設定済みの状態で始められます。

```bash
code train-dbt.code-workspace
```

初回起動時に推奨拡張機能のインストールを促されるので、すべて入れてください。

| 拡張機能 | 役割 |
| --- | --- |
| **dbt** (`dbtLabsInc.dbt`) | dbt Labs 公式。Fusion エンジン専用。`ref()` のジャンプ、列レベルリネージ、補完、**保存前のインラインエラー検出**、モデルのプレビュー実行 |
| YAML (`redhat.vscode-yaml`) | `schema.yml` / `dbt_project.yml` のキー補完とtypo検出 |
| Python (`ms-python.python`) | サンプルデータ生成スクリプトの実行・デバッグ用（dbt には不要） |

公式拡張は初回起動時に dbt Language Server (LSP) を自動ダウンロードし、
`~/.local/bin/dbt` にある dbt v2 バイナリを自動で見つけます。
ステータスバーに **dbt Extension** と表示されれば有効化成功です。

> **サインインについて**: 拡張機能は登録なしで **14日間**使えます。
> その後も使い続けるには無料の dbt Platform アカウントでのサインインが必要です（無料のまま継続できます）。
> CLI（`dbt build` など）はサインインなしで制限なく動きます。
>
> なお公式拡張は **Fusion エンジン専用**で、dbt v1（Python版 Core）では動作しません。
> v1 を使う場合はサードパーティの Power User 拡張（`innoverio.vscode-dbt-power-user`）が選択肢になります。

`.vscode/settings.json` で設定していること:

- 統合ターミナルに `DBT_ENGINE_PROFILES_DIR` を通す → どのディレクトリからでも profiles.yml が見つかる
- `dbt_project.yml` / `schema.yml` に dbt公式のJSON Schemaを適用 → キー補完が効く
- `target/` `logs/` `.venv/` を検索対象から除外

#### タスク

`Cmd+Shift+P` → **Tasks: Run Task** から、ターミナルにコマンドを打たずに実行できます。

| タスク | 内容 |
| --- | --- |
| **dbt: build** | `Cmd+Shift+B` で一発実行（既定のビルドタスク） |
| dbt: run / test / seed / compile / debug | 個別実行 |
| **dbt: 選択モデルとその下流を実行** | 編集中のファイルから `dbt build -s <model>+` を実行。開発中の主力 |
| dbt: lint | v2 で追加された linter（v1 の SQLFluff の代替） |
| dbt: docs serve | DAGをブラウザ表示 |
| data: サンプルデータを再生成 | `scripts/generate_seed_data.py` を実行 |

`.vscode/launch.json` にはデータ生成スクリプトのデバッグ構成も入れてあります（`F5` で起動）。

---

### 3-5. 結果を確認する

構築されたテーブルは DuckDB CLI で直接のぞけます。

```bash
brew install duckdb

duckdb dev.duckdb -c "show all tables"
duckdb dev.duckdb -c "select * from dim_customers order by lifetime_value desc limit 10"
duckdb dev.duckdb -c "select customer_segment, count(*), sum(lifetime_value) from dim_customers group by 1"
```

VS Code 公式拡張を入れていれば、モデルファイルを開いた状態で
**プレビュー実行**すると結果がエディタ内に表示されます（CLI を叩く必要がありません）。

<details>
<summary>Python から確認する場合</summary>

dbt v2 本体は Python を使わないため、DuckDB の Python パッケージは別途必要です。

```bash
pip install duckdb

python3 -c "
import duckdb
con = duckdb.connect('dev.duckdb', read_only=True)
print(con.sql('show all tables'))
"
```
</details>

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
cd jaffle_shop && dbt seed --full-refresh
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
              arguments:
                values: ['placed', 'shipped', 'completed', 'return_pending', 'returned']
      - name: customer_id
        data_tests:
          - relationships:
              arguments:
                to: ref('stg_customers')
                field: customer_id
```

組み込みテストは `unique` / `not_null` / `accepted_values` / `relationships` の4つ。
まずはこれを主キーと外部キーに付けるだけで、データ品質はかなり守れます。

> **v2 での重要な変更点**: テストに渡す引数（`values` / `to` / `field` など）は
> **`arguments:` の下にネストする**必要があります。
> ネットの記事や書籍の多くは v1 形式（引数を直下に書く）なので、そのまま写すと
> `Deprecated test arguments ... (dbt1159)` エラーになります。
>
>
> ```yaml
> # ❌ v1 形式（v2 ではエラーになる）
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
> 引数を取らない `unique` / `not_null` はそのままで構いません。
> 既存プロジェクトの一括変換には [dbt-autofix](https://github.com/dbt-labs/dbt-autofix) が使えます。

---

## 7. よく使うコマンド

```bash
dbt debug                    # 接続確認
dbt compile                  # Jinjaを展開したSQLを target/ に出力（デバッグの起点）
dbt build                    # seed/run/test/snapshot を依存順に一括
dbt run                      # 全モデル実行
dbt test                     # テストのみ実行
dbt seed --full-refresh      # CSVを作り直してロード
dbt docs generate && dbt docs serve   # DAG・カタログをブラウザで閲覧
dbt deps                     # packages.yml の依存パッケージ取得
dbt lint                     # v2 で追加。SQL の静的チェック（v1 の SQLFluff の代替）
dbt show -s dim_customers    # モデルの中身をターミナルに表示（DuckDB CLI 不要）
dbt show --inline "select ..."   # 任意のクエリをその場で実行
```

> v2 では `--models` / `-m` は廃止され `--select` / `-s` のみになりました。
> 古い記事のコマンドをそのまま打つとエラーになります。

### `-s`（`--select`）は必ず覚える

```bash
dbt run -s stg_orders        # そのモデルだけ
dbt run -s stg_orders+       # そのモデルと下流すべて
dbt run -s +fct_orders       # そのモデルと上流すべて
dbt run -s +fct_orders+      # 上流も下流も
dbt run -s staging           # staging ディレクトリ配下すべて
dbt run -s marts.*           # marts 配下すべて
dbt build -s state:modified+ # 変更したモデルと下流だけ（CIで多用）
dbt test -s dim_customers    # 特定モデルのテストだけ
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
- [ ] **Step 10**: `profiles.yml` の `type:` を BigQuery などに変え、同じモデルが動くことを確認する

### dbt_utils の導入（Step 7）

`jaffle_shop/packages.yml` を作成:

```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.1.0", "<2.0.0"]
```

```bash
dbt deps
```

> パッケージが v2 に対応しているかは [dbt package hub](https://hub.getdbt.com/) の
> v2 バッジで確認してください。未対応のパッケージは Fusion では動きません。

---

## 9. 別のデータウェアハウスに繋ぐ場合

dbt v2 では主要なアダプタが**バイナリに同梱**されています。
インストール作業は不要で、`profiles.yml` の `type:` を書き換えるだけで切り替わります。
初回利用時に必要なドライバが自動でダウンロードされます。

対応している主なもの: Snowflake / BigQuery / Databricks / Redshift / DuckDB /
ClickHouse / Spark / SQL Server / Salesforce

> v1 の場合はアダプタごとに `uv add dbt-bigquery` のような追加インストールが必要でした。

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
| `Could not find profile named 'jaffle_shop'` | `jaffle_shop/` の外で実行している。v2 はカレントディレクトリを見るので `cd jaffle_shop` するか `--profiles-dir` を付ける |
| `dbt: command not found` | PATH が通っていない。`exec $SHELL` でシェルを開き直す（curl 導入時は `~/.local/bin`） |
| `dbt` を叩くと v1 が起動する | v1 が同居している。v2 は `dbtf` で呼び出すか、v1 をアンインストールする |
| `Deprecated test arguments: [...] (dbt1159)` | v2 ではテスト引数を `arguments:` 配下にネストする必要がある。[6章の注意点](#6-覚えるべきコアな書き方)を参照 |
| `Invalid key: data_tests` | dbt が 1.8 未満。schema.yml の `data_tests:` を `tests:` に置換する |
| `Compilation Error: ... depends on a node named ... which was not found` | `ref()` のモデル名タイポ、またはファイル未作成 |
| `Database Error: table does not exist` | `dbt seed` 未実行。`dbt build` なら seed から実行される |
| `Runtime Error: IO Error: Could not set lock on file` | 別プロセスが `dev.duckdb` を掴んでいる。DuckDB CLI やPythonのコネクションを閉じる |
| VS Code 拡張が有効にならない | ステータスバーに dbt Extension が出るか確認。dbt プロジェクトがワークスペースに含まれている必要がある |
| 拡張の高度な機能が14日で止まった | 無料の dbt Platform アカウントでサインインすると継続できる。CLI は影響を受けない |
| DuckDB の拡張機能（httpfs 等）が使えない | v2 同梱ドライバは拡張機能に非対応。`dbc` でのドライバ導入が必要 |
| テストが落ちる理由が分からない | `target/compiled/jaffle_shop/models/.../<test名>.sql` に、失敗行を返すSQLがそのまま出ている |

デバッグの基本は **`target/compiled/` の実SQLを見る** ことです。Jinja 展開後の姿を確認すれば大半は解決します。
ログは `logs/dbt.log`。

---

## 11. 参考リンク

- dbt 公式ドキュメント: https://docs.getdbt.com/
- dbt v2 / Fusion とは: https://docs.getdbt.com/docs/fusion/about-fusion
- dbt のインストール（v2）: https://docs.getdbt.com/docs/local/install-dbt
- DuckDB セットアップ（v2 内蔵アダプタ）: https://docs.getdbt.com/docs/local/connect-data-platform/duckdb-setup
- dbt Fundamentals（無料コース）: https://learn.getdbt.com/
- ベストプラクティスガイド: https://docs.getdbt.com/best-practices
- dbt-duckdb アダプタ（v1 用。v2 では内蔵）: https://github.com/duckdb/dbt-duckdb
- dbt VS Code 拡張: https://docs.getdbt.com/docs/install-dbt-extension
- dbt_utils パッケージ: https://hub.getdbt.com/dbt-labs/dbt_utils/latest/
- 本家 jaffle_shop（本リポジトリのモデルはこれを参考にしています）: https://github.com/dbt-labs/jaffle_shop
