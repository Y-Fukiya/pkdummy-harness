---
layout: page
title: mrgsolve runner reference
permalink: /en/mrgsolve-runner/
lang: en
lang_pair: /MRGSOLVE_RUNNER.html
---

# mrgsolve runner reference

`tools/mrgsolve_runner.R` reads `drugs/<slug>/spec_pk1_*.yml` and integrates the one-compartment model in R. Its ODE solver provides an independent implementation of the equations used in the Python `analytical_demo`. For a single dose, the runner writes a `sim_full.csv` that `tools/run_workflow.py` can process.

Use the runner to compare implementations and test downstream data handling. Its output is synthetic. Clinical prediction and regulatory PopPK analyses would require an independently qualified model.

From the repository root, select a drug by name, for example `--drug triazolam`. Add `--no-iiv` to give all subjects the typical CL, V and KA. Add `--no-residual` to set DV equal to IPRED on observation rows. [Four concentration curves in R]({{ '/en/mrgsolve-first-run/' | relative_url }})

## Supported inputs

| Setting | How the runner uses it |
| --- | --- |
| `oral`, `po`, `sublingual`, `sl` | First-order input from the depot (`GUT`) to `CENT` using KA, ALAG1 and F1. The sublingual route uses this depot as a teaching approximation. |
| `iv`, `iv_bolus` | A bolus enters `CENT`. A positive arm-specific `infusion_h` on an `iv` regimen selects an infusion. |
| `iv_infusion` | An IV infusion enters `CENT` over the specified duration. |
| `iiv.eta` | Variances for the diagonal OMEGA matrix. |
| `residual.prop`, `residual.add` | Scale unit-variance random effects from SIGMA/EPS to generate DV. |
| `population.covariates.wt_kg` | Simulated weight using the specified median, CV, minimum and maximum of the truncated lognormal distribution. A CV of zero fixes the weight. |
| `--dose-count`, `--interval-h` | Number of dosing events and the interval between them in hours. |
| `regimen.units.dose` | Absolute amounts in mg. For weight-based source doses, the executable spec supplies the converted mg and the fixed reference weight. The runner does not calculate an independent mg/kg or BSA dose for each subject. |
| `model.units.conc` and `model.units.mult` | The concentration unit and multiplier must agree. Supported units are ng/mL, ug/mL, mg/mL, mg/L, ug/L, ng/L and g/L. |

The runner records `WT` as a subject attribute for auditing the output. Its CL and V equations do not use WT as a covariate. Running a simulation leaves the canonical PK, target and spec files intact.

## Install the R packages

```r
install.packages(c("yaml", "mrgsolve"))
```

