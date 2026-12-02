---
layout: page
title: "Historical drug audit, group B"
permalink: /en/research/2026-10-02-all-drug-audit/group-b/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/group-b.html
---

# Historical drug audit, group B

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

On October 2, 2026, the team compared 48 parameters across 12 drugs with official sources or original studies. Existing checked flags did not count as evidence. The canonical PK files were left intact.

`qualified_fixture` describes a workflow test with documented limitations. Clinical validation, prescribing recommendations and expert sign-off were outside the scope of this status.

## Priority findings

- Inulin. The study’s Vss was 11.00 L/70 kg. The stored 13 L was misattributed to that study. Its Discussion cites earlier literature for the general estimate.
- Ethinylestradiol. PK values for a combination tablet containing 0.02 mg EE were used in a single-dose 100 mg scenario. Attribution of the 16.5–17.6 h half-life was also inconsistent.
- Erythromycin. The original study administered 125 mg intravenously over 30 minutes. The audited specification used 1 hour.
- Mefenamic acid. The 2024 FDA label gives CL as 21.13, while the cited DailyMed version gives 21.23. The discrepancy requires identifying the source version.
- Mexiletine. The Vd range of 5–9 came from a review. DailyMed had been cited, and the V/F basis was unconfirmed.
- Efavirenz. A CL/F estimate from a repeated-dose HIV PopPK model was transferred to a healthy single-dose fixture. The original V/F of 237 L differed from the stored 1163.1 L.

## Findings by drug

<a id="drug-dapagliflozin"></a>

### dapagliflozin — qualified_fixture

IV CL and Vss matched the FDA review. Together they did not reproduce the oral terminal half-life. The rounding of F needed documentation.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 12.42 L/h (systemic) | VERIFIED_VALUE_ONLY | In Table 24, seven fasting healthy subjects received 10 mg orally and an 80 µg IV microdose. Geometric mean systemic CL was 207 mL/min, or 12.42 L/h. | Keep the geometric mean, CV of 23% and IV microdose conditions. |
| volume | 118 L (systemic Vss) | QUALIFIED | Table 24 reports arithmetic mean IV Vss of 118 L (SD 31.6). Vss is distinct from Vc and Vz. Using it as one-compartment V does not establish terminal-phase agreement. | Identify the volume as Vss and document the terminal-phase limitation. |
| half_life | 12.9 h | QUALIFIED | Table 1 gives a mean of 12.9 h (SD 5.54). The CL, V and F in Table 24 came from a different summary, with oral and IV half-lives of 13.7 and 12.2 h. | Keep the tables distinct. The 6.59 h calculated as ln(2) × 118/12.42 reflects the one-compartment assumptions. |
| bioavailability | 0.78 | QUALIFIED | Table 24 gives geometric mean absolute F of 77.8%, or 0.778. The text also gives 78%, which supports a rounded value of 0.78. The archived formula 77.8/100 omits that rounding. | Record the source percentage, conversion and rounding separately. |

**Sources and retrieval status**

