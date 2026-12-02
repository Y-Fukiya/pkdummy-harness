---
layout: page
title: Dose sources for 37 drugs
permalink: /en/dose-sources/
lang: en
lang_pair: /dose-sources/
---

# Dose sources for 37 drugs

Each heading gives the **dose per administration in mg** used by both the Python and R simulations. Use the quotation and section or table reference to check the product, indication and population.

<a href="{{ '/parameters/DOSE_CITATIONS.csv' | relative_url }}">Download the dose, conversion and source table (CSV)</a> · <a href="{{ '/en/dose-review/' | relative_url }}">Dose changes and verification</a> · <a href="{{ '/en/guide/' | relative_url }}">Run guide</a>

The CSV has SHA-256 `dc271112e117616f9ebe58c5a4a48da4a39d5f86e23e4e31d090c3d3e9cf3199`. Save the <a href="{{ '/parameters/DOSE_CITATIONS.csv.sha256' | relative_url }}">checksum file</a> beside the CSV and run `shasum -a 256 -c DOSE_CITATIONS.csv.sha256` to verify the download.

## Reading the entries

For US product labels, each entry identifies a particular indication and stage of treatment. For human studies, it identifies the cohort and route. For a combination product, the input covers the named component only. When a single dose is taken from a repeated regimen, later doses and steady-state exposure are outside the simulation.

For 6 weight-based doses, the amount is converted using the specified reference weight. The simulation fixes subject weight to the same value. The source cohort and the synthetic population are recorded separately. Actual disease state, food conditions, organ function and formulation properties may differ from the simulation.

The CSV column `evidence_kind` identifies the source of the dose. `infusion_duration_basis` explains how the IV input time was selected. The shared CSV retains the Japanese context in `context_ja`. English explanations appear beside each original quotation below.

| infusion_duration_basis | Interpretation |
| --- | --- |
| `reported_duration` | Duration reported in the source |
| `selected_label_minimum` | Minimum administration time specified in the label |
| `derived_from_rate_limit` | Calculated from the label’s upper infusion-rate limit |
| `not_applicable` | This route has no infusion duration. |

## Drug-specific sources

### abciximab · 17.5 mg per administration

Dosing regimen in US prescribing information. The source gives **0.25 mg/kg × 70 kg**. The model uses an IV bolus.

> The recommended dosage of Abciximab in adults is a 0.25 mg/kg intravenous bolus

Single IV bolus component in adults. The clinical PCI regimen also includes an infusion. The historical US label places the bolus 10–60 minutes before PCI. This specifies timing relative to the procedure. The model assumes an instantaneous bolus and omits the subsequent 12-hour infusion.

**Source population** · Adults undergoing percutaneous coronary intervention (PCI)

