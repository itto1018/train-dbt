# 04. 補講: state と運用

**出題領域7（state の活用）と領域4（clone）、領域3の一部（behavior flags）をカバーします。**

---

## 4.1 state とは何か

dbt は実行のたびに `target/manifest.json` に**プロジェクトの完全な状態**を書き出します。

| ファイル | 内容 |
| --- | --- |
| `manifest.json` | 全ノードの定義・設定・依存関係・description |
| `run_results.json` | 直近の実行結果（成功/失敗、所要時間） |
| `catalog.json` | DWH から取得した実際の列情報 |

**state 選択 = 保存しておいた `manifest.json` と、今のプロジェクトを比較する**機能です。

```bash
dbt run -s "state:modified" --state ./previous-state
```

`--state` には**比較対象の manifest がある「ディレクトリ」**を指定します。

---

## 4.2 state 選択

### セレクタ

| セレクタ | 対象 |
| --- | --- |
| `state:new` | **新規追加**されたリソース |
| `state:modified` | 新規 **または** 変更されたリソース |
| `state:modified+` | 上記 + **その下流** ← CI の定番 |

### サブセレクタ（粒度を細かく）

| サブセレクタ | 検知対象 |
| --- | --- |
| `state:modified.body` | SQL / ロジックの変更 |
| `state:modified.configs` | 設定の変更 |
| `state:modified.relation` | マテリアライゼーションに影響する変更 |
| `state:modified.persisted_descriptions` | description の変更（**`persist_docs` 有効時のみ**） |
| `state:modified.macros` | 変更されたマクロに依存するリソース |
| `state:modified.contract` | contract の変更 |

### defer — 上流を再構築せずに参照する

```bash
dbt test -s "state:modified" --defer --state ./previous-state
```

`--defer` は、**未ビルドの上流を state 側（本番など）の実体で代用**します。
CI で「変更したモデルだけビルドして、上流は本番を参照する」ために使います。

```bash
dbt run -s "state:modified" --defer --favor-state --state ./previous-state
```

`--favor-state` は、**現環境に実体があっても state 側を優先**します。
現環境が不完全なときや、別ブランチの状態を使いたいときに有効です。

### ⚠️ state 比較の落とし穴（出題されやすい）

**検知しないもの:**

| 対象 | 挙動 |
| --- | --- |
| **`tags` / `meta` の変更** | **検知しない**（メタデータのみでマテリアライズに影響しないため） |
| **`var()` / `env_var()` の値の変更** | **検知できない**。設定結果が変わらない限り未検知 |
| **データの変更（ソースに行が増えた等）** | **検知しない**。state はコード/設定の変更のみ |
| `description` の変更 | **`persist_docs` が有効なときだけ**検知 |

**シードの扱い:**

| サイズ | 比較方法 |
| --- | --- |
| **1 MiB 未満** | ファイルをハッシュ化して**内容の変更を検知** |
| **1 MiB 以上** | **ファイルパスのみ**で比較。パスが変わると modified 扱い |

**manifest の上書き問題（重要）:**

> ⚠️ dbt はパース時に `target/manifest.json` を**上書き**します。
> **`--state` と `--target-path` を同じ場所にすると、比較が壊れます。**

対処法:

```bash
# ① 生成後に別フォルダへ退避する
dbt run
cp target/manifest.json state/manifest.json
dbt run -s "state:modified" --state state/

# ② --no-write-json を使う
dbt ls --no-write-json --select state:modified --state target
```

**テストと defer の組み合わせ:**

> ⚠️ `--defer` 使用時、**変更モデルと未変更モデルをまたぐテスト**
> （特に `relationships`）は**2つの環境をまたいでクエリ**するため、誤検知することがあります。

```bash
dbt run  -s "state:modified"
dbt test -s "state:modified" --exclude "test_name:relationships"
```

**誤検知の削減（dbt 1.9+）:**

```yaml
# dbt_project.yml
flags:
  state_modified_compare_more_unrendered_values: true
```

**定期実行では使わない:**

> 💡 `state:modified` は**コードの変更**しか見ません。
> 「毎晩データを取り込む」ジョブに付けると、コード変更がない日は何も実行されません。
> **CI とマージジョブに限定**して使ってください。

---

## 4.3 `dbt clone`

### 何をするか

