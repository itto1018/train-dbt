# 13. トラブルシューティング

---

## 13.1 デバッグの基本手順

**この順序で見れば、大半の問題は解決します。**

```
① エラーメッセージを最後まで読む
      → dbt のエラーはファイル名と行番号を出してくれる
      ↓
② dbt parse を打つ
      → YAML の書式ミスなら一瞬で分かる
      ↓
③ target/compiled/ の SQL を読む
      → Jinja 展開後の姿を見る。ここで大半は自明になる
      ↓
④ そのSQLを DWH で直接実行する
      → dbt の問題か SQL の問題かを切り分ける
      ↓
⑤ dbt ls -s +<問題のモデル> で上流を洗い出す
      → 本当の原因が上流にある場合を確認
```

> 💡 **最重要: `target/compiled/` を読む習慣をつけてください。**
> 「dbt がおかしい」と思ったことの9割は、展開後の SQL を見れば自分のミスだと分かります。

```bash
cat target/compiled/jaffle_shop/models/marts/fct_orders.sql
```

---

## 13.2 エラー辞典

### セットアップ系

| エラー | 原因と対処 |
| --- | --- |
| `Could not find profile named 'xxx'` | `dbt_project.yml` の `profile:` と `profiles.yml` のトップレベルキーが不一致。または `jaffle_shop/` の外で実行している（v2 はカレントディレクトリを探す） |
| `dbt: command not found` | PATH が通っていない。`exec $SHELL` で開き直す（curl 導入時は `~/.local/bin`） |
| `dbt` を叩くと v1 が起動する | v1 が同居している。v2 は `dbtf` で呼ぶか v1 をアンインストール |
| `Runtime Error: IO Error: Could not set lock on file` | 別プロセスが `dev.duckdb` を掴んでいる。DuckDB CLI や Python の接続を閉じる |

### YAML 系