- [retrieved] [https://www.accessdata.fda.gov/drugsatfda_docs/nda/2014/202293Orig1s000ClinPharmR.pdf](https://www.accessdata.fda.gov/drugsatfda_docs/nda/2014/202293Orig1s000ClinPharmR.pdf) — The full 128-page FDA review and Tables 1 and 24 were retrieved. The inventory used full_label as a category for this regulatory review.

<a id="drug-efavirenz"></a>

### efavirenz — hold

The original study supported the CL/F value. The fixture applied clearance from a repeated-dose HIV model to a single-dose healthy population. V/F and ka also differed from the study.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 13.9 L/h (CL/F) | QUALIFIED | The population PK study included 89 White HIV patients receiving 600 mg/day. CL/F of 13.9 was estimated for the reference genotype with V/F fixed at 237 L/70 kg and KA fixed at 0.3/h. The study did not establish CL for a healthy adult given 100 mg once. | Preserve the patient population, steady state, CYP2B6 reference genotype and fixed parameters. |
| volume | 1163.1007419646824 L (V/F) | DERIVED | 13.9 × 58/ln(2) reproduces the recorded value, combining single-dose half-life with repeated-dose clearance. The source study fixed V/F at 237 L/70 kg. | Distinguish the derived fixture volume from the original model and reassess compatibility. |
| half_life | 58 h (stored range 52–76 h) | FIXTURE_ASSUMPTION | DailyMed distinguishes the single-dose range of 52–76 h from 40–55 h after repeated doses and autoinduction. The selected 58 h is within the single-dose range, away from its midpoint. | Document the selection and distinguish it from the repeated-dose CL/F conditions. |
| bioavailability | null; spec F1=1 | FIXTURE_ASSUMPTION | The audit found no stored numerical absolute F. F1=1 is a scaling convention for apparent CL/F and V/F. | Leave absolute F unknown and identify model F1 separately. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358) — The then-current DailyMed label was retrieved in full.
- [retrieved] [https://pubmed.ncbi.nlm.nih.gov/40851704/](https://pubmed.ncbi.nlm.nih.gov/40851704/) — The PubMed abstract was retrieved.
- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC12370162/](https://pmc.ncbi.nlm.nih.gov/articles/PMC12370162/) — The web view required a CAPTCHA. The team retrieved the full article HTML over HTTPS using curl and checked the Methods, Results and Discussion.

<a id="drug-erythromycin"></a>

### erythromycin — hold

CL and half-life matched the healthy group in the original study. V was derived. The study used a 30-minute infusion and the specification used 1 hour.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 0.53 L/h/kg → 37.1 L/h at 70 kg | VERIFIED_VALUE_ONLY | Table 2 gives total systemic CL of 0.53 ± 0.13 L/h/kg in 12 healthy subjects after 125 mg IV, calculated by Dose/AUC. Multiplication by 70 kg reproduces the fixture value. | Document the linear 70 kg conversion and distinguish the healthy group from the ESRD group (CL 0.35 L/h/kg). |
| volume | 1.7586452548436462 L/kg → 123.10516783905524 L | DERIVED | The fixture calculates V as 37.1 × 2.3/ln(2). The study reported Vss of 0.74 ± 0.19 L/kg. Multiplying group mean CL and mean half-life does not yield the mean individual V. | Record derived one-compartment V and observed Vss separately. |
| half_life | 2.3 h | VERIFIED_VALUE_ONLY | Table 2 reports a healthy-group terminal half-life of 2.30 ± 1.03 h from terminal regression. The fixture used this result to derive V. | Treat subsequent half-life agreement as a consistency check. |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION | IV F=1 defines systemic input from the IV dose. The study also examined 250 mg orally, with its own oral F. | Record F as defined by the IV route. |

**Sources and retrieval status**

- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/](https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/) — The web view required a CAPTCHA. The same PMC full text was retrieved over HTTPS with curl. The team checked Table 2 and the Methods.

<a id="drug-ethinylestradiol"></a>

### ethinylestradiol — hold

