# 07. 直前チェックリスト

受験前日〜当日に読む、暗記事項の総ざらいです。

---

## 7.1 コマンド

| コマンド | 効果 | DB への書き込み |
| --- | --- | --- |
| `dbt parse` | パースのみ | なし |
| `dbt compile` | Jinja 展開後の SQL を生成 | なし |
| `dbt run` | モデルを構築 | **あり** |
| `dbt test` | テストのみ | なし（`--store-failures` 時はあり） |
| `dbt seed` | CSV をロード | **あり** |
| `dbt snapshot` | スナップショットを更新 | **あり** |
| `dbt build` | **seed → run → test → snapshot を依存順に** | **あり** |
| `dbt clone` | state からクローン（**`--state` 必須**） | **あり** |
| `dbt retry` | **失敗したノードだけ**再実行 | あり |
| `dbt source freshness` | 鮮度チェック | なし |
| `dbt deps` | パッケージ取得 | なし |
| `dbt docs generate` | メタデータ生成 | なし |
| `dbt run-operation` | マクロ単体実行 | マクロ次第 |

> ⚠️ `dbt build` に含まれるもの: **seed / run / test / snapshot**
> `dbt run` に **snapshot は含まれません**。

---

## 7.2 ノード選択

```bash
-s model            # そのモデル
-s model+           # モデル + 下流
-s +model           # モデル + 上流
-s +model+          # 両方
-s 2+model          # 上流2階層
-s model+2          # 下流2階層
-s @model           # 下流 + それを作るのに必要な上流
-s path:models/mart # パス
-s tag:daily        # タグ
-s source:raw+      # ソースの下流
-s config.materialized:incremental
-s test_type:unit|generic|singular
-s state:modified+  # 変更 + 下流
--exclude X         # 除外
-s "A B"            # スペース = OR
-s "A,B"            # カンマ = AND
```

> ⚠️ **1.11 では `--models` / `-m` も動く**（警告付き）。v2 では削除。

---

## 7.3 マテリアライゼーション

| 種類 | 実体 | 特徴 |
| --- | --- | --- |
| `view` | ビュー | ビルド速、クエリ遅 |
| `table` | テーブル | 毎回作り直し |
| `incremental` | テーブル | 差分更新。`is_incremental()` + `{{ this }}` + `unique_key` |
| `ephemeral` | **なし** | CTE に展開。ログは `no-op` |

**incremental の3点セット:**
1. `is_incremental()` の**中**に `{{ this }}` を書く（外に書くと初回失敗）
2. ロジック変更時は **`--full-refresh`**
3. `incremental_strategy`: `append` / `merge` / `delete+insert`

**microbatch の必須3つ**: `event_time` / `batch_size` / `begin`

---

## 7.4 テスト

| 種類 | 定義場所 | 失敗条件 |
| --- | --- | --- |
| 汎用（generic） | `*.yml` | テスト SQL が行を返す |
| 単数（singular） | `tests/*.sql` | **1行でも返る** |
| カスタム汎用 | `tests/generic/*.sql` の `{% test %}` | 同上 |
| ユニット（unit） | `models/*.yml` の `unit_tests:` | `expect` と不一致 |

**組み込み4種**: `unique` / `not_null` / `accepted_values` / `relationships`

**config**: `severity`(error/warn) / `error_if` / `warn_if` / `where` / `limit` / `store_failures`

- ユニットテストは **`dbt build` の最初**に実行される
- `--store-failures` → `<schema>_dbt_test__audit` に保存
- 主キーには**必ず `unique` + `not_null`**

---

## 7.5 ガバナンス

### contract

- **ビルド前**に**形**を検証（テストはビルド後に中身）
- `enforced: true` なら**全列に `name` と `data_type` が必須**
- **使えない**: `ephemeral` / `materialized view` / **Python モデル** / カスタムマテリアライゼーション
- 制約の強制: **`not_null` はほぼ全 DWH で強制。他は Postgres のみ**

### access

| | 参照できる範囲 |
| --- | --- |
| `private` | **同じ group** |
| `protected` | **同じプロジェクト（既定）** |
| `public` | どこからでも |

> ⚠️ **`access: public` は DB 権限を付与しない**

### versions

- バージョン無指定の `ref()` → **`latest_version`**
- `ref('m', v=1)` でピン留め
- 新バージョンが必要なのは**破壊的変更**（列削除・型変更・NULL 許容性）
- `deprecation_date` は廃止予定日の宣言

