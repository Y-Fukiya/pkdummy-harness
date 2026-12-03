---
layout: page
title: Single-dose PK demo for 50 subjects
lang: en
lang_pair: /DEMO_DM_EX_PC_50_SPEC.html
permalink: /en/demo-dm-ex-pc-50-spec/
---

# Single-dose PK demo for 50 subjects

This v0.1 specification (27 July 2026) describes synthetic DM, EX and PC records for testing data import, subject joins, ADPC/NCA/PopPK conversion and reporting.

## Start with a 50-subject run that produces analysis inputs

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_alprazolam_50.yml
```

A single 1 mg oral dose of alprazolam and eight sampling times per subject produce 50 DM, 50 EX, 400 PC, 400 ADPC, 400 NCA input and 450 PopPK input records in `outputs/demo_alprazolam_50/alprazolam/workflow/`. The half-life target of 12.5 h is the midpoint of a reported 9–16 h range. The configuration specifies `targets.t_half.summary: arithmetic_mean`, so the comparison uses the 50-subject arithmetic mean of 10.30 h. The median was 9.99 h. [Interpret the checks]({{ '/en/guide/' | relative_url }}#results)

## Reproduce a strict validation failure with apixaban

Run the following from the repository root.

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_dm_ex_pc_50.yml
```

With the supplied seed, the run produced 7,250 concentration rows. Apixaban’s target is marked `summary: reported_approximate`, which leaves the population statistic unspecified. The comparison therefore uses the 50-subject median of 4.46 h against the 12 h reference, a difference of approximately 63%. With the supplied `validation.allow_failed: false`, Workflow and Validation both read **FAILED**. The run writes the concentration file and validation report, then stops before producing DM, EX, PC or analysis inputs.

For a CSV structure test, copy the configuration, give it a separate `out_dir` and set `validation.allow_failed: true` in the copy. With the same input, this produced 50 DM, 50 EX, 400 PC and 450 PopPK rows. Workflow then read **WARN** and Validation still read **FAILED**. The tables below describe this downstream output. [37-drug verification]({{ '/en/dose-review/' | relative_url }})

## Configuration and inputs

| Item | Value |
| --- | --- |
| Drug and source | `apixaban`, using `pk.yml`, `targets.yml` and `spec_pk1_oral.yml` under `drugs/apixaban/` |
| Study and regimen | `OSP_apixaban`, arm A, 10 mg orally once, 50 synthetic subjects |
| Engine and observations | `analytical_demo`, one compartment. PC uses `DV` in ng/mL. |
| Nominal sampling | 0, 1, 2, 3, 4, 8, 12 and 24 h |
| Variability | `iiv_cv: 0.1`, `residual_cv: 0.05`, seed `20260217`. Both CVs are demo assumptions. |
| Time origin | `2026-01-01T08:00:00` |

The YAML selects `mode: demo_set`, `drugs_dir: drugs`, `simulation.n_subjects: 50`, `sampling.method: exact` and `sampling.predose_mdv1: true`. This demo takes one drug with one arm. The subject count must be a positive integer. A single override for a multi-arm spec is ambiguous and produces an error. Sampling times must be unique and nonnegative, within the simulated range and present on the 0.5 h grid. The runtime overrides leave the canonical drug files intact. [Complete run configuration](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/harness_examples/demo_dm_ex_pc_50.yml) · [Dose source]({{ '/en/dose-sources/' | relative_url }})

## Data flow and outputs

