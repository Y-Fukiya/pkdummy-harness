---
layout: page
title: "Historical drug audit, group C"
permalink: /en/research/2026-10-02-all-drug-audit/group-c/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/group-c.html
---

# Historical drug audit, group C

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

The October 2, 2026 review covered 12 drugs and 48 core parameters. It preserved the canonical data.

qualified_fixture limits use to a synthetic workflow with explicit sources and assumptions. Clinical qualification, expert approval and full model validation require additional evidence. A hold denotes unresolved conflicts in values, parameter basis, population or related details.

## Priority findings

- Omeprazole. The conversion of 624 mL/min gives 37.44 L/h. The stored 43.56 disagreed with the formula.
- Sildenafil. The 105 L is IV Vss. Its classification as V/F and the selection of F at 44% conflicted with the source.
- Motavizumab-YTE. The exact midpoint of 43–68 mL/day is 55.5. Stored 55 disagreed with its description as the midpoint.
- Tefibazumab. The source enrolled ESRD hemodialysis patients. The fixture used an adult_healthy scenario.
- Raltegravir. Model F=1 is a relative scale. It cannot support absolute F or conversion to systemic CL/V.
- Sufentanil. The 30 mcg sublingual dose, CL/F 108, half-life 13.4, F 53% and AUC .278 ng·h/mL matched the label. V and absorption parameters were synthetic assumptions.

## Findings by drug

<a id="drug-moclobemide"></a>

### moclobemide — qualified_fixture

Initial IV CL, Vss and half-life, and initial oral F, matched the primary abstract. A single parameter set cannot generalize across repeat-dose-dependent kinetics.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | source_5 reported first-dose IV CL of 39.4 L/h in 12 normal men. IV CL after repeated oral dosing was 29.1 L/h. | Retain the initial IV conditions, avoid extrapolation to repeated dosing or patients, and verify dosing, sampling and estimation in the full text. |
| volume | QUALIFIED | First-dose IV Vss from source_5 was 84.3 L, an absolute value for that study population. It was not normalized to 70 kg. Substituting it for one-compartment V adds an assumption. | Identify Vss explicitly and preserve its distinction from Vz and Vc. |
| half_life | VERIFIED_VALUE_ONLY | The first-dose IV elimination half-life was 1.60 h. The abstract’s 15% is a CV. The target’s SD=1 h came from the fixture. | Distinguish the CV from the fixture SD and document transfer of an initial IV half-life to an oral model. |
| bioavailability | QUALIFIED | Initial oral F was 0.56. The same study gave 0.86 at 1 week and 0.90 at 2 weeks. Distinguish the initial dose from the repeated 100 mg three-times-daily period. | Retain initial oral conditions. Evaluate a steady-state model separately. |

**Sources**
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/3665338/) — A challenge blocked ordinary PubMed HTML. NCBI efetch XML supplied the same PMID’s abstract. The full text was unavailable.
- P2: spec.meta.sources omitted the adopted source_5 and retained an older PK summary. Align the metadata sources and summary with canonical provenance.

<a id="drug-montelukast"></a>

### montelukast — qualified_fixture

Stored CL, Vss and half-life came from 7 mg IV in healthy older adults. F=.615 averages two group means, 61% in older and 62% in younger adults. It is a fixture midpoint.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | 30.8 mL/min × 60/1000 = 1.848 L/h. In source_1 this was systemic CL in 12 healthy older adults after 7 mg IV over 5 minutes. | Record the age group, IV route and 7 mg dose separately from the adult_healthy 100 mg oral scenario. |
| volume | QUALIFIED | The 9.7 L in source_1 is elderly IV Vss. The CL conditions match, but a one-compartment V was not measured. | Record the Vss definition and avoid adopting it solely on the basis of a terminal half-life comparison. |
| half_life | VERIFIED_VALUE_ONLY | Mean terminal IV half-life in healthy older adults was 6.7 h. Stored CL/Vss imply a one-compartment half-life of about 3.64 h. The discrepancy reflects compartment structure. | Examine the original multicompartment disposition when reproducing the terminal phase. |
| bioavailability | FIXTURE_ASSUMPTION | For 10 mg orally, mean F was 61% in older adults and 62% in a previously reported younger group. The midpoint .615 is neither a pooled estimate nor an individual's F. The abstract did not establish measurement of older-adult F after 7 days of repeat treatment. | Obtain the group-specific F and timing from the full text and identify .615 as a constructed value. |