### grants

- `{'select': [...]}` → **置き換え**
- `{'+select': [...]}` → **追加**
- `select: []` → 全員から剥奪
- config ごと削除 → **dbt が管理しなくなる**（revoke されない）

### config vs property

| config（継承する） | property（継承しない） |
| --- | --- |
| `materialized`, `tags`, `schema`, `grants`, `contract`, `enabled` | `name`, `description`, `columns`, `data_tests`, `versions`, `latest_version` |

---

## 7.6 state

- `--state` は **manifest.json があるディレクトリ**
- **検知しない**: `tags` / `meta` / `var()` / `env_var()` / **データの変更**
- `description` は **`persist_docs` 有効時のみ**検知
- シード: **1 MiB 未満は内容比較、以上はパス比較**
- **`--state` と `--target-path` を同じにしない**（manifest が上書きされる）
- `--defer` = 上流を state で代用 / `--favor-state` = state を優先
- **定期実行に `state:modified` を使わない**（コード変更のみ検知するため）

### clone vs defer

| | clone | defer |
| --- | --- | --- |
| DB オブジェクト | **作る** | 作らない |
| dbt 外から見える | **見える** | 見えない |
| 必須フラグ | **`--state`** | `--state` |

---

## 7.7 設定の優先順位

```
モデル内 config()  >  YAML の config:  >  dbt_project.yml（深い階層ほど優先）
```

`dbt_project.yml` では**設定に `+` を付ける**（`+` 無しはディレクトリ名）。

---

## 7.8 Jinja / 実行の仕組み

```
① パース → ② コンパイル（target/compiled/）→ ③ CREATE でラップ（target/run/）→ ④ 実行
```

| 変数 | 内容 |
| --- | --- |
| `{{ this }}` | **ビルド中のモデル自身** |
| `{{ target.name }}` | dev / prod |
| `{{ ref('m') }}` | 他モデル参照。**DAG を構築する** |
| `{{ source('s','t') }}` | 生テーブル参照 |
| `{{ var('x', 'default') }}` | 変数 |
| `{{ env_var('X') }}` | 環境変数 |

---

## 7.9 1.11 固有（本教材の v2 と違う点）

- profiles.yml の既定は **`~/.dbt/profiles.yml`**
- 環境変数は **`DBT_PROFILES_DIR`**（v2 は `DBT_ENGINE_PROFILES_DIR`）
- **`dbt docs generate` / `dbt docs serve`** が正解（v2 では非推奨）
- `--models` / `-m` が**まだ動く**
- 旧形式（`arguments:` なし、`freshness` 直下）も**まだ動く**
- **Python モデル / microbatch / materialized view が出題範囲**

---

## 7.10 試験当日

### 形式の注意

> ⚠️ **分岐型の多肢選択**: 大問の最初の小問を落とすと、**その大問全体が 0 点**。
> 後から戻れません。**最初の小問を最も慎重に**解いてください。

- 65問 / 合格 65%
- **採点対象外の問題が混ざっている**（見分けはつかない）
- 知らない機能が出ても動揺しない

### 解くときのコツ

1. **設問が何を聞いているか**を確認する
   - 「推奨される書き方」か「エラーにならない書き方」かで答えが変わる（旧形式の扱い）
2. **「定義できる」と「強制される」を区別する**（constraints）
3. **「dbt の挙動」と「DB の挙動」を区別する**（`access` と `grants`）
4. 迷ったら **「dbt はどこまで面倒を見るか」** で考える

---

## 7.11 最終確認

- [ ] `dbt build` に含まれる4つを言える
- [ ] `-s` のグラフ演算子を全部書ける
- [ ] incremental の3点セットを説明できる
- [ ] microbatch の必須 config 3つを言える
- [ ] 汎用/単数/ユニットテストの違いを説明できる
- [ ] contract がビルド**前**の検証だと言える
- [ ] `not_null` 以外の制約は Postgres 以外で強制されないと言える
- [ ] `access: public` が DB 権限を付けないと言える
- [ ] grants の `+` の意味を言える
- [ ] config と property の違いを言える
- [ ] `state:modified` が検知しないものを3つ言える
- [ ] clone と defer の違いを言える
- [ ] 1.11 と v2 の違いを5つ言える

---

**幸運を祈ります。**

受験後、出題傾向が本教材と違っていたら、
[`docs/certification/`](README.md) を更新して次の学習者に引き継いでください。
