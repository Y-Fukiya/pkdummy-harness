---
layout: page
lang: en
lang_pair: /fixture-governance/
title: Model assessment, dose settings and parameter selection
permalink: /en/fixture-governance/
---

# Model assessment, dose settings and parameter selection

The library records the PK inputs, model assessment and dose references for all 37 fixtures. The December update added source-referenced single-dose conditions and revised the dose and dose-dependent AUC checks for 27 drugs. [Drug atlas]({{ '/en/parameters/' | relative_url }}) · [Assessment and dose CSV]({{ '/parameters/FIXTURE_GOVERNANCE.csv' | relative_url }}) · [Parameter selection CSV]({{ '/parameters/PARAMETER_SELECTIONS.csv' | relative_url }})

## Clinical assessment

Every `pk.yml` must declare `simulation_validity.status`. New entries default to `not_assessed`. Validation rejects missing status in an existing entry.

| Status | Interpretation |
| --- | --- |
| `not_assessed` | Clinical model validity has yet to be assessed. |
| `clinical_hold` | The record identifies a reason to withhold clinical adoption. A reason is required. |

Eight drugs are on hold and 29 are unassessed. For clarithromycin, the original study and clearance definition for 58.1 L/h remain unverified. Five retain their earlier holds after source corrections. Felodipine has an unresolved blood/plasma basis mismatch. For abciximab the model cannot distinguish free drug from platelet-bound drug. The atlas reports a source correction only for the five entries with a recorded correction. The 2 October 2026 audit describes its own input snapshot.

### Automated half-life screen

The check calculates `implied = ln(2) × V / CL` and `ratio = implied / recorded_half_life`. A record is a **hold candidate** when `abs(ln(ratio)) > ln(1.5)`. The boundaries 1.5 and 1/1.5 are inside the interval. Missing, nonpositive or nonfinite inputs cannot be evaluated.

Ten fixtures are flagged: abciximab, aciclovir, apixaban, cimetidine, clarithromycin, dapagliflozin, felodipine, montelukast, omeprazole and sildenafil. This screen leaves clinical assessments intact. A ratio of 1 can arise by construction when one parameter was calculated from the others. The Python numerical check uses a separate 25% relative-error warning threshold.

## Dose used in a simulation

The December update sets `targets.scenario.purpose` to `source_referenced_simulation` and records the citation check as `spec.regimen.dose_reference.status: source_checked`. The field `clinical_dose_verified: false` records the limit of the assessment. The selected regimen describes one simulation administration. The spec supplies the arm dose and infusion time for the page and CSV. Validation compares the spec dose with the target scenario.

For weight-based source doses (mg/kg or µg/kg), the record gives the 70 kg reference weight and its conversion to mg. Subjects in such scenarios also weigh 70 kg. Where the source describes a course of treatment or a bolus followed by infusion, the record specifies which part was simulated. Population labels such as `adult_healthy` and `elderly_healthy` describe the stored context. Their presence does not establish that the simulation reproduces a clinical trial, especially when PK is nonlinear. [Dose conditions and original references for all 37 drugs]({{ '/en/dose-sources/' | relative_url }})

## Nonlinearity, time dependence and structural limitations

