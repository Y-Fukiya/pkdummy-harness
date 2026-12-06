---
layout: page
title: Repeated oral dosing, troughs and interval NCA in 50 subjects
lang: en
lang_pair: /DEMO_REPEATED_ORAL_TROUGH_SS_50_SPEC.html
permalink: /en/demo-repeated-oral-trough-ss-50-spec/
---

# Repeated oral dosing, troughs and interval NCA in 50 subjects

This v0.1 specification (27 July 2026) defines a synthetic study for testing the order of doses and observations, extraction of serial troughs and calculation of PK measures over a dosing interval. It uses its own study ID and validation workflow. [Single-dose specification]({{ '/en/demo-dm-ex-pc-50-spec/' | relative_url }})

The supplied Python configuration returned **OK** on 3 December 2026 and produced 50 DM, 650 EX, 750 PC and 1,400 PopPK records. Its numerical checks evaluate the repeated-dose model and interval summaries.

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_repeated_oral_trough_ss_50.yml
```

To run the mrgsolve configuration, install the prerequisites in the [R guide]({{ '/en/guide/' | relative_url }}#r) and use `harness_examples/demo_repeated_oral_trough_ss_50_mrgsolve.yml` with the same command.

## Configuration and input checks

| Item | Supplied setting |
| --- | --- |
| Study | `OSP_apixaban_repeat`, 50 synthetic subjects in arm A, starting 2026-01-01 at 08:00 |
| Drug and regimen | A single oral, one-compartment, first-order absorption spec for apixaban. Arm A supplies 10 mg per administration. The demo supplies 13 administrations every 12 h. |
| Grid and interval | 0–156 h at 0.5 h intervals (313 observation times per subject). Final assessment at 144–156 h following dose 13. |
| Variability | The Python analytical demo sets `iiv_cv: 0.1` and `residual_cv: 0.05`. The R runner uses the spec’s diagonal `iiv.eta` variances and `residual.prop/add`. Seed `20260217`. |
| Measurements | `DV` in ng/mL for PC and NCA. Eight nominal troughs and nine final-interval samples yield 15 unique sampling times. |
| NCA | Linear-up/log-down, interval 0–12 h, partial intervals 0–4 and 4–12 h. |

Both engines read the dose, route, PK parameters and units from the canonical drug files. Number of doses, interval, study ID and simulation horizon are runtime settings. The assumed variability and 13-dose schedule exercise the data pipeline. [Python configuration](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/harness_examples/demo_repeated_oral_trough_ss_50.yml) · [R configuration](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/harness_examples/demo_repeated_oral_trough_ss_50_mrgsolve.yml) · [Dose source]({{ '/en/dose-sources/' | relative_url }})

The YAML uses `mode: repeated_oral_demo`, `sampling.method: exact` and `validation.allow_failed: false`. The subject count must be a positive integer and may be reduced for a smoke test. Dose interval must be positive, dose count at least two and analysis dose number between one and the dose count. Dose *n* occurs at `(n − 1) × interval_h`. The grid must cover the end of the analysis interval. Each sampling list must contain distinct, nonnegative times on the grid. A duplicate within either list fails validation. The workflow sorts the combined schedule by absolute time. When a trough and a final-interval sample coincide (144 and 156 h here), each time yields one observation. Contiguous partial intervals span the entire analysis interval, with samples at each boundary. Dose, CL, V and KA must be positive. F1 must be between 0 and 1 inclusive, and ALAG1 must be nonnegative.

## Doses, observations and record order

A trough must fall immediately before a dose or at the end of the last dosing interval, within the observation window. For example, the 12-hour regimen rejects a trough at 1 hour after the first dose.

All subjects receive doses at 0, 12, …, 144 h. A pre-dose sample precedes a dose at the same time. PopPK `ROW_ORDER` preserves that order. At 156 h there is a sample before the next scheduled dose and no dose 14.

| Absolute time (h) | Sample | Time relative to dose 13 (h) |
| --- | --- | --- |
| 0 | Baseline pre-dose | — |
| 24, 48, 72, 96, 120 | Morning pre-dose troughs on days 2–6 | — |
| 144 | Day 7 pre-dose trough and start of NCA interval | 0 |
| 144.5, 145, 146, 147, 148, 150, 152 | Final-interval samples | 0.5, 1, 2, 3, 4, 6, 8 |
| 156 | Final-interval endpoint and trough before the next scheduled dose | 12 |

The baseline at 0 h has `MDV=1` and is excluded from the PopPK observation likelihood and trough-stability assessment. Troughs from 24 h onward and all final-interval observations have `MDV=0`. The 144 h and 156 h samples each serve both purposes and each appears once in PC.

## Data flow and file counts

`raw/dosing_events.csv` supplies all EX and PopPK dose rows. Python writes dose events separately. The R runner retains them as `EVID=1` rows in the dense file and the repeated-dose workflow extracts them. Only observations supply PC and NCA concentrations. External CDISC DM/EX examples, if downloaded, remain separate.

All paths below are relative to the drug subdirectory of the run (for Python, `outputs/demo_repeated_oral_trough_ss_50/apixaban/`).

| File | Rows | Contents |
| --- | ---: | --- |
| `raw/sim_full.csv` | 15,650 (Python), 16,300 (R) | 50 × 313 observation times. The R file also contains 650 dose rows. |
| `raw/dosing_events.csv` | 650 | 13 doses per subject |
| `workflow/raw/clinical_samples.csv` | 750 | 15 unique samples per subject |
| `workflow/sdtm_like/DM.csv`, `EX.csv`, `PC.csv` | 50, 650, 750 | Subjects, administrations and concentrations |
| `workflow/sdtm_like/VS.csv`, `LB.csv` | 200, 50 | Four vital signs and one creatinine result per subject |
| `workflow/analysis_inputs/ADPC.csv`, `NCA_INPUT.csv` | 750 each | All PC observations. Use the separate interval input for SS NCA. |
| `TROUGH_INPUT.csv`, `TROUGH_SUMMARY.csv` in `analysis_inputs/` | 400, 50 | Eight troughs per subject and one subject-level summary |
| `NCA_SS_INPUT.csv`, `NCA_SS_SUMMARY.csv` in `analysis_inputs/` | 450, 50 | Nine final-interval observations per subject and one summary |
| `MODEL_QC.csv` in `analysis_inputs/` | 50 | Dense predicted interval AUC versus model-derived target |
| `POPPK_INPUT.csv` in `analysis_inputs/` | 1,400 | 650 administrations and 750 observations |

`HARNESS_STATUS.json`, `HARNESS_MANIFEST.yml`, workflow `MANIFEST.yml`, `trace.log` and `simulation_validation.md` record the engine, seed, number and interval of doses, analysis dose, schedule, actual row counts, methods and checks.

## Domain definitions

| Domain and key | Rules |
| --- | --- |
| DM, `USUBJID` | `STUDYID=OSP_apixaban_repeat`, `DOMAIN=DM`, `SUBJID` 1–50 and `USUBJID` ending in 001–050. The reference dates are 2026-01-01 and 2026-01-07. Both arm fields are A. Both engines assign ages from 40 to 59 in `YEARS`. Subject 001 is 41 in Python and 40 in R. Odd subject IDs are M and even IDs are F. |
| EX, `USUBJID + EXSEQ` | IDs match DM. `DOMAIN=EX`, `EXSEQ` runs from 1 to 13 *within subject*. `EXTRT=APIXABAN`, `EXDOSE` comes from arm A, `EXDOSU=mg`, `EXROUTE=ORAL` and both arm fields are A. Start and end date/time are the study time origin plus `(EXSEQ − 1) × 12 h`. Dose 13 occurs at 08:00 on 7 January. |
| PC, `USUBJID + PCSEQ` | IDs match DM. `DOMAIN=PC`, `PCSEQ` is 1–15 within subject. `PCTESTCD=DRUGCONC`, `PCTEST=Drug Concentration`. `PCORRES` and `PCSTRESN` use sampled `DV` in ng/mL. `PCDTC` is the time origin plus absolute sample time. `PCTPT` and `PCTPTNUM` identify the 15 times, `PCELTM` is elapsed time from the first dose, and only baseline has `PCMDV=1`. |

The fixture adds `TROUGHFL=Y` at the eight trough times and `SSNCAFL=Y` at the nine final-interval times. Final-interval records carry `TAD_H` (0–12 h) and `DOSESEQ_REF=13`. A formal standards mapping would need to locate the extra information in suitable analysis variables or supplemental qualifiers.

## Concentration model

The analytical engine draws individual CL, V and KA factors once per subject and keeps them fixed over all 13 doses. At time *t* it sums the predicted concentrations from each earlier dose with `t − dose_time − ALAG1 > 0`. `CP` and `IPRED` are predictions without residual error. `DV` includes residual error. Concentrations are nonnegative and the pre-first-dose prediction is zero. `CL_FACTOR`, `V_FACTOR` and `KA_FACTOR` record the demo’s variability. R integrates the model using the spec’s variability terms. With identical engine, inputs and seed, the dose events, DM, EX, PC and analysis CSVs are reproducible.

## Troughs and stabilization

`TROUGH_INPUT.csv` records `USUBJID`, absolute `TIME_H`, `STUDY_DAY`, `DOSESEQ_NEXT`, `DV`, `IPRED`, `CONC_UNIT` and `MDV`. The observed trough uses `DV`. The stabilization check uses residual-free `IPRED`, comparing the troughs at 120 and 144 h.

```text
PRED_TROUGH_REL_CHANGE_120_144 = abs(IPRED_144 - IPRED_120) / IPRED_144
```

A relative change of at most 0.05 passes the fixture stability check. The final 12 h window is called the “SS analysis interval.” Its interpretation is limited to stabilization in the simulated model.

## Interval NCA and model QC

For NCA, `TIME_H` in `NCA_SS_INPUT.csv` is time since dose 13 (0–12 h). `ABS_TIME_H` retains the absolute time. The sample just before dose 13 provides the 0 h concentration. Baseline at study time zero is outside the interval. The standard demo spec leaves LLOQ unset. When the inputs declare an LLOQ, a BLQ qualifier or a missing observation, the affected scheduled rows have `MDV=1` and blank `DV`. `BLQ=1` identifies a measured result below the quantification limit. Mixed units are converted to `ng/mL` before integration.

The trapezoidal integral uses quantified observations, with log interpolation for falling segments with two positive endpoints and linear interpolation otherwise. An absent scheduled row fails input checks. A partial AUC is blank when either boundary at 0, 4 or 12 h lacks a quantified result.

| Output | Definition |
| --- | --- |
| `AUC0_4_SS`, `AUC4_12_SS`, `AUCTAU_SS` | Partial areas at 0–4 and 4–12 h. The full 0–12 h area is their sum when both are available. |
| `CMAX_SS`, `TMAX_SS_H` | Largest observed concentration and its first time after dose 13 |
| `CPREDOSE_SS`, `CTROUGH_SS`, `CMIN_SS` | Quantified sample just before dose 13, quantified trough at 12 h, and lowest quantified concentration |
| `CAVG_SS`, `FLUCT_PCT_SS` | `AUCTAU_SS / 12` and, when the average is positive, `100 × (CMAX_SS − CMIN_SS) / CAVG_SS` |
| `N_POINTS`, `AUC_UNIT` | Number of quantified points and common AUC unit. For the fully quantified demo these are 9 and `ng*h/mL`. |

For a separate numerical check, the workflow integrates dense `IPRED` over 144–156 h. It compares this AUC with the individual model-derived target `F1 × Dose / CL`, with unit conversion from the spec. For apixaban the source-reviewed systemic CL is 3.3 L/h, the model uses Vss of 21 L as a one-compartment approximation, and F1 is 0.5. F1 enters the target once. `MODEL_QC.csv` contains each subject’s target, AUC, relative difference and result. The observed sparse `DV` AUC has a different purpose. These interval checks do not estimate terminal half-life, λz, AUC to infinity or extrapolated AUC. [Canonical apixaban records](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/drugs/apixaban)

## Implementation and acceptance

`run_harness.py` and `validate_harness_config.py` dispatch and check `repeated_oral_demo`. `run_repeated_oral_demo.py` runs the selected engine, handles mrgsolve events, annotates the sample roles and passes events to domain and analysis generators. `make_repeated_nca.py` builds trough and interval inputs and computes the summaries. [Repeated-dose implementation](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/tools/run_repeated_oral_demo.py)

For acceptance, check Workflow and repeated-dose Validation, the file counts above, 50 unique DM IDs, all EX/PC IDs present in DM, exact event and observation ordering, nonnegative numeric PC in ng/mL, and the MDV and flag rules. Check each subject’s nine NCA points, full and partial AUC identity within numerical tolerance, complete summary metrics, model QC and trough comparison. Compare primary CSV checksums between two same-seed runs. Verify that `pk.yml`, `targets.yml`, `spec_pk1_oral.yml`, `INDEX.csv` and `pk_library.yml` are unchanged and run `make harness-check`.

## Scope and extensions

This fixture tests event handling, joins and interval NCA. It provides no basis for patient dosing or clinical qualification of a PK model. Additional scenarios could cover other intervals, arms, missed or delayed doses, irregular sampling, an evidence-based trough LLOQ, comparison of day 1 and final interval AUC, cross-engine profile comparisons, and formal SDTM or ADaM adapters. Food effects, interactions, adherence, interoccasion variability and clinical estimates of an accumulation ratio fall outside this v0.1 design.
