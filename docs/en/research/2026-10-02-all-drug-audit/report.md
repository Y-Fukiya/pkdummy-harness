---
layout: page
title: "Historical PK parameter audit for 37 drugs"
permalink: /en/research/2026-10-02-all-drug-audit/report/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/REPORT.html
---

# Historical PK parameter audit for 37 drugs

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

Audit date: October 2, 2026 (Asia/Tokyo). The scope was all 37 `drugs/*/pk.yml` files in the working tree at the start of the audit, together with each drug’s `targets.yml` and `spec_pk1_*.yml`.

**All 37 drugs were reviewed. All 37 were placed on hold for use as clinical decision models.** Agreement with a source value cannot by itself establish suitability of the population, dosing conditions, parameter definition, model structure or variability. The audit documents discrepancies and outstanding evidence. It did not certify the clinical models.

SHA-256 hashes for all 111 input YAML files matched the start of the audit. No original numerical value was replaced by inference. Existing uncommitted changes were part of the starting snapshot. The audit did not edit `INDEX.csv`, `EXCLUDED.csv` or `pk_library.yml`.

**Which GitHub inputs were audited?** The local worktree included uncommitted changes. The hashes of 111 files in `input-manifest.json` identify that snapshot. GitHub received the audit results alone. The uncommitted drug, implementation and test files were outside the publication commit. The 1002 tests and audit of the canonical inputs therefore apply to the identified snapshot.

## Scope and methods

- The reviewers assessed CL, V, half-life and F separately for each drug, giving **37 × 4 = 148 items**. They recorded access to full papers, abstracts, official labels and regulatory reviews, including retrieval failures. Previous `checked` flags did not establish re-verification. Individual rows identify review-only evidence. The `full_label` retrieval category also covers complete FDA review documents; source_checks records the document type.
- They traced source values through unit, weight and BSA conversions to stored values, model theta and AUC/half-life targets. They also checked route, dose, infusion duration, population, KA/lag, IIV, residual error, summary statistics and observation windows.
- The generator’s 720-row provenance inventory assisted internal coverage checks. Its 720 rows did not each receive new external verification. A separate CSV contains 2,193 rows of scalar model and target values.
- The audit reviewed relevant evidence for individual values. The existing register contained 83 sources, without a comprehensive latest-version check of every URL. `source-access.csv` records supplementary sources and retrieval failures. A DailyMed setid can acquire a new version. Unspecified versions, assays and study populations remained unconfirmed.
- The review did not re-estimate parameters from individual concentrations, reproduce every original PopPK model, or comprehensively audit assays and below-quantification-limit handling in all studies.

| Verdict | Meaning | Count |
|---|---|---:|
| Numerical value verified (`VERIFIED_VALUE_ONLY`) | Source magnitude and conversion were confirmed. Suitability for the scenario or complete set remained unqualified. | 24 |
| Qualified (`QUALIFIED`) | The value is traceable, with restrictions on population, formulation, definition or access to primary text. | 46 |
| Contradiction (`CONTRADICTION`) | A specific inconsistency affected source, conversion, definition, statistic or stored metadata. | 14 |
| Unverified (`UNVERIFIED`) | Available material did not establish the evidence or definition. | 5 |
| Assumption (`FIXTURE_ASSUMPTION`) | A range midpoint or endpoint, convenient representative value, or convention such as F=1 for IV input. It does not establish an observed mean. | 42 |
| Derived (`DERIVED`) | Calculated from other parameters. Independent measurement or validation requires separate data. | 17 |

When several issues applied, the audit assigned one primary verdict and documented the other limitations under reasons and required actions. Contradictions include undocumented rounding or attribution to the wrong source as well as numerical errors.

## Priority findings

