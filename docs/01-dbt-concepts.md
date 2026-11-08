# 01. dbt の考え方

## 1.1 dbt が解決する問題

SQL でデータを加工していくと、必ずこうなります。

```sql
-- 誰かが手で実行している 20 個の CREATE TABLE 文
-- どれを先に実行すべきか、作った人しか知らない
-- テーブル名を変えたら、どこが壊れるか分からない
-- 「このテーブルの数字、合ってる？」に誰も答えられない
```

dbt はこれを **「SELECT 文を書くだけ」** に還元します。

```sql
-- models/marts/fct_orders.sql
select ... from {{ ref('stg_orders') }}
```

このファイルを置くだけで、dbt が次を自動でやります。

1. `ref()` を読み取り、依存関係グラフ（DAG）を構築する
2. 依存順に実行順序を決める
3. `CREATE TABLE AS` / `CREATE VIEW AS` でラップして実行する
4. テストを実行して品質を検証する
5. ドキュメントとリネージ図を生成する

---

## 1.2 担当範囲

| dbt が担当する | 担当しない |
| --- | --- |
| SQL の依存解決・実行順序（DAG） | データの抽出・ロード（EL部分） |
| マテリアライズ（table / view / incremental） | ジョブスケジューリング（Airflow 等） |
| テスト・ドキュメント生成 | BI ダッシュボード |
| SQL のモジュール化・再利用（Jinja） | データウェアハウス本体 |

**ELT の T（Transform）だけ**を担うツールです。
データを DWH に入れるところまでは別のツール（Fivetran, Airbyte, 自作スクリプト等）の仕事です。

> 💡 **設計のポイント**
> 「dbt でやるべきか？」の判断基準は **「DWH の中で SQL として表現できるか」**。
> API を叩く、ファイルを転送する、といった処理は dbt の外に置きます。

---

## 1.3 実行時に何が起きているのか

`dbt run` の内部は、ざっくり4段階です。

```
① パース   models/*.sql と *.yml を読み、Jinja を解析して DAG を作る
      ↓
② コンパイル Jinja を展開して、実行可能な純粋 SQL を生成
      ↓        （target/compiled/ に出力される）
③ ラップ    materialized の設定に応じて CREATE 文で包む
      ↓        （target/run/ に出力される）
④ 実行     DWH に投げる。DAG 順、threads 数だけ並列
```

### 🖐 手を動かす

```bash
cd jaffle_shop
dbt compile -s stg_payments

# ② の結果（Jinja が消えている）
cat target/compiled/jaffle_shop/models/staging/stg_payments.sql

# ③ の結果（CREATE VIEW で包まれている）
cat target/run/jaffle_shop/models/staging/stg_payments.sql
```

`{{ cents_to_dollars('amount') }}` が `round(cast(amount as numeric) / 100, 2)` に、
`{{ source('jaffle_shop', 'raw_payments') }}` が `read_parquet('data/raw_payments.parquet')` に変換されているはずです。

> **これが dbt のデバッグの基本です。**
> 「なぜか結果がおかしい」ときは、まず `target/compiled/` の SQL を読んでください。
> Jinja 展開後の姿を見れば、大半の問題は自明になります。

---

## 1.4 プロジェクトの構成要素

```
jaffle_shop/
├── dbt_project.yml    プロジェクト設定（必須）
├── profiles.yml       接続情報
├── models/            ★ SELECT 文。dbt の中心
├── seeds/             CSV をそのままテーブル化
├── snapshots/         変更履歴の保存（SCD Type2）
├── macros/            Jinja マクロ（SQL の関数化）
├── tests/             カスタムテスト
├── analyses/          実行対象外の SQL 置き場
└── target/            生成物（Git 管理外）
```

dbt が扱う「リソース」は次の通りです。それぞれ専用のドキュメントがあります。

| リソース | 実体 | 定義場所 | ドキュメント |
| --- | --- | --- | --- |
| model | SELECT 文 → table/view | `models/*.sql` | [03](03-models.md) |
| source | DWH 上の既存テーブルへの参照 | `models/*.yml` | [05](05-sources.md) |
| seed | CSV → table | `seeds/*.csv` | [06](06-seeds-snapshots.md) |
| snapshot | 変更履歴テーブル | `snapshots/*.yml` | [06](06-seeds-snapshots.md) |
| test | データ品質検証 | `*.yml` / `tests/*.sql` | [07](07-tests.md) |
| unit test | ロジック検証 | `models/*.yml` | [07](07-tests.md) |
| macro | Jinja 関数 | `macros/*.sql` | [08](08-jinja-macros.md) |
| exposure | 下流の利用先の宣言 | `models/*.yml` | [10](10-docs-lineage.md) |
| analysis | 実行しない SQL | `analyses/*.sql` | [10](10-docs-lineage.md) |

---

## 1.5 dbt Core / Fusion / Platform

かつては「dbt Core（OSS CLI）と dbt Cloud（SaaS）の二択」でしたが、現在は3構成です。

| | 位置づけ |
| --- | --- |
| **dbt Core** | 無償・OSS の CLI ランタイム。v2 では Rust 製（Apache 2.0） |
| **dbt Fusion** | 同じ Rust エンジンの拡張ディストリビューション。既定のインストール対象 |
| **dbt Platform** | SaaS（旧 dbt Cloud）。スケジューラ・CI/CD・ドキュメントホスティング |

### v1 と v2 の違い

| | dbt v1 | dbt v2（本教材） |
| --- | --- | --- |
| エンジン | Python | **Rust** |
| インストール | `pip install dbt-core dbt-<adapter>` | `brew install dbt-labs/dbt/dbt` |
| アダプタ | DWH ごとに pip で追加 | 主要なものは同梱（DuckDB も内蔵） |
| SQL の扱い | Jinja を展開して文字列として渡すだけ | **SQL を構文解析して理解する** |

> ⚠️ **v1 との違い**
> v2 は SQL を理解するため、列名の typo やテスト引数の書式ミスを**実行前に**検出します。
> 一方で、v1 では通っていた曖昧な書き方がエラーになることがあります。
> ネット上の記事は大半が v1 前提なので、書式の違いには本教材の ⚠️ 印を参照してください。

---

## 1.6 まとめ

- dbt は **SELECT 文から DAG を組み立てて実行する**ツール
- `ref()` を使うことが依存解決のすべての出発点
- 困ったら `target/compiled/` を見る
- 担当範囲は ELT の T のみ

**次へ**: [02. CLI とノード選択](02-cli-reference.md)
