---
layout: page
lang: en
lang_pair: /parameter-corrections/
title: PK parameter corrections of 28 October 2026
permalink: /en/parameter-corrections/
---

# PK parameter corrections of 28 October 2026

This historical review corrected parameter definitions, unit conversions, population assignments and elimination pathways in five records. All five retained `simulation_validity.status: clinical_hold`. The starting values below were those of the local atlas working version. Subsequent source-referenced doses are documented separately. [Current dose conditions]({{ '/en/dose-sources/' | relative_url }})

## Adopted values

| Drug | Field | Before | After | Basis |
| --- | --- | --- | --- | --- |
| Omeprazole | Systemic CL | 43.56 L/h | 37.44 L/h | Median 624 mL/min from the original study abstract, converted as `624 × 60 ÷ 1000`. |
| Apixaban | CL basis | Apparent | Systemic | The label reports total clearance of approximately 3.3 L/h. |
| Apixaban | Model V | 57.130723619202946 L | 21 L | Replaced a half-life-derived value with a one-compartment approximation using label Vss. |
| Apixaban | F1 | 1 | 0.5 | Systemic CL and label absolute bioavailability of approximately 50%. |
| Sildenafil | Systemic CL | 18.195113489698564 L/h, treated as apparent CL | 41 L/h | Adopted total body clearance in the EMA product information in place of a back-calculation from V and half-life. |
| Sildenafil | V basis | Apparent V/F | Systemic Vss | Corrected the definition of the retained 105 L value. |
| Sildenafil | F and F1 | F=0.44, F1=1 | F=0.41, F1=0.41 | Adopted the reported mean of 41%. The range is 25–63%. |
| Montelukast | F and F1 | 0.615 | 0.61 | Adopted the mean for the older population (61%) supplying the CL, V and half-life. The mean in younger adults was 62%. |
| Triazolam | Elimination | Renal excretion | CYP3A metabolism followed primarily by urinary excretion of metabolites | Numerical PK parameters retained. |

The review recalculated `ke = CL/V`. For oral fixtures using systemic CL, the AUC check is `F × Dose × 1000 / CL`; its dependence on the model inputs is explicit.

| Drug | Systemic CL (L/h) | Model V (L) | F1 | Model half-life (h, approximate) | Retained reference half-life (h) |
| --- | ---: | ---: | ---: | ---: | --- |
| Omeprazole | 37.44 | 16.1 | 0.35 | 0.298 | 0.75, midpoint of the label range |
| Apixaban | 3.3 | 21 | 0.5 | 4.411 | 12, apparent half-life after oral dosing |
| Sildenafil | 41 | 105 | 0.41 | 1.775 | 4, midpoint of 3–5 h |
| Montelukast | 1.8479999999999999 | 9.7 | 0.61 | 3.638 | 6.7, mean in the older-adult IV study |

Approximations in this table are for display. A one-compartment half-life calculated from CL and Vss can differ from the source's terminal half-life.

### Omeprazole

In eight healthy young adults given 10 mg IV and 20 mg as an oral buffered solution, median systemic CL was 624 mL/min and mean IV Vss was 0.23 L/kg. These give 37.44 L/h and, at 70 kg, 16.1 L. The two summaries use different statistics. The study reported median F of 39%. The fixture retained the midpoint F=0.35 of the label range of 30–40% at 20–40 mg in healthy adults, and a half-life of 0.75 h. These inputs do not form a jointly estimated set. The historical 100 mg stress arm differed from the 20 mg oral study arm. `pk_raw` retains the historical 0.4 L/kg V entry and identifies the adopted value of 0.23 L/kg. The approximately 77% recovered in urine in the label refers to metabolites. [Regårdh et al., PMID 2315973](https://pubmed.ncbi.nlm.nih.gov/2315973/) · [DailyMed label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=d8b466e0-a35e-4fba-9d43-4e6c0122e7ad)

### Apixaban

Section 12.3 reports total CL of about 3.3 L/h, Vss of about 21 L, absolute F of about 50% for oral doses up to 10 mg and an apparent oral half-life of about 12 h. The previous V of 57.130723619202946 L came from CL and that half-life. The revised fixture uses Vss as its one-compartment V; this produces a different half-life from the oral observation. The review did not assign absorption limitation to the 12 h value or introduce a 5 h IV estimate. The historical interpretation of apparent CL survives in `pk_raw.text` as provenance. [DailyMed, section 12.3](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c)

### Sildenafil

Section 5.2 reports total CL of 41 L/h, Vss of 105 L, mean absolute F of 41% and a terminal half-life of 3–5 h. The spec uses systemic CL=41 L/h and F1=0.41. The corresponding CL/F would be 100 L/h. The midpoint half-life of 4 h is used for comparison. Vss as one-compartment V, generic KA and lag, IIV and residual error remain model assumptions. [EMA product information](https://www.ema.europa.eu/en/documents/product-information/viagra-epar-product-information_en.pdf)

### Montelukast

In 12 healthy older adults given 7 mg IV over 5 min, mean CL was 30.8 mL/min, mean Vss 9.7 L and mean terminal half-life 6.7 h. The fixture retained these estimates. The general label values of 45 mL/min and 2.7–5.5 h concern healthy younger adults. The same abstract reports mean F of 61% after 10 mg orally in older adults; 62% had previously been reported in younger adults. The older-adult single-dose bioavailability comparison differs from the younger-adult 7-day study of 10 mg. The parameter provenance population is `elderly_healthy`. The historical 100 mg oral arm differed from the study's 10 mg oral and 7 mg IV arms; generating a weight distribution alone cannot reproduce older-adult physiology. [PMID 9429741](https://pubmed.ncbi.nlm.nih.gov/9429741/)

### Triazolam

CYP3A-mediated hydroxylation precedes glucuronidation. Urinary recovery consists mainly of metabolites; a small amount is unchanged drug. This correction addressed the pathway description only. [DailyMed, section 12.3](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5add318e-11b9-42f8-b052-0d8cebb32fcf)

## Scope of the historical change

KA, absorption lag, IIV, residual error, dose and observation grid were generic fixture settings at the time. The October corrections did not qualify the whole model or revise the 2 October audit snapshot. For subsequent clinical assessment fields, computational doses, the symmetric 1.5-fold screen, nonlinear limitations and value selection, see [fixture governance]({{ '/en/fixture-governance/' | relative_url }}).