PK from a dosing cycle with a combination product was transferred to a single-agent 100 mg scenario. The source attribution for the half-life range and the primary evidence for absolute F were inadequate.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 25.7 L/h (CL/F) | QUALIFIED | Table I gives CL/F of 25.7 (SD 9.1) for 0.02 mg ethinylestradiol combined with desogestrel on day 1 of cycle 3. This was a combination-treatment cycle. | Retain combination components, sex, cycle and 0.02 mg condition. |
| volume | 632.1673264919305 L (V/F) | DERIVED | 25.7 × 17.05/ln(2) reproduces the calculated value. The audit could not establish the range used for 17.05 h or a measured V/F of this size. | Defer adoption until the half-life source is resolved. |
| half_life | 17.05 h, stored 16.5–17.6 h range | CONTRADICTION | Table I reports 16.5 h on day 1, 23.9 h on day 21 and 18.8/18.9 h on day 24. The retrieved text did not contain 17.6 h or the attributed 16.5–17.6 h range. | Identify the source of the range and keep statistics from different cycles separate. |
| bioavailability | 0.43 (midpoint of 0.38–0.48) | FIXTURE_ASSUMPTION | The 38–48% range in source_2 summarizes other literature. The combination-tablet trial did not measure absolute F. The 93%/99% reported in source_1 are relative availability results. The fixture used the midpoint 0.43. | Distinguish absolute and relative F and retrieve the underlying IV comparison. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686) — The full DailyMed combination-tablet kit label was retrieved.
- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC4285808/](https://pmc.ncbi.nlm.nih.gov/articles/PMC4285808/) — The original PMC article was retrieved in full. For the range of absolute F it cited earlier work and did not measure that range itself.

<a id="drug-felodipine"></a>

### felodipine — hold

The fixture combined the upper bound for blood clearance with V and terminal half-life from a review. The official label differed in plasma clearance and formulation-specific half-life. Extrapolation to 100 mg had not been validated.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 90 L/h (1.5 L/min upper bound) | QUALIFIED | The review abstract gives total blood CL of 1–1.5 L/min and the fixture used the upper bound × 60. An official label gives plasma CL of about 0.8 L/min in healthy young adults. Blood and plasma values refer to different matrices. | Review a primary study using the intended matrix before transferring CL to a plasma model. |
| volume | 10 L/kg → 700 L at 70 kg | QUALIFIED | The review and official label support approximately 10 L/kg. The label calls it apparent volume without defining Vss, Vz or Vc. | Verify the volume definition and concentration matrix in the primary study. |
| half_life | 24.5 h (24–25 midpoint) | FIXTURE_ASSUMPTION | The review gives about 25 h. The historical 24.5 h is a midpoint across review summaries. The official label describes three IV phases and 11–16 h for the immediate-release terminal phase. | Resolve the formulation, sampling duration and terminal phase in the primary study. |
| bioavailability | 0.15 | QUALIFIED | The review gives approximately 15% for 5–40 mg orally. A separate official extended-release label gives about 20%. | Identify the study behind 15% and avoid extrapolation to the historical 100 mg fixture. |

**Sources and retrieval status**

- [failed] [https://pubmed.ncbi.nlm.nih.gov/1782737/](https://pubmed.ncbi.nlm.nih.gov/1782737/) — A CAPTCHA blocked the PubMed page. The abstract in search results was insufficient for verification on its own.
- [retrieved] [https://pubmed.ncbi.nlm.nih.gov/3327676/](https://pubmed.ncbi.nlm.nih.gov/3327676/) — A review abstract was retrieved from PubMed. Primary-study evidence remained to be checked.
- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a) — The official extended-release product label was retrieved in full.
- [failed] [https://pubmed.ncbi.nlm.nih.gov/3593901/](https://pubmed.ncbi.nlm.nih.gov/3593901/) — A candidate primary study was identified, but the abstract or full text could not be retrieved.

<a id="drug-fluconazole"></a>

### fluconazole — qualified_fixture

The label at the original setid was unavailable. A different official label supported the values. V was derived, and use of the values together for a 200 mg IV regimen from a single study remained unverified.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 0.23 mL/min/kg → 0.966 L/h at 70 kg | QUALIFIED | An alternative official label gives adult body clearance of 0.23 mL/min/kg, yielding 0.966 L/h at 70 kg. The original cited version and the study-specific route and sampling conditions remained unresolved. | Retrieve the original version or explicitly cite the replacement set ID and version. |
| volume | 41.80930228496216 L | DERIVED | 0.966 × 30/ln(2) reproduces the calculated volume. The label describes distribution approximating total body water and gives no directly observed value of 41.8093 L. | Label this as a derived volume. |
| half_life | 30 h | QUALIFIED | The alternative label gives about 30 h (20–50 h) after oral dosing in fasting healthy subjects. It describes similar IV and oral PK but does not establish this estimate for the fixture's 200 mg one-hour infusion. | Retain the oral origin and range and obtain the primary IV study. |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION | F=1 for the IV dose defines its route of input. The alternative label reports oral F above 90%. | Identify the IV value as route-defined. |

**Sources and retrieval status**

- [failed] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f6e44764-c652-4926-b081-9111c82c7957](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f6e44764-c652-4926-b081-9111c82c7957) — The web request failed, and curl returned the DailyMed homepage in place of the target label.
- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=4d7cf836-d115-456c-a636-6f05eae043cd](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=4d7cf836-d115-456c-a636-6f05eae043cd) — The complete official tablet label from another manufacturer contained IV and oral PK summaries.

<a id="drug-fluvoxamine"></a>

### fluvoxamine — hold

The source supported F of 53% and V of about 25 L/kg. Whether V meant V/F and whether the 9–28 h range represented single-dose conditions remained unconfirmed, affecting the derived CL.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 65.56797653945428 L/h (claimed CL/F) | DERIVED | 25 × 70 × ln(2)/18.5 yields the stored CL. The basis of V and the dose/population underlying 18.5 h were unconfirmed. | Confirm the volume definition and single-dose half-life in a common study. |
| volume | 25 L/kg → 1750 L at 70 kg (claimed V/F) | QUALIFIED | The source describes mean apparent volume of about 25 L/kg without explicitly identifying V/F. The term alone does not establish the division by F or the conversion to 927.5 L. | Review the original route and formula before assigning a confirmed basis. |
| half_life | 18.5 h (9–28 midpoint) | FIXTURE_ASSUMPTION | The label gives 15.6 h in young healthy subjects receiving 100 mg/day repeatedly, with other estimates by age and dose. The adopted 18.5 h is a midpoint from a broader summary. | Distinguish single and repeated doses and age groups, and identify each endpoint of the 9–28 h range. |
| bioavailability | 0.53; spec F1=1 | VERIFIED_VALUE_ONLY | The source reports absolute tablet F of 53%, yielding 0.53. F1=1 is a convention for apparent parameters. The basis of V/F remained unresolved. | Keep observed F distinct from model F1. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae) — The full official DailyMed tablet label was retrieved. Other secondary sites were excluded from value verification.