**Sources**
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/9429741/) — A challenge blocked PubMed HTML. NCBI efetch XML supplied the abstract.
- P2: The abstract does not establish the F provenance claim of “10 mg orally after 7 days.” Record repeat-dose PK in younger subjects and the older-adult F comparison as distinct study conditions.
- P2: The one-compartment oral 100 mg scenario differs from the cited oral 10 mg/IV 7 mg study. Clinical validity at 100 mg remained unverified.

<a id="drug-motavizumab_medi_524"></a>

### motavizumab_medi_524 — qualified_fixture

Primary full text and Table 2 were retrieved. Midpoints across adult IV dose groups for the parent antibody motavizumab were selected. These do not give pediatric RSV prophylaxis parameters.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | FIXTURE_ASSUMPTION | For 165–326 mL/day, midpoint 245.5/1000/24 = .0102291667 L/h. This combines dose groups at 0.3, 3, 15 and 30 mg/kg and does not estimate a single group mean. | Keep dose-group values and identify the midpoint as a fixture selection with no measured or typical PopPK interpretation. |
| volume | FIXTURE_ASSUMPTION | The parent antibody Vss ranged from 5.2 to 9.5 L, giving midpoint 7.35 L. The original volume definition was Vss. | State both the cross-group midpoint and the substitution of Vss for one-compartment V. |
| half_life | FIXTURE_ASSUMPTION | The text gives 19–34 days. The midpoint of 26.5 days × 24 = 636 h. Table 2 gives 18.9, 22.3, 20.4 and 34.4 days by group. | Identify the rounded-range midpoint and retain its distinction from a measured mean or SD. |
| bioavailability | FIXTURE_ASSUMPTION | F=1 is the IV route convention in this single-dose adult IV study. It does not measure an absorption fraction of 100%. | Record an IV route definition. |

**Sources**
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/) — The web view required a challenge. The team retrieved 159038 bytes of PMC HTML with curl and checked Methods, Results and Table 2.
- P2: The study compared investigational antibodies in 31 healthy adults, 15 receiving the parent. It provides no fixed 100 mg, pediatric or IM parameter set. Require metadata for the antibody, adult population, single IV route and dose group.

<a id="drug-motavizumab_yte"></a>

### motavizumab_yte — hold

The original full text distinguishes the Fc variant from the parent. The documented midpoint of 43–68 disagrees with the chosen 55 mL/day.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | CONTRADICTION | The text reports 43–68 mL/day. Stored .0022916667 L/h corresponds to 55 mL/day, whereas the documented midpoint gives 55.5 mL/day = .0023125 L/h. Rounding or selection of 55 was unexplained. | Decide on an explicit choice or the exact midpoint and align the raw value, formula and normalized value. The audit preserved existing values. |
| volume | DERIVED | The stored 6.744599 L follows selected CL 55 mL/day × 85 days / ln(2) with unit conversion. This is one-compartment V constructed from terminal half-life and CL. The published Vss range was 4.6–8.3 L. | Resolve CL selection and retain the distinction between derived V and Vss. |
| half_life | FIXTURE_ASSUMPTION | The 70–100-day midpoint is 85 days × 24 = 2040 h. Table 2 reports group values of 69.5, 100.4, 84.3 and 73.2 days. | Record the use of 85 days to derive V and distinguish it from an observed mean. |
| bioavailability | FIXTURE_ASSUMPTION | F=1 defines the adult IV input. Transfer of adult YTE IV data to a parent antibody, other YTE antibodies or children is unsupported. | Identify the product down to the M252Y/S254T/T256E variant. |

**Sources**
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/) — Full PMC text retrieved with curl. Of 31 healthy adults, 16 received YTE and 15 received the parent at 0.3, 3, 15 or 30 mg/kg in a single IV dose.
- P1: The exact CL midpoint 55.5 differs from the adopted 55. Repair calculation provenance and assess downstream CL, V and AUC.
- P2: Half-life was used to derive V despite the statement that t_half did not calibrate CL/V. Distinguish calibration inputs from independent validation targets.

<a id="drug-omeprazole"></a>

### omeprazole — hold

