---
layout: page
title: "Historical drug audit, group A"
permalink: /en/research/2026-10-02-all-drug-audit/group-a/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/group-a.html
---

# Historical drug audit, group A

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

On October 2, 2026 the audit reviewed 52 values for CL, V, half-life and F across 13 drugs. Original data were preserved. A hold applies to use of the parameter set in a clinical model. Individual source values may still be correct.

## Priority findings

- Apixaban. Primary IV data do not support reading total CL of 3.3 L/h as CL/F. Reassess derived systemic CL of 1.65 L/h and oral AUC first.
- Carbamazepine. Repeated-dose ER clearance and half-life were reused in a single 200 mg fixture without accounting for autoinduction or conditions of absorption.
- CDA1. CL and V came from different dose groups. Passing arithmetic checks cannot establish that they describe a common group.
- Buprenorphine. The source reported V of 806.4 L, stored as 806 L. The source terminal half-life of 25 h differs from the fixture’s calculated 10.35 h. Verify the units printed for V in the source table.
- Abciximab. HTTP 403 prevented rechecking the original conference abstract on Vss. A short free-plasma phase cannot be identified as the terminal phase from these data.
- For all drugs, the dosing, absorption, variability, residual error and independence of evidence require separate assessment. This numerical review provided no specialist sign-off, clinical qualification or dosing recommendations.

<a id="drug-abciximab"></a>

## abciximab — hold

CL transcription and conversion were verified. The original Vss abstract was inaccessible. The short plasma phase and the combination of CL and V from different studies remain unresolved for clinical modelling.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | The primary abstract reported steady-state CL of 183 ± 72 mL/min (mean ± SD) in 30 healthy adults. 183 × 60/1000 = 10.98 L/h. The single-dose CL in 32 angioplasty patients was 405 ± 240. | Verify the dose conditions and analyte in the full paper and pair clearance with a volume estimated under the same conditions. |
| volume | UNVERIFIED | The conversion 1.44 L/kg × 70 kg = 100.8 L is correct. A 403 error for source_6 prevented checking Vss, population and measurement method in the original conference abstract. Secondary search excerpts were excluded. | Obtain the original conference abstract, identify Vss, Vz or Vc, and investigate compatibility between the stable-angina population and healthy-adult clearance. |
| half_life | CONTRADICTION | A review abstract gives 20–30 minutes for a plasma phase. Its midpoint of 25 minutes is not an observed mean. The FDA source distinguishes initial free-plasma decline (<10 minutes), a second phase around 30 minutes, and slower subsequent decline. It does not support targets.phase=terminal with summary=arithmetic_mean. | Preserve the analyte and phase and flag the midpoint as fixture-derived. Distinguish it from the longer terminal phase and prolonged platelet binding. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 defines full systemic input for the administered dose. Oral bioavailability was not measured here. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: Healthy-adult steady-state CL was paired with Vss from an inaccessible source. The one-compartment half-life from CL and V is about 6.36 h, longer than the short plasma phase. Select parameters for the same study, population and phase without tuning the numbers to agree.
- P1: The 100 mg IV bolus fixture differed from the FDA regimen of 0.25 mg/kg bolus followed by infusion. Document the scope of the demonstration and exclude it from clinical model use.

