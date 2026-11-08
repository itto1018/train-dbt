# train-dbt

dbt (data build tool) を学習するための練習用リポジトリです。
**サンプルデータとモデル一式を同梱済み**なので、環境構築後すぐに `dbt build` が動きます。

データウェアハウスには **DuckDB** を使います（ローカルファイル1つで完結。クラウドのアカウント・課金は不要）。

> 📚 **体系的な学習教材は [`docs/`](docs/) にあります。**
> 環境構築が済んだら [docs/README.md](docs/README.md) から読み始めてください。

---

## リポジトリ構成

```
train-dbt/
├── README.md
├── docs/                       # ★ 学習ドキュメント（14章 + 演習）
├── train-dbt.code-workspace    # VS Code ワークスペース
├── .vscode/                    # 推奨拡張・設定・タスク
├── scripts/
│   └── generate_sample_data.py # 注文系サンプルデータ（Parquet）の生成スクリプト（乱数シード固定）
└── jaffle_shop/                # ★ dbt プロジェクト本体
    ├── dbt_project.yml
    ├── profiles.yml
    ├── data/                   # 注文系サンプルデータ（Parquet、source として参照）
    ├── seeds/                  # アンケートデータ（CSV、seed としてロード）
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
| sources | `raw_customers` / `raw_orders` / `raw_payments` | Parquet ファイル（`data/`）を直接読む |
| seeds | `raw_survey_responses` / `raw_survey_questions` / `raw_survey_choices` | table |
| staging | `stg_customers` / `stg_orders` / `stg_payments` | view |
| intermediate | `int_payments_pivoted_to_orders` | （ephemeral = 実体なし） |
| marts | `dim_customers` / `fct_orders` | table |

ステップごとに動きを見たい場合はこちら。

```bash
dbt seed    # アンケートの CSV をテーブルとしてロード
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
| data: サンプルデータを再生成 | `scripts/generate_sample_data.py` を実行 |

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

架空のカフェ「jaffle shop」のデータです。出どころの違う2種類があり、取り込み方も違います。

| データ | 形式 | 場所 | dbt での扱い | 想定している出どころ |
| --- | --- | --- | --- | --- |
| 注文系（顧客・注文・決済） | Parquet | `jaffle_shop/data/` | source（`source('jaffle_shop', ...)`） | アプリ DB からの書き出し |
| アンケート | CSV | `jaffle_shop/seeds/` | seed（`ref(...)`） | アンケートツールからのエクスポート |

### 4-1. 注文系データ（Parquet）

`scripts/generate_sample_data.py` で生成しており、乱数シードを固定しているため誰が何度実行しても同じ内容になります。
列の型は Parquet ファイル自体に保存されています。中身は DuckDB CLI で直接のぞけます。

```bash
cd jaffle_shop
duckdb -c "describe select * from 'data/raw_orders.parquet'"
duckdb -c "select * from 'data/raw_orders.parquet' limit 5"
```

#### raw_customers.parquet — 100行

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 顧客ID（主キー） |
| `first_name` | string | 名 |
| `last_name` | string | 姓 |

#### raw_orders.parquet — 200行（2026-01-01 〜 2026-08-20）

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 注文ID（主キー） |
| `user_id` | integer | 顧客ID（→ raw_customers.id） |
| `order_date` | date | 注文日 |
| `status` | string | `completed` 109 / `shipped` 49 / `placed` 26 / `returned` 8 / `return_pending` 8 |

#### raw_payments.parquet — 211行

| 列 | 型 | 説明 |
| --- | --- | --- |
| `id` | integer | 決済ID（主キー） |
| `order_id` | integer | 注文ID（→ raw_orders.id） |
| `payment_method` | string | `credit_card` 106 / `bank_transfer` 51 / `gift_card` 29 / `coupon` 25 |
| `amount` | integer | **セント単位**の金額。マクロで通貨単位に変換する |

#### データに仕込んである学習ポイント

意図的に「きれいすぎない」構造にしてあります。

