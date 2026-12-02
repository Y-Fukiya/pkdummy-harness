---
layout: page
title: 37薬剤の投与量と原典
permalink: /dose-sources/
lang: ja
lang_pair: /en/dose-sources/
---

# 37薬剤の投与量と原典

各薬剤の見出しに、PythonとRが使う**1投与イベント当たりの量（mg）**を示しました。製品・適応・集団が同じ条件かを、短い原文引用と該当箇所から確認できます。

<a href="{{ '/parameters/DOSE_CITATIONS.csv' | relative_url }}">薬剤別の投与量・換算・引用をCSVで開く</a> · [新旧の比較と検証範囲](DOSE_REGIMEN_REVIEW.md) · [実行ガイド](RUN_GUIDE.md)

このCSVのSHA-256は `dc271112e117616f9ebe58c5a4a48da4a39d5f86e23e4e31d090c3d3e9cf3199` です。<a href="{{ '/parameters/DOSE_CITATIONS.csv.sha256' | relative_url }}">照合用ファイル</a>も同じフォルダに保存すると、`shasum -a 256 -c DOSE_CITATIONS.csv.sha256` で確認できます。

## 読み方

米国ラベルでは具体的な適応・投与段階を選び、ヒトPK研究では対象群と投与経路を選びました。配合剤では対象成分だけを入力しています。原典の反復レジメンから1回を取り出した薬剤では、後続投与や定常状態の曝露まで再現することはできません。

体重当たり量の6件は、引用に付した基準体重から絶対量へ換算し、実行時の体重も同じ値に固定します。出典の対象集団と、モデルが生成する合成被験者は別項目です。合成被験者には原典の疾患、食事、臓器機能や製剤特性がすべて組み込まれているわけではありません。

CSVの `evidence_kind` は用量の出典の種類です。`infusion_duration_basis` は点滴時間の根拠を示します。

| infusion_duration_basis | 読み方 |
| --- | --- |
| `reported_duration` | 原典に記載された時間 |
| `selected_label_minimum` | 添付文書が示す最短時間を採用 |
| `derived_from_rate_limit` | 添付文書の速度上限から算出 |
| `not_applicable` | 点滴時間を設定しない投与経路 |

## 薬剤別の引用

### abciximab · 17.5 mg/回

米国添付文書の用法・用量。原資料の量は **0.25 mg/kg × 70 kg**。モデルの入力は静注ボーラス。

> The recommended dosage of Abciximab in adults is a 0.25 mg/kg intravenous bolus

旧米国ラベルのPCI前ボーラス0.25 mg/kgをモデル体重70 kgで17.5 mgに換算。「PCI開始10～60分前」は処置との時間関係を示し、ボーラス自体の所要時間を示さない。モデルは瞬時入力とし、その後の12時間の持続静注を含まない。

出典集団　Adults undergoing percutaneous coronary intervention (PCI)

