# 10. ドキュメントとリネージ

**「この数字はどこから来たのか」に答えられる状態**を作るのが、dbt を使う目的の一つです。

---

## 10.1 description を書く

```yaml
version: 2

models:
  - name: fct_orders
    description: |
      注文ファクトテーブル。1行 = 1注文。
      決済金額を支払方法ごとの列に展開済み。
      未決済の注文は is_unpaid = true。
    columns:
      - name: order_id
        description: "注文ID（主キー）"
      - name: amount
        description: "決済金額の合計（**通貨単位**。セントではない）"
```

- Markdown が使えます
- `|` を使うと複数行で書けます

> 💡 **description に書くべきこと**
> - **グレイン**（1行が何を表すか）← 最重要
> - 単位（円 / セント / 千円）
> - 含まれる/含まれないデータの範囲（例: キャンセル注文は除外）
> - 他モデルとの違い（似た名前のモデルがある場合）
>
> 「注文テーブルです」のような、名前から分かることは書く価値がありません。

---

## 10.2 docs ブロック（長文の共通化）

同じ説明を複数箇所で使う場合は、docs ブロックに切り出せます。

`models/docs.md`:

```markdown
{% docs order_status %}

注文のステータス。以下の値を取る。

| 値 | 意味 |
| --- | --- |
| placed | 注文受付済み。決済未確定 |
| shipped | 発送済み |
| completed | 完了 |
| return_pending | 返品手続き中 |
| returned | 返品完了。金額はマイナスで記録される |

{% enddocs %}
```

参照:

```yaml
      - name: status
        description: "{{ doc('order_status') }}"
```

> ⚠️ 同名の docs ブロックが複数ファイルにあると、v2 では**エラー**になります。

---

## 10.3 ドキュメントの生成と閲覧

```bash
dbt docs generate    # メタデータ（manifest.json / catalog.json）を生成
dbt docs serve       # ブラウザで開く
```

生成されるもの:

| ファイル | 内容 |
| --- | --- |
| `target/manifest.json` | プロジェクトの全構造（DAG、設定、description） |
| `target/catalog.json` | DWH から取得した実際の列情報・行数 |
| `target/run_results.json` | 直近の実行結果（成功/失敗、所要時間） |

ブラウザで見られるもの:

- モデルの一覧と description
- **列レベルの情報**（型、description）
- **リネージグラフ**（DAG の可視化）
- コンパイル済み SQL

### 🖐 手を動かす

```bash
cd jaffle_shop
dbt docs generate
dbt docs serve
```

ブラウザで `fct_orders` を開き、左下の **View Lineage Graph** をクリックしてください。
`raw_*` → `stg_*` → `int_*` → `fct_orders` → `dim_customers` の流れが見えます。

---

## 10.4 VS Code 拡張でリネージを見る

`dbt docs serve` を立ち上げなくても、VS Code 公式拡張の **Lineage** タブで確認できます。

> ⚠️ **"No nodes found" と表示される場合**
> Lineage タブは **現在アクティブなエディタのファイル**を起点に描画します。
> `profiles.yml` や `README.md` を開いている状態では起点ノードが無いため
> "No nodes found" になります。**モデルの `.sql` ファイルを開いてください。**

- **テーブルレベル**のリネージ … サインイン不要
- **列レベル**のリネージ … 無料の dbt Platform アカウントでのサインインが必要

---

## 10.5 exposure — 下流の利用先を宣言する

dbt の DAG は「dbt の中」で完結しています。
その先の **BI ダッシュボード・機械学習パイプライン・外部連携**を宣言するのが exposure です。

```yaml
version: 2

exposures:
  - name: sales_dashboard
    type: dashboard              # dashboard / notebook / analysis / ml / application
    maturity: high               # high / medium / low
    url: https://bi.example.com/dashboards/42
    description: "営業チームが毎朝見る売上ダッシュボード"
    depends_on:
      - ref('fct_orders')
      - ref('dim_customers')
    owner:
      name: Data Team
      email: data@example.com
```

### 何が嬉しいのか

| 効果 | 内容 |
| --- | --- |
| **影響範囲が分かる** | `fct_orders` を変更 → どのダッシュボードが壊れるか |
| **責任者が分かる** | 壊れたときに誰に連絡すべきか |
| **不要なモデルが分かる** | どこからも参照されていないモデルを削除できる |

```bash
dbt build -s +exposure:sales_dashboard   # そのダッシュボードが依存するもの全部
```

> 💡 **exposure は「dbt の外への出口」を可視化する仕組み**です。
> これが無いと、テーブル名を変えた瞬間に BI が壊れ、誰も気付きません。

---

## 10.6 analyses — 実行しない SQL

`analyses/` に置いた SQL は **`dbt run` の対象外**ですが、`dbt compile` で展開されます。

`analyses/monthly_revenue.sql`:

```sql
select
    order_month,
    count(*)    as orders,
    sum(amount) as revenue
from {{ ref('fct_orders') }}
where status not in ('returned', 'return_pending')
group by order_month
order by order_month
```

**使いどころ:**

- アドホックな調査クエリを、`ref()` を使いつつ Git で残したい
- 「モデルにするほどではないが、また使うかもしれない」クエリ
- モデル化する前の検討段階の SQL

```bash
dbt compile -s monthly_revenue
cat target/compiled/jaffle_shop/analyses/monthly_revenue.sql
```

---

## 10.7 メタデータの活用

`manifest.json` は機械可読なので、様々な用途に使えます。

| 用途 | やり方 |
| --- | --- |
| CI で変更範囲を特定 | `dbt build -s state:modified+ --state <前回のmanifest>` |
| データカタログ連携 | manifest.json を外部ツールに取り込む |
| テストカバレッジ計測 | manifest.json を集計してテストの無いモデルを検出 |

```bash
# テストが1つも無いモデルを探す簡易チェック
dbt ls --resource-types model > /tmp/models.txt
dbt ls --resource-types test > /tmp/tests.txt
```

---

## 10.8 ドキュメントを腐らせないコツ

> ⚠️ **ドキュメントは書いた瞬間から腐り始めます。**

| 対策 | 内容 |
| --- | --- |
| **グレインだけは必ず書く** | 他を書かなくてもこれだけは |
| description をテストで強制しない | 形式的な description が量産されるだけ |
| 列の description は重要な列だけ | 全列に書くと更新されなくなる |
| **テストで表現できることはテストに** | 「NULL はありません」と書くより `not_null` を張る |

> 💡 **最良のドキュメントはテストです。**
> description は嘘をつけますが、テストは嘘をつくと落ちます。

---

## 10.9 まとめ

- description には**グレインと単位**を必ず書く
- `dbt docs generate && dbt docs serve` で DAG を可視化
- VS Code の Lineage は**モデルファイルを開いた状態**で見る
- exposure で「dbt の外」への依存を宣言する
- analyses はアドホッククエリの保管場所
- **テストで表現できることはテストに書く**

**次へ**: [11. データモデリング実践](11-data-modeling.md)
