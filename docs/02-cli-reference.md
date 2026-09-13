# 02. CLI とノード選択

**このドキュメントの内容は暗記対象です。** 毎日使うので、調べずに打てる状態を目指します。

---

## 2.1 コマンド一覧

### 実行系

| コマンド | 何をするか | 使う場面 |
| --- | --- | --- |
| `dbt build` | seed → run → test → snapshot を**依存順に**一括実行 | **基本はこれ** |
| `dbt run` | モデルの構築のみ | テストを飛ばして速く回したいとき |
| `dbt test` | テストのみ | モデルは変えずに検証だけ |
| `dbt seed` | CSV をテーブル化 | seeds を更新したとき |
| `dbt snapshot` | スナップショットを更新 | 履歴を取りたいとき |

> 💡 `dbt run` と `dbt test` を別々に打つより `dbt build` が優れている理由:
> `build` は**モデル単位で run → test を実行**するため、上流のテストが落ちたら
> 下流のモデルは実行されません（壊れたデータが伝播しない）。

### 確認・デバッグ系

| コマンド | 何をするか |
| --- | --- |
| `dbt debug` | 接続確認。まずこれが通ることを確認する |
| `dbt compile` | Jinja を展開した SQL を `target/compiled/` に出力（実行はしない） |
| `dbt parse` | パースのみ。YAML の書式チェックに最速 |
| `dbt ls` (`dbt list`) | セレクタに一致するノードを一覧表示。**`-s` の練習に最適** |
| `dbt show -s <model>` | モデルの中身をターミナルに表示 |
| `dbt show --inline "select ..."` | 任意のクエリをその場で実行 |

> ⚠️ `dbt show` は内部で `limit 10` を付けるため、
> クエリ自身に `limit` を書くと `syntax error at or near "limit"` になります。
> 件数を絞りたいときは `--limit` フラグを使ってください。
| `dbt lint` | SQL の静的チェック（v2 で追加。v1 の SQLFluff の代替） |

### その他

| コマンド | 何をするか |
| --- | --- |
| `dbt deps` | `packages.yml` の依存パッケージを取得 |
| `dbt clean` | `target/` などの生成物を削除 |
| `dbt docs generate` | ドキュメント用のメタデータを生成 |
| `dbt docs serve` | ドキュメントをブラウザで表示 |
| `dbt source freshness` | ソースの鮮度をチェック |
| `dbt run-operation <macro>` | マクロを単体実行 |
| `dbt init` | 新規プロジェクトの雛形作成 |

---

## 2.2 ノード選択（`-s` / `--select`）

**dbt で最も重要な操作です。** 毎回フル実行するのは時間の無駄なので、必ず範囲を絞ります。

### 基本形

```bash
dbt run -s stg_orders          # そのモデルだけ
```

### グラフ演算子

```bash
dbt run -s stg_orders+         # stg_orders と、その【下流】すべて
dbt run -s +fct_orders         # fct_orders と、その【上流】すべて
dbt run -s +fct_orders+        # 上流も下流も
dbt run -s 2+fct_orders        # 上流2階層だけ
dbt run -s fct_orders+2        # 下流2階層だけ
dbt run -s @fct_orders         # fct_orders の下流 + その下流を作るのに必要な上流すべて
```

> 💡 **一番使うのは `+` 付き下流指定**です。
> `stg_orders` を直したら `dbt build -s stg_orders+` で影響範囲だけ検証する、が基本動作。

### パス・名前での指定

```bash
dbt run -s staging             # staging ディレクトリ配下すべて
dbt run -s marts.*             # marts 配下すべて（ドット区切り）
dbt run -s path:models/marts   # パス指定
dbt run -s stg_orders stg_payments   # スペース区切りで複数（OR）
```

### メソッド指定