| Drug | Finding | Required action |
|---|---|---|
| [omeprazole]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | A recorded 624 mL/min gives 37.44 L/h. Stored 43.56 L/h disagreed with the conversion. The raw V of 0.4 L/kg and adopted V of 0.23 L/kg also require separate histories. [Source 1](https://pubmed.ncbi.nlm.nih.gov/2315973/) [Source 2](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=d8b466e0-a35e-4fba-9d43-4e6c0122e7ad) | Preserve the original study’s median CL, mean Vss and population, then recalculate theta, derived values and AUC together. |
| [apixaban]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Total CL of 3.3 L/h was classified as CL/F. Primary IV CL of 3.2–3.5 L/h conflicts with stored systemic CL of 1.65 L/h. [Source 1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c) [Source 2](https://pubmed.ncbi.nlm.nih.gov/34342172/) [Source 3](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:34342172&format=json&resultType=core) | Review the systemic/apparent definition. At 10 mg with F1=1, the calculated AUC is about twice the value using systemic CL with F≈0.5. Vss of 21 L cannot simply replace a volume with another definition. |
| [sildenafil]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | The 105 L is IV Vss. The evidence did not support V/F. Stored F of 0.44 differed from the label’s mean of 41%. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC1874258/) [Source 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC1874251/) [Source 3](https://www.accessdata.fda.gov/drugsatfda_docs/label/2007/020895s027lbl.pdf) | Align the definitions of CL, V, F and half-life from one study. Distinguish the midpoint of 25–63% from the observed mean. |
| [inulin]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Stored V of 13 L/70 kg came from earlier literature cited in the Discussion. Measured Vss in the actual study was 11.00 L/70 kg. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC1873801/) | Match the CL estimation method (93.5 versus the main estimate of 96.1) to the V source, and reassess the derived half-life. |
| [ethinylestradiol]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | The cited table did not support the stored range of 16.5–17.6 h. The 100 mg fixture dose differed substantially from the source’s 0.02 mg EE. [Source 1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=142c4b90-c9ab-45ce-9172-f1ea7d366686) [Source 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC4285808/) | Specify combination product, cycle/day and summary statistic. Restrict the half-life-derived V and 100 mg demonstration to their documented scope. |
| [cda1]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | CL of 0.0014 mL/min/kg and V of 0.070 L/kg were selected from different dose groups. Half-life was also a midpoint across group geometric means. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC2628753/) [Source 2](https://pubmed.ncbi.nlm.nih.gov/18502001/) [Source 3](https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:18502001&format=json&resultType=core) | Adopt a parameter set from the same group using the same type of statistic. |
| [tefibazumab]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | The primary source enrolled ESRD patients on hemodialysis, while the scenario specified adult_healthy. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC1610062/) | Preserve the patient population and the 10/20 mg/kg study conditions separately from healthy-adult estimates. |
| [motavizumab_yte]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | The midpoint of 43–68 mL/day is 55.5. The recorded formula gives 0.0023125 L/h; the stored value corresponds to 55 mL/day. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC3837853/) | Resolve the undocumented rounding or selection and reassess dependent V and AUC. |
| [mexiletine]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | The source distribution volume of 5–7 L/kg did not directly support the stored V/F definition. CL also came from that V and the half-life. [Source 1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=ab73778b-6794-441c-b127-610a6d0733ea) [Source 2](https://pubmed.ncbi.nlm.nih.gov/10589372/) [Source 3](https://www.medicines.org.uk/emc/product/13305/smpc) | Hold derived systemic values until a primary study establishes the route and whether an F correction was applied. |
| [erythromycin]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | The study infused 125 mg IV over 30 minutes. The specification used 1 hour. [Source 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC3581054/) | Match input rate as well as dose to the source conditions. |

For dapagliflozin, an existing note described 77.8% → 0.78 as rounding. The recorded formula `77.8/100` yields 0.778. The issue is documenting precision and rounding. It has a different impact from misclassification of CL or V basis. For mefenamic acid, the DailyMed and FDA versions give CL of 21.23 and 21.13, respectively. Each value needs a version-specific source.

## Limitations shared across drugs

1. **Keep discrepancies between CL/V and half-life visible.** A one-compartment model gives `t½=ln(2)×V/CL`. In multicompartment models Vss, Vz and Vc have different interpretations. Vss/CL relates to mean residence time and generally does not reproduce the terminal half-life directly. Do not combine representative values from different phases or populations.
2. **For 18 drugs, one of CL, V and half-life was back-calculated from the others.** Reproducing the same half-life checks an internal identity. `internal-audit.json` records those dependencies. The AUC for 36 drugs was likewise a consistency target computed from the same CL. For sufentanil the label independently reported 278 h·pg/mL, equivalent to 0.278 ng·h/mL. This checks a source value; full model validation requires additional evidence.
3. **All 37 drugs used generic IIV and residual error.** IIV values were CL 0.09 and V 0.04, with KA 0.16 for 25 absorption models. In the implementation these are OMEGA variances. The residual model used proportional 0.25, additive 0 and no correlation. No drug-specific original PopPK estimate was established for these defaults. All 25 absorption models also shared KA=1.2/h and ALAG1=0.5 h.
4. **Identify what the target statistic measures.** Every half-life target (37 drugs) specified arithmetic_mean, although the sources included medians, geometric means, ranges, midpoints and calculations. The half-life SD was set to 1 h in 30 drugs and was also chosen pragmatically for the others. AUC variability used GCV 35% for all 37, including the independently sourced AUC. Interpret typical values, population means, variability and estimation uncertainty separately.
5. **The default demonstration dose was 100 mg for 28 drugs.** There was no common scientific basis for that dose. It could exceed conditions supported for nonlinear PK, enzyme induction or inhibition, formulation, food or interacting medication. The audit recorded simulated inputs and did not recommend dosing. Distinguish 70 kg weight conversion from a 1.73 m² BSA reference. Population distributions do not validate individual PK predictions.
6. **Some observation windows were shorter than the half-life.** End of observation/stored half-life was 168/636 h for motavizumab MEDI-524, 72/2040 h for YTE and 168/420 h for tefibazumab. Each covers less than 1 half-life. These comparisons describe coverage without imposing a universal pass criterion. Review terminal sampling, quantification limits and the AUC extrapolated fraction for the intended use.

The FDA’s guidance discusses model evaluation for the intended use, uncertainty in extrapolation, and the distinction between interindividual variability and estimation uncertainty. Clinical holds in this audit express the reviewers’ assessment of the available models and evidence. They do not represent FDA findings on the individual drugs. [FDA Population Pharmacokinetics guidance (2022), sections V.C–D](https://www.fda.gov/media/128793/download)

## Verdicts for all 37 drugs

A value match confirms the source value only. Clinical model adoption was on hold for every drug in the audited snapshot. Follow the drug link or consult the CSV/JSON for the 148 individual verdicts.

| Drug | CL | V | t½ | F | Main finding |
|---|---|---|---|---|---|
| [abciximab]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Unverified | Contradiction | Assumption | CL transcription and conversion were verified. The original Vss abstract was inaccessible. The short plasma phase and the combination of CL and V from different studies remain unresolved for clinical modelling. |
| [aciclovir]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Qualified | Qualified | Assumption | Assumption | No double adjustment of CL/F was found. However, BSA-normalized CL, review-derived Vss and the lower oral F bound came from disparate conditions. A single 100 mg clinical model remained unvalidated. |
| [albuterol]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Derived | Value matched | Assumption | The healthy-adult IV study supported CL and half-life. V was back-calculated. Metadata should identify the resulting dependence in the half-life check. |
| [alfentanil]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Assumption | Assumption | Assumption | The injection label confirmed CL and the V and half-life ranges. Clinical use remained on hold because the fixture combined three-compartment quantities in a one-compartment model, taking the upper V bound and midpoint half-life. |
| [alprazolam]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Qualified | Qualified | Assumption | Assumption | The review ranges were retrieved. Upper bounds for CL and V and midpoint half-life do not describe one group estimate. The primary 1 mg study differs from the 100 mg fixture. |
| [amikacin]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Value matched | Contradiction | Assumption | The label supported CL around 100 mL/min and V of 24 L. Review the conversion of “slightly over 2 hours” to exactly 2.0 h and the IV bolus assumption. |
| [apixaban]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Contradiction | Derived | Value matched | Qualified | Reading total CL as CL/F conflicts with the primary IV study. Reassess the handling of F in the oral 10 mg fixture. |
| [atazanavir]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Value matched | Qualified | Unverified | Original Table 3 supported CL/F and V/F. They came from steady-state HIV treatment with ritonavir (RTV) considerations, while the fixture used one 100 mg dose in healthy adults and different absorption parameters. |
| [buprenorphine]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Qualified | Contradiction | Derived | Assumption | The original study supported CL. Stored V of 806 L rounded the published 806.4 L. The model calculated 10.35 h in place of the study’s terminal 25 h. The V units in Table 1 also require review. |
| [carbamazepine]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Qualified | Derived | Assumption | Unverified | The original label URL was unavailable. A second official ER label supported repeated-dose clearance of 80 mL/min and half-life of 12–17 h. Use in the single 200 mg scenario remained unsupported. |
| [cda1]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Value matched | Assumption | Assumption | The primary full text located the values. CL and V came from different dose groups and half-life was the midpoint of a range of geometric means. They could not be adopted as one population’s parameter set. |
| [cimetidine]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Value matched | Qualified | Value matched | Qualified | A 200 mg IV/oral study in ulcer patients supported CL 495, Vss .8 and F near .6. Use at 100 mg in healthy subjects and use of Vss as a one-compartment V need separate assessment. |
| [clarithromycin]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}) | Unverified | Qualified | Assumption | Assumption | The fixture combined a review’s clearance range with V/F from an auto-inhibition model. The review abstract did not establish 58.1 as CL/F. Selection of midpoints for dose-dependent half-life and F remained unqualified. |
| [dapagliflozin]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Value matched | Qualified | Qualified | Qualified | IV CL and Vss matched the FDA review. Together they did not reproduce the oral terminal half-life. The rounding of F needed documentation. |
| [efavirenz]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Qualified | Derived | Assumption | Assumption | The original study supported the CL/F value. The fixture applied clearance from a repeated-dose HIV model to a single-dose healthy population. V/F and ka also differed from the study. |
| [erythromycin]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Value matched | Derived | Value matched | Assumption | CL and half-life matched the healthy group in the original study. V was derived. The study used a 30-minute infusion and the specification used 1 hour. |
| [ethinylestradiol]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Qualified | Derived | Contradiction | Assumption | PK from a dosing cycle with a combination product was transferred to a single-agent 100 mg scenario. The source attribution for the half-life range and the primary evidence for absolute F were inadequate. |
| [felodipine]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Qualified | Qualified | Assumption | Qualified | The fixture combined the upper bound for blood clearance with V and terminal half-life from a review. The official label differed in plasma clearance and formulation-specific half-life. Extrapolation to 100 mg had not been validated. |
| [fluconazole]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Qualified | Derived | Qualified | Assumption | The label at the original setid was unavailable. A different official label supported the values. V was derived, and use of the values together for a 200 mg IV regimen from a single study remained unverified. |
| [fluvoxamine]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Derived | Qualified | Assumption | Value matched | The source supported F of 53% and V of about 25 L/kg. Whether V meant V/F and whether the 9–28 h range represented single-dose conditions remained unconfirmed, affecting the derived CL. |
| [inulin]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Qualified | Contradiction | Derived | Assumption | The 13 L in the Discussion refers to an estimate from earlier literature. The study’s measured Vss in healthy subjects was 11.00 L/70 kg. The stored value had been attributed to the wrong source. |
| [itraconazole]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Value matched | Assumption | Assumption | Qualified | The label supported the CL and oral F values. Treating V >700 L as exactly 700 L, selecting a midpoint of 22 h, and linearizing the kinetics with one compartment were fixture assumptions. |
| [mefenamic_acid]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Contradiction | Qualified | Assumption | Qualified | The 2024 FDA label supported 21.13 L/h, while the then-current cited DailyMed text gave 21.23. The mapping of the stored value to its source version required correction. |
| [metoprolol]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Value matched | Derived | Assumption | Unverified | The original abstract supported IV CL of 48 L/h. The label cited for V and use of a Cmax ratio to establish F remained problematic. |
| [mexiletine]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) | Derived | Contradiction | Assumption | Qualified | The V range and source_id were misassigned. The V/F definition remained unverified, leaving the systemic conversion and derived CL on hold. |
| [moclobemide]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Qualified | Value matched | Qualified | Initial IV CL, Vss and half-life, and initial oral F, matched the primary abstract. A single parameter set cannot generalize across repeat-dose-dependent kinetics. |
| [montelukast]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Qualified | Value matched | Assumption | Stored CL, Vss and half-life came from 7 mg IV in healthy older adults. F=.615 averages two group means, 61% in older and 62% in younger adults. It is a fixture midpoint. |
| [motavizumab_medi_524]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Assumption | Assumption | Assumption | Assumption | Primary full text and Table 2 were retrieved. Midpoints across adult IV dose groups for the parent antibody motavizumab were selected. These do not give pediatric RSV prophylaxis parameters. |
| [motavizumab_yte]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Contradiction | Derived | Assumption | Assumption | The original full text distinguishes the Fc variant from the parent. The documented midpoint of 43–68 disagrees with the chosen 55 mL/day. |
| [omeprazole]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Contradiction | Qualified | Assumption | Assumption | The primary abstract gives CL of 624 mL/min. The stored conversion of 43.56 L/h was erroneous. Vss of 0.23 L/kg was supported, while the raw 0.4 L/kg and an older note conflicted. |
| [raltegravir]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Derived | Qualified | Contradiction | Two-compartment PopPK Table 2 supported CL/F of 60.2. F=1 was a relative scale but was used to generate systemic values. V combined this CL/F with half-life from another study. |
| [sildenafil]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Contradiction | Contradiction | Qualified | Contradiction | The evidence did not support treating V=105 L as V/F or storing 44% in place of a mean F of 41%. source_2 studied onset of erectile-dysfunction treatment effect and did not directly estimate the PK parameters. |
| [sufentanil]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Value matched | Derived | Value matched | Qualified | The fixture correctly identified 30 mcg sublingually. The DSUVIA label supported CL/F 108 L/h, half-life 13.4 h, F 53% and AUC0-inf .278 ng·h/mL. |
| [tefibazumab]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Qualified | Assumption | Assumption | The values match the primary summary for 8 patients with ESRD on hemodialysis, receiving 10 or 20 mg/kg IV. Clinical use of these values in an adult_healthy 100 mg single-dose scenario remained on hold. |
| [tizanidine]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Derived | Qualified | Value matched | Qualified | The label supported Vss, F and half-life. The 46.5795 L/h CL combined IV Vss and an oral half-life. Its use as clinical clearance remained unverified. |
| [triazolam]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Derived | Assumption | Qualified | The primary study supported CL/F of 31.56 L/h and a separate primary abstract supported 44% F. V combined this CL/F with a half-life midpoint from another source. Clinical extrapolation to 100 mg was unsupported. |
| [verapamil]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }}) | Qualified | Qualified | Assumption | Qualified | The original IV/oral study in 6 subjects supported CL, Vd(area) and F. The 5.1 h half-life is a separate label range midpoint. The two-compartment study’s terminal half-life was 4.21 h. |