`run_harness.py` passes the configuration to `run_demo_set.py`, which computes `raw/sim_full.csv` from the spec. After validation, `run_workflow.py` samples the requested times, builds the SDTM-like domains and converts them to analysis inputs. A concentration file from a separate mrgsolve run can enter through the single-dose post-simulation workflow. [Run guide]({{ '/en/guide/' | relative_url }}#r)

The paths below are relative to `outputs/demo_dm_ex_pc_50/apixaban/` with the default output location.

| File | Rows | Unit of observation |
| --- | ---: | --- |
| `raw/sim_full.csv` | 7,250 | 50 subjects × 145 grid points, 0–72 h at 0.5 h intervals |
| `workflow/raw/clinical_samples.csv` | 400 | Eight samples per subject |
| `workflow/sdtm_like/DM.csv` | 50 | One demographic record per subject |
| `workflow/sdtm_like/EX.csv` | 50 | One administration per subject |
| `workflow/sdtm_like/PC.csv` | 400 | Eight concentration records per subject |
| `workflow/sdtm_like/VS.csv` and `LB.csv` | 200 and 50 | Four vital signs and one creatinine result per subject |
| `workflow/analysis_inputs/ADPC.csv` and `NCA_INPUT.csv` | 400 each | Observations for downstream tests |
| `workflow/analysis_inputs/POPPK_INPUT.csv` | 450 | 50 dose events and 400 observations |

The run also writes `HARNESS_STATUS.json`, `HARNESS_MANIFEST.yml`, `DEMO_MANIFEST.yml`, and the workflow’s `MANIFEST.yml`, `trace.log` and `simulation_validation.md`.

## Record definitions

| Domain and key | Fields and rules |
| --- | --- |
| DM, `USUBJID` | `STUDYID=OSP_apixaban`, `DOMAIN=DM`. IDs range from `OSP_apixaban-001` to `OSP_apixaban-050` and `SUBJID` from 1 to 50. Both reference dates are 2026-01-01. `ARM` and `ACTARM` are A. Ages range from 40 to 59 years. Odd IDs are M and even IDs F (25 each). |
| EX, `USUBJID + EXSEQ` | Matches DM IDs. `DOMAIN=EX`. `EXSEQ` runs from 1 to 50 across the file. `EXTRT=APIXABAN`, `EXDOSE=10`, `EXDOSU=mg`, `EXROUTE=ORAL`, `EXINFH=0`. `EXSTDTC` and `EXENDTC` are the time origin. Both arm fields are A. |
| PC, `USUBJID + PCSEQ` | Matches DM IDs. `DOMAIN=PC`. `PCSEQ` runs from 1 to 400 across the file. `PCTESTCD=DRUGCONC`, `PCTEST=Drug Concentration`. `PCORRES` and `PCSTRESN` contain sampled `DV`, both in ng/mL. |
| Sampling fields | `PCTPTNUM` runs from 1 to 8. `PCTPT` is “Pre-dose” then the scheduled times in hours. `PCELTM` ranges from `PT0H` to `PT24H`. `PCDTC` is the time origin plus actual sampling time. Only the pre-dose row has `PCMDV=1`, excluding it from the PopPK observation likelihood. `PCLLOQ` stays empty because the spec supplies no supported quantification limit. |

## Concentration generation and reproducibility

The engine reads CL, V, KA, F1, ALAG1, dose and units from the execution spec. It applies independent lognormal factors with the same CV to CL, V and KA. `CP` and `IPRED` contain the prediction without residual error. `DV` includes proportional residual error. Concentrations are nonnegative. Body weight cycles through 64, 67, 70, 73 and 76 kg. Weight, age and sex support joins and do not enter the model equations. Repeated runs with the same inputs and seed reproduce the data CSVs. Manifest timestamps can vary.

## Implementation and acceptance

`run_harness.py` passes subject count, sampling method and the pre-dose rule to `run_demo_set.py`. The config validator checks subject count. Manifests record the requested and actual counts, schedule, method, seed and variability. Tests cover the override, invalid counts, multi-arm ambiguity, pre-dose MDV, counts and reproducibility. The optional CDISC reference adapter can fetch separate DM/EX examples and record URL, request, rows, subjects and SHA-256 in `CDISC_API_MANIFEST.yml`. PK observations remain local to this workflow.

The original target of Workflow and Validation both reporting OK is unmet for the current strict configuration. For downstream structure checks, verify 50 unique DM IDs, complete EX/PC joins, one EX and eight PC per subject, the time set and MDV rules above, and nonnegative numeric PC values in ng/mL. Check the EX amount, unit and route against the spec. Compare DM, EX and PC checksums between same-seed runs, confirm the inputs and indexes are unchanged, then run `make harness-check`.

## Scope and extensions

The fixture tests data handling. Clinical predictions, submission-ready SDTM/ADaM/XPT, drug-specific residuals or covariate effects, interoccasion variability, missingness models and correlated omega require separate work. This demo exercises the Python engine. Potential extensions include external or simPop demographics, multiple arms or doses, an evidence-based LLOQ, missed samples and visits outside their nominal windows. The [repeated-dose example]({{ '/en/demo-repeated-oral-trough-ss-50-spec/' | relative_url }}) exercises a different event and validation workflow.
