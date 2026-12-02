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

### dapagliflozin — qualified_fixture

IV CL and Vss matched the FDA review. Together they did not reproduce the oral terminal half-life. The rounding of F needed documentation.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 12.42 L/h (systemic) | VERIFIED_VALUE_ONLY |
| volume | 118 L (systemic Vss) | QUALIFIED |
| half_life | 12.9 h | QUALIFIED |
| bioavailability | 0.78 | QUALIFIED |

**Sources and retrieval status**

- [retrieved] [https://www.accessdata.fda.gov/drugsatfda_docs/nda/2014/202293Orig1s000ClinPharmR.pdf](https://www.accessdata.fda.gov/drugsatfda_docs/nda/2014/202293Orig1s000ClinPharmR.pdf) — The full 128-page FDA review and Tables 1 and 24 were retrieved. The inventory used full_label as a category for this regulatory review.

### efavirenz — hold

The original study supported the CL/F value. The fixture applied clearance from a repeated-dose HIV model to a single-dose healthy population. V/F and ka also differed from the study.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 13.9 L/h (CL/F) | QUALIFIED |
| volume | 1163.1007419646824 L (V/F) | DERIVED |
| half_life | 58 h (stored range 52–76 h) | FIXTURE_ASSUMPTION |
| bioavailability | null; spec F1=1 | FIXTURE_ASSUMPTION |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=13ca3456-e5bf-4bb1-af95-b1378658a358) — The then-current DailyMed label was retrieved in full.
- [retrieved] [https://pubmed.ncbi.nlm.nih.gov/40851704/](https://pubmed.ncbi.nlm.nih.gov/40851704/) — The PubMed abstract was retrieved.
- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC12370162/](https://pmc.ncbi.nlm.nih.gov/articles/PMC12370162/) — The web view required a CAPTCHA. The team retrieved the full article HTML over HTTPS using curl and checked the Methods, Results and Discussion.

### erythromycin — hold

CL and half-life matched the healthy group in the original study. V was derived. The study used a 30-minute infusion and the specification used 1 hour.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 0.53 L/h/kg → 37.1 L/h at 70 kg | VERIFIED_VALUE_ONLY |
| volume | 1.7586452548436462 L/kg → 123.10516783905524 L | DERIVED |
| half_life | 2.3 h | VERIFIED_VALUE_ONLY |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION |

**Sources and retrieval status**

- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/](https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/) — The web view required a CAPTCHA. The same PMC full text was retrieved over HTTPS with curl. The team checked Table 2 and the Methods.

### ethinylestradiol — hold

PK from a dosing cycle with a combination product was transferred to a single-agent 100 mg scenario. The source attribution for the half-life range and the primary evidence for absolute F were inadequate.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 25.7 L/h (CL/F) | QUALIFIED |
| volume | 632.1673264919305 L (V/F) | DERIVED |
| half_life | 17.05 h, stored 16.5–17.6 h range | CONTRADICTION |
| bioavailability | 0.43 (midpoint of 0.38–0.48) | FIXTURE_ASSUMPTION |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686) — The full DailyMed combination-tablet kit label was retrieved.
- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC4285808/](https://pmc.ncbi.nlm.nih.gov/articles/PMC4285808/) — The original PMC article was retrieved in full. For the range of absolute F it cited earlier work and did not measure that range itself.

### felodipine — hold

The fixture combined the upper bound for blood clearance with V and terminal half-life from a review. The official label differed in plasma clearance and formulation-specific half-life. Extrapolation to 100 mg had not been validated.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 90 L/h (1.5 L/min upper bound) | QUALIFIED |
| volume | 10 L/kg → 700 L at 70 kg | QUALIFIED |
| half_life | 24.5 h (24–25 midpoint) | FIXTURE_ASSUMPTION |
| bioavailability | 0.15 | QUALIFIED |

**Sources and retrieval status**

- [failed] [https://pubmed.ncbi.nlm.nih.gov/1782737/](https://pubmed.ncbi.nlm.nih.gov/1782737/) — A CAPTCHA blocked the PubMed page. The abstract in search results was insufficient for verification on its own.
- [retrieved] [https://pubmed.ncbi.nlm.nih.gov/3327676/](https://pubmed.ncbi.nlm.nih.gov/3327676/) — A review abstract was retrieved from PubMed. Primary-study evidence remained to be checked.
- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=2e4298cf-02e9-49c7-9803-887161e1989a) — The official extended-release product label was retrieved in full.
- [failed] [https://pubmed.ncbi.nlm.nih.gov/3593901/](https://pubmed.ncbi.nlm.nih.gov/3593901/) — A candidate primary study was identified, but the abstract or full text could not be retrieved.

### fluconazole — qualified_fixture

The label at the original setid was unavailable. A different official label supported the values. V was derived, and use of the values together for a 200 mg IV regimen from a single study remained unverified.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 0.23 mL/min/kg → 0.966 L/h at 70 kg | QUALIFIED |
| volume | 41.80930228496216 L | DERIVED |
| half_life | 30 h | QUALIFIED |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION |

**Sources and retrieval status**

- [failed] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f6e44764-c652-4926-b081-9111c82c7957](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=f6e44764-c652-4926-b081-9111c82c7957) — The web request failed, and curl returned the DailyMed homepage in place of the target label.
- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=4d7cf836-d115-456c-a636-6f05eae043cd](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=4d7cf836-d115-456c-a636-6f05eae043cd) — The complete official tablet label from another manufacturer contained IV and oral PK summaries.

### fluvoxamine — hold

The source supported F of 53% and V of about 25 L/kg. Whether V meant V/F and whether the 9–28 h range represented single-dose conditions remained unconfirmed, affecting the derived CL.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 65.56797653945428 L/h (claimed CL/F) | DERIVED |
| volume | 25 L/kg → 1750 L at 70 kg (claimed V/F) | QUALIFIED |
| half_life | 18.5 h (9–28 midpoint) | FIXTURE_ASSUMPTION |
| bioavailability | 0.53; spec F1=1 | VERIFIED_VALUE_ONLY |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae) — The full official DailyMed tablet label was retrieved. Other secondary sites were excluded from value verification.