## Rechecking the 11 existing warnings

The 25% threshold is the repository’s screening rule. It does not establish clinical equivalence. The 26 drugs without a warning still require evidence of validity.

| Drug | Stored t½ (h) | ln(2)×V/CL (h) |
|---|---:|---:|
|abciximab|0.41666667|6.3633184|
|aciclovir|2.5|1.6486681|
|alfentanil|1.675|2.3104906|
|amikacin|2|2.7725887|
|cimetidine|2|1.3069442|
|clarithromycin|5|2.052002|
|dapagliflozin|12.9|6.5854563|
|felodipine|24.5|5.3911447|
|itraconazole|22|29.08891|
|montelukast|6.7|3.6382725|
|omeprazole|0.75|0.25619076|

## Automated checks and reproducibility

- The initial `make validate` passed and reported the 11 warnings above.
- `make harness-check` exited with **code 0** in the temporary Python 3.12.2 environment using PyYAML 6.0.3 and pytest 9.1.1. **Of 1002 tests, 701 passed, 301 were skipped and 0 failed.**
- Skips comprised 299 SAS tests, 1 PKNCA/rpy2 comparison and 1 Quarto DOCX generation test. The Quarto skip followed a sandbox sysctl/architecture-detection failure.
- external-validation-probe ran with `execute=false`. nlmixr2 was successfully probed only; NONMEM and Phoenix executables were unavailable. The probe does not test execution, cross-tool agreement or clinical predictive performance.
- The initial Python 3.10 run had 3 failures. Two concerned differing trailing floating-point bytes in Japanese and US demographic distribution CSVs. One concerned an exception message for fractional seconds in an ISO timestamp. The same 5 cases and the complete checks passed on 3.12. Compatibility with 3.10 remained unresolved. The audit made no code changes to hide the failures.
- Of 123 documented conversions or derivations, 115 matched, 3 had differences between formula and stored value, and 5 were outside automated evaluation. The 5 were identified for manual review.
- Internal checks across theta, derived parameters, targets and F1 policy found no contradictions across the 37 drugs. The same incorrectly classified basis can propagate consistently across all fields, as the apixaban example illustrates.