**Sources and retrieval outcomes**
- [1](https://pubmed.ncbi.nlm.nih.gov/11907493/) — failed. A CAPTCHA blocked the web view. The official Europe PMC abstract API provided an alternative.
- [2](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:11907493&format=json&resultType=core) — retrieved. The original abstract was retrieved as JSON with curl.
- [3](https://ascpt.onlinelibrary.wiley.com/doi/abs/10.1016/j.clpt.2003.11.342) — failed. Both web and curl returned 403.
- [4](https://pubmed.ncbi.nlm.nih.gov/14618072/) — retrieved. Review abstract, a secondary source.
- [5](https://www.accessdata.fda.gov/drugsatfda_docs/label/2013/103575s5126lbl.pdf) — retrieved. Full 2013 FDA label. Current regulatory status was outside this retrieval.

<a id="drug-aciclovir"></a>

## aciclovir — hold

No double adjustment of CL/F was found. However, BSA-normalized CL, review-derived Vss and the lower oral F bound came from disparate conditions. A single 100 mg clinical model remained unvalidated.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | Injection label Table 2 gave CL 327 mL/min/1.73 m² at CrCl >80 mL/min/1.73 m². The conversion to 19.62 L/h/1.73 m² retains the BSA normalization and does not provide individual CL at 70 kg. | Preserve the BSA normalization in the units and document that this fixture has no mapping to individual BSA. |
| volume | QUALIFIED | The review abstract described Vss as roughly two thirds of body weight and reported two-compartment kinetics. The 46.666… L equals an approximate 2/3 L/kg × 70 kg. The precision of that result and its use as one-compartment Vz have no empirical basis here. The original study remained unidentified. | Identify the estimate as Vss and confirm its definition and population in the original study. Keep the older 0.6 L/kg spec metadata traceable. |
| half_life | FIXTURE_ASSUMPTION | The oral label gave 2.5–3.3 h. Its lower endpoint, 2.5 h, is not an observed arithmetic mean. Injection Table 2 also reported 2.5 h with normal renal function, in a different context. | Record the range and lower-bound selection. Review the arithmetic_mean label in targets. |
| bioavailability | FIXTURE_ASSUMPTION | The oral label reported mean oral F in the 10–20% range, decreasing with increasing dose. Stored F=.1 selects the lower bound. No measurement at a single 100 mg dose was established. | Establish the F appropriate to the historical 100 mg dose, formulation and meal conditions before using it as a fixed clinical value. |

**Required actions**
- P1: CL normalized to 1.73 m², V for 70 kg and the lower oral F bound do not form estimates for the same adult. Align study and population and document BSA and weight handling.
- P2: Using Vss as one-compartment V gives a half-life near 1.65 h. Its difference from 2.5 h alone cannot establish a source error. Keep the structural limitation visible and identify the two-compartment primary study.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=e8a0f9f8-294f-4dd6-bd55-10a6253f1aa8) — retrieved. Full oral tablet label updated April 29, 2026.
- [2](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=69a98000-adef-4323-89a7-09e035a257d4) — retrieved. Complete injection label.
- [3](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:7048912&format=json&resultType=core) — retrieved. Review abstract via the API. Primary evidence was not retrieved here.
- [4](https://pubmed.ncbi.nlm.nih.gov/7048912/) — failed. Web view was empty. The official API provided the abstract.

<a id="drug-albuterol"></a>

## albuterol — hold

The healthy-adult IV study supported CL and half-life. V was back-calculated. Metadata should identify the resulting dependence in the half-life check.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | The primary abstract reported total plasma CL of 480 ± 123 mL/min in 10 healthy subjects after IV administration. Multiplying by 60/1000 gives 28.8 L/h. | Verify dose, infusion duration and assay in the full text, then assess their relevance to the archived 1 mg/1 h regimen. |
| volume | DERIVED | One-compartment back-calculation gives 28.8 × 3.86/ln(2) = 160.3815 L. The source did not report this V directly. The abstract concatenates text in the units for V, precluding a separate quantitative reading. | Identify the volume as derived and verify the original volume definition and estimate in the paper. |
| half_life | VERIFIED_VALUE_ONLY | The abstract reported IV half-life of 3.86 ± 0.83 h. The stored 3.86 h matches. The target’s SD of 1.0 h differs from the original SD. The same half-life was used to derive V. | Distinguish the literature SD from the fixture SD and review the used_to_calibrate_cl_v=false flag. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 denotes full systemic input, with no oral bioavailability measurement. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: The half-life used to derive V was presented as a check with used_to_calibrate_cl_v=false. Mark the agreement as an identity by construction. It provides no independent clinical validation.

**Sources and retrieval outcomes**
- [1](https://pubmed.ncbi.nlm.nih.gov/3790406/) — retrieved. Original abstract retrieved. Administration procedures in the full text remained unverified.

<a id="drug-alfentanil"></a>

## alfentanil — hold

The injection label confirmed CL and the V and half-life ranges. Clinical use remained on hold because the fixture combined three-compartment quantities in a one-compartment model, taking the upper V bound and midpoint half-life.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | The label gave mean plasma CL of 5 mL/kg/min. Multiplication by 70 × 60/1000 gives 21 L/h. Preserve the adult population, liver function and concomitant anesthesia context. | Identify the population and dosing conditions. Document 70 kg as the reference weight for the fixture. |
| volume | FIXTURE_ASSUMPTION | The label gave apparent V of 0.4–1 L/kg after IV administration, without oral F in its definition. The stored 70 L uses the upper bound of 1 × 70 kg. The label alone does not establish a measured mean or distinguish Vss from Vz. | Preserve the range and the selection of its upper bound. Confirm the volume definition in the primary study. |
| half_life | FIXTURE_ASSUMPTION | The three-compartment label reports distribution phases of 1 and 14 minutes and a terminal phase of 90–111 minutes. The selected 1.675 h is the midpoint (90 + 111)/2/60. | Label the midpoint separately from an arithmetic mean and preserve the three-compartment context. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 denotes full systemic input, with no oral bioavailability measurement. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: The healthy-adult 100 mg IV bolus differs from the µg/kg amounts and anesthetized population in the label. One-compartment CL/V gives about 2.31 h. Align population and regimen with primary evidence before clinical use.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/downloadpdffile.cfm?setId=c965d63f-933b-4a83-88f6-c8c74159530b) — retrieved. Clinical Pharmacology in the full 15-page DailyMed PDF.

<a id="drug-alprazolam"></a>

## alprazolam — hold

The review ranges were retrieved. Upper bounds for CL and V and midpoint half-life do not describe one group estimate. The primary 1 mg study differs from the 100 mg fixture.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | The review abstract gives CL of 0.7–1.5 mL/min/kg after 1 mg orally. The upper bound × 70 × 60/1000 = 6.3 L/h. The abstract does not establish its CL/F definition or upper-bound population. A separate primary IV/oral study reports oral clearance of 0.89. | Trace the review to the original studies. Reconsider the confirmed basis until correction for F is established. |
| volume | QUALIFIED | The upper limit of the review’s 0.8–1.3 L/kg gives 1.3 × 70 = 91 L. The abstract does not establish V/F, Vss or Vz. The primary 1 mg crossover gave 0.84 L/kg orally. Applying another trial’s upper bound to every adult requires justification. | Verify the definition and treatment of F and identify the study matching the selected clearance. |
| half_life | FIXTURE_ASSUMPTION | The selected 12.5 h is the midpoint of the review range of 9–16 h. The primary crossover observed a mean oral half-life of 11.8 h. | Distinguish the range midpoint from the target's arithmetic_mean label. |
| bioavailability | FIXTURE_ASSUMPTION | The selected 0.9 lies in the review’s 80–100% range. The primary 1 mg crossover averaged 0.92, and the ER label gives about 0.9. The fixture’s unspecified formulation and KA of 1.2 were not demonstrated to match the ER formulation. | Identify formulation, food and dose conditions for F and distinguish measured F from F1=1 in the apparent model. |

**Required actions**
- P1: The oral 100 mg fixture lies outside the primary 1 mg study and the ER label’s linearity range of ≤10 mg. Match single-dose formulation, dose and population before clinical model adoption.

**Sources and retrieval outcomes**
- [1](https://pubmed.ncbi.nlm.nih.gov/8513649/) — failed. Empty web view. The Europe PMC abstract API provided an alternative.
- [2](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:8513649&format=json&resultType=core) — retrieved. The first source was a review. The second was the primary 1 mg IV/oral abstract in 6 men.
- [3](https://pubmed.ncbi.nlm.nih.gov/6152055/) — failed. Empty web view. The Europe PMC abstract API provided an alternative.
- [4](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:6152055&format=json&resultType=core) — retrieved. The first source was a review. The second was the primary 1 mg IV/oral abstract in 6 men.
- [5](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=29477df1-68aa-44b3-bf9e-80ecff6ce879) — retrieved. Complete ER label, used as a different-formulation comparator.

<a id="drug-amikacin"></a>

## amikacin — hold

The label supported CL around 100 mL/min and V of 24 L. Review the conversion of “slightly over 2 hours” to exactly 2.0 h and the IV bolus assumption.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | In adults with normal renal function, mean serum clearance was approximately 100 mL/min, or 6 L/h after multiplication by 60/1000. Renal clearance was separately given as 94 mL/min. | Preserve the approximate value, normal renal function and serum matrix. |
| volume | VERIFIED_VALUE_ONLY | The label gives mean total apparent V of 24 L for normal adults. In this IV context apparent does not denote V/F. The absolute 24 L comes directly from the label, independently of the adjacent 28% of body weight and any conversion to 70 kg. Vss versus Vz remains unresolved. | Keep the 24 L source estimate distinct from 28% of 70 kg and check the original study's volume definition. |
| half_life | CONTRADICTION | The source describes a half-life slightly over 2 hours. The stored 2.0 h and interval [2,2] turn that qualitative approximation into an exact value. | Preserve the wording of the approximate value. Avoid imputing a decimal or treating 2.0 h as an exact observed mean. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 denotes full systemic input, with no oral bioavailability measurement. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: The label administers adult IV doses over 30–60 minutes, whereas the spec used iv_bolus. Match administration and sampling conditions. The bolus fixture cannot support a clinical Cmax claim.
- P2: Compare the CL/V half-life of around 2.77 h with the source wording “slightly over 2 h.” A threshold comparison with exactly 2.0 h does not prove transcription error. Account for source precision and the V definition.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0b56f6df-a05d-4520-8bf0-d7cefe20f6ad) — retrieved. Full DailyMed injection label.

<a id="drug-apixaban"></a>

## apixaban — hold

Reading total CL as CL/F conflicts with the primary IV study. Reassess the handling of F in the oral 10 mg fixture.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | CONTRADICTION | The label gives 3.3 L/h as total CL and provides no basis for reclassifying it as CL/F. The primary IV study gives total plasma CL of 3.2–3.5 L/h. Stored systemic CL = 3.3 × .5 = 1.65 L/h conflicts with that definition. | Establish systemic or apparent clearance from the original study and align the spec, derived values and AUC. The audit made no speculative correction. |
| volume | DERIVED | The stored 57.1307 L is a one-compartment calculation (3.3 × 12/ln(2)). The label reports Vss near 21 L, and the IV study reports Vss of 17–26 L. Vss and a back-calculated Vz-like quantity have different definitions. The stored V/F basis inherits the CL misclassification. | Resolve the clearance basis before reviewing volume and its derivation. Do not substitute 21 L merely to match half-life. |
| half_life | VERIFIED_VALUE_ONLY | The label gives apparent half-life of approximately 12 h after oral dosing. Half-life also determines V in the fixture, so agreement provides no independent validation. | Record the approximate nature of the estimate and its use in derivations. |
| bioavailability | QUALIFIED | The label gives F around 50% for doses ≤10 mg, including the fixture’s 10 mg. If 3.3 L/h is systemic CL, AUC using F1=1 and CL=3.3 is about twice the value with F=.5 and CL=3.3. The 66.2% F from the IV/oral study is a separate estimate. | Use a common study and conditions to identify the F denominator and the model parameter basis. |

**Required actions**
- P1: pk_parsed.clearance_basis=apparent and derived systemic CL of 1.65 L/h conflict with evidence for total systemic CL. Review the classification and AUC of 3030.30 ng·h/mL as priorities.
- P1: Because V was calculated from the half-life, use independent published AUC or concentration measurements for validation.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c) — retrieved. Full DailyMed label updated June 15, 2021.
- [2](https://pubmed.ncbi.nlm.nih.gov/34342172/) — failed. Empty web view. The official API supplied the abstract.
- [3](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:34342172&format=json&resultType=core) — retrieved. Original abstract covering IV doses of 0.5–5 mg and an oral dose of 5 mg.

<a id="drug-atazanavir"></a>

## atazanavir — hold

Original Table 3 supported CL/F and V/F. They came from steady-state HIV treatment with ritonavir (RTV) considerations, while the fixture used one 100 mg dose in healthy adults and different absorption parameters.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | Table 3 gave CL/F 12.9 L/h from 214 patients with HIV at steady state. Unboosted treatment was the reference, with RTV decreasing CL by 46% in the model. Healthy-adult extrapolation requires evidence. | Tie HIV, steady state and ritonavir use to the scenario and identify the reference conditions. |
| volume | VERIFIED_VALUE_ONLY | Table 3 gave V/F of 88.3 L in a one-compartment oral population model. Absolute V requires the unknown F. | Check applicability of the absorption rate, lag, relative F and variability model from the same study. |
| half_life | QUALIFIED | Reported half-life was 4.6 h without and 8.8 h with RTV. The retained 4.6 h belongs to the unboosted condition. Rounded CL/V point estimates imply about 4.74 h, which alone is insufficient to identify transcription error. | Identify any unboosted regimen and document support for the mean and SD. |
| bioavailability | UNVERIFIED | Absolute F was null, appropriate for an unidentified or unmeasured value. The model’s F_sparse=.81 and F_rich=1 describe relative F/adherence. F1=1 is the fixture convention for CL/F. | Keep absolute F unknown and distinguish relative F from the normalization F1. |

**Required actions**
- P1: The adult_healthy, single 100 mg scenario differed from steady-state HIV regimens including 300 mg + RTV or 400 mg alone. Define the applicable population, dosing pattern and boosting status.
- P1: The original KA=.405/h and lag=.88 h differed from fixture KA=1.2/h and lag=.5 h. Transcribing CL/V alone cannot reproduce the source concentration profile. Document the origin of absorption and variability assumptions.

**Sources and retrieval outcomes**
- [1](https://pmc.ncbi.nlm.nih.gov/articles/PMC1635184/) — retrieved. The web view required a CAPTCHA. Full NCBI PMC HTML was retrieved with curl and Table 3 checked.
- [2](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC1635184/fullTextXML) — failed. The API returned 500. PMC HTML provided the full text.

<a id="drug-buprenorphine"></a>

## buprenorphine — hold

The original study supported CL. Stored V of 806 L rounded the published 806.4 L. The model calculated 10.35 h in place of the study’s terminal 25 h. The V units in Table 1 also require review.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | The original study enrolled 5 healthy nondependent male IV opioid users, with 2–16 mg IV over 1 minute. Across doses the mean ± SE was 54.0 ± 1.7 L/h. The fixture used 0.3 mg over 1 h in a general healthy-adult scenario. | Identify the population, hydrochloride dose basis, administration duration and scope of extrapolation. |
| volume | CONTRADICTION | Text and table reported 806.4 ± 38.2 L; stored raw_value 806 was rounded. The table labels Vz(predicted)/F and lists the unit L/h, conflicting with L in the text. Neither Vss nor Vc was established. | Record why 806.4 became 806. Check the definition, units and consistency with CL and half-life against the authors' report or supplements. |
| half_life | DERIVED | The calculation ln(2) × 806/54 = 10.3459 h differs from the source terminal mean ± SE of 25.0 ± 1.3 h. Provenance identifies a derived value, but targets.phase=terminal and summary=arithmetic_mean suggest an observed terminal mean. | Distinguish observed terminal half-life of 25 h from the calculated 10.35 h. Reproducing a derived value is a consistency check. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 denotes full systemic input, with no oral bioavailability measurement. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: The 25 h terminal estimate and 10.35 h fixture estimate require a modelling decision and resolution of the V definition and units. Numerical identity with a derived half-life cannot establish clinical validity.
- P2: The study reported doses of 2–16 mg as hydrochloride over 1 minute in male opioid users. Obtain evidence appropriate for the fixture’s 0.3 mg over 1 h, prior exposure and dose moiety.

**Sources and retrieval outcomes**
- [1](https://pmc.ncbi.nlm.nih.gov/articles/PMC3663890/) — retrieved. A CAPTCHA blocked the web view. Full NCBI PMC HTML was retrieved with curl.
- [2](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC3663890/fullTextXML) — failed. The API returned 500. PMC HTML provided the full text.

<a id="drug-carbamazepine"></a>

## carbamazepine — hold

The original label URL was unavailable. A second official ER label supported repeated-dose clearance of 80 mL/min and half-life of 12–17 h. Use in the single 200 mg scenario remained unsupported.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | The other ER label gives single-dose CL/F of 25 ± 5 and repeated-dose CL/F of 80 ± 30 mL/min. The stored 4.8 L/h = 80 × 60/1000 is the repeated-dose value. | Distinguish autoinduced steady state from a single dose, and identify the original source version and formulation. |
| volume | DERIVED | The one-compartment V/F of 100.4116 L was derived as 4.8 × 14.5/ln(2) using repeated-dose CL and a half-life midpoint. It was not independently measured. | Label the value as derived. Reassess the derivation after aligning single- or repeated-dose conditions. |
| half_life | FIXTURE_ASSUMPTION | The other ER label gives 35–40 h after a single dose and 12–17 h after repeated doses. The stored 14.5 h is the latter midpoint, unsupported as an observed mean after a first 200 mg dose. | Identify the scenario as autoinduced steady state or initial dosing, and review the target's summary label. |
| bioavailability | UNVERIFIED | The pk_parsed F=1 had no evidence for absolute bioavailability. Model F1=1 normalizes the CL/F and V/F representation and cannot establish complete absorption. | Leave measured F unverified and retain a separate field for the normalization F1. |

**Required actions**
- P1: Repeated-dose ER values were combined with a single 200 mg input, KA=1.2 and lag=.5. The label describes autoinduction-related differences in CL and half-life between single and repeated doses. Align dose history, formulation and absorption.
- P1: The half-life used to derive V was marked used_to_calibrate_cl_v=false. Record that dependence in the interpretation of validation.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=52f0f753-a70c-4572-a85c-97ea7a2601a9) — failed. Original URL inaccessible to the web tool.
- [2](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=c1876184-0323-4b06-b459-603b40c0c002) — retrieved. Full 2026 ER capsule label from a separate ANDA. Equivalence to the original product was unconfirmed.

<a id="drug-cda1"></a>

## cda1 — hold

The primary full text located the values. CL and V came from different dose groups and half-life was the midpoint of a range of geometric means. They could not be adopted as one population’s parameter set.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | Table 2 gave median CL .0014 mL/min/kg in the 1 mg/kg group, also seen in other groups. Conversion gives .0014 × 60/1000 × 70 = .00588 L/h. This is a group median. | Select clearance from the same group and type of summary statistic as volume. Preserve the weight normalization assumption. |
| volume | VERIFIED_VALUE_ONLY | Table 2 gives median Vd .070 L/kg in the 0.3 mg/kg group, or 4.9 L at 70 kg. Vd was .081 L/kg in the 1 mg/kg group used for CL. The selected CL and V were from different groups. | Review CL, V and terminal half-life as a matched group. Check the Methods for definitions of Vss and Vz. |
| half_life | FIXTURE_ASSUMPTION | The abstract gave group geometric means of 25.3–31.8 days. Stored 685.2 h = (25.3 + 31.8)/2 × 24, the midpoint across groups. Table 2 reports a different statistic, medians of 550–728 h. | Review the arithmetic_mean designation and select a matched group and summary statistic. |
| bioavailability | FIXTURE_ASSUMPTION | IV F=1 denotes full systemic input, with no oral bioavailability measurement. | Record F as defined by IV dosing and restrict its interpretation to that route. |

**Required actions**
- P1: CL at 1 mg/kg, V at .3 mg/kg and a midpoint of geometric means were combined. Passing model warnings cannot establish these values belong together. Align group, dose and summary statistic.
- P2: The original study used infusion; the fixture used a 100 mg bolus. Its observation window ended at 3938.4 h, not 72 h. Align infusion duration and dose group with the study and use independent observed data for validation.

**Sources and retrieval outcomes**
- [1](https://pmc.ncbi.nlm.nih.gov/articles/PMC2628753/) — retrieved. A CAPTCHA blocked the web view. The team retrieved full NCBI PMC HTML with curl and checked Table 2.
- [2](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:18502001&format=json&resultType=core) — retrieved. Primary abstract retrieved via API.
- [3](https://www.ebi.ac.uk/europepmc/webservices/rest/PMC2628753/fullTextXML) — failed. The API returned 500. PMC HTML provided the full text.

<a id="drug-cimetidine"></a>

## cimetidine — hold

A 200 mg IV/oral study in ulcer patients supported CL 495, Vss .8 and F near .6. Use at 100 mg in healthy subjects and use of Vss as a one-compartment V need separate assessment.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | In 6 gastric ulcer and 6 duodenal ulcer patients aged 28–64 years, a 200 mg IV/oral study reported plasma CL of 495 mL/min, or 29.7 L/h after multiplying by 60/1000. The older rounded pk_raw of 500 differs from the parsed value. | Distinguish the source's 495 from the legacy 500 and verify age and renal function. |
| volume | QUALIFIED | The primary abstract gives Vss around 80% of body weight. The approximation .8 L/kg × 70 kg = 56 L is traceable. This is Vss, distinct from terminal Vz and oral V/F. | Keep the limitation of adopting Vss as a one-compartment V and verify the source model in the full paper. |
| half_life | VERIFIED_VALUE_ONLY | The primary abstract and oral label support about 2 h. The study found a longer half-life with older age. The fixed SD of 1 h has no cited source. | Separate the approximate and age-dependent source values from fixture variability. |
| bioavailability | QUALIFIED | A 200 mg IV/oral study in 12 ulcer patients supports F near 60%. Fixed F at 100 mg in healthy adults remained unverified. The systemic CL/V and F1=.6 combination is algebraically consistent. | Match population, dose and meal conditions before adopting F. |

**Required actions**
- P1: The adult_healthy scenario reused CL, V and F from ulcer patients. Link dose and population to the source or add healthy-adult primary evidence.
- P2: Vss and CL imply about 1.31 h versus the label’s approximately 2 h. Assess volume definition and distribution kinetics separately from transcription accuracy; do not change CL/V solely to force agreement.

**Sources and retrieval outcomes**
- [1](https://pubmed.ncbi.nlm.nih.gov/7363531/) — retrieved. Original abstract retrieved. Full text was unavailable.
- [2](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=496e258d-a5fd-42da-9a86-73afc8be359b) — retrieved. The Pharmacokinetics section of the full oral label was checked.

<a id="drug-clarithromycin"></a>

## clarithromycin — hold

The fixture combined a review’s clearance range with V/F from an auto-inhibition model. The review abstract did not establish 58.1 as CL/F. Selection of midpoints for dose-dependent half-life and F remained unqualified.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | UNVERIFIED | The review abstract reports adult total body CL of 29.2–58.1 L/h. The primary study and definition for treating the upper bound 58.1 as CL/F were unidentified. Table 1 of the primary V study gives apparent baseline CL of 60 L/h with time-dependent auto-inhibition. | Identify the study behind 58.1 and whether it is systemic or apparent, then pair it with volume from the same model. |
| volume | QUALIFIED | Table 1 gives apparent V of 172 L (95% CI 145–198) in a model of 12 fasting healthy adults given 7 oral suspension doses of 500 mg every 12 h. V was jointly estimated with time-dependent CL. Compatibility with a different review’s upper CL bound was undocumented. | Assess use with the absorption and inhibition models, population and dose from the original study. |
| half_life | FIXTURE_ASSUMPTION | The immediate-release label reports 3–4 h at 250 mg every 12 h and 5–7 h at 500 mg every 8–12 h. The selected 5 h is the midpoint of 3–7 h across conditions. It does not establish an observed single-dose 100 mg mean. | Record dose and repeated-dose conditions separately and review the arithmetic_mean label. |
| bioavailability | FIXTURE_ASSUMPTION | The 250 mg tablet label gives absolute F around .50, and a review gives 52–55%. Stored .525 is the midpoint of the combined 50–55% range, with no single-study measurement or mean. The value_provenance field was missing. | Identify the primary study for each formulation and dose and document any conversion. Defer adopting F for a derived systemic parameter. |

**Required actions**
- P1: The unconfirmed CL basis and cross-study combination also leave systemic CL 30.5025 and V 90.3 unverified. Resolve the primary CL definition and source of F before adopting systemic values.
- P1: The fixture treats time-dependent auto-inhibition clearance as constant and averages a dose-dependent half-life. Specify whether the use requires the original model, including interaction and repeated-dose conditions, or a limited-purpose fixture.

**Sources and retrieval outcomes**
- [1](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=b1bdf526-4f16-4130-b614-4cb678f060d7) — retrieved. Complete 2021 immediate-release tablet label.
- [2](https://pubmed.ncbi.nlm.nih.gov/10589373/) — failed. Empty web view. The official API supplied the review abstract.
- [3](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:10589373&format=json&resultType=core) — retrieved. Review abstract retrieved as JSON, a secondary source.
- [4](https://journals.asm.org/doi/10.1128/aac.01193-08) — retrieved. Full original ASM article and Table 1.

## Interpretation and limitations

VERIFIED_VALUE_ONLY covers source magnitude and unit conversion. QUALIFIED indicates restrictions in conditions, definitions, population or approximation. DERIVED denotes a calculated value. FIXTURE_ASSUMPTION covers representative choices and conventions. CONTRADICTION flags inconsistent numbers, definitions or records. UNVERIFIED identifies a question the available sources did not resolve.

Targets such as AUC=dose/CL check internal consistency. They provide no independent literature AUC. Likewise, reproducing a half-life previously used to derive V gives no independent validation. The overall audit addresses shared fixture assumptions for IIV, residual error, KA and lag.