The primary abstract gives CL of 624 mL/min. The stored conversion of 43.56 L/h was erroneous. Vss of 0.23 L/kg was supported, while the raw 0.4 L/kg and an older note conflicted.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | CONTRADICTION | In source_4, 8 young healthy subjects received 10 mg IV and a 20 mg buffered oral solution. Median systemic CL of 624 mL/min × 60/1000 gives 37.44 L/h, differing from stored 43.56 L/h. | Flag the arithmetic difference for correction and verify recalculated derived values, theta and AUC. |
| volume | QUALIFIED | In source_4 mean IV Vss was 0.23 ± 0.04 L/kg. At 70 kg, the calculation gives 16.1 L. pk_raw retained 0.4 L/kg and basis_note still said unresolved. | Link the older raw value and the newly adopted value to their sources. Identify 70 kg as a standardization assumption. |
| half_life | FIXTURE_ASSUMPTION | The label in source_2 gives 0.5–1 h in healthy subjects. The .75 h midpoint differs in meaning from the IV and oral medians of 35 and 39 minutes in source_4. | Keep label ranges and primary medians distinct. A midpoint is not an observed arithmetic mean. |
| bioavailability | FIXTURE_ASSUMPTION | The fixture selected .35 from the delayed-release 20–40 mg label’s F estimate of about 30–40%. The label describes nonlinear AUC above 40 mg due to first-pass saturation. Constant F at 100 mg was unvalidated. | Exclude the 100 mg scenario from clinical use or obtain independent evidence for that dose and formulation. |

**Sources**
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/2315973/) — The PubMed abstract was retrieved. Full text was unavailable.
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=d8b466e0-a35e-4fba-9d43-4e6c0122e7ad) — Complete DailyMed repackaged delayed-release capsule label, updated January 12, 2011.
- P1: The CL conversion disagrees with its raw input and formula, affecting theta and AUC. Trace and correct the origin of 43.56.
- P1: Applying F of 30–40% to 100 mg ignores the label’s nonlinearity above 40 mg. Dose-matched inputs are required for clinical concentration or AUC predictions.

<a id="drug-raltegravir"></a>

### raltegravir — hold

Two-compartment PopPK Table 2 supported CL/F of 60.2. F=1 was a relative scale but was used to generate systemic values. V combined this CL/F with half-life from another study.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | Table 2 in source_1 gives CL/F=60.2 L/h (SE 44.3%) from a two-compartment model in HIV-positive and healthy subjects. The provenance exact_quote covers half-life, not CL. | Cite Table 2 for CL/F and distinguish it from systemic CL. |
| volume | DERIVED | Calculated V/F is 677.431883 L = 60.2 × 7.8/ln(2). This differs from the primary two-compartment V1/F of 223 L and V2/F of 113 L. The 7.8 h half-life comes from another healthy-subject study. | Record a synthetic one-compartment V/F, with no measured Vss, Vz or Vc claim. |
| half_life | QUALIFIED | PMC3165315 (source_2) gives plasma geometric mean half-life of 7.8 h (95% CI 5.5–11.3) in 6 healthy men after one oral 400 mg dose. The target labels it an arithmetic mean. | Preserve the GM and 95% CI. A CI is not an individual range or SD. |
| bioavailability | CONTRADICTION | Table 2 in source_1 fixes reference-group F at 1 as a relative scale. It does not show measured absolute F=1. Stored bioavailability_frac=1 cannot support a systemic CL or V conversion. | Leave absolute F unresolved and retain F1=1 only as the apparent-parameter convention. |

**Sources**
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC3370715/) — A challenge blocked the web view. Full PMC HTML retrieved with curl allowed direct review of Methods, Results and tables.
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC3165315/) — A challenge blocked the web view. Full PMC HTML retrieved with curl allowed direct review of Methods, Results and tables.
- P1: Systemic values derived by interpreting relative F=1 as absolute F lacked support. Hold these values and record absolute F separately from model-relative F.
- P2: Geometric mean half-life was labelled arithmetic_mean and the CL quotation referred to a different value. Correct the statistic, locator and quotation.

<a id="drug-sildenafil"></a>

### sildenafil — hold