| エラー | 原因と対処 |
| --- | --- |
| `Deprecated test arguments: [...] (dbt1159)` | **v2 ではテスト引数を `arguments:` 配下にネストする**。→ [07](07-tests.md#72-汎用テスト組み込み4種) |
| `Ignored unexpected key "freshness"` (dbt1060) | **v2 では `loaded_at_field` / `freshness` を `config:` 配下に置く**。→ [05](05-sources.md#53-鮮度チェックfreshness) |
| `Found duplicate resource definitions for model named 'x'` | 同じモデルを2つの YAML で定義している。1箇所にまとめる |
| `Invalid key: data_tests` | dbt が 1.8 未満。`data_tests:` を `tests:` に置換 |
| YAML のインデントエラー | `dbt parse` で行番号を特定。タブではなくスペース2つ |

### モデル・コンパイル系

| エラー | 原因と対処 |
| --- | --- |
| `depends on a node named 'x' which was not found` | `ref()` のモデル名タイポ、またはファイル未作成 |
| `Database Error: table does not exist` | `dbt seed` 未実行。`dbt build` なら seed から走る |
| `IO Error: No files found that match the pattern "data/....parquet"` | Parquet のパスは実行ディレクトリからの相対パス。`jaffle_shop/` で dbt を実行する |
| `Compilation Error: ... is undefined` | Jinja 変数・マクロ名のタイポ。v2 はパース時に検出する |
| `syntax error at or near "limit"` (dbt show) | `dbt show` は内部で `limit 10` を付ける。クエリ側の `limit` を消し、`--limit` フラグを使う |
| 循環参照 | A が B を、B が A を `ref()` している。DAG に閉路は作れない |
| incremental の初回が失敗 | `is_incremental()` の**外**で `{{ this }}` を参照していないか確認 |
| incremental にロジック変更が反映されない | **`--full-refresh` が必要** |

### テスト系

| 症状 | 対処 |
| --- | --- |
| どの行が違反か分からない | `dbt test --store-failures` → `<schema>_dbt_test__audit` を SELECT |
| `unique` が落ちる | **グレインが壊れている。** JOIN で行が増えていないか確認 |
| `relationships` が落ちる | 参照先に存在しないキーがある。上流の取り込み漏れを疑う |
| `not_null` が落ちる | LEFT JOIN 後に `coalesce` を忘れていないか |
| ユニットテストが「上流が無い」で失敗 | 先に `dbt build` で上流を実在させる |

### VS Code 拡張

| 症状 | 対処 |
| --- | --- |
| Lineage が **"No nodes found"** | **モデルの `.sql` ファイルを開く。** Lineage は現在のファイルを起点に描画するため、`profiles.yml` や README を開いていると何も出ない |
| 拡張が有効にならない | ステータスバーに `dbt Extension` が出ているか確認。dbt プロジェクトがワークスペースに含まれている必要がある |
| 高度な機能が14日で止まった | 無料の dbt Platform アカウントでサインイン。CLI は影響を受けない |

---

## 13.3 症状別の切り分け

### 「数字が合わない」

最も多く、最も厄介な問題です。次の順で確認してください。

```bash
# ① 行数がグレイン通りか
dbt show --inline "select count(*), count(distinct <主キー>) from <model>"
# 一致しなければ JOIN で行が増えている

# ② 上流と合計が一致するか
dbt show --inline "
  select
    (select sum(amount) from <下流>) as downstream,
    (select sum(amount) from <上流>) as upstream
"
# 一致しなければ、どこかで行が増減している

# ③ 件数が減っていないか
# INNER JOIN で消えていないか、where で落としていないか
```

| 症状 | 典型的な原因 |
| --- | --- |
| 合計が大きすぎる | JOIN による二重計上（1対多の JOIN） |
| 件数が少ない | INNER JOIN で相手のいない行が消えた → LEFT JOIN に |
| NULL が混ざる | LEFT JOIN 後の `coalesce` 漏れ |
| 微妙にズレる | 型（integer 除算）、丸め、タイムゾーン |

> 💡 **本リポジトリのサンプルデータには、この4パターンすべてが仕込んであります。**
> 分割払い22件（二重計上）、注文ゼロ顧客24人（INNER JOIN で消える）、
> 決済なし注文11件（NULL）、セント単位（型と丸め）。

### 「遅い」

→ [12.6 パフォーマンスの改善](12-workflow.md#126-パフォーマンスの改善)

### 「Skipped が大量に出る」

上流が失敗しています。**Skipped は結果であって原因ではありません。**
ログを上にスクロールして、最初の `Failed` を探してください。

```bash
dbt build --fail-fast    # 最初の失敗で止めれば原因が見つけやすい
```

---

## 13.4 困ったときのコマンド集

```bash
# 設定と接続の確認
dbt debug

# YAML の書式チェック（最速）
dbt parse

# 展開後の SQL を見る
dbt compile -s <model>
cat target/compiled/jaffle_shop/models/.../<model>.sql

# モデルの中身を見る
dbt show -s <model>
dbt show --inline "select ... "

# 依存関係の確認
dbt ls -s +<model>        # 上流
dbt ls -s <model>+        # 下流

# 生成物を消して作り直す
dbt clean
dbt build --full-refresh

# 失敗行を保存
dbt test --store-failures
```

---

## 13.5 ログの場所

| ファイル | 内容 |
| --- | --- |
| `logs/dbt.log` | 実行ログ（詳細） |
| `target/compiled/` | **Jinja 展開後の SQL** ← 最重要 |
| `target/run/` | 実際に実行された CREATE 文 |
| `target/run_results.json` | 直近の実行結果（所要時間、成功/失敗） |
| `target/manifest.json` | プロジェクトの全構造 |

VS Code 拡張の LSP ログは
`~/Library/Application Support/Code/logs/<日時>/window*/exthost/output_logging_*/` にあります。

---

## 13.6 それでも分からないとき

1. **最小再現を作る** — 問題のモデルを 5 行に削って、どこで壊れるか二分探索する
2. **`dbt show --inline` で分解する** — CTE を1つずつ実行して、どの段階で想定とズレるか確認
3. **公式ドキュメントを引く** — https://docs.getdbt.com/
   （検索結果が v1 前提のことが多いので、v2 のページか確認する）

> ⚠️ **ネット記事の情報は v1 前提のことが多い**です。
> `arguments:`、`freshness` の位置、`--models` の廃止など、
> 本教材の ⚠️ 印が付いている箇所は特に注意してください。

**次へ**: [14. 演習問題](14-exercises.md)
