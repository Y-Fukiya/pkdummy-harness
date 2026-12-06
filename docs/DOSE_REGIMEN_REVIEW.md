---
layout: page
title: 37薬剤の投与設定の変更点と検証範囲
permalink: /dose-review/
---

# 37薬剤の投与設定の変更点と検証範囲

2026年12月2日の改訂で、37薬剤すべての実行用YAMLに、投与量を記載した原文、資料名、該当箇所、対象集団、単回シミュレーションで採用した条件を記録しました。[薬剤別の投与量と原典](SOURCE_REFERENCED_DOSES.md)

投与設定と37剤の投与イベント照合表を公開したコミットは [`a35869e`](https://github.com/Y-Fukiya/pkdummy-harness/commit/a35869e773412ba0771b0a53a58cebf69facd1c2)、投与量・原典一覧と半減期判定の説明を更新したコミットは [`4e6ccaa`](https://github.com/Y-Fukiya/pkdummy-harness/commit/4e6ccaa11ee47d056e6e00cbf1fced82c5381ab0) です。
{% if site.github.build_revision %}
このページの公開コミットは <a href="https://github.com/Y-Fukiya/pkdummy-harness/commit/{{ site.github.build_revision }}"><code>{{ site.github.build_revision | slice: 0, 7 }}</code></a> です。
{% endif %}

## サンプルビューアと検証記録の判定を比較する
{: #sample-validation}

12月2日のPython監査は、個体間変動・残差誤差を切った典型値で、各薬剤2例の投与イベントとPKを検査した記録です。現行Python列は典型値1例を同じ薬剤設定で再計算した結果です。ビューアのmrgsolve列は、個体間変動を含む各50例について、全計算グリッドのモデル予測濃度から求めた結果です。後者の2列は同じ終末相の推定法・AUCの外挿チェックを使います。半減期の目標との比較では、ビューアは50例の中央値を明示的に選び、通常のCLI実行は薬剤の目標ファイルに指定された統計量を使います。各列が答える問いが異なるため、当時の記録と現行の結果をそれぞれ表示しています。

表の外挿率は個人ごとの100 × (AUC₀–∞ − AUC₀–last) / AUC₀–∞です。中央値と20%超の人数は、AUC₀–∞を算出できた人について集計します。採血窓は全薬剤とも0〜72 hですが、計算グリッドの終了時刻は実行用specの設定に従います。長い半減期に対して観察が短い場合、Dose/CLとの一致だけでは観察期間の十分さを示せません。本教材では、外挿率が20%を超えた例や算出不能例を別に示し、数値チェックの総合判定に反映します。

{% include sample_validation_table.html lang="ja" %}

チザニジンの現行mrgsolveでは、終末半減期の中央値は2.74 h（目標2.5 h）でOKです。オメプラゾールは中央値0.610 hとなり、個々のCL・V・KAから求めたモデル終末半減期とも一致します。一方、吸収律速の終末半減期とCL・V由来の消失半減期を比べると不一致が残るため、薬剤全体はFAILEDです。モタビズマブYTEでは50例全例のAUC外挿率が20%を超え、中央値は97.63%です。

<a href="https://raw.githubusercontent.com/Y-Fukiya/pkdummy-harness/{{ site.github.build_revision | default: 'main' }}/docs/_data/sample_validation.csv">比較表をCSVで開く</a> · <a href="{{ '/samples/' | relative_url }}">薬剤別の検証結果と採血データ</a>

### 同じ観察期間でモタビズマブの2群を比べる

収載時の計算終了時刻はYTEが72 h、MEDI-524が168 hです。CDA1の長い計算期間も含め、元の設定は全薬剤で同じ終末相カバー率を保証する設計ではありません。上の表の最終列は、各薬剤で共通の10採血時点だけに絞り、モデル予測値から外挿率を計算し直した結果です。

期間だけの効果を見るため、典型値1例・個体間変動なし・残差誤差なし、同一の15分刻みで両群を計算しました。比較用の10,200 hは、2群で長い方の目標半減期2,040 hの5倍です。YTEのAUC外挿率は72 hの97.59%から10,200 hの3.13%へ、MEDI-524は90.48%から0.0000684%へ下がりました。これは既存モデル上で計算期間を変えた感度分析です。実際の試験の採血時点はこの操作で決まりません。

```sh
for drug in motavizumab_yte motavizumab_medi_524; do
  for end in 72 10200; do
    out="outputs/window_comparison/${drug}_${end}"
    Rscript --vanilla tools/mrgsolve_runner.R --spec "drugs/$drug/spec_pk1_iv.yml" \
      --out "$out/sim_full.csv" --n-subjects 1 --no-iiv --no-residual --dt-h 0.25 --t-end-h "$end"
    python3 -m tools.validate_simulation "$out/sim_full.csv" --spec "drugs/$drug/spec_pk1_iv.yml" \
      --pk "drugs/$drug/pk.yml" --targets "drugs/$drug/targets.yml" --out-md "$out/check.md"
  done
done
```

## 公開版から変わった量

旧版 `1861c8a` では28薬剤の設定が100 mg/回でした。12月2日の改訂で、そのうち26薬剤を変更しました。アルブテロールも1 mgから0.4 mgに変更し、合計で27薬剤の1回量が変わりました。メトプロロールとモクロベミドの100 mgは、それぞれの引用に基づく量です。

全37薬剤の新旧の量は、照合表の `baseline_1861c8a_mg`（旧量）と `expected_mg`（改訂量）で比較できます。`dose_changed` が `True` の行が変更された27剤です。<a href="{{ '/parameters/DOSE_EVENT_AUDIT_20261202.csv' | relative_url }}">37剤の新旧用量・投与イベント照合表</a> · [旧版の実行設定](https://github.com/Y-Fukiya/pkdummy-harness/tree/1861c8a56ecbf484cd2f6df0a39d6e7b98b93d38/drugs)

| 薬剤 | 公開版 → 改訂版（mg/回） | 実行設定の意味 |
| --- | ---: | --- |
| エチニルエストラジオール | 100 → 0.02 | 白色配合錠中の成分量20 µg。別の相の錠剤は成分量が異なります。 |
| アルブテロール | 1 → 0.4 | 健常者試験の400 µgを5分で静注した群。モデルは初期負荷のみ。 |
| テフィバズマブ | 100 → 700 | 透析を要する末期腎不全患者4例の10 mg/kg群を参照し、仮想体重70 kgで換算。30分点滴。 |
| メトプロロール | 100 → 100 | 米国ラベルの成人狭心症・徐放製剤。塩の相当量表記を原典で確認できます。 |
| モクロベミド | 100 → 100 | 健康男性の経口PK試験で100 mgを反復。モデルは最初の1回分。 |

量が同じ10薬剤にも根拠を付けました。例えばアピキサバンは成人のDVT・PE初期治療の10 mgを1日2回、最初の7日間投与するうちの1回を使います。[アピキサバンの米国添付文書 §2.1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c)

## 地域・製品・試験集団

21件は米国添付文書の用法・用量、2件はラベルに掲載されたPK試験、13件はヒト試験の原著、1件は配合錠の対象成分量に基づきます。研究用抗体4件には原著の試験量を使いました。日本での投与を想定するときは国内の該当製品・適応の条件が必要です。例えばフルボキサミンの成人開始量は、米国ラベルのOCD例では就寝時50 mgを1回、日本のルボックスでは50 mg/日を2回に分けます。[米国添付文書 §2.1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae)・[PMDA電子添文 §6](https://www.pmda.go.jp/PmdaSearch/iyakuDetail/ResultDataSetPDF/112130_1179039F1036_3_17)

原典の集団は各specの `regimen.dose_reference.source_population` で確認できます。テフィバズマブの出典は透析患者、シメチジンの出典は胃・十二指腸潰瘍患者です。生成する被験者は合成集団で、原著の患者特性・臓器機能を自動で再現しません。モンテルカストでは、高齢者群からPK値を採用した既存の設定を保持しています。

## 確認の単位

- **投与量の根拠**。原単位を保持し、µg・gからmgへの変換、体重当たり量から70 kgでの絶対量、点滴時間とその根拠を薬剤別に記録します。
- **投与イベント**。PythonとRは共通specの投与経路・1回量・入力時間を読みます。原典の用量を確認した記録は出力manifestの `dose_reference` または `fixture_context.dose_reference` で追跡できます。
- **PKの妥当性**。用量照合により、CL・V・吸収・IIVなどの外部妥当性が確立することはありません。Dose/CLまたはF×Dose/CLから求めたAUCは計算上の整合性の指標です。独立な文献値を用いる照合では、用量・剤形・集団・採血区間を合わせる必要があります。[実行結果の読み方](RUN_GUIDE.md#results)

現在の静注ボーラス出力では、Python・Rとも時刻0の観測行は投与前（`DOSE_PHASE=PREDOSE`）です。`CP`・`IPRED` は投与前の予測値、`DV` は投与前の模擬測定値です。投与直後（0+）の個体予測は同じ行の `IPRED_0PLUS` に保存します。PopPK入力では、時刻0の投与前採血行の次に投与行が並びます。

## 2026年12月2日の実行記録

全37薬剤ともアームはAの1つです。各薬剤で2例に1回ずつ投与したため、Python、R/mrgsolveそれぞれで **37薬剤 × 2例 × 1回＝74投与イベント** になります。照合表は薬剤ごとに1行で、`n_per_engine` は各エンジンの例数です。投与量・経路・点滴時間・速度の照合は37薬剤すべてで一致しました。

当時のPythonが時刻0に出した投与直後の予測値とRの投与前観測を区別するため、濃度は投与後の共通正時刻で照合しました。半減期などのPK数値検査を行ったのはPythonです。照合表の `r_pk_validation_status` は37剤すべて `NOT_RUN`（R単独のPK数値検査は未実施）です。

### PK数値検査の24剤OK・7剤WARN・6剤FAILEDの読み方

この判定は、12月2日のPython実行（個体間変動・残差誤差なし）で、濃度から求めた半減期やAUCなどを設定と照合した薬剤単位の結果です。半減期の照合がどこまで独立しているかを確認するため、照合表と評価台帳を薬剤名で結合しました。[37剤の評価台帳（FIXTURE_GOVERNANCE.csv）](https://y-fukiya.github.io/pkdummy-harness/parameters/FIXTURE_GOVERNANCE.csv)

| 台帳での半減期比較の性質 | OK | WARN | FAILED | 計 |
| --- | ---: | ---: | ---: | ---: |
| CL・V・半減期の間に導出関係が記録されている（`circular=True`） | 16 | 0 | 0 | 16 |
| この導出関係の記録がない（`circular=False`） | 8 | 7 | 6 | 21 |
| 計 | 24 | 7 | 6 | 37 |

OKのうち16剤では、たとえば元の半減期を使ってVを求め、そのVとCLで半減期を計算し直しています。これら16剤で半減期比が約1となるのは自己整合の確認です。残る8剤は alprazolam、atazanavir、cda1、mefenamic_acid、moclobemide、motavizumab_medi_524、tefibazumab、verapamil で、文献・添付文書から採用した半減期と照合しています。8剤のうち、アタザナビルとモクロベミドは記録された点推定値、残り6剤は報告範囲の中点を比較に使っています。同一研究の要約値を使う例もあり、独立した患者の濃度データによる外部検証は行っていません。

### 半減期のどの比較で6剤がFAILEDになったか

次の5剤では、シミュレーションの終末半減期と設定の目標半減期との比較で失敗しました。倍率は分子を分母で割った値です。相対誤差は「差の絶対値 ÷ 分母」の百分率です。

| 薬剤 | 経口または静注後の終末半減期（h） | 設定の目標半減期（h） | 終末 ÷ 目標 | 相対誤差 |
| --- | ---: | ---: | ---: | ---: |
| アブシキシマブ（abciximab） | 6.36332 | 0.416667 | 15.27倍 | 1,427.2% |
| アピキサバン（apixaban） | 4.41094 | 12 | 0.37倍 | 63.2% |
| クラリスロマイシン（clarithromycin） | 2.052 | 5 | 0.41倍 | 59.0% |
| フェロジピン（felodipine） | 5.39114 | 24.5 | 0.22倍 | 78.0% |
| シルデナフィル（sildenafil） | 1.77513 | 4 | 0.44倍 | 55.6% |

#### オメプラゾールの3つの半減期比較

6剤目のオメプラゾールでは、添付文書にある健康成人の血漿半減期0.5～1 hの中点 **0.75 h** を目標に採用しています。消失半減期は ln(2)/ke、経口の終末半減期はシミュレーションした濃度曲線の終末勾配から求めます。[半減期の出典となった米国添付文書](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d8b466e0-a35e-4fba-9d43-4e6c0122e7ad&type=display)

| 何を調べたか | 分子（h） | 分母（h） | 倍率 | 相対誤差 | 判定 |
| --- | ---: | ---: | ---: | ---: | --- |
| 経口の終末半減期は目標に合うか | 終末 0.577623 | 目標 0.75 | 0.770倍 | 23.0% | OK。このモデルでは吸収律速のため、経口の終末半減期が目標の許容範囲に入る。消失半減期は目標の0.397倍。 |
| 経口の終末半減期は消失半減期に合うか | 終末 0.577623 | 消失 0.298068 | 1.938倍 | 93.8% | Pythonのこの比較はFAIL。薬剤全体はFAILED |
| CLとVから求めた消失半減期は目標に合うか | 消失 0.298068 | 目標 0.75 | 0.397倍 | 60.3% | 台帳の `half_life_ratio`。自動の保留候補 |

このモデルの吸収速度定数は KA = 1.2 h⁻¹、消失速度定数は ke = CL/V = 37.44/16.1 = 2.3255 h⁻¹ です。KA < ke のため、経口投与後の終末相は遅い吸収に支配されます（flip-flop）。Pythonの濃度計算を典型値で再現し、終末3点の対数濃度の傾きから求めると、終末半減期は0.577623 hでした。これは吸収半減期 ln(2)/KA と一致します。KAは教材で置いた仮定で、患者や実製剤での吸収律速は未検証です。 [Flip-flop薬物動態の解説](https://pubmed.ncbi.nlm.nih.gov/21837267/)

### 12月2日の臨床評価と今回の見直し

`clinical_assessment=clinical_hold` は、原典の集団・剤形、パラメータの出典やモデルの限界を検討し、各薬剤の `pk.yml` に理由とともに記録した臨床評価上の保留です。12月2日の記録では7剤が保留、残る30剤の臨床妥当性は未評価（`not_assessed`）でした。下表はその時点の内訳です。

`hold_candidate=True` は、台帳の半減期比 **（ln(2) × V/CL）÷ 採用した半減期** が2/3より小さいか、1.5より大きい場合に付く自動判定です。境界値は含みません。PythonのPK数値検査は、個々の比較の相対誤差が25%超で警告、50%超で失敗となる別の判定です。

| 理由を記録した臨床評価 | 自動の保留候補 | 剤数 | 薬剤 |
| --- | --- | ---: | --- |
| clinical_hold | True | 6 | abciximab、apixaban、felodipine、montelukast、omeprazole、sildenafil |
| clinical_hold | False | 1 | triazolam |
| not_assessed | True | 4 | aciclovir、cimetidine、clarithromycin、dapagliflozin |
| not_assessed | False | 26 | 残りの26剤 |

今回の見直しでクラリスロマイシンを臨床評価上の保留に加え、現在は8剤が保留、29剤が未評価です。総説にあるクリアランス上限58.1 L/hの元試験と定義を確認できず、V/F 172 Lは別の経口反復投与試験の値です。教材では従来の設定を用い、全身CL・Vへの換算は保留しています。12月2日の終末半減期の誤差59.0%と、半減期比による自動の保留候補10剤はこの見直しの影響を受けません。[総説](https://pubmed.ncbi.nlm.nih.gov/10589373/) / [V/Fの出典](https://doi.org/10.1128/AAC.01193-08)

モンテルカストは健康高齢者群の目標6.7 hに対してモデルの終末半減期が3.64 hで、Pythonの判定はWARNです。高齢者群のPK値を採用したこと、合成被験者がその集団を再現していないこと、1コンパートメントで目標半減期を再現できないことが臨床評価上の保留理由です。トリアゾラムはVを半減期から逆算したため比が1でPK数値検査はOKですが、CL/Fと半減期は別の資料に由来し、臨床評価は保留です。[評価方針と根拠](https://y-fukiya.github.io/pkdummy-harness/fixture-governance/)

### 照合表の列と12月2日の記録を使う理由

`clinical_dose_verified` は、個別患者の用量選択にこのモデルを使えることまで検証したかを示します。37剤すべてでその検証は未実施（`False`）です。投与量と原典を照合した記録は、各薬剤の設定の `regimen.dose_reference.status`（全37剤で `source_checked`）と、出典CSVの引用・該当箇所で確認できます。

`revision_spec_sha256` は12月2日の実行に使った各薬剤の `spec_pk1_*.yml` のファイル全体のハッシュです。12月3日時点で、12剤のspecで出典の説明・引用・確認日・点滴時間の根拠区分を更新したため、この12ファイルのハッシュは変わりました。メキシレチンの `targets.yml` の変更は注記のみです。[ハッシュの照合先となる12月2日の設定](https://github.com/Y-Fukiya/pkdummy-harness/tree/a35869e773412ba0771b0a53a58cebf69facd1c2/drugs)

全37剤で投与量・経路・点滴時間・速度・体重・集団設定と、濃度計算に使うPKパラメータが12月2日の実行時と一致しました。投与イベントの照合表には12月2日の実行結果を使っています。ページ冒頭の[37剤の判定比較](#sample-validation)のmrgsolve列は、12月3日に各薬剤50例を新たに実行した結果です。

照合表自体のSHA-256は `1bfd86fdebd5919894505e01370318fabd1c886c03195bf910154c3e0b0d7acf` です。Git履歴を含むチェックアウトで `python3 tools/check_dose_review.py` を実行すると、新旧の量・件数・当時の設定ファイルを再照合できます。

この改訂版の投与量・原典CSVのSHA-256は `dc271112e117616f9ebe58c5a4a48da4a39d5f86e23e4e31d090c3d3e9cf3199` です。公開後は、出典ページからダウンロードしたCSVと照合できます。[薬剤別の投与量と原典](SOURCE_REFERENCED_DOSES.md)