<a id="drug-inulin"></a>

### inulin — hold

The 13 L in the Discussion refers to an estimate from earlier literature. The study’s measured Vss in healthy subjects was 11.00 L/70 kg. The stored value had been attributed to the wrong source.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 5.61 L/h (93.5 mL/min at 70 kg) | QUALIFIED | The six-point log-trapezoid method gave systemic CL of 93.5 mL/min/70 kg (5.61 L/h). The primary tri-exponential fit gave 96.1 mL/min/70 kg. Sixteen healthy men received 5 g IV over 1 minute. The historical fixture used 100 mg. | Identify the six-point method separately from the primary analysis. |
| volume | 13 L (claimed study Vss) | CONTRADICTION | The study's healthy-group Vss was 11.00 L/70 kg (SD 1.21). The Discussion cites 13 L/70 kg from earlier literature. Attributing 13 L to the measured Vss of this group was incorrect. | Correct the attribution and review Vss in the source units before changing a canonical value. |
| half_life | 1.6062234130622617 h | DERIVED | ln(2) × 13/5.61 reproduces the calculated half-life but uses the misattributed volume. The source study used a three-exponential model. | Identify this as a constructed one-compartment half-life, separate from clinical terminal half-life. |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION | IV input defines F=1. The study's 98% urinary recovery measures a different quantity. | Record the IV route definition. |

**Sources and retrieval status**

- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/](https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/) — The web view required a CAPTCHA. The full original paper was retrieved over HTTPS with curl. The team directly checked the Abstract, Methods and Discussion.

<a id="drug-itraconazole"></a>

### itraconazole — qualified_fixture