| 仕込み | 件数 | これで学べること |
| --- | --- | --- |
| 注文が1件も無い顧客 | 24人 | `LEFT JOIN` + `coalesce` を使わないと顧客が消える |
| 決済レコードが無い注文 | 11件 | 同上。`fct_orders.is_unpaid` で表現している |
| 1注文に複数の決済（分割払い） | 22件 | 素直に JOIN すると注文が重複し金額が二重計上される |
| 返品によるマイナス金額 | 8件 | 単純な `sum()` が意図とズレる。テストで守る対象 |
| 金額がセント単位 | 全件 | マクロ（`cents_to_dollars`）でロジックを1か所に集約する |

#### データを作り直す・増やす

```bash
# 件数を変えたい場合は scripts/generate_sample_data.py の N_CUSTOMERS / N_ORDERS を編集
# Parquet の書き出しに DuckDB CLI を使う（brew install duckdb）
python3 scripts/generate_sample_data.py
cd jaffle_shop && dbt build
```

### 4-2. アンケートデータ（CSV）

購入後の顧客満足度アンケートを、アンケートツール（Qualtrics 風）からエクスポートしたままの形で置いています。
**まだモデルは作っていません。** staging 層でのクレンジングを自分で書く練習用です。

| ファイル | 行数 | 中身 |
| --- | --- | --- |
| `raw_survey_responses.csv` | 320 | 回答。1行 = 1回答で、設問が列に並ぶ横持ち |
| `raw_survey_questions.csv` | 14 | 設問マスタ（設問コード・設問文・形式・追加されたバージョン） |
| `raw_survey_choices.csv` | 70 | 選択肢マスタ（コード → ラベル。`is_missing` は集計から外すべきコード） |

`customer_id` / `order_id` は注文系データと同じ ID 体系なので、注文と JOIN できます。

#### データに仕込んである学習ポイント

| 仕込み | 件数 | これで学べること |
| --- | --- | --- |
| 社内テスト回答（`distribution_channel = preview`） | 6件 | 集計前に除外する条件を staging で明示する |
| 途中離脱（`finished = False`） | 38件 | 後半の設問が空。分析対象に含めるかを決める |
| 同じ注文への二重送信 | 5組 | 数分差の重複。`row_number()` で1件に絞る |
| 店頭 QR からの匿名回答 | 約200件 | `customer_id` が空。注文と JOIN できない回答がある |
| 存在しない `customer_id`（0, 1001） | 3件 | `relationships` テストが落ちる。直せない生データへの対処 |
| Q3（複数選択）がカンマ区切りのコード | 全件 | 文字列の分割と縦持ち化（`unnest(string_split(...))`） |
| Q4 マトリクスの `6` =「利用していない」 | 73件（Q4_4/Q4_5） | 点数として平均すると誤り。選択肢マスタの `is_missing` で除外 |
| Q4_5 は 2026-05-01 以降（v2）に追加 | v1 の約160件 | 設問の途中追加。空欄の意味が「未回答」ではない |
| Q6/Q7 の「回答しない」コード | 一部 | 欠損として扱うべき値 |
| 自由記述にカンマ・改行・`"`・前後の空白、「特になし」「-」 | 一部 | CSV のクォート処理、`trim` と無意味回答の除外 |

> 💡 型は `dbt_project.yml` で指定していないため、dbt が推論しています。
> 汚れを残したまま取り込むために全列を `varchar` に固定するのも練習課題の1つです
> （[docs/06](docs/06-seeds-snapshots.md) を参照）。

---

## 5. 同梱モデルの構成

