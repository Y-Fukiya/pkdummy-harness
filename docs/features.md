---
layout: page
title: 目的別の機能案内
lang: ja
lang_pair: /en/features/
permalink: /features/
---

# 目的別の機能案内

37剤の設定と公開済みの結果はブラウザで読めます。薬剤や採血時点を変えてデータを生成するときは、手元のリポジトリで実行します。

## ブラウザで調べる

| 知りたいこと | どこを見るか |
| --- | --- |
| ある薬剤のCL・Vをどう選んだか | 薬剤名で検索するか、投与経路で絞り込んでください。薬剤詳細には採用値、単位、全身値・見かけ値の区別、原典、保留理由があります。[薬剤アトラス]({{ '/parameters/' | relative_url }}) |
| 濃度は時間とともにどう変わるか | 37薬剤それぞれの合成濃度推移と、50例の被験者別の採血データを確認できます。採血データはCSVで保存できます。<a href="{{ '/samples/' | relative_url }}">Shinyliveでサンプルを見る</a> |
| 複数薬剤の設定を並べたい | 一覧表で比較できます。手元で集計する場合は、値の由来、選択ルール、薬剤別評価をCSVで取得できます。[パラメータ一覧とCSV]({{ '/parameter-values/' | relative_url }}) |
| なぜその投与量を使ったか | 用量を記載した原文と該当箇所を開き、製剤・経路・対象集団と、シミュレーションに取り入れた1回分を確認できます。[投与量と原典]({{ '/dose-sources/' | relative_url }}) |
| 生成結果はどこまで確かめたか | 投与イベントのエンジン間照合、PythonのPK数値検査、臨床評価の保留をそれぞれ確認できます。照合表には薬剤別の判定があります。[37剤の検証結果]({{ '/dose-review/' | relative_url }}) |

## 手元で実行する

| やりたいこと | 実行方法と得られるもの |
| --- | --- |
| 解析用のデータを作る | 薬剤を選ぶときは統一CLIの `simulate`、既定のYAMLを再現するときは `run`。採血データ、SDTM-like・ADPC-like・NCA・PopPK用のCSVと実行記録を出力します。[CLIの実行手順]({{ '/guide/' | relative_url }}#cli) |
| Rで濃度を生成する | 同梱のmrgsolve runnerで `sim_full.csv` を生成。単回投与ではCLIの `workflow` で検証・採血・形式変換を実行します。反復投与には投与行と観測行を区別する専用設定があります。[Rの実行手順]({{ '/guide/' | relative_url }}#r)・[反復50例の仕様](DEMO_REPEATED_ORAL_TROUGH_SS_50_SPEC.md) |
| AIに同じ作業を頼む | CodexやClaude Codeが、リポジトリの作業ルールに従って人と同じCLIを呼び出します。別配布のSkillsには専用の手順・仕様があります。[AI用の依頼例]({{ '/guide/' | relative_url }}#ai)・[本体と別配布Skillsの対応]({{ '/architecture/' | relative_url }}) |
| 外部ツールに接続する | `downstream-smoke` でNCA・PopPK入力の読み取りと形式変換を確認できます。Phoenix・NONMEM・nlmixr2の実行には、各ツールと環境別の設定が必要です。`external-validation` の既定動作は実行環境の検出で、実行結果は `--execute` を指定したときに記録します。[外部ツールの検証手順](EXTERNAL_TOOL_VALIDATION_GUIDE.md) |
| 参照用のDM・EXの列を調べる | 任意のCDISC Dataset Generator APIアダプタで参照用CSVを取得し、列構造を比較できます。PKデモで使うDM・EX・PCは手元で生成します。[CDISC APIの利用手順]({{ '/CDISC_API_SUPPLEMENT.html' | relative_url }}) |

## 結果を読むとき

単回投与デモ（`demo_set`）の `summary.md` では、**Workflow** は処理の完了状態、**Validation** は採用値との数値照合、**Clinical** はモデルの臨床評価です。例えばトリアゾラムを3例で実行すると、WorkflowとValidationはいずれも `OK`、Clinicalは `clinical_hold` です。根拠を確認するときは、どの列で判定したかと、何を比較したかを合わせて読んでください。[実行結果の読み方]({{ '/guide/' | relative_url }}#results)

50例の単回投与例では、アピキサバンの半減期検査で処理が止まり、既定設定では解析用CSVを生成しません。反復投与50例では、投与イベントと最終投与間隔のNCAを検査し、PopPK入力1,400行を生成します。反復投与の数値判定は `<薬剤名>/workflow/reports/simulation_validation.md` で確認できます。[単回投与の検査結果](DEMO_DM_EX_PC_50_SPEC.md)・[反復投与の検査内容](DEMO_REPEATED_ORAL_TROUGH_SS_50_SPEC.md)