[ReoPro (Abciximab) for intravenous administration](<https://www.accessdata.fda.gov/drugsatfda_docs/label/2013/103575s5126lbl.pdf>) — DOSAGE AND ADMINISTRATION, p. 20, lines 688–690 (2013 FDA label)

### aciclovir · 200 mg per administration

Dosing regimen in US prescribing information. The source gives **200 mg**. The model uses oral dosing.

> 200mg every 4 hours, 5 times daily for 10 days.

Adult oral tablets. The source treatment schedule is 200 mg every 4 hours, five times daily. The course in the label lasts ten days. The listed product is packaged as 400 mg tablets. The 200 mg value describes one administration.

**Source population** · Adults with an initial episode of genital herpes.

[ACYCLOVIR tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=a1086845-ba08-4fb2-81dc-aea9c68bf2c3>) — Dosage and Administration — Genital Herpes — Treatment of Initial Genital Herpes

### albuterol · 0.4 mg per administration

Published human PK study. The source gives **400 µg**. The model uses an IV infusion over 5 minutes (duration reported in the source).

> a loading dose of 400 μg salbutamol (as the sulphate salt)

Eight of ten healthy volunteers received the 400 µg loading infusion over 5 minutes; the model omits subsequent maintenance. The volunteers were fasting. The other two received 200 µg. The eight in the 400 µg group subsequently received 10 µg/min for up to two hours.

**Source population** · Healthy volunteers aged 22–25 years; eight of ten received the 400 μg loading dose

[Pharmacokinetics of intravenous and oral salbutamol and its sulphate conjugate](<https://doi.org/10.1111/j.1365-2125.1986.tb02939.x>) — Methods, p. 588, intravenous phase; Fig. 1(a) and Table 1, p. 590

### alfentanil · 0.35 mg per administration

Dosing regimen in US prescribing information. The source gives **5 µg/kg × 70 kg**. The model uses an IV bolus.

> At doses of 5 mcg/kg, ALFENTA provides analgesia for the conscious but sedated patient.

Conscious, sedated adults under monitored anesthesia care. At 70 kg, 5 µg/kg corresponds to 0.35 mg. Instantaneous input is a model assumption. The three-minute duration in the label applies to a separate high-dose general-anesthesia induction regimen.

**Source population** · Sedated, responsive, spontaneously breathing patients receiving monitored anesthesia care

[ALFENTA (alfentanil hydrochloride injection)](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=bb56df52-5abf-47dc-ab8d-902cfe19ccb2>) — CLINICAL PHARMACOLOGY, paragraph beginning “For longer procedures”; DOSAGE AND ADMINISTRATION, DOSAGE GUIDELINES, MONITORED ANESTHESIA CARE (MAC) row

### alprazolam · 1 mg per administration

Published human PK study. The source gives **1 mg**. The model uses oral dosing.

> IV and oral alprazolam are very similar after a 1.0-mg dose.

Six fasting men aged 20 to 32 received a 1 mg oral tablet and a 1 mg IV dose in a crossover study. The selected value is the dose in the oral period of the PK study. The study did not establish a starting dose for treatment.

**Source population** · Six fasting male subjects aged 20–32 years in a crossover study.

[Pharmacokinetics and pharmacodynamics of alprazolam after oral and IV administration](<https://link.springer.com/article/10.1007/BF00431449>) — Abstract, first and final sentences (Psychopharmacology 84, 452–456, 1984)

### amikacin · 500 mg per administration

PK study described in the product label. The source gives **500 mg**. The model uses an IV infusion over 30 minutes (duration reported in the source).

> Single doses of 500 mg (7.5 mg/kg) administered to normal adults

Normal adults received a single 500 mg dose over 30 minutes. The simulation uses the fixed 500 mg dose in the label’s PK study. Recalculating the accompanying 7.5 mg/kg figure for a hypothetical 70 kg person would give a different amount.

**Source population** · Normal adults in the intravenous pharmacokinetic study reported in the US label

[Amikacin Sulfate Injection, USP](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0b56f6df-a05d-4520-8bf0-d7cefe20f6ad>) — CLINICAL PHARMACOLOGY, Intravenous Administration, first paragraph

### apixaban · 10 mg per administration

Dosing regimen in US prescribing information. The source gives **10 mg**. The model uses oral dosing.

> 10 mg taken orally twice daily for the first 7 days of therapy.

Adult DVT/PE initial treatment is 10 mg twice daily for seven days. The label then switches to 5 mg twice daily. The simulation represents one administration in the initial seven-day phase.

**Source population** · Adults starting treatment for deep vein thrombosis or pulmonary embolism.

[APIXABAN tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c>) — 2.1 Recommended Dose — Treatment of DVT and PE

### atazanavir · 400 mg per administration

PK study described in the product label. The source gives **400 mg**. The model uses oral dosing.

> a single 400 mg dose of atazanavir with a light meal

The food-effect comparison tested a single 400 mg unboosted oral dose with a light meal and under fasting conditions. The study also included a different regimen with 300 mg atazanavir plus 100 mg ritonavir.

**Source population** · Participants in the single-dose food-effect comparison; the paragraph does not specify HIV status or sample size.

[ATAZANAVIR SULFATE- atazanavir capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=7fbea274-d6b5-4faa-bbf0-05fefab42114>) — 12.3 Pharmacokinetics — Food Effect, first paragraph

### buprenorphine · 0.3 mg per administration

Dosing regimen in US prescribing information. The source gives **0.3 mg**. The model uses an IV infusion over 2 minutes (minimum administration time specified in the label).

> The initial starting dose is 1 mL buprenorphine hydrochloride (0.3 mg buprenorphine)

Adults and patients over twelve may receive 0.3 mg by slow IV injection over at least two minutes. One millilitre of the injection contains 0.3 mg buprenorphine. The model selects the label's minimum IV administration time.

**Source population** · Adults and pediatric patients over 12 years of age receiving parenteral analgesia

[Buprenorphine Hydrochloride Injection](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=34767dda-ce52-4f98-a45f-bb5cee0cd5e6>) — DOSAGE AND ADMINISTRATION, Dosing, Adults and Pediatric Patients over 12 years of age, first paragraph

### carbamazepine · 200 mg per administration

Dosing regimen in US prescribing information. The source gives **200 mg**. The model uses oral dosing.

> 200 mg twice a day

Extended-release tablets start at 200 mg twice daily in adults. This epilepsy starting schedule totals 400 mg per day. The one-compartment model does not reproduce extended release or time-dependent autoinduction.

**Source population** · Patients over 12 years of age initiating extended-release carbamazepine for epilepsy, including adults.

[CARBAMAZEPINE tablet, film coated, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1fc170d7-db1a-486d-8c10-faa6e3da3b1e>) — Dosage and Administration — dosing table, Epilepsy, Over 12 yr, Initial Dose, Extended-Release Tablets

### cda1 · 70 mg per administration

Published human PK study. The source gives **1 mg/kg × 70 kg**. The model uses an IV infusion over 120 minutes (duration reported in the source).

> 2 hours for the 1 mg/kg and 5 mg/kg cohorts.

Healthy adult cohort received a single 1 mg/kg infusion over two hours. CDA1 is actoxumab, an antibody against toxin A. The 70 mg input is a conversion for the model's 70 kg reference subject.

**Source population** · Healthy adult volunteers aged 18–55 years, phase I 1 mg/kg cohort

[Open-Label, Dose Escalation Phase I Study in Healthy Volunteers to Evaluate the Safety and Pharmacokinetics of a Human Monoclonal Antibody to Clostridium difficile Toxin A](<https://pmc.ncbi.nlm.nih.gov/articles/PMC2628753/>) — Subjects and Methods, Study Product Administration (1 mg/kg cohort and infusion duration); Subject Population

### cimetidine · 200 mg per administration

Published human PK study. The source gives **200 mg**. The model uses oral dosing.

> 200 mg given intravenously and orally

Six gastric-ulcer and six duodenal-ulcer patients received 200 mg IV and orally.

**Source population** · Six gastric ulcer patients and six duodenal ulcer patients, aged 28–64 years.

[Pharmacokinetics and bioavailability of cimetidine in gastric and duodenal ulcer patients](<https://pubmed.ncbi.nlm.nih.gov/7363531/>) — Abstract, first sentence (PMID 7363531)

### clarithromycin · 250 mg per administration

Dosing regimen in US prescribing information. The source gives **250 mg**. The model uses oral dosing.

> 250 mg

Immediate-release adult regimens include 250 mg every twelve hours. The selected regimen treats pharyngitis or tonsillitis for ten days. The simulation includes one oral dose.

**Source population** · Adults with mild to moderate streptococcal pharyngitis or tonsillitis who cannot use first-line therapy.

[CLARITHROMYCIN tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=81c0c69e-b1ae-42f3-9e85-09b8daa75d8d>) — 2.2 Adult Dosage, Table 1. Adult Dosage Guidelines — Pharyngitis/Tonsillitis row, Dosage (every 12 hours); see also 1.4

### dapagliflozin · 10 mg per administration

Dosing regimen in US prescribing information. The source gives **10 mg**. The model uses oral dosing.

> the dosage can be increased to 10 mg orally once daily.

Adults with type 2 diabetes may increase from 5 mg to 10 mg once daily for additional glycemic control under the labeled renal conditions.

**Source population** · Adults with type 2 diabetes requiring additional glycemic control, with eGFR at least 45 mL/min/1.73 m² for this indication.

[DAPAGLIFLOZIN- dapagliflozin tablet, film coated](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8019c87e-752c-4b06-8485-e21ed4391231>) — 2.2 Recommended Dosage for Glycemic Control in Adults with Type 2 Diabetes Mellitus, first paragraph

### efavirenz · 600 mg per administration

Dosing regimen in US prescribing information. The source gives **600 mg**. The model uses oral dosing.

> The recommended dosage of efavirenz is 600 mg orally, once daily

Adults receive 600 mg once daily on an empty stomach as part of combination antiretroviral treatment. The label expresses a preference for administration at bedtime.

**Source population** · Adults with HIV-1 receiving combination antiretroviral therapy.

[EFAVIRENZ tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358>) — 2.2 Adults, first paragraph; 1 Indications and Usage

### erythromycin · 125 mg per administration

Published human PK study. The source gives **125 mg**. The model uses an IV infusion over 30 minutes (duration reported in the source).

> 30-min i.v. infusion (125 mg) of ER.

Healthy control participants received a 125 mg IV infusion over thirty minutes. The controls were fasting. The crossover study also had a separate 250 mg oral period.

**Source population** · Twelve healthy controls and twelve hemodialysis patients with end-stage renal disease; healthy controls selected

[Hepatic Clearance, but Not Gut Availability, of Erythromycin Is Altered in Patients With End-Stage Renal Disease](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/>) — Methods, Study procedures, second paragraph; Table 2, Healthy controls column

### ethinylestradiol · 0.02 mg per administration

Amount of one component of a combination tablet. The source gives **0.02 mg**. The model uses oral dosing.

> 0.15 mg of desogestrel and 0.02 mg of ethinyl estradiol

The active oral combination tablet contains 0.02 mg ethinyl estradiol with a progestin. In the US 28-tablet pack, the selected white tablet contains 20 µg ethinyl estradiol and 0.15 mg desogestrel. Only ethinyl estradiol is simulated. Later ethinyl-estradiol-only tablets contain 0.01 mg.

**Source population** · Women using the US combined oral contraceptive during its 21-day white combination-tablet phase.

[DESOGESTREL AND ETHINYL ESTRADIOL AND ETHINYL ESTRADIOL kit](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686>) — Principal Display Panel — 0.15 mg/0.02 mg and 0.01 mg, NDC 0378-7296-53, pouch contents (21 white tablets)

### felodipine · 5 mg per administration

Dosing regimen in US prescribing information. The source gives **5 mg**. The model uses oral dosing.

> The recommended starting dose is 5 mg once a day.

Adults start extended-release tablets at 5 mg once daily, without food or with a light meal. The indication is adult hypertension. The label calls for consistent food conditions across doses. Extended-release absorption has not been validated in this model.

**Source population** · Adults starting extended-release felodipine for hypertension.

[FELODIPINE tablet, film coated, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a>) — Dosage and Administration, first paragraph

### fluconazole · 200 mg per administration

Dosing regimen in US prescribing information. The source gives **200 mg**. The model uses an IV infusion over 60 minutes (calculated from the label’s upper infusion-rate limit).

> 200 mg on the first day […] at a maximum rate of approximately 200 mg/hour

The label gives a 200 mg first-day dose and an approximate maximum infusion rate of 200 mg/hour. The simulation uses this rate to derive 60 minutes (200 mg / 200 mg/hour). A slower infusion would take longer. Later 100 mg doses are omitted.

**Source population** · Adults with oropharyngeal or esophageal candidiasis

[Fluconazole in Sodium Chloride Injection, USP](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=cd24a261-9c15-42b4-8040-89d2dbda174e>) — DOSAGE AND ADMINISTRATION, Dosage and Administration in Adults, Multiple Dose, Oropharyngeal candidiasis and Esophageal candidiasis; Administration

### fluvoxamine · 50 mg per administration

Dosing regimen in US prescribing information. The source gives **50 mg**. The model uses oral dosing.

> 50 mg, administered as a single daily dose at bedtime.

Adults start immediate-release tablets at 50 mg at bedtime. For adult OCD, the US initial dose is taken once at bedtime. The Japanese label starts adults at 50 mg per day in two divided doses. These are different amounts per administration. [Japanese PMDA prescribing information, section 6 (in Japanese)](<https://www.pmda.go.jp/PmdaSearch/iyakuDetail/ResultDataSetPDF/112130_1179039F1036_3_17>).

**Source population** · Adults initiating immediate-release fluvoxamine maleate for obsessive-compulsive disorder.

[FLUVOXAMINE MALEATE tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae>) — 2.1 Adults, first paragraph; 1.1 Obsessive-Compulsive Disorder

### inulin · 5000 mg per administration

Published human PK study. The source gives **5 g**. The model uses an IV infusion over 1 minutes (duration reported in the source).

> 5 g of inulin […] were infused at a constant rate over 1 min

After an overnight fast, participants received 5 g by a constant-rate IV input over one minute. The study calls the Inutest material inulin. A later study described Inutest as sinistrin. The identity of the earlier batch and equivalence to the Japanese product Inulead have not been established. The example does not reproduce the Japanese label's loading and maintenance infusions.

**Source population** · Sixteen healthy male volunteers and eight men with decompensated cirrhosis and ascites

[Determination of inulin clearance by bolus intravenous injection in healthy subjects and ascitic patients: equivalence of systemic and renal clearances as glomerular filtration markers](<https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/>) — Methods, Protocol (first sentence, dose and infusion duration) and Subjects (population)

### itraconazole · 200 mg per administration

Dosing regimen in US prescribing information. The source gives **200 mg**. The model uses oral dosing.

> The recommended dose is 200 mg once daily (2 capsules).

Capsules are taken after a full meal. The listed regimen includes 200 mg once daily. The capsule dose corresponds to two 100 mg capsules taken immediately after a full meal. Capsules and oral solution are not interchangeable.

**Source population** · Adults treated for blastomycosis or histoplasmosis with itraconazole capsules

[Itraconazole capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2ab38a8a-3708-4b97-9f7f-8e554a15348d>) — Dosage and Administration, Treatment of Blastomycosis and Histoplasmosis

### mefenamic_acid · 500 mg per administration

Dosing regimen in US prescribing information. The source gives **500 mg**. The model uses oral dosing.

> the recommended dose is 500 mg as an initial dose

The initial adult oral dose is 500 mg, followed by 250 mg every six hours as needed. This is the initial dose for acute pain, given as two 250 mg capsules. The simulation omits the subsequent as-needed doses.

**Source population** · Adults and adolescents aged 14 years or older with acute pain

[Mefenamic Acid Capsules, USP 250 mg](<https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf>) — Dosage and Administration, acute pain, PDF p. 18 of 22

### metoprolol · 100 mg per administration

Dosing regimen in US prescribing information. The source gives **100 mg**. The model uses oral dosing.

> The usual initial dosage is 100 mg daily, given in a single dose.

The extended-release adult angina starting dose is 100 mg daily. The labeled strength is equivalent to 100 mg metoprolol tartrate and contains 95 mg metoprolol succinate. The absorption model and bioavailability have not been validated for this extended-release formulation.

**Source population** · Adults starting metoprolol succinate extended-release tablets for angina pectoris

[Metoprolol succinate tablet, extended release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419>) — §2.2 Angina Pectoris; §11 Description (strength equivalence)

### mexiletine · 200 mg per administration

Dosing regimen in US prescribing information. The source gives **200 mg**. The model uses oral dosing.

> 100 mg of mexiletine hydrochloride is equivalent to 83.31 mg of mexiletine base. […] Initiate mexiletine therapy with 200 mg every eight hours

The fixture uses the labeled 200 mg hydrochloride dose with food or antacid. The label gives 83.31 mg of base per 100 mg of salt (166.62 mg for this dose). The molecular-weight calculation gives 166.20 mg (200 × 179.26 / 215.72, free-base weight from NIST Chemistry WebBook, CAS 31828-71-4). The model uses the salt mass. Comparability with measured free-base concentrations remains unverified. The selected starting regimen applies when rapid suppression of the arrhythmia is not essential.

**Source population** · Patients with documented life-threatening ventricular arrhythmias who do not require rapid control

[Mexiletine hydrochloride capsule](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ab73778b-6794-441c-b127-610a6d0733ea>) — Dosage and Administration, initiation when rapid control is not essential; Description (salt basis)

### moclobemide · 100 mg per administration

Published human PK study. The source gives **100 mg**. The model uses oral dosing.

> a 15-day multiple oral dosing regimen (100 mg t.i.d.).

Twelve healthy men were studied after the first oral dose and during 100 mg three-times-daily treatment. The oral course lasted 15 days. The study also included a separate IV phase.

**Source population** · Twelve healthy male subjects

[Disposition kinetics of moclobemide, a monoamine oxidase-A enzyme inhibitor: single and multiple dosing in normal subjects](<https://pubmed.ncbi.nlm.nih.gov/3665338/>) — Abstract, study design, second sentence (PMID 3665338)

### montelukast · 10 mg per administration

Published human PK study. The source gives **10 mg**. The model uses oral dosing.

> Following a 10 mg oral dose,

The 10 mg single oral dose and the PK inputs refer to 12 healthy elderly volunteers (elderly_healthy). Systemic CL, Vss and terminal half-life come from their 7 mg IV phase, and F from the 10 mg oral phase. The separate young group received 10 mg once daily for seven days. The paper used a previously reported young group for the bioavailability comparison. In the default simulation, synthetic adults carry ages in the 40–59 year range. The model does not reproduce the elderly cohort’s age distribution.

**Source population** · Healthy elderly volunteers (n=12) in the oral bioavailability arm; separate healthy young group (n=12)

[Pharmacokinetics and bioavailability of montelukast sodium (MK-0476) in healthy young and elderly volunteers](<https://onlinelibrary.wiley.com/doi/abs/10.1002/%28SICI%291099-081X%28199712%2918%3A9%3C769%3A%3AAID-BDD60%3E3.0.CO%3B2-K>) — Abstract, elderly oral bioavailability following the 10 mg dose (PMID 9429741)

### motavizumab_medi_524 · 21 mg per administration

Published human PK study. The source gives **0.3 mg/kg × 70 kg**. The model uses an IV infusion over 15 minutes (duration reported in the source).

> cohort 1, 0.3 mg/kg dose group

This is the parent antibody (MEDI-524) arm of the same randomized study used for motavizumab-YTE (NCT00578682). Healthy adults in the lowest-dose cohort received a single 0.3 mg/kg infusion over 15 minutes. The 21 mg input uses a reference weight of 70 kg.

**Source population** · Healthy normotensive adult volunteers aged 18–45 years, weight ≤90 kg; phase I cohort 1

[A Novel Investigational Fc-Modified Humanized Monoclonal Antibody, Motavizumab-YTE, Has an Extended Half-Life in Healthy Adults](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/>) — Materials and Methods, Study design (cohort 1 and intravenous infusion duration); Participants

### motavizumab_yte · 21 mg per administration

Published human PK study. The source gives **0.3 mg/kg × 70 kg**. The model uses an IV infusion over 15 minutes (duration reported in the source).

> cohort 1, 0.3 mg/kg dose group

This is the YTE-modified antibody arm of the same randomized study used for the parent motavizumab (MEDI-524, NCT00578682). Healthy adults in the lowest-dose cohort received a single 0.3 mg/kg infusion over 15 minutes. The 21 mg input uses a reference weight of 70 kg.

**Source population** · Healthy normotensive adult volunteers aged 18–45 years, weight ≤90 kg; phase I cohort 1

[A Novel Investigational Fc-Modified Humanized Monoclonal Antibody, Motavizumab-YTE, Has an Extended Half-Life in Healthy Adults](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/>) — Materials and Methods, Study design (cohort 1 and intravenous infusion duration); Participants

### omeprazole · 20 mg per administration

Dosing regimen in US prescribing information. The source gives **20 mg**. The model uses oral dosing.

> 20 mg once daily

Adult delayed-release oral regimens include 20 mg once daily before a meal.

**Source population** · Adults with active duodenal ulcer receiving omeprazole delayed-release capsules

[Omeprazole capsule, delayed release](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=54612d26-9e1a-1960-e063-6394a90a5784>) — §2.1 Recommended Adult Dosage Regimen by Indication, Table 1, Treatment of Active Duodenal Ulcer; §2.3 Administration Instructions

### raltegravir · 400 mg per administration

Published human PK study. The source gives **400 mg**. The model uses oral dosing.

> Volunteers were given 400 mg of RAL while fasting.

Healthy men received a single 400 mg oral dose. Six fasting volunteers took the dose with water at 8 a.m. The simulation covers that single exposure. The study condition does not represent repeated HIV treatment.

**Source population** · Six healthy male volunteers

[Pharmacokinetic Modeling of Plasma and Intracellular Concentrations of Raltegravir in Healthy Volunteers](<https://pmc.ncbi.nlm.nih.gov/articles/PMC3165315/>) — Materials and Methods, Study design (PMCID PMC3165315)

### sildenafil · 50 mg per administration

Dosing regimen in US prescribing information. The source gives **50 mg**. The model uses oral dosing.

> For most patients, the recommended dose is 50 mg

The adult tablet dose is usually 50 mg as needed, approximately one hour before sexual activity. This is the erectile dysfunction regimen, with a maximum frequency of once per day. Pulmonary arterial hypertension has a separate regimen.

**Source population** · Adult men with erectile dysfunction

[Sildenafil tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=7086e222-0f2b-4c02-84c0-4f8635c90993>) — §2.1 Dosage Information

### sufentanil · 0.03 mg per administration

Dosing regimen in US prescribing information. The source gives **30 µg**. The model uses sublingual dosing.

> The recommended dosage of DSUVIA is 30 mcg sublingually as needed

Adults in a certified medically supervised setting receive a 30 ug sublingual tablet as needed. A healthcare professional administers the tablet. The label permits another dose after at least one hour. This interval does not determine the model's absorption time.

**Source population** · Adults in a certified medically supervised healthcare setting with acute pain severe enough to require an opioid and inadequate alternative treatments

[DSUVIA (sufentanil) sublingual tablet, CII](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8b580f3d-e3b5-4086-b093-87a980631147>) — §1 Indications and Usage; §2.1 Important Administration Instructions; §2.2 Dosage Information, first paragraph

### tefibazumab · 700 mg per administration

Published human PK study. The source gives **10 mg/kg × 70 kg**. The model uses an IV infusion over 30 minutes (duration reported in the source).

> single doses of 10 mg/kg intravenously over 30 min.

Adults with end-stage renal disease requiring hemodialysis received a single 10 mg/kg IV dose over thirty minutes. There were four participants in this dose group, with a reported mean weight of 89 kg. The model's 700 mg is calculated for its reference weight of 70 kg.

**Source population** · Adults with end-stage renal disease requiring hemodialysis; four in the 10 mg/kg cohort; active infection excluded

[Phase I Dose Escalation Study To Evaluate the Safety and Pharmacokinetic Profile of Tefibazumab in Subjects with End-Stage Renal Disease Requiring Hemodialysis](<https://pmc.ncbi.nlm.nih.gov/articles/PMC1610062/>) — p. 3499, unheaded paragraphs describing eligibility and dosing; Table 1 (10 mg/kg cohort)

### tizanidine · 2 mg per administration

Dosing regimen in US prescribing information. The source gives **2 mg**. The model uses oral dosing.

> The recommended starting dose is 2 mg.

The adult starting tablet dose is 2 mg, with consistent administration relative to food. The cited US tablet has a score and contains 4 mg. The label keeps food conditions and formulation consistent and permits another dose as needed after 6–8 hours, up to three doses in 24 hours.

**Source population** · Adults starting tizanidine for spasticity

[Zanaflex (tizanidine hydrochloride) capsules and tablets](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=043d9e51-bfa2-4add-9058-5ece332f7e99>) — §2.1 Dosing Information; §3 Dosage Forms and Strengths

### triazolam · 0.25 mg per administration

Dosing regimen in US prescribing information. The source gives **0.25 mg**. The model uses oral dosing.

> The recommended dosage is 0.25 mg once daily before bedtime.

The usual adult tablet dose is 0.25 mg before bedtime. Geriatric adults start at 0.125 mg. In some adults, including those with low body weight, 0.125 mg may be sufficient.

**Source population** · Non-geriatric adults receiving short-term treatment for insomnia

[Triazolam tablet](<https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5add318e-11b9-42f8-b052-0d8cebb32fcf>) — §2.1 Dosing Information; §2.2 Use in Geriatric Patients

### verapamil · 120 mg per administration

Published human PK study. The source gives **120 mg**. The model uses oral dosing.

> Verapamil was given intravenously (10 mg) and orally (120 mg) in six healthy subjects.

Six healthy volunteers received 120 mg orally and 10 mg intravenously.

**Source population** · Six healthy subjects

[Pharmacokinetics of verapamil in man](<https://pubmed.ncbi.nlm.nih.gov/432439/>) — Abstract, opening sentence (PMID 432439)