The evidence did not support treating V=105 L as V/F or storing 44% in place of a mean F of 41%. source_2 studied onset of erectile-dysfunction treatment effect and did not directly estimate the PK parameters.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | CONTRADICTION | The 18.1951 L/h derives from 105 × ln(2)/4 in a one-compartment model. The premise that 105 L is V/F is wrong. Additional primary Table 1 gives IV CL of 40.8 L/h. The derived number is unqualified as either measured CL/F or systemic CL. | Reassess the relation among systemic CL, Vss and terminal half-life. Distinguish measured CL/F. |
| volume | CONTRADICTION | FDA source_3 identifies 105 L as Vss. Additional primary study PMC1874258 explicitly describes IV estimation in the Methods and Table 1. The word apparent in prose cannot on its own establish V/F. | Reclassify the 105 L as systemic IV Vss and assess the effects on F corrections, theta and derived values. |
| half_life | QUALIFIED | DailyMed source_1 gives a terminal half-life near 4 h. source_2 concerns duration of efficacy and cites earlier PK summaries; it supplies no new PK estimate. | Distinguish the approximate label value from original estimates such as harmonic means. It cannot independently justify deriving CL from Vss. |
| bioavailability | CONTRADICTION | The label in source_1 gives mean absolute F of 41% (range 25–63%). Stored .44 is the range midpoint, differing from both the raw 41% and the 41% in primary Table 1. Its derivation was undocumented. | Retain mean and range, and correct the classification of 44% as a measured mean. |

**Sources**
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=7086e222-0f2b-4c02-84c0-4f8635c90993) — Retrieved DailyMed and the full 2007 FDA label PDF. The FDA document is prescribing information.
- [retrieved](https://www.accessdata.fda.gov/drugsatfda_docs/label/2007/020895s027lbl.pdf) — Retrieved DailyMed and the full 2007 FDA label PDF. The FDA document is prescribing information.
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC1874258/) — Full PMC HTML retrieved with curl. Additional primary study PMC1874258 reports a 50 mg IV/oral crossover in 12 healthy men and a 100 mg food study in 34 participants.
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC1874251/) — Full PMC HTML retrieved with curl. Additional primary study PMC1874258 reports a 50 mg IV/oral crossover in 12 healthy men and a 100 mg food study in 34 participants.
- [failed](https://labeling.pfizer.com/ShowLabeling.aspx?id=14610) — Redirected to Pfizer Error.htm. Excluded as evidence.
- P1: Systemic IV Vss 105 L was classified as V/F and multiplied by F to obtain systemic V 46.2 L. Reassess volume basis, derived clearance, theta and F application together.
- P1: Stored .44 had no provenance as a replacement for the source mean F=.41. Preserve the distinction between mean and range midpoint.
- P2: source_3 was labelled FDA clinical review and given an untraceable exact_quote. Correct the document type to label and provide the precise locator.

<a id="drug-sufentanil"></a>

### sufentanil — qualified_fixture

The fixture correctly identified 30 mcg sublingually. The DSUVIA label supported CL/F 108 L/h, half-life 13.4 h, F 53% and AUC0-inf .278 ng·h/mL.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | VERIFIED_VALUE_ONLY | The DSUVIA label gives mean apparent plasma CL of 108 L/h after a single sublingual dose. The CL/F convention F1=1 is consistent. It cannot be transferred to swallowed oral dosing. | Obtain source-population details from the primary PK study. A label mean does not define the distribution across subjects. |
| volume | DERIVED | Derived V is 2087.868 L = 108 × 13.4/ln(2). The label did not report this as an observed Vd. It produces the specified terminal slope in a one-compartment model. | Mark V as derived and exclude agreement with the input half-life from independent validation. |
| half_life | VERIFIED_VALUE_ONLY | The label gives 13.4 h as mean terminal half-life after a single dose. Repeated dosing, IV half-life and duration of action have different meanings. | Align targets.used_to_calibrate_cl_v=false with the documented use of half-life to derive V. |
| bioavailability | QUALIFIED | Absolute F near 53% for 30 mcg sublingual was relative to 30 mcg IV over 1 minute. Swallowed oral dosing gives 9%. | Preserve the SL and GI oral distinction. F1=1 in an apparent model does not imply 100% absolute F. |

**Sources**
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=8b580f3d-e3b5-4086-b093-87a980631147) — Full DailyMed label, revised December 2025, section 12.3.
- P2: targets.auc uses the label value, while downstream notes describe a nonindependent dose/CL calculation. Reconcile the narrative with the source record.
- P2: spec_pk1_oral and the template name refer to a generic extravascular model. The actual route is sublingual, and DSUVIA-specific KA/ALAG were unverified. Preserve the route in outputs and label the absorption assumptions.