### inulin — hold

The 13 L in the Discussion refers to an estimate from earlier literature. The study’s measured Vss in healthy subjects was 11.00 L/70 kg. The stored value had been attributed to the wrong source.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 5.61 L/h (93.5 mL/min at 70 kg) | QUALIFIED |
| volume | 13 L (claimed study Vss) | CONTRADICTION |
| half_life | 1.6062234130622617 h | DERIVED |
| bioavailability | 1.0; IV | FIXTURE_ASSUMPTION |

**Sources and retrieval status**

- [retrieved] [https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/](https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/) — The web view required a CAPTCHA. The full original paper was retrieved over HTTPS with curl. The team directly checked the Abstract, Methods and Discussion.

### itraconazole — qualified_fixture

The label supported the CL and oral F values. Treating V >700 L as exactly 700 L, selecting a midpoint of 22 h, and linearizing the kinetics with one compartment were fixture assumptions.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 16.68 L/h systemic | VERIFIED_VALUE_ONLY |
| volume | 700 L from >700 L | FIXTURE_ASSUMPTION |
| half_life | 22 h from single-dose 16–28 h | FIXTURE_ASSUMPTION |
| bioavailability | 0.55 | QUALIFIED |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=b1274d78-1096-4ae3-8299-a2e94eaa0ea5](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=b1274d78-1096-4ae3-8299-a2e94eaa0ea5) — The DailyMed label for the 100 mg capsule was retrieved in full.

### mefenamic_acid — hold

The 2024 FDA label supported 21.13 L/h, while the then-current cited DailyMed text gave 21.23. The mapping of the stored value to its source version required correction.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 21.13 L/h (oral CL/F) | CONTRADICTION |
| volume | 1.06 L/kg → 74.2 L at 70 kg | QUALIFIED |
| half_life | 3 h from 2–4 h | FIXTURE_ASSUMPTION |
| bioavailability | null; spec F1=1 | QUALIFIED |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d0291319-ab3e-20c8-e053-2a95a90afabb](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d0291319-ab3e-20c8-e053-2a95a90afabb) — The DailyMed text was retrieved and the oral CL of 21.23 confirmed directly.
- [retrieved] [https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf](https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/015034s046lbl.pdf) — The full 2024 FDA label PDF was retrieved and the value of 21.13 was confirmed in Table 1.

### metoprolol — hold

The original abstract supported IV CL of 48 L/h. The label cited for V and use of a Cmax ratio to establish F remained problematic.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 48 L/h systemic | VERIFIED_VALUE_ONLY |
| volume | 346.2468098133512 L | DERIVED |
| half_life | 5 h from 3–7 h | FIXTURE_ASSUMPTION |
| bioavailability | 0.5; spec F1=0.5 | UNVERIFIED |

**Sources and retrieval status**

- [retrieved] [https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419](https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=cbc32a80-717b-4cf2-b76a-6d03a3720419) — The DailyMed extended-release label was retrieved.
- [failed] [https://pubmed.ncbi.nlm.nih.gov/6102500/](https://pubmed.ncbi.nlm.nih.gov/6102500/) — The PubMed page text could not be retrieved.
- [retrieved] [https://link.springer.com/article/10.2165/00003088-198005020-00004](https://link.springer.com/article/10.2165/00003088-198005020-00004) — The publisher’s summary of the same primary study was retrieved. The full text required a subscription and was not checked.

### mexiletine — hold

The V range and source_id were misassigned. The V/F definition remained unverified, leaving the systemic conversion and derived CL on hold.

| Parameter | Stored value | Verdict |
|---|---|---|
| clearance | 30.87655622494302 L/h (claimed CL/F) | DERIVED |
| volume | 7 L/kg → 490 L, claimed V/F | CONTRADICTION |
| half_life | 11 h from 10–12 h | FIXTURE_ASSUMPTION |
| bioavailability | 0.9; spec F1=1 | QUALIFIED |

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