The label supported the CL and oral F values. Treating V >700 L as exactly 700 L, selecting a midpoint of 22 h, and linearizing the kinetics with one compartment were fixture assumptions.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 16.68 L/h systemic | VERIFIED_VALUE_ONLY | The source reports mean total plasma CL of 278 mL/min after IV dosing, yielding 16.68 L/h. It also describes saturable, dose-dependent metabolism. | Preserve the dose and single-dose conditions, and avoid extrapolating constant clearance to higher or repeated doses. |
| volume | 700 L from >700 L | FIXTURE_ASSUMPTION | The source reports apparent volume greater than 700 L. Adopting exactly 700 L uses the bound and loses the inequality. The source does not distinguish Vss, Vz and Vc. | Keep the original inequality, record the fixture assumption and review the not_applicable limitation classification. |
| half_life | 22 h from single-dose 16–28 h | FIXTURE_ASSUMPTION | The label gives 16–28 h after a single dose and 34–42 h after repeated doses. The 22 h fixture target is the single-dose midpoint. CL/V gives about 29.09 h. | Preserve the range and midpoint assumption and qualify any terminal-phase comparison. |
| bioavailability | 0.55 | QUALIFIED | Observed absolute availability of capsules is approximately 55%. Absorption is highest after food and falls with reduced gastric acidity. At the same dose, solution gives different exposure. The label alone did not establish meal conditions for the 55% estimate. | Retain the capsule formulation and verify the food conditions in the primary study. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=b1274d78-1096-4ae3-8299-a2e94eaa0ea5](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=b1274d78-1096-4ae3-8299-a2e94eaa0ea5) — The DailyMed label for the 100 mg capsule was retrieved in full.

<a id="drug-mefenamic_acid"></a>

### mefenamic_acid — hold

The 2024 FDA label supported 21.13 L/h, while the then-current cited DailyMed text gave 21.23. The mapping of the stored value to its source version required correction.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 21.13 L/h (oral CL/F) | CONTRADICTION | Table 1 in source_1 gives 21.23 L/h, differing from its attributed quote of 21.13. Table 1 of the 2024 FDA label supports 21.13. Both describe oral clearance. | Align the source ID, label version and quote, and retain the discrepancy. |
| volume | 1.06 L/kg → 74.2 L at 70 kg | QUALIFIED | Both sources give Vz/F of 1.06 L/kg and the 70 kg conversion agrees. The distribution text describes 500 mg orally. The historical fixture used 100 mg. Vz/F and Vss differ. | Keep the 500 mg context and Vz/F definition and qualify extrapolation to the historical dose. |
| half_life | 3 h from 2–4 h | FIXTURE_ASSUMPTION | Both labels give a 2–4 h range. The fixture selected the 3 h midpoint. These bounds do not describe an individual's distribution or supply a measured mean or SD. | Record a midpoint assumption separately from an arithmetic mean. |
| bioavailability | null; spec F1=1 | QUALIFIED | The FDA label says availability of the capsule relative to IV administration or oral solution has not been studied. F1=1 sets the scale of the apparent parameters. | Keep absolute F unknown. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d0291319-ab3e-20c8-e053-2a95a90afabb](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d0291319-ab3e-20c8-e053-2a95a90afabb) — The DailyMed text was retrieved and the oral CL of 21.23 confirmed directly.
- [retrieved] [https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf](https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf) — The full 2024 FDA label PDF was retrieved and the value of 21.13 was confirmed in Table 1.

<a id="drug-metoprolol"></a>

### metoprolol — hold

