---
layout: page
title: CLI・AI・別配布Skillsの関係
permalink: /architecture/
---

# CLI・AI・別配布Skillsの関係

公開本体は、設定を読み、PKダミーデータを生成・変換し、検証結果と実行記録を残すハーネスです。人とAIエージェントは同じCLIを使えます。[デモの実行ガイド](RUN_GUIDE.md)

## 公開本体で誰が何をするか

| 役割 | 入口 | 担当する処理 |
| --- | --- | --- |
| 実行する人・AI | ターミナルを操作できる環境 | 設定を選び、実行記録を読む。 |
| AIへの共通ルール | `AGENTS.md`、これを参照する `CLAUDE.md` | 数値の出典、単位、前後の整合性、変更後の検査を確認する。 |
| 実行基盤 | `python3 -m tools.pk_fixture_cli` | `run` は設定からハーネスを起動し、`simulate` は選択した薬剤のspecでPythonデモを実行する。`workflow` は生成済み濃度の検証・採血時点抽出・形式変換を実行する。 |
| 濃度の生成 | Pythonの `analytical_demo` またはRの `tools/mrgsolve_runner.R` | 指定した計算経路で濃度を生成する。実行したエンジンと設定を記録する。 |

出典と採用値は薬剤ごとの `pk.yml`、検査対象は `targets.yml`、実行設定は `spec_pk1_*.yml` で確認します。経口剤でもCL・Vの由来は試験デザインと算出方法に戻って判断します。見かけのCL/F・V/Fと全身のCL・Vを換算する場合はF、式、出典を確認します。[パラメータ仕様](SCHEMA.md)・[投与条件と出典](SOURCE_REFERENCED_DOSES.md)・[本体のCLI](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/tools/pk_fixture_cli.py)・[共通ルール](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/AGENTS.md)

## 配布物ごとの範囲

この版には2026年12月1日更新パッチの機能を取り込んでいます。以前の公開版（`1861c8a`）を参照する場合や別配布ZIPを使う場合は、利用できる入口が異なります。

| 配布物 | 利用できる機能 | 実行時の注意 |
| --- | --- | --- |
| 本リポジトリ | 統一CLI、同梱R runner、AI向け文書。12月1日パッチ由来の `simulate` とR初回実習を含む | `simulate` はPython解析式を使用。Rの実習は `Rscript --vanilla scripts/first_pk.R` で起動。この版では作業用の `SKILL.md` とAI編集後の自動検証hookを同梱していません。 |
| 旧公開版 `1861c8a` | `run`、`workflow`、R runner、AI向け文書 | この版に `simulate` とR初回実習を加えたものが12月1日の更新パッチです。 |
| mrg-dummy v4.4 | mrgsolveで合成データを生成する別配布のSkill | 専用specを読み、付属の `run_mrg_dummy.R` はRscriptからも起動できます。 |
| mrgsolve_harness_ready（提案版） | 薬剤情報・テンプレート管理用の4つのSkillsと5つのサブエージェント定義 | `add-drug`、`revise-drug`、`run-eval`、`write-report` を収録。`make eval DRUG=<slug>` はPythonでCL・Vから求めた半減期を根拠値と比較します。mrgsolveによる濃度生成はこの配布物の機能外です。 |

2026年12月2日、同梱の `simulate` でトリアゾラムとチザニジンを各3例実行したところ、両薬剤の数値検査はOKでした。チザニジンの全身クリアランスを用いたAUC比較にはバイオアベイラビリティを適用しています。数値検査と臨床モデルの評価状態は、薬剤ごとに別の列に記録されます。

提案版の `.claude/settings.json` は `PostToolUse` で `validate_changed_drugs.py` を呼びます。確認された配布版では、このスクリプトは検証コマンドを案内するだけです。変更後の検証は利用者またはエージェントが明示的に実行します。Skillの自動読込みも各端末の導入状況に依存します。

## 本体のYAMLを別配布Skillで使う前に

| 確認項目 | 公開本体の同梱spec・R runner | mrg-dummy v4.4 |
| --- | --- | --- |
| specの版 | `version: 0.1` | `version: 1` |
| 投与群 | `regimen.arms` | `population.arms` |
| 比例残差 | 単位分散のEPSに掛ける標準偏差相当の係数 | 分散として設定 |
| 実行プログラム | `tools/mrgsolve_runner.R` | `run_mrg_dummy.R` |

バージョン番号を書き換えるだけでは互換になりません。群と投与条件の対応、残差の単位と分散の定義を確認し、それぞれのrunnerに合うspecを使います。公開本体だけを試す場合は、[同梱R runnerの手順](MRGSOLVE_RUNNER.md)で完結します。[本体のアシクロビルspec](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/drugs/aciclovir/spec_pk1_oral.yml)・[本体のR実装](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/tools/mrgsolve_runner.R)