```bash
dbt run -s tag:daily           # タグが daily のもの
dbt run -s config.materialized:incremental   # 特定の設定のもの
dbt run -s source:raw+         # ソース raw の下流すべて
dbt run -s resource_type:snapshot
dbt test -s test_type:unit     # ユニットテストだけ
dbt test -s test_type:generic  # 汎用テストだけ
dbt test -s test_type:singular # 単数テストだけ
```

### 状態比較（CI で多用）

```bash
dbt build -s state:modified+ --state ./prod-artifacts
```

前回の実行結果（`manifest.json`）と比較し、**変更されたモデルとその下流だけ**を実行します。
CI で「変更箇所だけ検証する」定番パターンです。詳細は [12. 開発ワークフロー](12-workflow.md)。

### 除外

```bash
dbt run -s marts.* --exclude fct_orders_heavy
dbt build --exclude tag:slow
```

### 集合演算

```bash
dbt run -s "stg_orders+ marts.*"      # スペース = OR（和集合）
dbt run -s "stg_orders+,marts.*"      # カンマ = AND（積集合）
```

> ⚠️ カンマの AND は見落としやすい記法です。「両方を満たすもの」を絞り込むときに使います。

### 🖐 手を動かす

`dbt ls` はデータベースに触らないので、セレクタの練習に最適です。

```bash
cd jaffle_shop

dbt ls -s stg_orders+           # 下流に何があるか
dbt ls -s +fct_orders           # 上流に何があるか
dbt ls -s staging               # staging 配下（テストも含まれることに注目）
dbt ls -s test_type:singular    # カスタムテストだけ
dbt ls --resource-types model   # モデルだけに絞る
```

`dbt ls -s staging` の結果に `unique_stg_orders_order_id` のような
**テストも含まれている**ことを確認してください。セレクタはモデル以外も拾います。

---

## 2.3 よく使うフラグ

| フラグ | 効果 |
| --- | --- |
| `--full-refresh` | incremental モデルを作り直す |
| `--exclude` | 除外 |
| `--vars '{key: value}'` | 変数を渡す |
| `--target prod` | 接続先（profiles.yml の outputs）を切り替え |
| `--threads 8` | 並列度を指定 |
| `--store-failures` | テストの失敗行をテーブルに保存 |
| `--fail-fast` | 最初の失敗で全体を止める |
| `--profiles-dir <dir>` | profiles.yml の場所を指定 |

> ⚠️ **v1 との違い**
> `--models` / `-m` は **v2 で廃止**されました。`--select` / `-s` を使ってください。
> 同様に `--resource-type` は `--resource-types`（複数形）になっています。
> 古い記事のコマンドをそのまま打つとエラーになります。

---

## 2.4 実行ログの読み方

```
Succeeded [  0.02s] model  main.stg_payments (view)
Passed    [  0.00s] test   unique_stg_orders_order_id
Failed    [  0.01s] test   not_null_fct_orders_amount
Skipped   [-------] model  main.dim_customers (table)

Finished 'build' with 1 error for target 'dev' [4.0s]
Processed: 6 models | 35 tests | 3 seeds
Summary: 44 total | 43 success | 1 error
```

- **Skipped** が出たら、その**上流が失敗している**ということ。真の原因は上を見る
- `no-op` は ephemeral モデル（実体を作らないので「何もしない」が正常）
- 失敗したテスト名は `<テスト種別>_<モデル>_<列>` の形式。名前から対象が分かる

---

## 2.5 チートシート

```bash
# 日常の開発ループ
dbt build -s <編集したモデル>+      # 影響範囲だけ検証
dbt compile -s <モデル>             # SQL を確認
dbt show -s <モデル>                # 結果を確認

# 朝イチ / 取り込み直し
dbt build                           # 全部
dbt build --full-refresh            # incremental も作り直す

# 壊れたとき
dbt ls -s +<壊れたモデル>           # 上流を洗い出す
cat target/compiled/jaffle_shop/models/.../<モデル>.sql
```

**次へ**: [03. モデル](03-models.md)