指定した state のノードを、**ターゲットスキーマに複製**します。

```bash
dbt clone --state path/to/artifacts                        # 全モデル
dbt clone --select "one_specific_model" --state path/...   # 特定モデル
dbt clone --state path/... --full-refresh                  # 既存リレーションも作り直す
dbt clone --state path/... --threads 50                    # 並列度を上げる
```

> ⚠️ **`--state` は必須フラグ**です。

### プラットフォームによる挙動の違い（頻出）

| プラットフォーム | 挙動 |
| --- | --- |
| **ゼロコピークローン対応**（Snowflake / Databricks / BigQuery） | ソースがテーブルなら**実際のクローン**を作成 |
| **その他** | `SELECT * FROM` の**ポインタビュー**を作成 |

既定では、**ターゲットに既存のリレーションがあれば再作成しません**。
作り直すには `--full-refresh` を付けます。

### 主な用途

- Blue/Green デプロイ（ゼロコピー対応の DWH）
- 本番を開発スキーマにクローンして検証
- **CI で incremental モデルのフルリフレッシュを回避する**
- BI ツールなど dbt 外の下流で変更を検証する

### ⚠️ clone と defer の違い（頻出）

| | `dbt clone` | `--defer` |
| --- | --- | --- |
| DB オブジェクト | **実際に作る** | **作らない**（参照先を切り替えるだけ） |
| コンピュート | **消費する** | ほぼ消費しない |
| dbt 外のツールから見える | **見える** | 見えない |
| 用途 | BI での検証、incremental の CI | CI でのビルド/テスト |

---

## 4.4 `dbt retry`

```bash
dbt retry
```

**直前の実行で失敗した（およびスキップされた）ノードだけ**を、
**同じ選択条件・同じ地点から**再実行します。

- 直前の `run_results.json` を参照する
- 成功済みのノードは再実行しない
- microbatch では**失敗したバッチだけ**を再実行する

> 💡 大規模プロジェクトで1モデルだけ失敗したとき、
> 全体を再実行せずに済ませるためのコマンドです。

---

## 4.5 behavior flags

`dbt_project.yml` の `flags:` で、後方互換性に関わる挙動を切り替えます。

```yaml
flags:
  state_modified_compare_more_unrendered_values: true
  require_generic_test_arguments_property: true
```

**目的**: 新しい挙動を**段階的に導入**するため。
新機能はまずフラグで opt-in にし、次のメジャーバージョンで既定になります。

> 💡 [01. v1/v2 差分](01-v1-v2-diff.md) で触れた非推奨化は、
> すべてこの behavior flags の仕組みで導入されています。
> 「非推奨警告 → フラグで有効化 → 次バージョンで必須」という流れを理解しておいてください。

### その他の主要フラグ（`flags:` に書けるもの）

```yaml
flags:
  send_anonymous_usage_stats: false
  fail_fast: true
  warn_error: true             # 警告をエラーとして扱う
  printer_width: 120
```

`warn_error` は CI で「警告を見逃さない」ために使われます。

---

## 4.6 CI の典型パターン（まとめ）

```bash
# ① 本番ジョブ: manifest を保存
dbt build --target prod
aws s3 cp target/manifest.json s3://bucket/prod/manifest.json

# ② CI ジョブ: 保存した manifest と比較
mkdir -p state && aws s3 cp s3://bucket/prod/manifest.json state/
dbt build -s "state:modified+" --defer --state state/ --target ci
```

---

## 4.7 この章の暗記事項

- [ ] `--state` は **manifest.json があるディレクトリ**を指す
- [ ] `state:modified` は **tags / meta / var の変更・データの変更を検知しない**
- [ ] シードは **1 MiB 未満なら内容比較、以上ならパス比較**
- [ ] **`--state` と `--target-path` を同じにしてはいけない**（manifest が上書きされる）
- [ ] `--defer` は上流を state 側で代用、`--favor-state` は state を優先
- [ ] **`dbt clone` は `--state` 必須**。ゼロコピー対応なら実クローン、非対応ならポインタビュー
- [ ] **clone は実体を作る、defer は作らない**
- [ ] `dbt retry` は**失敗ノードだけ**を再実行する
- [ ] behavior flags は非推奨化の段階的導入に使われる

**次へ**: [05. 補講: 高度なモデル](05-advanced-models.md)