```
sources (Parquet)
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

## 6. 学習ドキュメント

**体系的な学習教材は [`docs/`](docs/) にあります。**
`ref()` の書き方からデータモデリングの設計手順まで、順に読めば自走できる構成です。

```bash
open docs/README.md
```

| # | ドキュメント | 内容 |
| --- | --- | --- |
| — | [学習の進め方](docs/README.md) | 到達目標と読む順番 |
| 01 | [dbt の考え方](docs/01-dbt-concepts.md) | なぜ dbt か、実行時に何が起きているか |
| 02 | [CLI とノード選択](docs/02-cli-reference.md) | コマンド網羅、`-s` セレクタ完全ガイド |
| 03 | [モデル](docs/03-models.md) | `ref()` / `source()`、設定の優先順位 |
| 04 | [マテリアライゼーション](docs/04-materializations.md) | view / table / ephemeral / incremental |
| 05 | [ソース](docs/05-sources.md) | `source()`、鮮度チェック |
| 06 | [シードとスナップショット](docs/06-seeds-snapshots.md) | CSV取り込み、SCD Type2 |
| 07 | [テスト](docs/07-tests.md) ★ | 汎用/単数/ユニットテスト、severity、失敗行の保存 |
| 08 | [Jinja とマクロ](docs/08-jinja-macros.md) | 制御構文、マクロ、変数、hooks |
| 09 | [YAML と設定](docs/09-yaml-config.md) | `dbt_project.yml`、設定の階層、パッケージ |
| 10 | [ドキュメントとリネージ](docs/10-docs-lineage.md) | description、docs ブロック、exposure |
| 11 | [データモデリング実践](docs/11-data-modeling.md) ★ | 層設計、グレイン、ファクト/ディメンション |
| 12 | [開発ワークフロー](docs/12-workflow.md) | 環境分け、`state:modified`、CI |
| 13 | [トラブルシューティング](docs/13-troubleshooting.md) | エラー辞典とデバッグ手順 |
| 14 | [演習問題](docs/14-exercises.md) ★ | 解答付き。自力で解けたら自走できる |

### とりあえず動かしたい人向けの最小セット

```bash
cd jaffle_shop

dbt build                    # seed + run + test を一括
dbt build -s stg_orders+     # 編集したモデルと下流だけ（日常はこれ）
dbt compile -s fct_orders    # Jinja 展開後の SQL を確認
dbt show -s dim_customers    # 中身を確認
dbt docs generate && dbt docs serve   # DAG をブラウザで見る
```

---

## 7. 別のデータウェアハウスに繋ぐ場合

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

## 8. トラブルシューティング

| 症状 | 原因と対処 |
| --- | --- |
| `Could not find profile named 'jaffle_shop'` | `jaffle_shop/` の外で実行している。v2 はカレントディレクトリを見るので `cd jaffle_shop` するか `--profiles-dir` を付ける |
| `dbt: command not found` | PATH が通っていない。`exec $SHELL` でシェルを開き直す（curl 導入時は `~/.local/bin`） |
| `dbt` を叩くと v1 が起動する | v1 が同居している。v2 は `dbtf` で呼び出すか、v1 をアンインストールする |
| `Deprecated test arguments: [...] (dbt1159)` | v2 ではテスト引数を `arguments:` 配下にネストする必要がある。[docs/07-tests.md](docs/07-tests.md)を参照 |
| `Invalid key: data_tests` | dbt が 1.8 未満。schema.yml の `data_tests:` を `tests:` に置換する |
| `Compilation Error: ... depends on a node named ... which was not found` | `ref()` のモデル名タイポ、またはファイル未作成 |
| `Database Error: table does not exist` | `dbt seed` 未実行。`dbt build` なら seed から実行される |
| `IO Error: No files found that match the pattern "data/....parquet"` | Parquet のパスは実行ディレクトリからの相対パス。`jaffle_shop/` で dbt を実行する |
| `Runtime Error: IO Error: Could not set lock on file` | 別プロセスが `dev.duckdb` を掴んでいる。DuckDB CLI やPythonのコネクションを閉じる |
| VS Code 拡張が有効にならない | ステータスバーに dbt Extension が出るか確認。dbt プロジェクトがワークスペースに含まれている必要がある |
| 拡張の高度な機能が14日で止まった | 無料の dbt Platform アカウントでサインインすると継続できる。CLI は影響を受けない |
| DuckDB の拡張機能（httpfs 等）が使えない | v2 同梱ドライバは拡張機能に非対応。`dbc` でのドライバ導入が必要 |
| テストが落ちる理由が分からない | `target/compiled/jaffle_shop/models/.../<test名>.sql` に、失敗行を返すSQLがそのまま出ている |

デバッグの基本は **`target/compiled/` の実SQLを見る** ことです。Jinja 展開後の姿を確認すれば大半は解決します。
ログは `logs/dbt.log`。

> より詳しいエラー辞典・切り分け手順は [docs/13-troubleshooting.md](docs/13-troubleshooting.md) を参照してください。
> 「数字が合わない」の調査手順もそちらにあります。

---

## 9. 参考リンク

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