The following commands record the audit environment. A new environment needs PyYAML and pytest in a Python 3.12 virtual environment and its own Python path in place of `/private/tmp/...`. `audit_internal.py` requires matching hashes on all 111 inputs. The original uncommitted snapshot cannot be reproduced from a fresh GitHub clone alone, so the check intentionally stops. `consolidate.py` can aggregate the saved results using only the standard library.

```bash
PYTHONDONTWRITEBYTECODE=1 /private/tmp/pk-audit-20261002-py312/bin/python docs/research/2026-10-02-all-drug-audit/audit_internal.py
PYTHONDONTWRITEBYTECODE=1 /private/tmp/pk-audit-20261002-py312/bin/python docs/research/2026-10-02-all-drug-audit/consolidate.py
PYTHONDONTWRITEBYTECODE=1 make harness-check PYTHON=/private/tmp/pk-audit-20261002-py312/bin/python
```

## Requirements for data collected automatically

For each collected value, preserve drug, analyte, matrix, total/unbound measure, CL or CL/F, Vss/Vz/Vc/V/F, route, formulation, dose moiety, amount, infusion duration, single/repeated/steady-state dosing, food, concomitant drugs, sample size, age, renal and hepatic function, summary statistic, type of variability, source version, table and footnote, original text and conversion formula in the same record.

