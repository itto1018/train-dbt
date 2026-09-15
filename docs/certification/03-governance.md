# 03. 補講: モデルガバナンス

**出題領域2の全体と、領域1の一部（grants）をカバーします。**
本教材（`docs/01`〜`14`）で扱っていない、試験専用の補講です。

> 💡 ガバナンス機能は「**複数チーム・複数プロジェクトで dbt を共有する**」場面の道具です。
> 個人の学習プロジェクトでは出番がないため、実務経験がないと初見になりがちです。
> **「誰の何を守るための機能か」**をセットで覚えると定着します。

---

## 3.1 モデル契約（contracts）

### 何を守るのか

モデルの**出力の形（列名・データ型・制約）**を宣言し、
**ビルド前に検証**します。違反したらビルドが失敗します。

> **守る対象**: 下流の利用者（ダッシュボード、他チームのモデル、外部システム）
> **防ぐ事故**: 列を消した・型を変えた → 気付かないうちに下流が壊れる

### 書き方

```yaml
models:
  - name: dim_customers
    config:
      contract:
        enforced: true        # ← これで契約が有効になる
    columns:
      - name: customer_id
        data_type: int        # ← 必須
        constraints:
          - type: not_null
      - name: customer_name
        data_type: string
      - name: created_at
        data_type: timestamp
```

**`enforced: true` にしたときの要件:**

| 要件 | 内容 |
| --- | --- |
| 全列を宣言する | 1列でも漏れるとエラー |
| 全列に `name` と `data_type` | `data_type` の省略は不可 |
| 型はプラットフォームの表記に合わせる | |
| `constraints` は任意 | table / incremental でのみサポート |

### 検証の2段階

```
① プリフライトチェック
   クエリが返す列名・型が契約と一致するか（順序は問わない）
        ↓
② DDL への反映
   CREATE TABLE 文に列名・型・制約を含めて実行
```

### 制約（constraints）の種類とプラットフォーム差

**ここは頻出です。「定義できる」と「強制される」は別**であることを覚えてください。

| 制約 | 定義 | 強制 |
| --- | --- | --- |
| `not_null` | ほぼ全プラットフォーム | **ほぼ全プラットフォームで強制される** |
| `primary_key` | 全プラットフォーム | **Postgres のみ**（他はメタデータ扱い） |
| `unique` | ほぼ全て | **Postgres のみ** |
| `foreign_key` | ほぼ全て | **Postgres のみ** |
| `check` | 限定的 | **Postgres のみ** |

> ⚠️ **Snowflake / BigQuery / Redshift / Databricks では、
> `not_null` 以外の制約は「定義できるが強制されない」**（メタデータとして記録されるだけ）。
> 「primary_key 制約を付ければ重複を防げる」は**誤り**です。重複防止には `unique` テストが必要です。

### contract が使えない条件

| 使えるもの | 使えないもの |
| --- | --- |
| SQL モデル | **Python モデル** |
| `table` | **`ephemeral`** |
| `view`（列と型のみ。制約は不可） | **`materialized view`** |
| `incremental`（`on_schema_change` が `append_new_columns` か `fail`） | **カスタムマテリアライゼーション** |
| | ソース / シード / スナップショット |

> ⚠️ **「ephemeral に contract を付けられない理由」は説明できるようにしてください。**
> 物理テーブルを作らない（CTE に展開される）ため、DDL に制約を書き込めないからです。

### contract とテストの違い（頻出）

| | contract | データテスト |
| --- | --- | --- |
| 検証タイミング | **ビルド前**（プリフライト） | **ビルド後** |
| 対象 | **形**（列・型・制約） | **中身**（データ品質） |
| 失敗時 | ビルドが失敗し、テーブルは作られない | テーブルは作られ、テストが失敗 |
| デバッグ | 即座に失敗 | 作られたテーブルを SELECT できる |
| コスト | 低い | 高い（クエリを実行するため） |

### 破壊的変更の検知

contract が有効なとき、dbt は次を**破壊的変更**として検知します。

- 既存の列の**削除**
- 列の `data_type` の**変更**
- 既存列の制約の削除・変更
- contract 付きモデル自体の削除
  （**バージョン付き** → エラー / **バージョンなし** → 警告）

