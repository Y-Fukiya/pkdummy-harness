---
layout: page
title: 薬剤別シミュレーションパラメータ
permalink: /parameter-values/
lang: ja
lang_pair: /en/parameter-values/
---

# 薬剤別シミュレーションパラメータ

このコミットの正本YAMLから生成した採用値です。CLはL/h、VはL、KAは1/h、F1は無次元、ALAG1はhです。
数値の整合性は臨床モデルの妥当性を意味しません。全37剤とも臨床モデルとしては未承認です。

25剤は吸収速度定数 KA = 1.2 h⁻¹ と吸収ラグ時間 ALAG1 = 0.5 h を共通の仮定として使います。薬剤・製剤別の吸収の裏付けはありません。オメプラゾールのモデルでは KA が CL/V より小さいため、経口の終末半減期は吸収律速（flip-flop）です。[オメプラゾールの比較結果](https://y-fukiya.github.io/pkdummy-harness/dose-review/)

モデルパラメータと用量の表示は最大6有効桁です。実行用YAMLとダウンロード用CSVには元の精度の値を格納しています。

[検索・詳細画面](https://y-fukiya.github.io/pkdummy-harness/parameters/) / [原典修正と残る制約](https://y-fukiya.github.io/pkdummy-harness/parameter-corrections/)

薬剤資料に基づく1回分の投与条件を採用しています。各specのdose_referenceに出典・換算・対象条件を記録しています。

| 薬剤 | 経路 | CL | V | KA | F1 | ALAG1 | CL basis / V basis | 臨床評価 | 半減期比・候補 | 実行用量・計算用 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abciximab | iv_bolus | 10.98 | 100.8 | — | — | — | systemic / systemic | clinical_hold | 15.272 保留候補 | A: 17.5 mg・出典付き単回設定 |
| aciclovir | oral | 19.62 | 46.6667 | 1.2 | 0.1 | 0.5 | systemic / systemic | not_assessed | 0.659 保留候補 | A: 200 mg・出典付き単回設定 |
| albuterol | iv_infusion | 28.8 | 160.382 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 0.4 mg・出典付き単回設定 |
| alfentanil | iv_bolus | 21 | 70 | — | — | — | systemic / systemic | not_assessed | 1.379 判定基準内 | A: 0.35 mg・出典付き単回設定 |
| alprazolam | oral | 6.3 | 91 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.801 判定基準内 | A: 1 mg・出典付き単回設定 |
| amikacin | iv_infusion | 6 | 24 | — | — | — | systemic / systemic | not_assessed | 1.386 判定基準内 | A: 500 mg・出典付き単回設定 |
| apixaban | oral | 3.3 | 21 | 1.2 | 0.5 | 0.5 | systemic / systemic | clinical_hold | 0.368 保留候補 | A: 10 mg・出典付き単回設定 |
| atazanavir | oral | 12.9 | 88.3 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.031 判定基準内 | A: 400 mg・出典付き単回設定 |
| buprenorphine | iv_infusion | 54 | 806 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 0.3 mg・出典付き単回設定 |
| carbamazepine | oral | 4.8 | 100.412 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 200 mg・出典付き単回設定 |
| cda1 | iv_infusion | 0.00588 | 4.9 | — | — | — | systemic / systemic | not_assessed | 0.843 判定基準内 | A: 70 mg・出典付き単回設定 |
| cimetidine | oral | 29.7 | 56 | 1.2 | 0.6 | 0.5 | systemic / systemic | not_assessed | 0.653 保留候補 | A: 200 mg・出典付き単回設定 |
| clarithromycin | oral | 58.1 | 172 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.410 保留候補 | A: 250 mg・出典付き単回設定 |
| dapagliflozin | oral | 12.42 | 118 | 1.2 | 0.78 | 0.5 | systemic / systemic | not_assessed | 0.511 保留候補 | A: 10 mg・出典付き単回設定 |
| efavirenz | oral | 13.9 | 1163.1 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 600 mg・出典付き単回設定 |
| erythromycin | iv_infusion | 37.1 | 123.105 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 125 mg・出典付き単回設定 |
| ethinylestradiol | oral | 25.7 | 632.167 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 0.02 mg・出典付き単回設定 |
| felodipine | oral | 90 | 700 | 1.2 | 0.15 | 0.5 | systemic / systemic | clinical_hold | 0.220 保留候補 | A: 5 mg・出典付き単回設定 |
| fluconazole | iv_infusion | 0.966 | 41.8093 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 200 mg・出典付き単回設定 |
| fluvoxamine | oral | 65.568 | 1750 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 50 mg・出典付き単回設定 |
| inulin | iv_infusion | 5.61 | 13 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 5000 mg・出典付き単回設定 |
| itraconazole | oral | 16.68 | 700 | 1.2 | 0.55 | 0.5 | systemic / systemic | not_assessed | 1.322 判定基準内 | A: 200 mg・出典付き単回設定 |
| mefenamic_acid | oral | 21.13 | 74.2 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.811 判定基準内 | A: 500 mg・出典付き単回設定 |
| metoprolol | oral | 48 | 346.247 | 1.2 | 0.5 | 0.5 | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 100 mg・出典付き単回設定 |
| mexiletine | oral | 30.8766 | 490 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 200 mg・出典付き単回設定 |
| moclobemide | oral | 39.4 | 84.3 | 1.2 | 0.56 | 0.5 | systemic / systemic | not_assessed | 0.927 判定基準内 | A: 100 mg・出典付き単回設定 |
| montelukast | oral | 1.848 | 9.7 | 1.2 | 0.61 | 0.5 | systemic / systemic | clinical_hold | 0.543 保留候補 | A: 10 mg・出典付き単回設定 |
| motavizumab_medi_524 | iv_infusion | 0.0102292 | 7.35 | — | — | — | systemic / systemic | not_assessed | 0.783 判定基準内 | A: 21 mg・出典付き単回設定 |
| motavizumab_yte | iv_infusion | 0.00229167 | 6.7446 | — | — | — | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 21 mg・出典付き単回設定 |
| omeprazole | oral | 37.44 | 16.1 | 1.2 | 0.35 | 0.5 | systemic / systemic | clinical_hold | 0.397 保留候補 | A: 20 mg・出典付き単回設定 |
| raltegravir | oral | 60.2 | 677.432 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 400 mg・出典付き単回設定 |
| sildenafil | oral | 41 | 105 | 1.2 | 0.41 | 0.5 | systemic / systemic | clinical_hold | 0.444 保留候補 | A: 50 mg・出典付き単回設定 |
| sufentanil | sublingual | 108 | 2087.87 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 判定基準内 | A: 0.03 mg・出典付き単回設定 |
| tefibazumab | iv_infusion | 0.012 | 7.3 | — | — | — | systemic / systemic | not_assessed | 1.004 判定基準内 | A: 700 mg・出典付き単回設定 |
| tizanidine | oral | 46.5795 | 168 | 1.2 | 0.4 | 0.5 | systemic / systemic | not_assessed | 1.000 判定基準内 | A: 2 mg・出典付き単回設定 |
| triazolam | oral | 31.56 | 159.36 | 1.2 | 1 | 0.5 | apparent / apparent | clinical_hold | 1.000 判定基準内 | A: 0.25 mg・出典付き単回設定 |
| verapamil | oral | 30.0384 | 175.7 | 1.2 | 0.2247 | 0.5 | systemic / systemic | not_assessed | 0.795 判定基準内 | A: 120 mg・出典付き単回設定 |

## 出典・変換・確認状態

- [評価・投与設定・値の選択方針](https://y-fukiya.github.io/pkdummy-harness/fixture-governance/)
- [投与量・原文引用・換算CSV](https://y-fukiya.github.io/pkdummy-harness/parameters/DOSE_CITATIONS.csv)
- [全37剤の評価・投与設定CSV](https://y-fukiya.github.io/pkdummy-harness/parameters/FIXTURE_GOVERNANCE.csv)
- [全パラメータの選択ルールCSV](https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_SELECTIONS.csv)
- [全パラメータCSV](https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_PROVENANCE.csv)
- [出典CSV](https://y-fukiya.github.io/pkdummy-harness/parameters/SOURCES.csv)
- [値の由来一覧](https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_PROVENANCE.html)

F1=1は、apparent CL/F・V/Fを用いたモデルでは実際の利用率100%を主張しません。
原典照合、導出、fixture仮定、未確認事項を区別して確認してください。