[ReoPro (Abciximab) for intravenous administration](<https://www.accessdata.fda.gov/drugsatfda_docs/label/2013/103575s5126lbl.pdf>) — DOSAGE AND ADMINISTRATION, p. 20, lines 688–690 (2013 FDA label)

### aciclovir · 200 mg/回

米国添付文書の用法・用量。原資料の量は **200 mg**。モデルの入力は経口。

> 200mg every 4 hours, 5 times daily for 10 days.

米国添付文書にある経口投与1回200 mgを採用。4時間ごと、1日5回、10日間のうち1回をモデル化する。掲載製品の包装規格は400 mg錠で、200 mgは1錠の含量を示さない。

出典集団　Adults with an initial episode of genital herpes.

[ACYCLOVIR tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=a1086845-ba08-4fb2-81dc-aea9c68bf2c3>) — Dosage and Administration — Genital Herpes — Treatment of Initial Genital Herpes

### albuterol · 0.4 mg/回

ヒトPK試験の原著。原資料の量は **400 µg**。モデルの入力は静注（有限時間）、5分（原典に記載された時間）。

> a loading dose of 400 μg salbutamol (as the sulphate salt)

絶食下の静注試験で400 µgを5分かけて投与した8例の初期負荷を採用。残りの2例は200 µg。400 µg群に直後から最長2時間行った10 µg/minの維持注入はモデルに含めない。

出典集団　Healthy volunteers aged 22–25 years; eight of ten received the 400 μg loading dose

[Pharmacokinetics of intravenous and oral salbutamol and its sulphate conjugate](<https://doi.org/10.1111/j.1365-2125.1986.tb02939.x>) — Methods, p. 588, intravenous phase; Fig. 1(a) and Table 1, p. 590

### alfentanil · 0.35 mg/回

米国添付文書の用法・用量。原資料の量は **5 µg/kg × 70 kg**。モデルの入力は静注ボーラス。

> At doses of 5 mcg/kg, ALFENTA provides analgesia for the conscious but sedated patient.

意識下鎮静の5 µg/kgを70 kgで換算し0.35 mg。瞬時静注はモデルの仮定。高用量の全身麻酔導入欄にある3分を、このMAC用量の入力時間には適用しない。

出典集団　Sedated, responsive, spontaneously breathing patients receiving monitored anesthesia care

[ALFENTA (alfentanil hydrochloride injection)](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=bb56df52-5abf-47dc-ab8d-902cfe19ccb2>) — CLINICAL PHARMACOLOGY, paragraph beginning “For longer procedures”; DOSAGE AND ADMINISTRATION, DOSAGE GUIDELINES, MONITORED ANESTHESIA CARE (MAC) row

### alprazolam · 1 mg/回

ヒトPK試験の原著。原資料の量は **1 mg**。モデルの入力は経口。

> IV and oral alprazolam are very similar after a 1.0-mg dose.

ヒトPK原著。経口錠と静注を比較したクロスオーバー試験の経口期1 mgを採用。承認開始用量を示す引用ではない。

出典集団　Six fasting male subjects aged 20–32 years in a crossover study.

[Pharmacokinetics and pharmacodynamics of alprazolam after oral and IV administration](<https://link.springer.com/article/10.1007/BF00431449>) — Abstract, first and final sentences (Psychopharmacology 84, 452–456, 1984)

### amikacin · 500 mg/回

添付文書に掲載されたPK試験。原資料の量は **500 mg**。モデルの入力は静注（有限時間）、30分（原典に記載された時間）。

> Single doses of 500 mg (7.5 mg/kg) administered to normal adults

ラベルの健康成人PK試験そのものの固定量500 mgを30分で静注。原典の併記値7.5 mg/kgを仮想70 kgへ再換算した例ではない。

出典集団　Normal adults in the intravenous pharmacokinetic study reported in the US label

[Amikacin Sulfate Injection, USP](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0b56f6df-a05d-4520-8bf0-d7cefe20f6ad>) — CLINICAL PHARMACOLOGY, Intravenous Administration, first paragraph

### apixaban · 10 mg/回

米国添付文書の用法・用量。原資料の量は **10 mg**。モデルの入力は経口。

> 10 mg taken orally twice daily for the first 7 days of therapy.

米国添付文書のDVT・PE初期治療で、最初の7日間は1回10 mgを1日2回、その後は1回5 mgを1日2回。モデルは初期の経口投与1回を表す。

出典集団　Adults starting treatment for deep vein thrombosis or pulmonary embolism.

[APIXABAN tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c>) — 2.1 Recommended Dose — Treatment of DVT and PE

### atazanavir · 400 mg/回

添付文書に掲載されたPK試験。原資料の量は **400 mg**。モデルの入力は経口。

> a single 400 mg dose of atazanavir with a light meal

米国添付文書の食事影響試験。軽食時と空腹時を比較した、リトナビルを併用しないアタザナビルとして400 mgの単回投与を採用。300 mg＋リトナビル100 mg群とは異なる。

出典集団　Participants in the single-dose food-effect comparison; the paragraph does not specify HIV status or sample size.

[ATAZANAVIR SULFATE- atazanavir capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=7fbea274-d6b5-4faa-bbf0-05fefab42114>) — 12.3 Pharmacokinetics — Food Effect, first paragraph

### buprenorphine · 0.3 mg/回

米国添付文書の用法・用量。原資料の量は **0.3 mg**。モデルの入力は静注（有限時間）、2分（添付文書が示す最短時間を採用）。

> The initial starting dose is 1 mL buprenorphine hydrochloride (0.3 mg buprenorphine)

注射剤1 mLに含まれるブプレノルフィンとしての0.3 mgを初回1回分とした。ラベルの緩徐静注は少なくとも2分で、モデルでは下限の2分を選択。

出典集団　Adults and pediatric patients over 12 years of age receiving parenteral analgesia

[Buprenorphine Hydrochloride Injection](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=34767dda-ce52-4f98-a45f-bb5cee0cd5e6>) — DOSAGE AND ADMINISTRATION, Dosing, Adults and Pediatric Patients over 12 years of age, first paragraph

### carbamazepine · 200 mg/回

米国添付文書の用法・用量。原資料の量は **200 mg**。モデルの入力は経口。

> 200 mg twice a day

米国添付文書のてんかんに対する徐放錠開始時の1回200 mg（1日2回、計400 mg）。徐放性や自己誘導による時間変化を単純モデルは再現しない。

出典集団　Patients over 12 years of age initiating extended-release carbamazepine for epilepsy, including adults.

[CARBAMAZEPINE tablet, film coated, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1fc170d7-db1a-486d-8c10-faa6e3da3b1e>) — Dosage and Administration — dosing table, Epilepsy, Over 12 yr, Initial Dose, Extended-Release Tablets

### cda1 · 70 mg/回

ヒトPK試験の原著。原資料の量は **1 mg/kg × 70 kg**。モデルの入力は静注（有限時間）、120分（原典に記載された時間）。

> 2 hours for the 1 mg/kg and 5 mg/kg cohorts.

健康成人の1 mg/kg試験群から2時間の単回点滴を選択。70 mgは仮想体重70 kgでの換算値。CDA1はactoxumab（抗毒素A）。

出典集団　Healthy adult volunteers aged 18–55 years, phase I 1 mg/kg cohort

[Open-Label, Dose Escalation Phase I Study in Healthy Volunteers to Evaluate the Safety and Pharmacokinetics of a Human Monoclonal Antibody to Clostridium difficile Toxin A](<https://pmc.ncbi.nlm.nih.gov/articles/PMC2628753/>) — Subjects and Methods, Study Product Administration (1 mg/kg cohort and infusion duration); Subject Population

### cimetidine · 200 mg/回

ヒトPK試験の原著。原資料の量は **200 mg**。モデルの入力は経口。

> 200 mg given intravenously and orally

ヒトPK原著。胃・十二指腸潰瘍患者で静注と経口各200 mgを比較した試験の経口投与量を採用。

出典集団　Six gastric ulcer patients and six duodenal ulcer patients, aged 28–64 years.

[Pharmacokinetics and bioavailability of cimetidine in gastric and duodenal ulcer patients](<https://pubmed.ncbi.nlm.nih.gov/7363531/>) — Abstract, first sentence (PMID 7363531)

### clarithromycin · 250 mg/回

米国添付文書の用法・用量。原資料の量は **250 mg**。モデルの入力は経口。

> 250 mg

米国添付文書にある成人の咽頭炎・扁桃炎に対する通常放出錠の1回250 mg。12時間ごと、10日間のうち経口投与1回を採用。

出典集団　Adults with mild to moderate streptococcal pharyngitis or tonsillitis who cannot use first-line therapy.

[CLARITHROMYCIN tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=81c0c69e-b1ae-42f3-9e85-09b8daa75d8d>) — 2.2 Adult Dosage, Table 1. Adult Dosage Guidelines — Pharyngitis/Tonsillitis row, Dosage (every 12 hours); see also 1.4

### dapagliflozin · 10 mg/回

米国添付文書の用法・用量。原資料の量は **10 mg**。モデルの入力は経口。

> the dosage can be increased to 10 mg orally once daily.

米国添付文書による成人2型糖尿病の血糖管理では、1日1回5 mgから開始し、追加の血糖改善が必要な場合に10 mgへ増量できる。増量後の経口投与1回を採用。

出典集団　Adults with type 2 diabetes requiring additional glycemic control, with eGFR at least 45 mL/min/1.73 m² for this indication.

[DAPAGLIFLOZIN- dapagliflozin tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8019c87e-752c-4b06-8485-e21ed4391231>) — 2.2 Recommended Dosage for Glycemic Control in Adults with Type 2 Diabetes Mellitus, first paragraph

### efavirenz · 600 mg/回

米国添付文書の用法・用量。原資料の量は **600 mg**。モデルの入力は経口。

> The recommended dosage of efavirenz is 600 mg orally, once daily

米国添付文書の抗HIV薬併用療法におけるエファビレンツ1回600 mg、1日1回。空腹時、できれば就寝時に服用する。

出典集団　Adults with HIV-1 receiving combination antiretroviral therapy.

[EFAVIRENZ tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358>) — 2.2 Adults, first paragraph; 1 Indications and Usage

### erythromycin · 125 mg/回

ヒトPK試験の原著。原資料の量は **125 mg**。モデルの入力は静注（有限時間）、30分（原典に記載された時間）。

> 30-min i.v. infusion (125 mg) of ER.

クロスオーバー試験の健康対照群の静注期を採用。絶食下で125 mgを30分かけて静注。経口期の250 mgとは区別する。

出典集団　Twelve healthy controls and twelve hemodialysis patients with end-stage renal disease; healthy controls selected

[Hepatic Clearance, but Not Gut Availability, of Erythromycin Is Altered in Patients With End-Stage Renal Disease](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/>) — Methods, Study procedures, second paragraph; Table 2, Healthy controls column

### ethinylestradiol · 0.02 mg/回

配合錠中の成分量。原資料の量は **0.02 mg**。モデルの入力は経口。

> 0.15 mg of desogestrel and 0.02 mg of ethinyl estradiol

米国の28錠入り避妊製剤。白色配合錠1錠のエチニルエストラジオール0.02 mg（20 µg）のみをモデル化する。同錠はデソゲストレル0.15 mgも含み、後半のエチニルエストラジオール単剤錠は0.01 mg。

出典集団　Women using the US combined oral contraceptive during its 21-day white combination-tablet phase.

[DESOGESTREL AND ETHINYL ESTRADIOL AND ETHINYL ESTRADIOL kit](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686>) — Principal Display Panel — 0.15 mg/0.02 mg and 0.01 mg, NDC 0378-7296-53, pouch contents (21 white tablets)

### felodipine · 5 mg/回

米国添付文書の用法・用量。原資料の量は **5 mg**。モデルの入力は経口。

> The recommended starting dose is 5 mg once a day.

米国添付文書による成人高血圧に対する徐放錠の一般的な開始量は1回5 mg、1日1回。空腹時または軽食とともに毎回同じ条件で服用する。単純モデルは徐放特性を検証していない。

出典集団　Adults starting extended-release felodipine for hypertension.

[FELODIPINE tablet, film coated, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a>) — Dosage and Administration, first paragraph

### fluconazole · 200 mg/回

米国添付文書の用法・用量。原資料の量は **200 mg**。モデルの入力は静注（有限時間）、60分（添付文書の速度上限から算出）。

> 200 mg on the first day […] at a maximum rate of approximately 200 mg/hour

初日200 mgの静注を1回モデル化。ラベルが示す速度上限は約200 mg/h。モデルではこの速度を選び、200 mg ÷ 200 mg/h ＝ 1時間（60分）とした。より遅い速度では投与時間は長くなる。後続の100 mg反復投与は含まない。

出典集団　Adults with oropharyngeal or esophageal candidiasis

[Fluconazole in Sodium Chloride Injection, USP](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=cd24a261-9c15-42b4-8040-89d2dbda174e>) — DOSAGE AND ADMINISTRATION, Dosage and Administration in Adults, Multiple Dose, Oropharyngeal candidiasis and Esophageal candidiasis; Administration

### fluvoxamine · 50 mg/回

米国添付文書の用法・用量。原資料の量は **50 mg**。モデルの入力は経口。

> 50 mg, administered as a single daily dose at bedtime.

米国添付文書の成人強迫症に対する開始量は就寝時1回50 mg。日本の成人用法での開始量50 mg/日・1日2回分割とは1回量が異なる。

出典集団　Adults initiating immediate-release fluvoxamine maleate for obsessive-compulsive disorder.

[FLUVOXAMINE MALEATE tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae>) — 2.1 Adults, first paragraph; 1.1 Obsessive-Compulsive Disorder

### inulin · 5000 mg/回

ヒトPK試験の原著。原資料の量は **5 g**。モデルの入力は静注（有限時間）、1分（原典に記載された時間）。

> 5 g of inulin […] were infused at a constant rate over 1 min

原著がinulinと記載するInutest 5 gを1分間の一定速度で静注。後年の別試験はInutestをシニストリン製剤と報告したが、旧試験ロットの物質同定や国内イヌリードとの同等性は確認していない。国内添文の初期・維持注入へは外挿しない。

出典集団　Sixteen healthy male volunteers and eight men with decompensated cirrhosis and ascites

[Determination of inulin clearance by bolus intravenous injection in healthy subjects and ascitic patients: equivalence of systemic and renal clearances as glomerular filtration markers](<https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/>) — Methods, Protocol (first sentence, dose and infusion duration) and Subjects (population)

### itraconazole · 200 mg/回

米国添付文書の用法・用量。原資料の量は **200 mg**。モデルの入力は経口。

> The recommended dose is 200 mg once daily (2 capsules).

米国ラベルで100 mgカプセル2個を1日1回。吸収を確保するため十分な食事の直後に服用し、内用液と置換しない。例では1回分を扱う。

出典集団　Adults treated for blastomycosis or histoplasmosis with itraconazole capsules

[Itraconazole capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2ab38a8a-3708-4b97-9f7f-8e554a15348d>) — Dosage and Administration, Treatment of Blastomycosis and Histoplasmosis

### mefenamic_acid · 500 mg/回

米国添付文書の用法・用量。原資料の量は **500 mg**。モデルの入力は経口。

> the recommended dose is 500 mg as an initial dose

米国ラベルの急性疼痛の初回量。250 mgカプセル2個を用い、続く250 mgの必要時6時間ごとの投与はこの単回例に含めない。

出典集団　Adults and adolescents aged 14 years or older with acute pain

[Mefenamic Acid Capsules, USP 250 mg](<https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf>) — Dosage and Administration, acute pain, PDF p. 18 of 22

### metoprolol · 100 mg/回

米国添付文書の用法・用量。原資料の量は **100 mg**。モデルの入力は経口。

> The usual initial dosage is 100 mg daily, given in a single dose.

米国徐放錠の狭心症開始量を1回分採用。製剤表示100 mgは酒石酸塩100 mg相当でコハク酸塩95 mg。徐放製剤に対する吸収モデルとFの妥当性は未確認。

出典集団　Adults starting metoprolol succinate extended-release tablets for angina pectoris

[Metoprolol succinate tablet, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419>) — §2.2 Angina Pectoris; §11 Description (strength equivalence)

### mexiletine · 200 mg/回

米国添付文書の用法・用量。原資料の量は **200 mg**。モデルの入力は経口。

> 100 mg of mexiletine hydrochloride is equivalent to 83.31 mg of mexiletine base. […] Initiate mexiletine therapy with 200 mg every eight hours

速やかな抑制が不要な場合の開始量から1回分を採用。食事または制酸薬とともに服用する。ラベル記載の塩酸塩100 mg当たり遊離塩基83.31 mgを2倍すると166.62 mg。分子量比では200 × 179.26 ÷ 215.72 ≈ 166.20 mg（遊離塩基の分子量はNIST Chemistry WebBook、CAS 31828-71-4）。モデルには製剤表示量の塩酸塩200 mgを入力する。血中遊離塩基濃度との質量基準の対応は未確認。

出典集団　Patients with documented life-threatening ventricular arrhythmias who do not require rapid control

[Mexiletine hydrochloride capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ab73778b-6794-441c-b127-610a6d0733ea>) — Dosage and Administration, initiation when rapid control is not essential; Description (salt basis)

### moclobemide · 100 mg/回

ヒトPK試験の原著。原資料の量は **100 mg**。モデルの入力は経口。

> a 15-day multiple oral dosing regimen (100 mg t.i.d.).

健康男性12例に経口100 mgを1日3回、15日間投与した試験の初回経口投与を採用。試験には別途静注期がある。

出典集団　Twelve healthy male subjects

[Disposition kinetics of moclobemide, a monoamine oxidase-A enzyme inhibitor: single and multiple dosing in normal subjects](<https://pubmed.ncbi.nlm.nih.gov/3665338/>) — Abstract, study design, second sentence (PMID 3665338)

### montelukast · 10 mg/回

ヒトPK試験の原著。原資料の量は **10 mg**。モデルの入力は経口。

> Following a 10 mg oral dose,

「elderly_healthy」はPKの出典集団で、健康高齢者12例を指す。CL・Vss・終末半減期はこの群の7 mg静注時、Fは10 mg単回経口投与時の値。若年群の経口投与は10 mgを1日1回7日間で、Fの比較には既報の若年群の値を使用。シミュレーションの標準設定では合成成人に40～59歳の範囲で年齢を付与する。試験の高齢者の年齢分布は再現していない。

出典集団　Healthy elderly volunteers (n=12) in the oral bioavailability arm; separate healthy young group (n=12)

[Pharmacokinetics and bioavailability of montelukast sodium (MK-0476) in healthy young and elderly volunteers](<https://onlinelibrary.wiley.com/doi/abs/10.1002/%28SICI%291099-081X%28199712%2918%3A9%3C769%3A%3AAID-BDD60%3E3.0.CO%3B2-K>) — Abstract, elderly oral bioavailability following the 10 mg dose (PMID 9429741)

### motavizumab_medi_524 · 21 mg/回

ヒトPK試験の原著。原資料の量は **0.3 mg/kg × 70 kg**。モデルの入力は静注（有限時間）、15分（原典に記載された時間）。

> cohort 1, 0.3 mg/kg dose group

motavizumab_yteと同じ無作為化比較試験（NCT00578682）の親抗体（MEDI-524）群。健康成人の最低用量群では0.3 mg/kgを15分かけて単回点滴した。モデルの21 mgは仮想体重70 kgでの換算値。

出典集団　Healthy normotensive adult volunteers aged 18–45 years, weight ≤90 kg; phase I cohort 1

[A Novel Investigational Fc-Modified Humanized Monoclonal Antibody, Motavizumab-YTE, Has an Extended Half-Life in Healthy Adults](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/>) — Materials and Methods, Study design (cohort 1 and intravenous infusion duration); Participants

### motavizumab_yte · 21 mg/回

ヒトPK試験の原著。原資料の量は **0.3 mg/kg × 70 kg**。モデルの入力は静注（有限時間）、15分（原典に記載された時間）。

> cohort 1, 0.3 mg/kg dose group

motavizumab_medi_524と同じ無作為化比較試験（NCT00578682）のYTE改変抗体群。健康成人の最低用量群では0.3 mg/kgを15分かけて単回点滴した。モデルの21 mgは仮想体重70 kgでの換算値。

出典集団　Healthy normotensive adult volunteers aged 18–45 years, weight ≤90 kg; phase I cohort 1

[A Novel Investigational Fc-Modified Humanized Monoclonal Antibody, Motavizumab-YTE, Has an Extended Half-Life in Healthy Adults](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/>) — Materials and Methods, Study design (cohort 1 and intravenous infusion duration); Participants

### omeprazole · 20 mg/回

米国添付文書の用法・用量。原資料の量は **20 mg**。モデルの入力は経口。

> 20 mg once daily

米国ラベルの活動性十二指腸潰瘍用の遅延放出カプセル。20 mgを1日1回、食前に服用する用法の1回分を扱う。

出典集団　Adults with active duodenal ulcer receiving omeprazole delayed-release capsules

[Omeprazole capsule, delayed release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=54612d26-9e1a-1960-e063-6394a90a5784>) — §2.1 Recommended Adult Dosage Regimen by Indication, Table 1, Treatment of Active Duodenal Ulcer; §2.3 Administration Instructions

### raltegravir · 400 mg/回

ヒトPK試験の原著。原資料の量は **400 mg**。モデルの入力は経口。

> Volunteers were given 400 mg of RAL while fasting.

健康男性6例に空腹時、午前8時に水とともに経口400 mgを単回投与したPK試験。HIV治療の反復投与を評価する例ではない。

出典集団　Six healthy male volunteers

[Pharmacokinetic Modeling of Plasma and Intracellular Concentrations of Raltegravir in Healthy Volunteers](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3165315/>) — Materials and Methods, Study design (PMCID PMC3165315)

### sildenafil · 50 mg/回

米国添付文書の用法・用量。原資料の量は **50 mg**。モデルの入力は経口。

> For most patients, the recommended dose is 50 mg

米国ラベルの勃起不全に対する通常の1回量。性行為の約1時間前に必要時服用し、最大頻度は1日1回。肺動脈性肺高血圧症の用法とは異なる。

出典集団　Adult men with erectile dysfunction

[Sildenafil tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=7086e222-0f2b-4c02-84c0-4f8635c90993>) — §2.1 Dosage Information

### sufentanil · 0.03 mg/回

米国添付文書の用法・用量。原資料の量は **30 µg**。モデルの入力は舌下。

> The recommended dosage of DSUVIA is 30 mcg sublingually as needed

医療従事者が舌下錠1錠30 µgを1回投与する条件。追加は1時間以上空ける。1時間は再投与間隔で、モデルの吸収時間を定める値ではない。

出典集団　Adults in a certified medically supervised healthcare setting with acute pain severe enough to require an opioid and inadequate alternative treatments

[DSUVIA (sufentanil) sublingual tablet, CII](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8b580f3d-e3b5-4086-b093-87a980631147>) — §1 Indications and Usage; §2.1 Important Administration Instructions; §2.2 Dosage Information, first paragraph

### tefibazumab · 700 mg/回

ヒトPK試験の原著。原資料の量は **10 mg/kg × 70 kg**。モデルの入力は静注（有限時間）、30分（原典に記載された時間）。

> single doses of 10 mg/kg intravenously over 30 min.

血液透析を要する成人末期腎不全患者4例の10 mg/kg群。単回30分点滴。700 mgは仮想体重70 kgでの換算値で、原著の群平均体重は89 kg。

出典集団　Adults with end-stage renal disease requiring hemodialysis; four in the 10 mg/kg cohort; active infection excluded

[Phase I Dose Escalation Study To Evaluate the Safety and Pharmacokinetic Profile of Tefibazumab in Subjects with End-Stage Renal Disease Requiring Hemodialysis](<https://pmc.ncbi.nlm.nih.gov/articles/PMC1610062/>) — p. 3499, unheaded paragraphs describing eligibility and dosing; Table 1 (10 mg/kg cohort)

### tizanidine · 2 mg/回

米国添付文書の用法・用量。原資料の量は **2 mg**。モデルの入力は経口。

> The recommended starting dose is 2 mg.

米国の開始量2 mgを1回分採用。米国引用製品の錠剤は割線付き4 mg錠。服用時の食事条件と剤形を一定にする。必要時6～8時間間隔、24時間に最大3回。

出典集団　Adults starting tizanidine for spasticity

[Zanaflex (tizanidine hydrochloride) capsules and tablets](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=043d9e51-bfa2-4add-9058-5ece332f7e99>) — §2.1 Dosing Information; §3 Dosage Forms and Strengths

### triazolam · 0.25 mg/回

米国添付文書の用法・用量。原資料の量は **0.25 mg**。モデルの入力は経口。

> The recommended dosage is 0.25 mg once daily before bedtime.

米国ラベルの通常成人の就寝前1回量。高齢者の開始量は0.125 mgで、低体重などでは成人でも0.125 mgで足りる場合がある。

出典集団　Non-geriatric adults receiving short-term treatment for insomnia

[Triazolam tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5add318e-11b9-42f8-b052-0d8cebb32fcf>) — §2.1 Dosing Information; §2.2 Use in Geriatric Patients

### verapamil · 120 mg/回

ヒトPK試験の原著。原資料の量は **120 mg**。モデルの入力は経口。

> Verapamil was given intravenously (10 mg) and orally (120 mg) in six healthy subjects.

経口120 mgと静注10 mgを比較したヒトPK試験の経口期を採用。抄録では経口製剤の放出特性を特定できない。

出典集団　Six healthy subjects

[Pharmacokinetics of verapamil in man](<https://pubmed.ncbi.nlm.nih.gov/432439/>) — Abstract, opening sentence (PMID 432439)