---

## 3.2 アクセス制御と groups

### 3つのアクセスレベル

```yaml
groups:
  - name: customer_success
    owner:
      name: Customer Success Team
      email: cx@jaffle.shop

models:
  - name: dim_customers
    config:
      group: customer_success
      access: public          # 誰でも ref() できる

  - name: int_customer_rollup
    config:
      group: customer_success
      access: private         # 同じ group からのみ

  - name: stg_survey_results
    config:
      group: customer_success
      access: protected       # 同じプロジェクト内のみ（既定値）
```

| レベル | 参照できる範囲 | 用途 |
| --- | --- | --- |
| `private` | **同じ group 内のみ** | 実装の詳細、中間モデル |
| `protected` | **同じプロジェクト内**（**既定値**） | プロジェクト内では使うが外には出さない |
| `public` | **どの group / パッケージ / プロジェクトからも** | 安定した公開インターフェース |

**group のルール:**
- 1モデルは**1つの group にのみ**所属
- group は**入れ子にできない**
- `dbt_project.yml` でディレクトリ単位に指定し、モデル単位で上書き可能

### 違反時のエラー

```
dbt.exceptions.DbtReferenceError: Parsing Error
  Node model.jaffle_shop.marketing_model attempted to reference
  node model.jaffle_shop.finance_model, which is not allowed
  because the referenced node is private to the finance group.
```

### ⚠️ 最重要の誤解ポイント

> **`access: public` にしても、データベースの SELECT 権限は付きません。**
>
> `access` は **dbt の `ref()` が通るかどうか**を制御するだけです。
> 実際の DB 権限は **`grants` config**（次節）や DBA の設定で別途管理します。

### ephemeral は public にできない

物理テーブルを作らないため、`private` か `protected` のみです。

### パッケージとして公開する場合

```yaml
# dbt_project.yml（パッケージ提供側）
restrict-access: True    # 既定は False
```

`True` にすると、外部からは **`public` モデルしか参照できなくなります**。

---

## 3.3 モデルバージョニング

### 何を守るのか

contract のあるモデルに破壊的変更を加えるとき、
**新旧を同時に本番に共存させ、下流に移行期間を与える**ための仕組みです。

### バージョンを切るべき変更 / 切らなくてよい変更

| 新バージョンが必要（破壊的） | 不要（非破壊的） |
| --- | --- |
| 列の削除・リネーム | 列の**追加** |
| データ型の変更 | 計算ロジックのバグ修正 |
| NULL 許容性の変更 | |

### 書き方

```yaml
models:
  - name: dim_customers
    latest_version: 2                    # どれが「最新」か
    config:
      materialized: table
      contract:
        enforced: true

    # 全バージョン共通の定義
    columns:
      - name: customer_id
        data_type: int
      - name: country_name
        data_type: varchar
      - name: email
        data_type: varchar

    versions:
      - v: 2                             # 最新
        columns:
          - include: all
            exclude: [country_name]      # v2 で削除した列
      - v: 1
        config:
          alias: dim_customers           # 旧テーブル名を維持
        deprecation_date: 2027-12-31     # 廃止予定日
```

### ファイル名と `ref()` の対応（頻出）

| v | 状態 | ファイル名 | DB のリレーション名 | `ref()` |
| --- | --- | --- | --- | --- |
| 3 | プレリリース | `dim_customers_v3.sql` | `dim_customers_v3` | `ref('dim_customers', v=3)` |
| 2 | **最新** | `dim_customers_v2.sql` または `dim_customers.sql` | `dim_customers_v2` | `ref('dim_customers')` または `v=2` |
| 1 | 旧 | `dim_customers_v1.sql` | `dim_customers_v1` | `ref('dim_customers', v=1)` |

**ポイント:**
- **バージョンを指定しない `ref()` は `latest_version` に解決される**
- 最新版だけはサフィックス無しのファイル名も使える
- `defined_in` でファイル名の規約を上書きできる

### 実行時の選択

```bash
dbt run --select dim_customers            # 全バージョン
dbt run --select dim_customers.v2         # v2 のみ
dbt run --select dim_customers_v2         # 同上
dbt run -s dim_customers,version:latest   # 最新のみ
```

