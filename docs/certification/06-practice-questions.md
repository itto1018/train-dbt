# 06. 模擬問題 60問

> ⚠️ **これは本教材オリジナルの自作問題です。** 公式の過去問ではありません。
> 出題範囲の理解度を測るための練習用であり、実際の問題文・形式とは異なります。
> 公式のサンプル問題は[公式ページ](https://www.getdbt.com/certifications/analytics-engineer-certification-exam)から入手してください。

**使い方**: 各問に答えてから解説を開いてください。
間違えた問題は、解説末尾の参照先に戻って復習します。

---

## 領域1. モデルの開発と最適化（Q1〜Q14）

### Q1
`ephemeral` マテリアライゼーションの説明として正しいものは？

- A. DWH に一時テーブルを作成し、実行後に削除する
- B. DWH には何も作成せず、参照先で CTE として展開される
- C. ビューを作成するが、権限を制限する
- D. メモリ上にテーブルを保持する

<details><summary>解答</summary>

**B**

ephemeral は DWH にオブジェクトを作りません。`ref()` した先の SQL に CTE として埋め込まれます。
そのため実行ログでは `no-op` と表示され、SELECT して中身を確認することもできません。

→ [docs/04.4](../04-materializations.md#44-ephemeral)
</details>

---

### Q2
次のモデルを初めて実行したときに起きることは？

```sql
{{ config(materialized='incremental') }}
select * from {{ ref('stg_orders') }}
where order_date > (select max(order_date) from {{ this }})
```

- A. 全件がロードされる
- B. 0件になる
- C. **エラーになる**
- D. 警告が出るが成功する

<details><summary>解答</summary>

**C**

`{{ this }}` が `is_incremental()` の**外**にあるため、テーブルが存在しない初回実行で
「テーブルが見つからない」エラーになります。正しくは:

```sql
{% if is_incremental() %}
where order_date > (select max(order_date) from {{ this }})
{% endif %}
```

→ [docs/04.5](../04-materializations.md#45-incremental--差分更新)
</details>

---

### Q3
incremental モデルのロジックを変更した。変更を反映するには？

- A. `dbt run`
- B. `dbt run --full-refresh`
- C. `dbt build`
- D. `dbt clean` してから `dbt run`

<details><summary>解答</summary>

**B**

通常の `dbt run` は差分だけを処理するため、**既存行には変更後のロジックが適用されません**。
`--full-refresh` でテーブルを作り直す必要があります。実務で最も多い事故のひとつです。

→ [docs/04.5](../04-materializations.md#incremental-の落とし穴)
</details>

---

### Q4
`grants` config で、上位の設定を**置き換えずに追加**したい。正しい書き方は？

- A. `{{ config(grants = {'select': ['user_c']}) }}`
- B. `{{ config(grants = {'+select': ['user_c']}) }}`
- C. `{{ config(grants = {'select+': ['user_c']}) }}`
- D. `{{ config(grants_append = {'select': ['user_c']}) }}`

<details><summary>解答</summary>

**B**

既定では、より具体的な設定が上位を**置き換え（clobber）** ます。
権限名の前に `+` を付けると**追加**になります。`+` は権限ごとに個別に効きます。

→ [03.4](03-governance.md#34-grants--権限付与)
</details>

---

### Q5
microbatch 戦略で**必須**の config の組み合わせは？

- A. `event_time`, `batch_size`, `begin`
- B. `event_time`, `lookback`, `unique_key`
- C. `partition_by`, `batch_size`, `begin`
- D. `event_time`, `batch_size`, `lookback`

<details><summary>解答</summary>

**A**

`lookback` は任意（既定 1）。`unique_key` は dbt-postgres で、`partition_by` は
dbt-spark / dbt-bigquery で追加的に必要になるアダプタ固有の要件です。

→ [05.1](05-advanced-models.md#51-microbatch-incremental-戦略)
</details>

---

### Q6
Python モデルで使えるマテリアライゼーションは？

- A. `table` と `view`
- B. `table` と `incremental`
- C. すべて使える
- D. `table` のみ

<details><summary>解答</summary>

**B**

Python モデルは `table` と `incremental` のみ。`view` と `ephemeral` は使えません。
また **ephemeral モデルを参照することもできず、contract も付けられません。**

→ [05.2](05-advanced-models.md#52-python-モデル)
</details>

---

### Q7
Python モデルの関数シグネチャとして正しいものは？

- A. `def model(session, dbt):`
- B. `def model(dbt, session):`
- C. `def dbt_model(context):`
- D. `def run(dbt, session):`

<details><summary>解答</summary>

**B**

関数名は `model`、引数は `(dbt, session)` の順で固定です。戻り値は DataFrame を1つ。

→ [05.2](05-advanced-models.md#52-python-モデル)
</details>

---

### Q8
設定の優先順位が**高い順**に正しく並んでいるのは？

- A. `dbt_project.yml` > YAML の `config:` > モデル内 `config()`
- B. モデル内 `config()` > YAML の `config:` > `dbt_project.yml`
- C. YAML の `config:` > モデル内 `config()` > `dbt_project.yml`
- D. すべて同じ優先度で、後から読まれたものが勝つ

<details><summary>解答</summary>

**B**

**より具体的な指定が勝ちます。** `dbt_project.yml` 内ではディレクトリ階層が深いほど優先されます。

→ [docs/03.5](../03-models.md#35-設定configの書き方と優先順位)
</details>

---

### Q9
`dbt_project.yml` で `staging` ディレクトリ配下すべてを view にする正しい記述は？

```yaml
models:
  jaffle_shop:
    staging:
      ???
```

- A. `materialized: view`
- B. `+materialized: view`
- C. `config: {materialized: view}`
- D. `default_materialization: view`

<details><summary>解答</summary>

**B**

`dbt_project.yml` では**設定に `+` を付けます**。`+` の無いキーはディレクトリ名として解釈されます。

→ [docs/09.2](../09-yaml-config.md#92-dbt_projectyml)
</details>

---

### Q10
`{{ this }}` が参照するものは？

- A. 現在のターゲット（dev / prod）
- B. 直前に実行されたモデル
- C. **現在ビルド中のモデル自身**
- D. プロジェクトのルートディレクトリ

<details><summary>解答</summary>

**C**

`{{ this }}` は現在ビルド中のモデル自身の完全修飾名に解決されます。
incremental モデルや post_hook で頻繁に使われます。

→ [docs/08.6](../08-jinja-macros.md#86-組み込み変数)
</details>

---

### Q11
スナップショットで、更新日時の列が無いテーブルの変更を検知する戦略は？

- A. `timestamp`
- B. `check`
- C. `merge`
- D. `append`

<details><summary>解答</summary>

**B**

`check` 戦略は `check_cols` に指定した列の値を突き合わせて変更を検知します。
更新日時の列がある場合は `timestamp` 戦略のほうが確実で高速です。

→ [docs/06.8](../06-seeds-snapshots.md#68-2つの戦略)
</details>

---

### Q12
スナップショットで「現在有効な行」を取り出す条件は？

- A. `where dbt_valid_from is null`
- B. `where dbt_valid_to is null`
- C. `where dbt_updated_at = current_date`
- D. `where dbt_scd_id is not null`

<details><summary>解答</summary>

**B**

`dbt_valid_to` が `null` = まだ無効化されていない = 現在有効、という意味です。

→ [docs/06.9](../06-seeds-snapshots.md#69-自動的に付く列)
</details>

---

### Q13
`packages.yml` に記述した依存を取得するコマンドは？

- A. `dbt install`
- B. `dbt deps`
- C. `dbt packages install`
- D. `dbt init`

<details><summary>解答</summary>

**B**

`dbt deps` が `dbt_packages/` に依存パッケージを取得します。

→ [docs/09.5](../09-yaml-config.md#95-パッケージ)
</details>

---

### Q14
contract を有効にした incremental モデルで、`on_schema_change` に指定できる値は？

- A. `ignore` または `sync_all_columns`
- B. `append_new_columns` または `fail`
- C. 何でもよい
- D. `on_schema_change` は指定できない

<details><summary>解答</summary>

**B**

contract を守るため、スキーマ変更を無視する `ignore` や、
列を勝手に削除しうる `sync_all_columns` は使えません。

→ [05.5](05-advanced-models.md#55-incremental-の-on_schema_change)
</details>

---

## 領域2. モデルガバナンス（Q15〜Q26）

### Q15
モデル契約（contract）が検証されるタイミングは？

- A. モデルのビルド**後**
- B. モデルのビルド**前**（プリフライト）
- C. `dbt test` の実行時
- D. `dbt docs generate` の実行時

<details><summary>解答</summary>

**B**

contract は**ビルド前**にクエリが返す列名・型を検証します。
違反するとテーブルは作られません。データテストは**ビルド後**に中身を検証します。

→ [03.1](03-governance.md#contract-とテストの違い頻出)
</details>

---

### Q16
`contract: enforced: true` にしたとき**必須**になるのは？

- A. すべての列に `description` を書くこと
- B. すべての列に `name` と `data_type` を書くこと
- C. すべての列に `constraints` を書くこと
- D. モデルを `table` にすること

<details><summary>解答</summary>

**B**

全列の宣言と、各列の `name` / `data_type` が必須です。
`constraints` は任意。`view` でも contract は使えます（制約は不可）。

→ [03.1](03-governance.md#31-モデル契約contracts)
</details>

---

### Q17
Snowflake で `primary_key` 制約を contract に定義した。実際の挙動は？

- A. 重複行があるとビルドが失敗する
- B. 重複行は自動的に削除される
- C. **メタデータとして記録されるだけで、強制はされない**
- D. エラーになり定義できない

<details><summary>解答</summary>

**C**

**制約を「定義できる」ことと「強制される」ことは別です。**
`not_null` は多くのプラットフォームで強制されますが、
`primary_key` / `unique` / `foreign_key` / `check` が強制されるのは **Postgres のみ**です。
重複を防ぎたいなら `unique` **テスト**を使ってください。

→ [03.1](03-governance.md#制約constraintsの種類とプラットフォーム差)
</details>

---

### Q18
contract を付けられない**マテリアライゼーション**は？

- A. `table`
- B. `view`
- C. `incremental`
- D. `ephemeral`

<details><summary>解答</summary>

**D**

ephemeral は物理オブジェクトを作らない（CTE に展開される）ため、
DDL に制約を書き込めず contract を付けられません。
`materialized view` とカスタムマテリアライゼーションも不可です。

→ [03.1](03-governance.md#contract-が使えない条件)
</details>

---

### Q19
`access` の既定値は？

- A. `private`
- B. `protected`
- C. `public`
- D. 指定必須で既定値は無い

<details><summary>解答</summary>

**B**

`protected` = 同じプロジェクト内からは参照できる、が既定です。

→ [03.2](03-governance.md#3つのアクセスレベル)
</details>

---

### Q20
`access: public` にした効果として正しいものは？

- A. どのプロジェクトからも `ref()` できるようになる
- B. データベースの SELECT 権限が全ユーザーに付与される
- C. A と B の両方
- D. ドキュメントに公開される

<details><summary>解答</summary>

**A**

> ⚠️ **`access` は dbt の `ref()` を制御するだけで、DB の権限には一切影響しません。**
> DB 権限は `grants` config などで別途管理します。混同が頻出の引っかけです。

→ [03.2](03-governance.md#-最重要の誤解ポイント)
</details>

---

### Q21
`private` なモデルを参照できるのは？

- A. 同じプロジェクト内のすべてのモデル
- B. **同じ group 内のモデル**
- C. 同じディレクトリのモデル
- D. 誰も参照できない

<details><summary>解答</summary>

**B**

`private` は **group** 単位のスコープです。ディレクトリやプロジェクトではありません。

→ [03.2](03-governance.md#3つのアクセスレベル)
</details>

---

### Q22
1つのモデルが所属できる group の数は？

- A. 1つ
- B. 複数可
- C. 制限なし（入れ子も可）
- D. 0個（group は非推奨）

<details><summary>解答</summary>

**A**

1モデル = 1 group。group は入れ子にもできません。

→ [03.2](03-governance.md#32-アクセス制御と-groups)
</details>

---

### Q23
`latest_version: 2` のモデルに対し `{{ ref('dim_customers') }}` はどれに解決される？

- A. v1
- B. **v2**
- C. 最も新しく定義された version
- D. エラーになる（バージョン指定が必須）

<details><summary>解答</summary>

**B**

バージョンを指定しない `ref()` は `latest_version` に解決されます。
プレリリース版（例: v3）があっても、`latest_version` に昇格するまでは解決先になりません。

→ [03.3](03-governance.md#ファイル名と-ref-の対応頻出)
</details>

---

### Q24
新しいモデルバージョンを切るべき変更は？

- A. 新しい列を追加した
- B. 計算ロジックのバグを修正した
- C. **列を削除した**
- D. description を更新した

<details><summary>解答</summary>

**C**

**破壊的変更**（列の削除・リネーム、型の変更、NULL 許容性の変更）のときに新バージョンを切ります。
列の追加は非破壊的なので不要です。

→ [03.3](03-governance.md#バージョンを切るべき変更--切らなくてよい変更)
</details>

---

### Q25
`deprecation_date` の役割は？

- A. その日にモデルが自動削除される
- B. その日以降ビルドが失敗する
- C. **そのバージョンの廃止予定日を宣言し、下流に移行を促す**
- D. スナップショットの保持期間を指定する

<details><summary>解答</summary>

**C**

宣言的なメタデータで、下流の利用者に移行期限を伝えるものです。

→ [03.3](03-governance.md#deprecation_date)
</details>

---

### Q26
次のうち **property**（config ではない）はどれ？

- A. `materialized`
- B. `tags`
- C. `grants`
- D. `description`

<details><summary>解答</summary>

**D**

`description` / `name` / `columns` / `data_tests` / `versions` は **property**。
`materialized` / `tags` / `grants` / `contract` / `enabled` は **config** で、
`dbt_project.yml` に `+` 付きで書けて**継承されます**。

→ [03.5](03-governance.md#35-config-と-property-の違い)
</details>

---

## 領域3. デバッグ（Q27〜Q34）

### Q27
モデルの実行結果がおかしい。**最初に**確認すべきは？

- A. `logs/dbt.log`
- B. `target/compiled/` の SQL
- C. `target/run_results.json`
- D. DWH のクエリ履歴

<details><summary>解答</summary>

**B**

Jinja 展開後の実際の SQL を読むのがデバッグの基本です。大半の問題はここで自明になります。

→ [docs/13.1](../13-troubleshooting.md#131-デバッグの基本手順)
</details>

---

### Q28
`target/compiled/` と `target/run/` の違いは？

- A. 同じもの
- B. compiled は Jinja 展開後の SELECT、run は CREATE 文で包んだもの
- C. compiled は成功したもの、run は失敗したもの
- D. compiled は開発用、run は本番用

<details><summary>解答</summary>

**B**

```
① パース → ② コンパイル（target/compiled/）→ ③ ラップ（target/run/）→ ④ 実行
```

→ [docs/01.3](../01-dbt-concepts.md#13-実行時に何が起きているのか)
</details>

---

### Q29
`dbt build` の実行ログで多数の `Skipped` が出た。原因は？

- A. セレクタの指定ミス
- B. **上流のモデルまたはテストが失敗している**
- C. スキップ設定が有効になっている
- D. 並列度が足りない

<details><summary>解答</summary>

**B**

`Skipped` は**結果であって原因ではありません**。ログを遡って最初の `Failed` を探します。
`--fail-fast` を付けると最初の失敗で止まるので原因を特定しやすくなります。

→ [docs/13.3](../13-troubleshooting.md#133-症状別の切り分け)
</details>

---

### Q30
YAML の書式ミスを**最速**で検出するコマンドは？

- A. `dbt run`
- B. `dbt compile`
- C. `dbt parse`
- D. `dbt debug`

<details><summary>解答</summary>

**C**

`dbt parse` はパースのみ（DB に接続せず、SQL も生成しない）ため最速です。
CI の最初に置くのが定石です。

→ [docs/02.1](../02-cli-reference.md#確認デバッグ系)
</details>

---

### Q31
`Could not find profile named 'jaffle_shop'` の原因として考えられるのは？

- A. `dbt_project.yml` の `profile:` と `profiles.yml` のキーが不一致
- B. DWH への接続が切れている
- C. モデルの `ref()` が間違っている
- D. `dbt deps` を実行していない

<details><summary>解答</summary>

**A**

`dbt_project.yml` の `profile:` の値が、`profiles.yml` のトップレベルキーと一致している必要があります。
profiles.yml が想定の場所（1.11 では `~/.dbt/profiles.yml`）に無い場合も同じエラーになります。

→ [docs/13.2](../13-troubleshooting.md#132-エラー辞典)
</details>

---

### Q32
`warn_error` フラグの効果は？

- A. エラーを警告に格下げする
- B. **警告をエラーとして扱う**
- C. 警告を非表示にする
- D. 警告をログファイルにのみ出力する

<details><summary>解答</summary>

**B**

CI で「警告を見逃さない」ために使います。非推奨警告を確実に潰したいときに有効です。

→ [04.5](04-state-and-ops.md#45-behavior-flags)
</details>

---

### Q33
behavior flags の目的は？

- A. 実行速度を調整する
- B. **新しい挙動を段階的に導入する（後方互換性の管理）**
- C. ログの詳細度を変える
- D. 並列度を制御する

<details><summary>解答</summary>

**B**

「非推奨警告 → フラグで opt-in → 次のメジャーバージョンで既定」という流れで、
破壊的変更を段階的に導入するための仕組みです。

→ [04.5](04-state-and-ops.md#45-behavior-flags)
</details>

---

### Q34
循環参照（A が B を、B が A を `ref()`）を作るとどうなる？

- A. 警告が出るが実行される
- B. 片方だけ実行される
- C. **エラーになる**
- D. 無限ループする

<details><summary>解答</summary>

**C**

DAG（有向**非巡回**グラフ）に閉路は作れないため、パース時にエラーになります。

→ [docs/13.2](../13-troubleshooting.md#132-エラー辞典)
</details>

---

## 領域4. パイプラインの最適化（Q35〜Q40）

### Q35
`dbt clone` に**必須**のフラグは？

- A. `--select`
- B. `--state`
- C. `--target`
- D. `--full-refresh`

<details><summary>解答</summary>

**B**

`--state` でクローン元の artifacts（manifest）の場所を指定します。

→ [04.3](04-state-and-ops.md#43-dbt-clone)
</details>

---

### Q36
Snowflake で `dbt clone` を実行したときの挙動は？

- A. `SELECT * FROM` のビューを作る
- B. **ゼロコピークローンを作る**
- C. テーブルを物理コピーする
- D. 何も作らず参照先を切り替える

<details><summary>解答</summary>

**B**

ゼロコピークローン対応（Snowflake / Databricks / BigQuery）ではクローンを、
非対応のプラットフォームでは `SELECT * FROM` のポインタビューを作成します。

→ [04.3](04-state-and-ops.md#プラットフォームによる挙動の違い頻出)
</details>

---

### Q37
`dbt clone` と `--defer` の違いとして正しいものは？

- A. clone は DB オブジェクトを作るが、defer は作らない
- B. defer は DB オブジェクトを作るが、clone は作らない
- C. どちらも DB オブジェクトを作る
- D. どちらも作らない

<details><summary>解答</summary>

**A**

clone は**実体を作る**ためコンピュートを消費しますが、BI ツールなど dbt 外から参照できます。
defer は**参照先を切り替えるだけ**で実体を作りません。

→ [04.3](04-state-and-ops.md#-clone-と-defer-の違い頻出)
</details>

---

### Q38
`dbt retry` が再実行するのは？

- A. すべてのノード
- B. **直前の実行で失敗した（およびスキップされた）ノード**
- C. 最後に成功したノード
- D. 変更されたノード

<details><summary>解答</summary>

**B**

直前の `run_results.json` を参照し、失敗地点から再開します。成功済みは再実行しません。
microbatch では失敗したバッチだけを再実行します。

→ [04.4](04-state-and-ops.md#44-dbt-retry)
</details>

---

### Q39
プロジェクト全体が遅い。**最初に**検討すべきは？

- A. threads を増やす
- B. すべてを incremental にする
- C. **view の多段重ねを table 化できないか検討する**
- D. DWH のスペックを上げる

<details><summary>解答</summary>

**C**

view は参照のたびに計算が走るため、多段に重ねると急激に遅くなります。
中間層を table 化するのが第一手です。

→ [docs/12.6](../12-workflow.md#126-パフォーマンスの改善)
</details>

---

### Q40
`dbt build` が `dbt run && dbt test` より優れている点は？

- A. 実行が速い
- B. **モデル単位で run→test を行い、テストが落ちたら下流を実行しない**
- C. 並列度が高い
- D. ログが詳細

<details><summary>解答</summary>

**B**

`build` はモデルごとに run → test を行うため、
**壊れたデータが下流に伝播しません**。日常的には `build` を使うべきです。

→ [docs/07.7](../07-tests.md#dbt-build-との関係)
</details>

---

## 領域5. テスト（Q41〜Q50）

### Q41
組み込みの汎用テスト4種は？

- A. `unique`, `not_null`, `accepted_values`, `relationships`
- B. `unique`, `not_null`, `range`, `foreign_key`
- C. `primary_key`, `not_null`, `accepted_values`, `relationships`
- D. `unique`, `not_null`, `accepted_values`, `equality`

<details><summary>解答</summary>

**A**

→ [docs/07.2](../07-tests.md#72-汎用テスト組み込み4種)
</details>

---

### Q42
単数テスト（singular test）が「失敗」と判定される条件は？

- A. 結果が 0 行のとき
- B. **結果が 1 行以上返ったとき**
- C. エラーが発生したとき
- D. `false` を返したとき

<details><summary>解答</summary>

**B**

「違反行を返す SQL を書く」のが単数テストの考え方です。1行でも返れば失敗。

→ [docs/07.4](../07-tests.md#74-単数テストsingular)
</details>

---

### Q43
カスタム汎用テストを定義する構文は？

- A. `{% macro test_my_test(model, column_name) %}`
- B. `{% test my_test(model, column_name) %}` 〜 `{% endtest %}`
- C. `{% generic_test my_test() %}`
- D. YAML にのみ定義できる

<details><summary>解答</summary>

**B**

`model` と `column_name` は dbt が自動的に渡します。追加引数も定義できます。

→ [docs/07.5](../07-tests.md#75-カスタム汎用テスト)
</details>

---

### Q44
ユニットテストと汎用テストの違いとして正しいものは？

- A. ユニットテストは実データを検証する
- B. **ユニットテストは固定入力で変換ロジックを検証する**
- C. ユニットテストは本番でのみ実行される
- D. 違いはない

<details><summary>解答</summary>

**B**

| 汎用テスト | ユニットテスト |
| --- | --- |
| **今あるデータ**が正しいか | **ロジック**が正しいか |
| データが変われば落ちる | データに依存しない |

→ [docs/07.6](../07-tests.md#76-ユニットテスト-)
</details>

---

### Q45
`dbt build` におけるユニットテストの実行タイミングは？

- A. すべてのモデルのビルド後
- B. **ビルドの最初**
- C. 汎用テストと同時
- D. `dbt test` でのみ実行される

<details><summary>解答</summary>

**B**

ロジックが壊れているならビルドする意味がないため、最初に実行されます。

→ [docs/07.6](../07-tests.md#注意点)
</details>

---

### Q46
テストの失敗行をテーブルに保存するオプションは？

- A. `--save-failures`
- B. `--store-failures`
- C. `--keep-failures`
- D. `--debug`

<details><summary>解答</summary>

**B**

`<schema>_dbt_test__audit` スキーマに保存されます。config でも指定可能です。

→ [docs/07.3](../07-tests.md#73-テストの設定config)
</details>

---

### Q47
「10件までは許容するが、それを超えたらエラーにしたい」設定は？

- A. `severity: warn`
- B. `limit: 10`
- C. `error_if: ">10"`
- D. `where: "count > 10"`

<details><summary>解答</summary>

**C**

`error_if` / `warn_if` で閾値を指定します。`limit` は失敗行の**取得件数**の上限で、
判定には影響しません。

→ [docs/07.3](../07-tests.md#73-テストの設定config)
</details>

---

### Q48
ソースに対してのみテストを実行するセレクタは？

- A. `dbt test -s sources`
- B. `dbt test -s source:raw`
- C. `dbt test --sources`
- D. `dbt test -s resource_type:source`

<details><summary>解答</summary>

**B**

`source:<ソース名>` で指定します。`source:raw+` とすれば下流も含められます。

→ [docs/05.4](../05-sources.md#54-ソースへのテスト)
</details>

---

### Q49
モデルの主キーに必ず張るべきテストの組み合わせは？

- A. `not_null` のみ
- B. **`unique` + `not_null`**
- C. `relationships`
- D. `accepted_values`

<details><summary>解答</summary>

**B**

これが**グレイン（粒度）の機械的な保証**になります。
dbt プロジェクトで最も多い事故は「グレインが壊れていることに気付かない」ことです。

→ [docs/11.2](../11-data-modeling.md#112-グレイン粒度-最重要概念)
</details>

---

### Q50
`severity: warn` を設定したテストが失敗した場合、`dbt build` は？

- A. 失敗として終了する
- B. **警告を出すが成功として終了し、下流も実行される**
- C. その場で停止する
- D. テストがスキップされる

<details><summary>解答</summary>

**B**

`warn` は CI を止めません。ただし**警告が常態化すると誰も見なくなる**ため、
`error_if` で閾値を決めて悪化を検知できるようにするのが実務的です。

→ [docs/07.3](../07-tests.md#73-テストの設定config)
</details>

---

## 領域6. 外部依存（Q51〜Q55）

### Q51
exposure を定義する目的は？

- A. モデルを外部に公開する
- B. **dbt の外（BI・ML 等）への依存を宣言し、影響範囲を可視化する**
- C. DB の権限を設定する
- D. ソースの鮮度を監視する

<details><summary>解答</summary>

**B**

`dbt build -s +exposure:sales_dashboard` で、そのダッシュボードが依存するもの全部を実行できます。
「テーブル名を変えたらどのダッシュボードが壊れるか」が分かるようになります。

→ [docs/10.5](../10-docs-lineage.md#105-exposure--下流の利用先を宣言する)
</details>

---

### Q52
ソースの鮮度チェックを実行するコマンドは？

- A. `dbt freshness`
- B. `dbt source freshness`
- C. `dbt test --sources`
- D. `dbt run --check-freshness`

<details><summary>解答</summary>

**B**

→ [docs/05.3](../05-sources.md#53-鮮度チェックfreshness)
</details>

---

### Q53
`loaded_at_field` に指定する列に必要な型は？

- A. date
- B. **timestamp**
- C. string
- D. integer

<details><summary>解答</summary>

**B**

date 型を指定すると
`loaded_at_field should have a timestamp type, but got Date32 type` のようなエラーになります。

→ [docs/05.3](../05-sources.md#53-鮮度チェックfreshness)
</details>

---

### Q54
`warn_after` と `error_after` の違いは？

- A. 警告とエラーで通知先が違う
- B. **閾値を超えたときの深刻度が違い、`error_after` は CI を止められる**
- C. `warn_after` はソース用、`error_after` はモデル用
- D. 同じ

<details><summary>解答</summary>

**B**

`period` には `minute` / `hour` / `day` を指定できます。

→ [docs/05.3](../05-sources.md#53-鮮度チェックfreshness)
</details>

---

### Q55
ソース定義を使うべき層は？

- A. すべての層
- B. **staging 層の入口のみ**
- C. marts 層
- D. intermediate 層

<details><summary>解答</summary>

**B**

marts から直接 `source()` を呼ぶのは層を飛ばした設計ミスです。
「1ソーステーブル = 1 staging モデル」を守ります。

→ [docs/05.2](../05-sources.md#52-定義)
</details>

---

## 領域7. state の活用（Q56〜Q60）

### Q56
`state:modified` が**検知しない**変更は？

- A. モデルの SQL の変更
- B. `materialized` の変更
- C. **`tags` の変更**
- D. 新しいモデルの追加

<details><summary>解答</summary>

**C**

`tags` と `meta` はメタデータのみでマテリアライズに影響しないため検知されません。
`var()` / `env_var()` の値の変更、および**データの変更**も検知されません。

→ [04.2](04-state-and-ops.md#-state-比較の落とし穴出題されやすい)
</details>

---

### Q57
`--state` が指すべきものは？

- A. `manifest.json` ファイルそのもの
- B. **`manifest.json` を含むディレクトリ**
- C. 前回の実行 ID
- D. Git のコミットハッシュ

<details><summary>解答</summary>

**B**

ディレクトリを指定します。`--state ./prod-artifacts` のように使います。

→ [04.1](04-state-and-ops.md#41-state-とは何か)
</details>

---

### Q58
`--state` と `--target-path` を同じディレクトリにするとどうなる？

- A. 問題ない
- B. **dbt がパース時に manifest.json を上書きし、比較が壊れる**
- C. パフォーマンスが向上する
- D. エラーで実行できない

<details><summary>解答</summary>

**B**

対処法は、生成後に別フォルダへ退避するか `--no-write-json` を使うことです。

→ [04.2](04-state-and-ops.md#-state-比較の落とし穴出題されやすい)
</details>

---

### Q59
`--defer` の役割は？

- A. 実行を遅延させる
- B. **未ビルドの上流を state 側の実体で代用する**
- C. 失敗したノードを後で実行する
- D. テストをスキップする

<details><summary>解答</summary>

**B**

CI で「変更したモデルだけビルドし、上流は本番を参照する」ために使います。
`--favor-state` を併用すると、現環境に実体があっても state 側を優先します。

→ [04.2](04-state-and-ops.md#defer--上流を再構築せずに参照する)
</details>

---

### Q60
定期実行（毎晩のバッチ）に `state:modified` を使うべきでない理由は？

- A. 実行が遅くなる
- B. **コードの変更しか検知しないため、コード変更がない日は何も実行されない**
- C. manifest が壊れる
- D. 並列実行できない

<details><summary>解答</summary>

**B**

`state:modified` は**コード/設定の変更**のみを検知し、
ソースに行が増えたなどの**データの変更は検知しません**。
**CI とマージジョブに限定**して使ってください。

→ [04.2](04-state-and-ops.md#-state-比較の落とし穴出題されやすい)
</details>

---

## 採点と復習

| 正答数 | 判定 |
| --- | --- |
| 52問以上（87%） | 十分。仕上げに [07 直前チェック](07-final-checklist.md) へ |
| 39〜51問（65〜85%） | 合格ライン付近。**間違えた領域を重点復習** |
| 38問以下（65%未満） | 該当領域を [02 対応表](02-syllabus-map.md) から読み直す |

### 領域別の集計

| 領域 | 問題 | 正答数 |
| --- | --- | --- |
| 1. モデルの開発と最適化 | Q1〜Q14 | ___ / 14 |
| 2. モデルガバナンス | Q15〜Q26 | ___ / 12 |
| 3. デバッグ | Q27〜Q34 | ___ / 8 |
| 4. パイプライン最適化 | Q35〜Q40 | ___ / 6 |
| 5. テスト | Q41〜Q50 | ___ / 10 |
| 6. 外部依存 | Q51〜Q55 | ___ / 5 |
| 7. state | Q56〜Q60 | ___ / 5 |

**次へ**: [07. 直前チェックリスト](07-final-checklist.md)