| Drug | Finding and interpretation for this fixture | Source and section |
| --- | --- | --- |
| Carbamazepine | Autoinduction takes 3–5 weeks at a fixed dose. Initial half-life is 25–65 h and declines to 12–17 h with repeated dosing. The selected CL and 14.5 h half-life describe the repeated-dose setting. | Clinical Pharmacology, Pharmacokinetics. An additional label was recorded because the earlier link was unavailable. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1fc170d7-db1a-486d-8c10-faa6e3da3b1e) |
| Clarithromycin | Half-life is 3–4 h at 250 mg every 12 h and 5–7 h at 500 mg every 8–12 h. The label describes mild nonlinearity. Fixed CL/V omits this dose dependence and the 14-OH metabolite. Renal CL is relatively independent of dose. | Clinical Pharmacology, Pharmacokinetics. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=b1bdf526-4f16-4130-b614-4cb678f060d7) |
| Fluvoxamine | Concentrations increased more than proportionally in 30 subjects receiving 100, 200 or 300 mg/day for 10 days. This observation alone cannot identify CYP2D6 saturation as the cause. | Sections 12.3 (Absorption) and 7.1. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae) |
| Aciclovir | Oral F falls as dose increases. Concentration increases were less than proportional at 200, 400 and 800 mg. Fixed F1 cannot reproduce this. The comparison does not identify a specific saturation mechanism. | Clinical Pharmacology, Pharmacokinetics, Tables 1–2. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=e8a0f9f8-294f-4dd6-bd55-10a6253f1aa8) |
| Efavirenz | Induces its own metabolism. Single-dose half-life is 52–76 h and multiple-dose half-life is 40–55 h. CL/F of 13.9 L/h comes from 89 patients with HIV taking 600 mg daily. Combining it with the single-dose value of 58 h to derive V/F mixes populations and stages of dosing. | Section 12.3, Metabolism and Elimination, and the original study abstract. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358) · [PMID 40851704](https://pubmed.ncbi.nlm.nih.gov/40851704/) |
| Verapamil | The label describes extensive first-pass metabolism, nonlinear dose–concentration relationships and a longer half-life with repeated dosing. A human study reports stereoselective first-pass metabolism. One CL/V/F set cannot distinguish enantiomers or time dependence. | Clinical Pharmacology, Pharmacokinetics and metabolism, and the original study abstract. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=c9d71191-b32a-44f9-bc5a-283a06884c82) · [PMID 6508982](https://pubmed.ncbi.nlm.nih.gov/6508982/) |

These checks document limitations in the six fixtures reviewed.

## How values are selected

All 37 records provide a selection rule and rationale for each existing `value_provenance` entry.

1. Prefer a reported point estimate that matches the population and dosing conditions. Distinguish means from medians.
2. If only a range is available, identify the selected endpoint, midpoint or historical value within the range, and explain the choice.
3. Preserve the equation and inputs for each derived value. Establish whether CL, V and half-life provide independent observations.
4. Recheck the original conditions and selection rationale before changing the adopted value. Retain the assessment or hold until the evidence supports a change.

`recorded_point_value` means that the existing record retains a point value. Consult its raw entry, conversion and assumptions to establish what the point represents. Prepublication checks reject missing records and unknown rules.

| Entry | Recorded choice |
| --- | --- |
| Alprazolam CL and V | Upper bounds for CL and V; a separate midpoint for half-life. These historical choices were not jointly estimated. |
| Felodipine CL | Upper bound of 1–1.5 L/min. The local historical summary uses 24.5 h; the review says approximately 25 h. |
| Clarithromycin CL | Upper bound of 29.2–58.1 L/h. The separate half-life of 5 h is a midpoint. Dose dependence remains. |
| Efavirenz half-life | Historical value of 58 h within 52–76 h. The midpoint is 64 h. |
| Itraconazole V | Uses 700 L as a computational boundary for the reported `>700 L`. The source gives a lower bound. |

## Felodipine blood and plasma

The cited review reports total blood clearance of 1–1.5 L/min, a triphasic plasma concentration curve and an elimination half-life of approximately 25 h. The fixture takes 90 L/h from the upper blood CL limit. Suitability for a plasma model remains unresolved. No blood/plasma ratio was established, so the assessment retained the original basis, applied no conversion and recorded `clinical_hold`. Whether absorption governs the reported 25 h value for an extended-release formulation remains undetermined. [PMID 3327676](https://pubmed.ncbi.nlm.nih.gov/3327676/) · [Formulation-specific review]({{ '/en/felodipine-label-review/' | relative_url }})

[How the atlas and outputs carry these assessments]({{ '/en/atlas-output-semantics/' | relative_url }})