### `deprecation_date`

そのバージョンの**廃止予定日**を宣言します。
下流の利用者に「いつまでに移行すべきか」を伝えるためのメタデータです。

---

## 3.4 grants — 権限付与

### 何をするのか

**ビルド時に `grant` / `revoke` 文を発行**して、DB の権限を宣言的に管理します。
対象は**モデル・シード・スナップショット**（テーブルとビュー）。

```yaml
models:
  - name: my_model
    config:
      grants:
        select: ['reporter', 'bi_user']
```

```sql
{{ config(materialized='table', grants={'select': ['bi_user', 'reporter']}) }}
```

### ⚠️ `+` プレフィックスの挙動（最頻出の引っかけ）

既定では、**より具体的な設定が上位を「置き換え」ます**（clobber）。

```yaml
# dbt_project.yml
models:
  +grants:
    select: ['user_a', 'user_b']
```

```sql
-- 置き換え（user_a, user_b の権限は REVOKE される）
{{ config(grants = {'select': ['user_c']}) }}
--  → user_c のみ

-- 追加（+ プレフィックス）
{{ config(grants = {'+select': ['user_c']}) }}
--  → user_a, user_b, user_c すべて
```

> ⚠️ この `+` は **`dbt_project.yml` のディレクトリ指定の `+` とは別物**です。
> 権限ごとに個別に効きます（`+select` を付けても `insert` は置き換えのまま）。

### 権限の削除

| やりたいこと | 書き方 |
| --- | --- |
| 特定ユーザーから剥奪 | リストからそのユーザーを消す |
| 全員から剥奪 | `select: []` |
| dbt による管理をやめる | `grants` セクションごと削除 |

> 💡 **dbt は `grants` config があるノードしか権限を変更しません。**
> config を消すと「現状維持」になります（revoke されるわけではない）。

### 環境による出し分け

```yaml
models:
  +grants:
    select: "{{ ['user_a', 'user_b'] if target.name == 'prod' else ['user_c'] }}"
```

### grants では足りない場合

次のケースは **hooks** を使います。

- テーブル/ビュー以外のオブジェクトへの権限
- 行レベル・列レベルのアクセス制御やマスキングポリシー
- future grants

---

## 3.5 config と property の違い

公式ブログが**名指しで挙げている頻出ポイント**です。

| | **config** | **property** |
| --- | --- | --- |
| 何を決めるか | dbt の**振る舞い** | リソースの**メタデータ** |
| 書ける場所 | `dbt_project.yml` / `config()` / YAML の `config:` | **YAML のみ** |
| 継承 | **する**（ディレクトリ階層で継承・上書き） | **しない** |
| 例 | `materialized`, `tags`, `schema`, `grants`, `contract`, `enabled` | `name`, `description`, `columns`, `data_tests`, `versions`, `latest_version` |

```yaml
models:
  - name: dim_customers          # ← property
    description: "顧客ディメンション"  # ← property
    latest_version: 2             # ← property
    config:                       # ↓ ここから下が config
      materialized: table
      tags: ['core']
      contract:
        enforced: true
    columns:                      # ← property
      - name: customer_id
        data_tests: [unique]      # ← property
```

> 💡 **見分け方**: `dbt_project.yml` に `+` 付きで書けるなら **config**。
> 書けない（そのモデル固有の情報）なら **property**。

---

## 3.6 この章の暗記事項

- [ ] contract は**ビルド前**に**形**を検証する（テストはビルド後に中身を検証）
- [ ] `not_null` は多くの DWH で**強制される**が、`primary_key` / `unique` は **Postgres 以外ではメタデータのみ**
- [ ] **ephemeral / Python モデルに contract は付けられない**
- [ ] access は `private` < `protected`（既定） < `public`
- [ ] **`access: public` は DB 権限を付与しない**
- [ ] バージョン無指定の `ref()` は `latest_version` に解決される
- [ ] grants の `+` プレフィックスは「置き換え」ではなく「追加」
- [ ] config は継承する、property は継承しない

**次へ**: [04. 補講: state と運用](04-state-and-ops.md)
