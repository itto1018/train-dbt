# 12. 開発ワークフロー

個人の学習から、チームでの運用までの橋渡しです。

---

## 12.1 日常の開発ループ

```bash
# 1. モデルを編集する
vim models/staging/stg_orders.sql

# 2. 影響範囲だけビルド＆テスト
dbt build -s stg_orders+

# 3. 結果を確認
dbt show -s stg_orders

# 4. SQL がおかしければコンパイル結果を見る
cat target/compiled/jaffle_shop/models/staging/stg_orders.sql
```

**`dbt build -s <編集したモデル>+` が基本動作です。** 毎回フル実行しないでください。

### VS Code ならタスクで

本リポジトリには「選択モデルとその下流を実行」タスクを用意してあります。
`Cmd+Shift+P` → Tasks: Run Task → 編集中のファイルに対して `dbt build -s <model>+` が走ります。

---

## 12.2 環境の分け方

`profiles.yml`:

```yaml
jaffle_shop:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: dev.duckdb
      schema: dbt_yourname      # 個人ごとに分ける
      threads: 4
    prod:
      type: duckdb
      path: prod.duckdb
      schema: analytics
      threads: 8
```

```bash
dbt build                 # dev
dbt build --target prod   # prod
```

### チーム開発での鉄則

| 原則 | 理由 |
| --- | --- |
| **開発者ごとにスキーマを分ける**（`dbt_taro`, `dbt_hanako`） | 同じテーブルを取り合わない |
| 本番スキーマには CI/CD からのみ書き込む | 手元から本番を壊さない |
| 本番のソースは**読み取りのみ**参照する | 開発中に本番データを汚さない |

> 💡 実務では `schema: dbt_{{ env_var('USER') }}` のように
> 環境変数から自動で個人スキーマを作る構成が一般的です。

---

## 12.3 Git ブランチとの付き合い方

```bash
git checkout -b feature/add-monthly-revenue

# モデルを追加
vim models/marts/fct_monthly_revenue.sql
vim models/marts/schema.yml      # description とテストも必ず

dbt build -s fct_monthly_revenue+

git add -A && git commit -m "Add monthly revenue fact"
```

### PR に含めるべきもの

- [ ] モデル（`.sql`）
- [ ] **description**（特にグレイン）
- [ ] **主キーの unique + not_null テスト**
- [ ] ロジックが複雑なら**ユニットテスト**
- [ ] `dbt build` が通ることの確認

> 💡 **「テストの無いモデルはマージしない」をチームのルールにしてください。**
> 後から追加されることはまずありません。

---

## 12.4 CI（継続的インテグレーション）

PR ごとに「変更したモデルとその下流だけ」を検証するのが定番です。

### state:modified の仕組み

```bash
dbt build -s state:modified+ --state ./prod-artifacts
```

- `--state` に**本番の `manifest.json`** を置いたディレクトリを指定
- 現在のプロジェクトと比較し、変更があったモデルを特定
- `+` を付けて下流も含めて検証

### GitHub Actions の例

```yaml
name: dbt CI
on: pull_request

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install dbt
        run: |
          curl -fsSL https://public.cdn.getdbt.com/fs/install/install.sh | sh -s -- --update
          echo "$HOME/.local/bin" >> $GITHUB_PATH

      - name: Fetch production manifest
        run: |
          mkdir -p prod-artifacts
          # 本番の manifest.json を取得（S3/GCS/アーティファクトなど）

      - name: Build changed models
        run: |
          cd jaffle_shop
          dbt build -s state:modified+ --state ../prod-artifacts --target ci
```

### CI で見るべきもの

| チェック | コマンド |
| --- | --- |
| パースが通るか | `dbt parse` |
| 変更範囲がビルド＆テストできるか | `dbt build -s state:modified+ --state ...` |
| SQL のスタイル | `dbt lint` |
| ソースの鮮度 | `dbt source freshness` |

> 💡 **`dbt parse` は一瞬で終わる**ので、CI の最初に置くと
> YAML の書式ミスを数秒で弾けます。

---

## 12.5 本番運用

### スケジュール実行

dbt Core / Fusion 自体にスケジューラはありません。外部から起動します。

| 方法 | 特徴 |
| --- | --- |
| **dbt Platform** | 公式 SaaS。スケジューラ・監視・アラート込み |
| Airflow / Dagster | 他のパイプラインと統合したい場合 |
| cron + コンテナ | 最小構成 |
| GitHub Actions | 小規模なら十分 |

### 本番での実行コマンド

```bash
dbt deps
dbt build --target prod --fail-fast
```

| フラグ | 理由 |
| --- | --- |
| `--fail-fast` | 最初の失敗で止める。無駄な実行を避ける |
| `--target prod` | 接続先を明示 |

### 失敗時の調査

```bash
# 直近の実行結果
cat target/run_results.json | head -50

# 失敗したテストの違反行を残す
dbt test --store-failures
```

---

## 12.6 パフォーマンスの改善

遅くなったときの調査順序です。

```
① どのモデルが遅いか特定する
      → 実行ログの [ 0.02s ] を見る / run_results.json を集計
      ↓
② そのモデルの materialized を見直す
      → view を大量に重ねていないか？ → table 化
      ↓
③ データ量が問題なら incremental 化
      ↓
④ それでも遅いなら SQL 自体を見直す
      → target/compiled/ の SQL を DWH の EXPLAIN にかける
```

**よくある原因:**

| 症状 | 原因 |
| --- | --- |
| 全体が遅い | view の多段重ね。中間を table 化する |
| 特定モデルだけ遅い | JOIN の爆発。グレインを確認 |
| 毎回同じだけ遅い | incremental 化の候補 |
| 並列度が上がらない | DAG が縦に長い。横に並べられないか検討 |

```bash
dbt build --threads 8    # 並列度を上げる
```

---

## 12.7 プロジェクトの育て方

| 規模 | 構成 |
| --- | --- |
| 〜20モデル | `staging` / `marts` の2層でよい |
| 20〜100 | `intermediate` を追加。YAML をモデル単位に分割 |
| 100〜 | ドメインごとにサブディレクトリ（`marts/finance/`, `marts/sales/`） |

### ディレクトリ構成の例（中規模）

```
models/
├── staging/
│   ├── shopify/
│   │   ├── _shopify__sources.yml
│   │   ├── stg_shopify__orders.sql
│   │   └── stg_shopify__customers.sql
│   └── stripe/
│       ├── _stripe__sources.yml
│       └── stg_stripe__payments.sql
├── intermediate/
│   └── int_payments_pivoted_to_orders.sql
└── marts/
    ├── core/
    │   ├── fct_orders.sql
    │   └── dim_customers.sql
    └── finance/
        └── fct_monthly_revenue.sql
```

> 💡 staging はソースシステムごとにディレクトリを切り、
> `stg_<システム>__<テーブル>` と**アンダースコア2つ**で区切るのが dbt Labs の慣習です。

---

## 12.8 まとめ

- 日常は `dbt build -s <編集モデル>+`
- 開発者ごとにスキーマを分ける
- PR には description とテストを必ず含める
- CI は `state:modified+` で変更範囲だけ検証
- 遅くなったら materialized の見直しから

**次へ**: [13. トラブルシューティング](13-troubleshooting.md)