The original abstract supported IV CL of 48 L/h. The label cited for V and use of a Cmax ratio to establish F remained problematic.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 48 L/h systemic | VERIFIED_VALUE_ONLY | The publisher's summary of the primary study gives CL of 0.8 ± 0.1 L/min in healthy subjects after 20 mg IV tartrate, yielding 48 L/h. CL was 1.0 L/min in the renal impairment group. | Record the IV dose and identify evidence available only from the summary. |
| volume | 346.2468098133512 L | DERIVED | 48 × 5/ln(2) reproduces the derived volume. The retrieved extended-release label did not contain the attributed 3.2–5.6 L/kg range. | Find the original source for the volume range and keep it separate from the derived value. |
| half_life | 5 h from 3–7 h | FIXTURE_ASSUMPTION | The ER label gives 3–7 h. The adopted 5 h is its midpoint. The archived reviewer note's 3–4 h/7–9 h figures were absent from the label retrieved. The primary clearance study gave 4.1 ± 1.0 h for healthy subjects. | Distinguish a midpoint from a measured mean and preserve the label version for each figure. |
| bioavailability | 0.5; spec F1=0.5 | UNVERIFIED | The quoted label compared peak concentrations between conventional oral tablets and IV administration. This ratio of about 50% is not a dose-normalized AUC ratio. The ER relative F was 77%, and the primary study reports steady-state F of 55 ± 7% in controls. | Find primary or official evidence for conventional-tablet absolute F and discontinue deriving it from the Cmax ratio. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419) — The DailyMed extended-release label was retrieved.
- [failed] [https://pubmed.ncbi.nlm.nih.gov/6102500/](https://pubmed.ncbi.nlm.nih.gov/6102500/) — The PubMed page text could not be retrieved.
- [retrieved] [https://link.springer.com/article/10.2165/00003088-198005020-00004](https://link.springer.com/article/10.2165/00003088-198005020-00004) — The publisher’s summary of the same primary study was retrieved. The full text required a subscription and was not checked.

<a id="drug-mexiletine"></a>

### mexiletine — hold

The V range and source_id were misassigned. The V/F definition remained unverified, leaving the systemic conversion and derived CL on hold.

| Parameter | Stored value | Verdict | Evidence and limitations | Required action |
|---|---|---|---|---|
| clearance | 30.87655622494302 L/h (claimed CL/F) | DERIVED | (7 × 70) × ln(2)/11 reproduces the derived clearance. The source did not identify V as V/F, leaving the claimed CL/F basis unresolved. | Verify the original volume definition and obtain the terminal half-life from the same study. |
| volume | 7 L/kg → 490 L, claimed V/F | CONTRADICTION | The source_1 label gives 5–7 L/kg. The quoted 5–9 L/kg range comes from the source_2 review abstract. Neither explicitly identifies V/F. The value 7 uses an upper bound or midpoint, depending on the source. | Correct the source ID and reassess whether the volume was systemic or apparent. |
| half_life | 11 h from 10–12 h | FIXTURE_ASSUMPTION | The source gives approximately 10–12 h in normal subjects. The 11 h midpoint was used to derive CL, so agreement is circular. | Keep the midpoint assumption explicit. |
| bioavailability | 0.9; spec F1=1 | QUALIFIED | The label reports approximately 90% absorption. A separate official product SmPC section 5.2 explicitly gives systemic bioavailability of about 90%. F1=1 is solely a model-scale convention here. | Link F to the systemic availability source, retain the product distinction and review V/F separately. |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ab73778b-6794-441c-b127-610a6d0733ea](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ab73778b-6794-441c-b127-610a6d0733ea) — The full DailyMed capsule label was retrieved.
- [retrieved] [https://pubmed.ncbi.nlm.nih.gov/10589372/](https://pubmed.ncbi.nlm.nih.gov/10589372/) — A review abstract was retrieved. The full primary study was unavailable.
- [retrieved] [https://www.medicines.org.uk/emc/product/13305/smpc](https://www.medicines.org.uk/emc/product/13305/smpc) — The full Clinigen 100 mg capsule SmPC, revised September 30, 2024, was retrieved.

## Limitations across the group

- Correct conversion to a 70 kg reference does not validate applying the same weight relationship across a 40–120 kg population.
- Range midpoints, upper or lower bounds, and values combined across studies have no automatic interpretation as population means or SDs.
- The source checks on the four core parameters did not validate defaults such as KA 1.2/h, ALAG 0.5 h, IIV, residual error or SD 1 h.
- AUC = dose/CL or F × dose/CL reuses the same inputs and checks internal consistency. An independent check requires measured AUC.
- In multiphasic kinetics, ln(2)Vss/CL may differ from the terminal half-life. Back-calculation that forces all three quantities to agree cannot establish clinical validity.
- [Group B structured findings]({{ '/research/2026-10-02-all-drug-audit/group-b.json' | relative_url }}) records the parameter-level reasons, source locations and required actions. Unavailable source evidence remains unresolved.
