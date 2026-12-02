---
layout: page
lang: en
lang_pair: /top-level-context/
title: Clinical context in run summaries and reasons for holds
permalink: /en/top-level-context/
---

# Clinical context in run summaries and reasons for holds

[Drug atlas]({{ '/en/parameters/' | relative_url }}) · [Assessment fields in outputs]({{ '/en/atlas-output-semantics/' | relative_url }})

## Files to open first

`summary.md`, `summary.csv`, `HARNESS_MANIFEST.yml`, `DEMO_MANIFEST.yml` and `HARNESS_STATUS.json` carry the clinical assessment and computational dose context alongside each drug's generated files. Workflow `OK` means that the process succeeded.

For multi-drug runs the manifest and status JSON store per-drug `fixture_contexts`. Single-drug steps preserve their existing `fixture_context`. This keeps mixed holds and unassessed entries distinguishable. Markdown shows `Clinical`, `Clinical use`, `Dose purpose` and `Clinical dose verified`. CSV summaries include the same six assessment columns as the lower-level outputs, even when failed validation prevents ADPC generation.

| Drug | Workflow | Validation | Clinical | Clinical use | Dose purpose |
| --- | --- | --- | --- | --- | --- |
| triazolam | OK | OK | clinical_hold | not_approved | computational_stress_test |
| albuterol | OK | OK | not_assessed | not_approved | computational_stress_test |

These historical outputs come from two subjects per drug. Clinical dose verification was `false` for both. Adding the assessment fields retained concentrations, times, doses and record counts. The December release introduced [source-referenced dose settings]({{ '/en/dose-sources/' | relative_url }}).

## Why triazolam is on hold

The apparent V was derived from CL/F and the selected half-life of 3.5 h. Its agreement with ln(2)·V/CL is circular. The apparent oral CL of 526 mL/min came from 54 healthy young men given a single 0.5 mg dose. Their mean half-life was 2.6 h. The fixture instead used 3.5 h, the midpoint of the label range of 1.5–5.5 h. The estimates were not obtained jointly. The historical 100 mg stress fixture lacked qualification against an independent concentration profile. [Study, PMID 3567010](https://pubmed.ncbi.nlm.nih.gov/3567010/) · [DailyMed label](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=5add318e-11b9-42f8-b052-0d8cebb32fcf)

`simulation_validity.reasons` records current limitations and flows into `HOLD_REASONS`. Corrections to metabolism and urinary recovery belong to `simulation_validity.correction_notes` and appear in the correction history. The same separation was applied to all five drugs with source corrections. This documentation change preserved existing assessment states, numerical PK data, specs and targets.

## Current limitations and historical corrections

Four entries previously repeated the same text in both lists. Their records now distinguish the reason the model remains on hold from the specific correction.

| Drug | Reason for hold | Correction history |
| --- | --- | --- |
| Apixaban | One-compartment approximation using Vss, mismatch with oral half-life, unqualified generic KA and IIV | Corrected CL to systemic, replaced half-life-derived V and corrected F1. |
| Sildenafil | Structural mismatch between Vss and terminal half-life; generic model assumptions | Replaced earlier CL, corrected V basis, F and F1. |
| Montelukast | Older study population differs from generated population, terminal-phase mismatch and former untested extrapolation to 100 mg | Corrected F previously formed by averaging older and younger groups. |
| Omeprazole | Mixed statistics and source conditions, half-life mismatch, dose and model assumptions | Corrected CL conversion, documented adopted and earlier V, and corrected the description of excretion. |

The historical sildenafil raw field corrected the spacing in `section 5.2`. All other characters in that raw string, scientific values, quotations, equations and source URLs were preserved. Other spacing corrections were in narrative fields.

Parameter contract checks detect identical entries across both lists and missing spaces such as `CL3.3`, `approximately50%` and `section5.2`. They distinguish identifiers such as `F1`, `CYP3A4` and `CDA1`, and exclude preserved raw text, quotations, URLs, code and dedicated equation fields. These checks address duplication and typography.

## Extended CSV, SDTM and XPT

`sdtm_like` EX and PC are extended workflow-test CSVs. The six assessment columns are project-specific. ADPC is likewise a fixture. Submission-ready datasets require additional design and validation against a specified SDTMIG or ADaM version.

Slide 4 of the CDISC presentation describes XPT v5 limits such as eight-character variable names and 200-character fields. Section 3.1.4 of the FDA technical guide also addresses variable-name restrictions. Long column names and reasons in these CSVs require a separate mapping for XPT v5. Shortening them alone cannot establish conformance. [CDISC slides](https://www.cdisc.org/sites/default/files/pdf/COSA-Dataset-JSON-Pilot-2023-10-05.pdf) · [FDA technical guide](https://www.fda.gov/media/153632/download)

Context belongs to a dataset, but each CSV row retains it so that standalone extracts remain interpretable. Keep the manifest with the complete reasons. Any future submission design must distinguish row-level qualifiers from dataset-level metadata. This change does not produce XPT files or run CORE conformance checks.