<a id="drug-tefibazumab"></a>

### tefibazumab — hold

The values match the primary summary for 8 patients with ESRD on hemodialysis, receiving 10 or 20 mg/kg IV. Clinical use of these values in an adult_healthy 100 mg single-dose scenario remained on hold.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | source_1’s abstract gives mean 12 mL/h = .012 L/h. This approximates group CL of 12.65 and 11.80 mL/h in Table 1, for 2 dialysis groups of 4 patients each. | Retain ESRD, hemodialysis and the 10–20 mg/kg 30-minute IV infusion conditions. |
| volume | QUALIFIED | Mean 7.3 L in the abstract summarizes group values of 7.43 and 7.11 L from Table 1. The NCA methods refer to V without establishing Vss. | Verify the volume definition in the original analysis before labelling Vss or Vc. |
| half_life | FIXTURE_ASSUMPTION | The abstract’s 17–18 days gives a midpoint of 17.5 × 24 = 420 h. Table 1 gives 439.35 and 416.69 h. Neither observed group mean was 420 h. | Identify the range midpoint. An observed mean or SD-based target requires corresponding evidence. |
| bioavailability | FIXTURE_ASSUMPTION | F=1 defines IV input. Extravascular bioavailability was not measured. | Record the IV route convention. |

**Sources**
- [retrieved](https://pmc.ncbi.nlm.nih.gov/articles/PMC1610062/) — PMC full text retrieved with curl (119044 bytes). Methods, Abstract and Table 1 checked.
- P1: The source enrolled patients receiving hemodialysis for ESRD. The target specified adult_healthy. Commentary on similarity to another healthy group does not prove identical conditions. Correct the population and obtain a complete healthy-adult parameter set if needed.
- P2: The fixed 100 mg dose differs from the source’s 10 or 20 mg/kg infused over 30 minutes. It cannot represent generic antibody dosing. Record the investigational product, study population, dose and infusion duration.

<a id="drug-tizanidine"></a>

### tizanidine — qualified_fixture

The label supported Vss, F and half-life. The 46.5795 L/h CL combined IV Vss and an oral half-life. Its use as clinical clearance remained unverified.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | DERIVED | 2.4 L/kg × 70 kg × ln(2)/2.5 h = 46.57949 L/h. The label did not report this as systemic CL. IV Vss and an oral terminal half-life do not identify that clearance. | Obtain primary CL from matched conditions before clinical use. |
| volume | QUALIFIED | Mean healthy-adult IV Vss was 2.4 L/kg (CV 21%), or 168 L at 70 kg. It is not V/F. | Distinguish Vss from terminal volume. |
| half_life | VERIFIED_VALUE_ONLY | Metabolism and Excretion gives approximately 2.5 h (CV 33%). A separate fasted 8 mg formulation comparison also gives about 2 h. | Specify formulation and feeding, identify target SD of 1 h as a fixture choice, and document the use of half-life to derive CL. |
| bioavailability | QUALIFIED | Absolute oral F was about 40% (CV 24%). Tablet and capsule were bioequivalent only while fasting. Food and sprinkling capsule contents altered absorption. | Require formulation and feeding status. The 100 mg scenario exceeded the studied 1–20 mg linearity range. |

**Sources**
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=043d9e51-bfa2-4add-9058-5ece332f7e99) — Full DailyMed label updated May 5, 2025 and revised December 2020.
- P2: Clearances derived from Vss and half-life reproduce that half-life by construction. Mark CL as fixture_derived and keep it separate from clinical estimation.
- P2: A 100 mg dose exceeds the label’s tested 1–20 mg linearity range. Mark it as unverified and exclude clinical use.

<a id="drug-triazolam"></a>

### triazolam — qualified_fixture

