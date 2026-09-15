# 01. v1 と v2 の書式差分 ★必読

本教材は **dbt Fusion（v2）**、認定試験は **dbt 1.11（v1 系）** が対象です。
この章で、両者の関係を正しく整理しておきます。

---

## 1.1 結論 — 覚え直す必要はない

**本教材で覚えた書式は、1.11 でも正しい書式です。**

dbt Labs は v2 への移行を見据えて、**1.10 / 1.11 の段階で新形式を導入し、旧形式を非推奨化**しました。
つまり v2 で「必須」になった書式は、1.11 では「推奨（旧形式も動くが警告）」という位置づけです。

```
dbt 1.9 以前    旧形式のみ
dbt 1.10/1.11   新形式が推奨。旧形式は動くが【非推奨警告】     ← 試験対象
dbt v2 (Fusion) 新形式のみ。旧形式は【エラー】                 ← 本教材
```

> 💡 **あなたは新形式を覚えています。それは 1.11 でも正解です。**
> 追加で必要なのは「**旧形式を読めること**」と「**1.11 にしか無い機能を知ること**」の2点だけです。

---

## 1.2 新旧で書式が違うもの（読めるようにしておく）

### ① ジェネリックテストの引数

非推奨化されたのは **dbt 1.10**（behavior flag `require_generic_test_arguments_property`）。

```yaml
# 旧形式（1.11 では動くが警告 / v2 ではエラー）
data_tests:
  - relationships:
      to: ref('stg_customers')
      field: customer_id

# 新形式（1.11 推奨 / v2 必須）★本教材で覚えたのはこちら
data_tests:
  - relationships:
      arguments:
        to: ref('stg_customers')
        field: customer_id
```

> ⚠️ **試験の選択肢に旧形式が出てきても「間違い」とは限りません。**
> 1.11 では有効だからです。設問が「推奨される書き方は？」なのか
> 「エラーにならないのは？」なのかを読み分けてください。

### ② ソースの freshness / loaded_at_field

```yaml
# 旧形式（1.11 では動くが警告 / v2 ではエラー）
sources:
  - name: ecom
    tables:
      - name: orders
        loaded_at_field: ordered_at
        freshness:
          warn_after: {count: 24, period: hour}

# 新形式（1.11 推奨 / v2 必須）★本教材で覚えたのはこちら
sources:
  - name: ecom
    tables:
      - name: orders
        config:
          loaded_at_field: ordered_at
          freshness:
            warn_after: {count: 24, period: hour}
```

### ③ ノード選択フラグ

```bash
# 旧形式（1.11 では動くが警告 / v2 ではエラー）
dbt run --models my_model
dbt run -m my_model

# 新形式（1.11 推奨 / v2 必須）★本教材で覚えたのはこちら
dbt run --select my_model
dbt run -s my_model
```

`--models` は **dbt 0.21** で非推奨化され、**1.10 で警告が出るように**なり、**v2 で削除**されました。
長い歴史があるため、ネット上の記事や試験の例文に登場する可能性が高いです。

> ⚠️ 同様に `--resource-type`（単数形）は v2 で `--resource-types`（複数形）になりました。

### ④ `tests:` と `data_tests:`

`data_tests:` は **dbt 1.8** で導入されたキー名です。
1.11 では `data_tests:` を使ってください（本教材と同じ）。

---

## 1.3 1.11 にあって v2（Fusion）に無いもの

**ここが本当の落とし穴です。** 出題範囲に含まれるのに、**手元の Fusion では練習できません。**

| 機能 | 出題領域 | 手元で試せるか |
| --- | --- | --- |
| **Python モデル** | 領域1 | ❌ Fusion 未対応 |
| **microbatch incremental** | 領域1 | ❌ Fusion 未対応（ロードマップ） |
| materialized view / dynamic table | 領域1 | ❌ Fusion 未対応 |
| カスタムマテリアライゼーション | 領域1 | ❌ Fusion 未対応 |

これらは **[05. 補講: 高度なモデル](05-advanced-models.md)** で、
実行せずに理解できるようまとめてあります。**知識問題として暗記**してください。

---

## 1.4 v2 にあって 1.11 に無いもの（試験では使わない）

逆に、本教材で紹介したもののうち **Fusion 固有**のものは試験に出ません。

| 機能 | 備考 |
| --- | --- |
| `dbt lint` / `dbt format` | Fusion 固有。1.11 では SQLFluff を別途使う |
| `dbt check` | Fusion 固有 |
| `DBT_ENGINE_PROFILES_DIR` | v2 の環境変数名。**1.11 では `DBT_PROFILES_DIR`** |
| profiles.yml のカレントディレクトリ探索 | v2 の挙動。**1.11 は `~/.dbt/profiles.yml` が既定** |

> ⚠️ **`DBT_PROFILES_DIR` と `~/.dbt/profiles.yml` は試験で問われる可能性があります。**
> 本教材では v2 の挙動で説明したので、ここで上書きしておいてください。

### ドキュメント生成コマンドの違い

```bash
# 1.11（試験対象）
dbt docs generate
dbt docs serve

# v2 / Fusion では dbt docs は非推奨
dbt compile --write-catalog
```

試験では **`dbt docs generate`** が正解です。

---

## 1.5 手元で「1.11 の挙動」を確認したいとき

Fusion と 1.11 は共存できます。v1 を別途入れて挙動を比べるのが最も確実です。

```bash
# 別の仮想環境に dbt 1.11 系を入れる
uv init --name dbt-v1-check --python 3.12 --no-workspace
uv add "dbt-core~=1.11.0" dbt-duckdb

# 本リポジトリのプロジェクトをコピーして試す
cp -r jaffle_shop /tmp/jaffle_v1 && cd /tmp/jaffle_v1
uv run dbt build --profiles-dir .
```

> 💡 本リポジトリのモデルは新形式で書かれているため、1.11 でもそのまま動きます。
> 逆に **旧形式に書き換えて警告メッセージを見ておく**と、試験で旧形式を見たときに反応できます。

---

## 1.6 まとめ — 試験前に頭を切り替える3点

1. **新形式はそのままでよい。** 1.11 でも推奨形式
2. **旧形式を「読める」ようにする。** `arguments:` なし、`freshness` 直下、`--models`
3. **1.11 限定機能を知識として押さえる。** Python モデル、microbatch、`~/.dbt/profiles.yml`、`dbt docs`

**次へ**: [02. 出題範囲と教材の対応表](02-syllabus-map.md)