Keep source-reported values, derivations, selections from ranges and assumptions distinct. Avoid combining groups. Keep the record at `needs_review` if its required definition, population or source is unresolved. Stop automatic adoption for arithmetic discrepancies, misattribution or mismatched phases or statistics. Specify model purpose and evaluate independent observed data and drug-specific variability before adoption.

## Audit artifacts

- [Audit CSV for all 148 parameters]({{ '/research/2026-10-02-all-drug-audit/core-parameter-audit.csv' | relative_url }}) · [Structured JSON for all 37 drugs]({{ '/research/2026-10-02-all-drug-audit/all-drug-audit.json' | relative_url }})
- Detailed drug reviews for [group A]({{ '/en/research/2026-10-02-all-drug-audit/group-a/' | relative_url }}), [group B]({{ '/en/research/2026-10-02-all-drug-audit/group-b/' | relative_url }}) and [group C]({{ '/en/research/2026-10-02-all-drug-audit/group-c/' | relative_url }})
- [Findings and required actions]({{ '/research/2026-10-02-all-drug-audit/review-findings.csv' | relative_url }}) · [Source retrieval outcomes and alternative access routes]({{ '/research/2026-10-02-all-drug-audit/source-access.csv' | relative_url }})
- [URLs and SHA-256 hashes for 27 captured sources]({{ '/research/2026-10-02-all-drug-audit/source-capture-manifest.json' | relative_url }}). The manifest covers shell downloads only. Source text was stored temporarily. For sources accessed only through the web, consult source-access.
- [Internal values and model conditions for all drugs]({{ '/research/2026-10-02-all-drug-audit/all-drug-internal.csv' | relative_url }}) · [Conversion recalculations]({{ '/research/2026-10-02-all-drug-audit/arithmetic-checks.csv' | relative_url }}) · [All model and target scalars]({{ '/research/2026-10-02-all-drug-audit/model-and-target-scalars.csv' | relative_url }})
- [Existing 720-row provenance register]({{ '/research/2026-10-02-all-drug-audit/provenance-inventory/PARAMETER_PROVENANCE.csv' | relative_url }}). Its pre-existing review states differ in scope from the audit’s external checks.
- [Input hashes at the start]({{ '/research/2026-10-02-all-drug-audit/input-manifest.json' | relative_url }}) · [Machine checks]({{ '/research/2026-10-02-all-drug-audit/internal-audit.json' | relative_url }})
- [Harness log]({{ '/research/2026-10-02-all-drug-audit/harness-check-py312.log' | relative_url }}) · [pytest XML]({{ '/research/2026-10-02-all-drug-audit/test-results-py312.xml' | relative_url }}) · [Test summary]({{ '/research/2026-10-02-all-drug-audit/test-summary.json' | relative_url }}) · [Initial Python 3.10 failure log]({{ '/research/2026-10-02-all-drug-audit/initial-tests-py310.log' | relative_url }})

The 37-drug library excludes the single caffeine candidate from the earlier Hermes audit. The separate local document was `docs/research/2026-10-02-pk-collector-reverification.md`, outside the GitHub publication scope. This audit extended that limited review to 37 drugs. Changes to Hermes execution, publication or automatic adoption settings were outside its scope.
