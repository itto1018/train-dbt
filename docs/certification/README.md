# dbt 認定資格 対策

[`docs/`](../) の学習教材の延長として、**dbt Analytics Engineering Certification** の
対策をまとめたセクションです。

---

## ⚠️ 最初に読んでください — 教材本体との重要な差分

本教材は **dbt Fusion（v2）**、認定試験は **dbt 1.11（v1 系）** が対象です。

**良い知らせ**: 本教材で覚えた書式は、1.11 でも**正しい書式**です。
`arguments:` ネストも `config: freshness` も、1.11 で推奨されている新形式であり、
v2 で必須になっただけです。**覚え直す必要はありません。**

**注意すべき点**: 1.11 では**旧形式も動きます**（警告は出ますがエラーになりません）。
そのため試験問題や解説に旧形式が登場する可能性があり、
**「読んで理解できる」必要**があります。また 1.11 にしか無い機能も出題されます。

| | 本教材（v2 / Fusion） | 試験（1.11） |
| --- | --- | --- |
| `arguments:` ネスト | **必須** | 推奨。旧形式も可（警告） |
| `config: freshness` | **必須** | 推奨。旧形式も可（警告） |
| `--models` / `-m` | **廃止（エラー）** | **有効**（警告付き） |
| Python モデル / microbatch | 未対応（手元で練習不可） | **出題範囲** |

詳細と対処法は [01. v1 と v2 の書式差分](01-v1-v2-diff.md) にまとめました。**最初に読んでください。**

---

## 目次

| # | ドキュメント | 内容 |
| --- | --- | --- |
| 00 | [試験の概要](00-exam-overview.md) | 形式・費用・申込・学習計画 |
| 01 | [v1 と v2 の書式差分](01-v1-v2-diff.md) ★ | **必読**。本教材との差分 |
| 02 | [出題範囲と教材の対応表](02-syllabus-map.md) | 7領域 × `docs/` の対応 |
| 03 | [補講: モデルガバナンス](03-governance.md) | contracts / access / versions / grants |
| 04 | [補講: state と運用](04-state-and-ops.md) | state 選択 / defer / clone / retry |
| 05 | [補講: 高度なモデル](05-advanced-models.md) | microbatch / Python models / dry-run |
| 06 | [模擬問題 60問](06-practice-questions.md) ★ | 領域別・解説付き |
| 07 | [直前チェックリスト](07-final-checklist.md) | 暗記事項の総ざらい |

---

## 学習の進め方

```
前提: docs/01〜14 を一周し、dbt build が自力で回せる状態

Week 1   00 を読んで申込日を決める（締切を作らないと終わらない）
         01 で v1/v2 の差分を頭に入れる
         02 で自分の弱点領域を特定する

Week 2-3 03〜05 の補講を読む（本教材で未カバーの範囲）
         → 特に governance と state は実務経験がないと初見になりやすい

Week 4   06 の模擬問題を解く → 間違えた領域を 02 の対応表から復習
         07 で暗記事項を固める

受験
```

> 💡 公式は「**SQL の習熟 + dbt 実務経験6か月以上**」を推奨しています。
> 未経験から挑むなら、本教材の演習（[14](../14-exercises.md)）を
> 全問自力で解ける状態にしてから取りかかってください。

---

## 出典

本セクションの試験情報は以下の公式ページに基づいています。
**受験前に必ず最新情報を公式サイトで確認してください**（内容は変更されます）。

- [dbt Analytics engineer certification exam（公式）](https://www.getdbt.com/certifications/analytics-engineer-certification-exam)
- [公式スタディガイド](https://www.getdbt.com/dbt-assets/certifications/dbt-certificate-study-guide)
- [Tips and advice to study for, and pass, the dbt Certification exam（公式ブログ）](https://docs.getdbt.com/blog/tips-for-the-dbt-certification-exam)
