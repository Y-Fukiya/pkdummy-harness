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
| AIに同じ作業を頼む | CodexやClaude Codeが、リポジトリの作業ルールに従って人と同じCLIを呼び出します。別配布のSkillsには専用の手順・仕様があります。[AI用の依頼例]({{ '/guide/' | relative_url }}#ai)・[CLI・AI・Rの入口]({{ '/architecture/' | relative_url }}) |
| 外部ツールに接続する | `downstream-smoke` でNCA・PopPK入力の読み取りと形式変換を確認できます。Phoenix・NONMEM・nlmixr2の実行には、各ツールと環境別の設定が必要です。`external-validation` の既定動作は実行環境の検出で、実行結果は `--execute` を指定したときに記録します。[外部ツールの検証手順](EXTERNAL_TOOL_VALIDATION_GUIDE.md) |
| 参照用のDM・EXの列を調べる | 任意のCDISC Dataset Generator APIアダプタで参照用CSVを取得し、列構造を比較できます。PKデモで使うDM・EX・PCは手元で生成します。[CDISC APIの利用手順]({{ '/CDISC_API_SUPPLEMENT.html' | relative_url }}) |

## 結果を読むとき

単回投与デモ（`demo_set`）の `summary.md` では、**Workflow** は処理の完了状態、**Validation** は採用値との数値照合、**Clinical** はモデルの臨床評価です。アルプラゾラム3例ではWorkflowとValidationはいずれも `OK`、Clinicalは `not_assessed` です。根拠を確認するときは、どの列で判定したかと、何を比較したかを合わせて読んでください。[実行結果の読み方]({{ '/guide/' | relative_url }}#results)

単回投与のアルプラゾラム50例ではPCを400行、PopPK入力を450行生成します。失敗時の挙動を確かめる別例では、アピキサバンの半減期検査で処理が止まり、既定設定では解析用CSVを生成しません。反復投与50例では、投与イベントと最終投与間隔のNCAを検査し、PopPK入力1,400行を生成します。反復投与の数値判定は `<薬剤名>/workflow/reports/simulation_validation.md` で確認できます。[単回投与の検査結果](DEMO_DM_EX_PC_50_SPEC.md)・[反復投与の検査内容](DEMO_REPEATED_ORAL_TROUGH_SS_50_SPEC.md)

## アシクロビルでBLQの扱いを試す
{: #blq}

リポジトリ直下で次を実行すると、アシクロビルを1回200 mg経口投与した合成3例について、各7時点の濃度に測定法の定量下限（LLOQ）を適用します。

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_aciclovir_blq.yml
```

Yuらがヒト血漿0.5 mLを用いて報告した逆相HPLC法のLLOQは0.05 µg/mLです。この例では50 ng/mLに換算して、採血時点の模擬測定値（DV）がこれを下回るとBLQとします。対象はこの測定法を設定した実習で、既定の37剤のサンプルには各測定法のLLOQを設定していません。著者らが観測した患者・被験者データは使用していません。[測定法の原著（PMID 18540483）](https://pubmed.ncbi.nlm.nih.gov/18540483/)

`outputs/demo_aciclovir_blq/aciclovir/workflow/` を開いてください。固定seedでは21採血中11件がBLQ（投与前3件、8 hに2件、12 h・24 hに各3件）で、10件が定量可能です。

| 出力 | 確認できること |
| --- | --- |
| `raw/clinical_samples.csv` と `sdtm_like/PC.csv` | 前者には連続値のDVが残ります。PCでは11件のBLQで `PCORRES` と `PCSTRESC` がともに `<50`、`PCLLOQ=50`、`PCSTRESN` は空欄です。21件とも測定済みで `PCSTAT` と `PCREASND` は空欄です。`PCBLFL=Y` は初回投与前の3件に付きます。ちょうど50なら定量可能です。 |
| `analysis_inputs/ADPC.csv` と `NCA_INPUT.csv` | 全採血行を残し、BLQでは濃度を空欄、`BLQ=1`、`MDV=1` とします。この例のNCAでは11件を除外し、0やLLOQ/2による補完は行いません。 |
| `analysis_inputs/POPPK_INPUT.csv` | 投与行を加えた24行です。BLQの観測行は `EVID=0`、`CENS=1`、`LIMIT=50`、`MDV=1`、DV空欄です。除外用の入力と打ち切り情報を提供します。M3による尤度推定を行うにはモデル側の実装が必要です。 |
