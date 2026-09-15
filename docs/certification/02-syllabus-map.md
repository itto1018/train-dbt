# 02. 出題範囲と教材の対応表

公式の7領域を、本教材のどこで学べるかにマッピングしました。
**まずこの表を上から読み、「説明できない」項目に印を付けてください。** そこがあなたの穴です。

凡例: ✅ 教材でカバー済 / 🔺 一部のみ / ❌ 補講が必要

---

## 領域1. モデルの開発と最適化

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| マテリアライゼーション（view/table/incremental/ephemeral） | ✅ | [04](../04-materializations.md) |
| モジュール化・`ref()`・DAG | ✅ | [03](../03-models.md) |
| dbt コマンド全般 | ✅ | [02](../02-cli-reference.md) |
| 設定（config）と優先順位 | ✅ | [03.5](../03-models.md#35-設定configの書き方と優先順位) / [09](../09-yaml-config.md) |
| パッケージ | ✅ | [09.5](../09-yaml-config.md#95-パッケージ) |
| スナップショット | ✅ | [06](../06-seeds-snapshots.md) |
| incremental 戦略（append/merge/delete+insert） | ✅ | [04.5](../04-materializations.md#45-incremental--差分更新) |
| **grants** | ❌ | [03.4](03-governance.md#34-grants--権限付与) |
| **Python モデル** | ❌ | [05.2](05-advanced-models.md#52-python-モデル) |
| **microbatch** | ❌ | [05.1](05-advanced-models.md#51-microbatch-incremental-戦略) |
| **dry-run** | ❌ | [05.3](05-advanced-models.md#53-dry-run) |

## 領域2. モデルガバナンスの管理

**本教材で最もカバーが薄い領域です。** 補講を丸ごと読んでください。

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| **モデル契約（contracts）** | ❌ | [03.1](03-governance.md#31-モデル契約contracts) |
| **YAML での制約定義（constraints）** | ❌ | [03.1](03-governance.md#31-モデル契約contracts) |
| **アクセス制御（private/protected/public）・groups** | ❌ | [03.2](03-governance.md#32-アクセス制御と-groups) |
| **モデルバージョニング** | ❌ | [03.3](03-governance.md#33-モデルバージョニング) |
| **非推奨化（deprecation_date）** | ❌ | [03.3](03-governance.md#33-モデルバージョニング) |

## 領域3. データモデリングエラーのデバッグ

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| エラーメッセージの読解 | ✅ | [13.2](../13-troubleshooting.md#132-エラー辞典) |
| コンパイル済みコードの調査 | ✅ | [13.1](../13-troubleshooting.md#131-デバッグの基本手順) |
| YAML のコンパイル問題 | ✅ | [13.2](../13-troubleshooting.md#132-エラー辞典) |
| **behavior flags による挙動制御** | 🔺 | [04.5](04-state-and-ops.md#45-behavior-flags) |

## 領域4. パイプラインのトラブルシュートと最適化

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| DAG の障害点の特定（Skipped の読み方） | ✅ | [02.4](../02-cli-reference.md#24-実行ログの読み方) / [13.3](../13-troubleshooting.md#133-症状別の切り分け) |
| パフォーマンス最適化 | ✅ | [12.6](../12-workflow.md#126-パフォーマンスの改善) |
| **`dbt clone`** | ❌ | [04.3](04-state-and-ops.md#43-dbt-clone) |

## 領域5. テストの実装

**本教材が最も手厚い領域です。** [07](../07-tests.md) を読み直せば十分です。

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| 汎用テスト4種 | ✅ | [07.2](../07-tests.md#72-汎用テスト組み込み4種) |
| 単数テスト | ✅ | [07.4](../07-tests.md#74-単数テストsingular) |
| カスタム汎用テスト | ✅ | [07.5](../07-tests.md#75-カスタム汎用テスト) |
| ユニットテスト | ✅ | [07.6](../07-tests.md#76-ユニットテスト-) |
| ソースへのテスト | ✅ | [05.4](../05-sources.md#54-ソースへのテスト) |
| severity / store_failures / where | ✅ | [07.3](../07-tests.md#73-テストの設定config) |

## 領域6. 外部依存の実装と維持

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| exposure | ✅ | [10.5](../10-docs-lineage.md#105-exposure--下流の利用先を宣言する) |
| ソースの鮮度監視 | ✅ | [05.3](../05-sources.md#53-鮮度チェックfreshness) |
| パッケージ依存 | ✅ | [09.5](../09-yaml-config.md#95-パッケージ) |

## 領域7. dbt state の活用

| 項目 | 状況 | 参照先 |
| --- | --- | --- |
| state の概念・`manifest.json` | 🔺 | [04.1](04-state-and-ops.md#41-state-とは何か) |
| **state 選択（サブセレクタ含む）** | 🔺 | [04.2](04-state-and-ops.md#42-state-選択) |
| **defer / --favor-state** | ❌ | [04.2](04-state-and-ops.md#42-state-選択) |
| **`dbt retry`** | ❌ | [04.4](04-state-and-ops.md#44-dbt-retry) |

---

## 弱点診断チェック

以下に**即答できない項目**が、あなたの学習すべき箇所です。

### 領域1〜2

- [ ] `ephemeral` モデルに contract を付けられない理由を説明できる
- [ ] `grants` config が何を発行するか説明できる
- [ ] microbatch に必須の3つの config を挙げられる
- [ ] `access: public` にしても DB の SELECT 権限は付かない理由を説明できる
- [ ] `latest_version` と `deprecation_date` の役割を説明できる

### 領域3〜4

- [ ] `Skipped` が出たとき、どこを見るべきか説明できる
- [ ] `dbt clone` と `--defer` の違いを説明できる
- [ ] `dbt clone` に必須のフラグを答えられる

### 領域5〜6

- [ ] 汎用テストとユニットテストの違いを説明できる
- [ ] `severity: warn` と `error_if` の使い分けを説明できる
- [ ] exposure を定義する目的を説明できる
- [ ] `loaded_at_field` に必要な型を答えられる

### 領域7

- [ ] `state:modified` が検知**しない**変更を2つ挙げられる
- [ ] `--state` と `--target-path` を同じにしてはいけない理由を説明できる
- [ ] `dbt retry` が何を再実行するか説明できる

---

**次へ**: [03. 補講: モデルガバナンス](03-governance.md)