The primary study supported CL/F of 31.56 L/h and a separate primary abstract supported 44% F. V combined this CL/F with a half-life midpoint from another source. Clinical extrapolation to 100 mg was unsupported.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | Source_3, PMID 3567010, studied 54 healthy young men after 0.5 mg orally. Mean oral CL was 526 ± 38 mL/min (mean ± SEM), or 31.56 L/h after multiplication by 60/1000. | Retain SEM separately from SD. This is absolute CL/F in a population with mean weight 77 kg, without 70 kg normalization. |
| volume | DERIVED | 159.3601 L = 31.56 × 3.5/ln(2). This one-compartment V/F combines a label half-life midpoint and CL/F from another study. | Record a cross-study derived volume and the dependence of the half-life check. |
| half_life | FIXTURE_ASSUMPTION | The midpoint of 1.5–5.5 h is 3.5 h. The primary clearance study gives mean half-life of 2.6 h. | Keep the midpoint distinct from the observed arithmetic mean. |
| bioavailability | QUALIFIED | No value_provenance entry supported stored .44. A separate primary abstract, PMID 7593708, reports mean F of 44% in 12 men after a 0.25 mg commercial oral tablet versus IV. The clearance study used 0.5 mg. | Add the source_id and study conditions, distinguishing absolute F from F1=1 in the CL/F model. |

**Sources**
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/3567010/) — PubMed abstract and full DailyMed label retrieved. Ordinary PMC access to source_3 required a challenge.
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ce6ddb53-89ca-4edf-a519-553d34ce7938) — PubMed abstract and full DailyMed label retrieved. Ordinary PMC access to source_3 required a challenge.
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/7593708/) — The additional primary abstract was retrieved via NCBI efetch XML.
- P2: The 44% F had no source mapping, and systemic values multiplied by F from a different study. Review the additional primary source and limit cross-study systemic conversion.
- P2: The fixture’s 100 mg is 200 times the clearance study’s 0.5 mg. Keep this as a synthetic test condition pending correction of the clinical dose context.

<a id="drug-verapamil"></a>

### verapamil — qualified_fixture

The original IV/oral study in 6 subjects supported CL, Vd(area) and F. The 5.1 h half-life is a separate label range midpoint. The two-compartment study’s terminal half-life was 4.21 h.

| Parameter | Verdict | Evidence and limitations | Required action |
|---|---|---|---|
| clearance | QUALIFIED | In source_3, 6 healthy subjects received 10 mg IV. Mean systemic body CL 500.64 mL/min × 60/1000 = 30.0384 L/h in a two-compartment model. | Do not combine this with enantiomer-specific repeated-dose clearance. |
| volume | QUALIFIED | IV Vd(area) 2.51 L/kg × 70 kg = 175.7 L. The original phrase apparent volume refers to an area-method volume, without oral F in its definition. | Retain Vd(area)/Vz as the volume type. Vss and Vc have different definitions. |
| half_life | FIXTURE_ASSUMPTION | The selected 5.1 h is the midpoint of mean half-lives of 2.8–7.4 h from single-dose studies in the label. Mean IV terminal half-life in source_3 was 4.21 h. | Identify 5.1 h as a fixture midpoint. |
| bioavailability | QUALIFIED | A 120 mg oral/10 mg IV comparison in 6 subjects gave mean F of 22.47% = .2247. These single-dose results do not establish repeated-dose or extended-release F. | Check the oral formulation in the full text. The abstract does not identify it as immediate release. |

**Sources**
- [retrieved](https://pubmed.ncbi.nlm.nih.gov/432439/) — A challenge blocked PubMed HTML. Its abstract was retrieved via NCBI efetch XML.
- [retrieved](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=c9d71191-b32a-44f9-bc5a-283a06884c82) — Complete DailyMed label retrieved.
- P2: The abstract does not establish immediate_release_oral for F, and spec.meta.sources omitted primary source_3. Verify the formulation in the full article and add the adopted primary study to the metadata.

## Retrieval methods and limitations

Reviewers used full DailyMed/FDA labels, public PMC HTML via curl, and NCBI efetch XML for abstracts when ordinary PubMed pages presented a challenge. Search snippets alone were insufficient. Access to the primary studies for moclobemide, montelukast, verapamil and omeprazole, and the additional triazolam F study, was limited to their abstracts. Formulations and estimation methods that the abstracts did not describe remained unconfirmed.

The consolidated report covers shared simulated IIV, residual error and SD, unverified KA/ALAG, and the clinical relevance of doses and sampling windows. Arithmetic consistency does not establish clinical validity.