The runner uses base R, yaml and mrgsolve. Model compilation requires a working C++ toolchain. [mrgsolve installation guide](https://mrgsolve.org/user-guide/install.html)

## Single oral administration in 50 simulated subjects

```bash
mkdir -p outputs/mrgsolve_demo/apixaban/raw

Rscript tools/mrgsolve_runner.R \
  --spec drugs/apixaban/spec_pk1_oral.yml \
  --out outputs/mrgsolve_demo/apixaban/raw/sim_full.csv \
  --n-subjects 50 \
  --seed 20260217 \
  --model-code outputs/mrgsolve_demo/apixaban/raw/mrgsolve_model.cpp

python3 tools/run_workflow.py \
  --sim-full outputs/mrgsolve_demo/apixaban/raw/sim_full.csv \
  --drug apixaban \
  --times 0,1,2,3,4,8,12,24 \
  --out-dir outputs/mrgsolve_demo/apixaban/workflow \
  --allow-validation-failed

Rscript tools/make_adnca.R \
  --analysis-dir outputs/mrgsolve_demo/apixaban/workflow/analysis_inputs \
  --out-dir outputs/mrgsolve_demo/apixaban/workflow/adnca \
  --mode single
```

The `--allow-validation-failed` option lets post-processing continue even when numerical validation produces `FAILED`. The reports retain the validation result. Review that result before interpreting the output.

## IV infusion

```bash
Rscript tools/mrgsolve_runner.R \
  --spec drugs/albuterol/spec_pk1_iv.yml \
  --out outputs/mrgsolve_demo/albuterol_sim_full.csv \
  --n-subjects 50 \
  --seed 20260217
```

The runner reads the infusion duration from `spec_pk1_iv.yml` and writes `RATE = DOSE_MG / infusion_h` on dose rows. The albuterol example uses the study's 400 µg loading infusion over 5 minutes, giving `AMT = 0.4` mg and `RATE = 4.8` mg/h. [Drug-specific loading doses, infusion times and sources]({{ '/en/dose-sources/' | relative_url }})

This IV model has a single central compartment numbered 1. To use the same model downstream, set both the dose and observation compartments to 1 when generating `POPPK_INPUT.csv`.

```bash
python3 -m tools.pk_fixture_cli workflow \
  --sim-full outputs/mrgsolve_demo/albuterol_sim_full.csv --drug albuterol \
  --times 0,0.5,1,2,4,8,12,24 --dose-cmt 1 --observation-cmt 1 \
  --out-dir outputs/mrgsolve_demo/albuterol_central1 --allow-validation-failed
```

For the same IV dose in a model with depot 1 and central 2, set both numbers to 2. The oral apixaban example above doses the depot, so its dose and observation use the defaults of 1 and 2. [Compartment mappings by route]({{ '/en/schema/' | relative_url }}#poppk-cmt)

## Repeated dosing

```bash
Rscript tools/mrgsolve_runner.R \
  --spec drugs/apixaban/spec_pk1_oral.yml \
  --out outputs/mrgsolve_demo/apixaban_repeat_sim_full.csv \
  --n-subjects 50 \
  --t-end-h 156 \
  --dt-h 0.5 \
  --dose-count 13 \
  --interval-h 12 \
  --seed 20260217
```

At shared times, the observation precedes the dose. Use `ROW_ORDER`, `EVID`, `AMT` and `RATE` to pass the event sequence to PC, EX and PopPK adapters. In the repeated-dose workflow, `dosing_events.csv` is the authoritative event table for `make_repeated_nca.py` and site-specific adapters. The single-dose `run_workflow.py` assumes a single event when validating the run and constructing EX, so passing repeated-dose raw CSVs directly to it would misrepresent the regimen.

The example above sets the number and spacing of events for a software exercise. An individual source-cited dose does not by itself establish a clinical rationale for every repeat schedule.

### Use the repeated-dose harness

With `simulation.engine: mrgsolve`, the harness starts the R runner, then builds DM, EX and PC, computes troughs and processes the final dosing interval for steady-state NCA.

```bash
python3 tools/run_harness.py \
  harness_examples/demo_repeated_oral_trough_ss_50_mrgsolve.yml
```

The harness extracts `EVID=1` records into `raw/dosing_events.csv`, which supplies the dose records for EX and PopPK. Although `raw/sim_full.csv` contains both dose and observation rows, sampling-time extraction uses only `EVID=0`. Both simulation engines therefore use the same definitions for troughs and the final NCA interval. Subject-specific `CL_I` is available for repeated-model QC against the Dose/CL-derived target.

## Read the output

Key columns are `STUDYID`, `USUBJID`, `ID`, `time`, `TIME_H`, `CMT`, `EVID`, `MDV`, `AMT`, `RATE`, `CP`, `IPRED`, `DV`, `CP_UNIT`, `IPRED_UNIT`, `DV_UNIT`, `CONC_UNIT`, `WT`, `AGE`, `SEX`, `ARM`, `DOSE_MG`, `DOSE_UNIT`, `ROUTE` and `ROW_ORDER`.

| Record or field | Interpretation |
| --- | --- |
| `CP`, `IPRED` | Model-predicted concentration before residual error. |
| `DV` | Simulated observation using EPS from `$SIGMA` when residual error is enabled. |
| `CMT` | Dose goes to compartment 1, the depot for oral or sublingual input, or the central compartment for IV input. Observations use the central compartment, numbered 2 in the depot model and 1 in the IV model. |
| `EVID=1` | Dose record. DV is blank. |
| `EVID=0` | Observation record. |
| Concentration units, `DOSE_UNIT` | Concentration units come from `spec.model.units.conc`. For supported units the runner checks the conversion from mg/L against `model.units.mult`. Dose units come from `regimen.units.dose`. |
| Manifest beside the CSV | Records the package version, seed, theta, IIV, residual error, row counts, input specification and generated model code path. |

With the same spec, seed and settings in the same environment, the CSV is reproducible. The manifest also includes the run time in `created_at`.

## Compare with the Python engine

Use the same spec for `run_demo_set.py` (Python analytical solution) and the mrgsolve runner (ODE integration). Write the runs to separate directories. Use `run_workflow.py` for single doses or the repeated-dose adapter and `make_adnca.R` for repeated doses. If results differ, inspect `simulation_validation.md` and both manifests before drawing conclusions about PK parameters.
