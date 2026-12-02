---
layout: page
lang: en
lang_pair: /simulation-parameters/
title: Inputs to a one-compartment PK simulation
permalink: /en/simulation-parameters/
---

# Inputs to a one-compartment PK simulation

The `spec_pk1_*.yml` file supplies execution inputs to `tools/mrgsolve_runner.R`. The scientific record is in `pk.yml`, and comparison targets are in `targets.yml`. These simulations generate fixtures for testing downstream workflows. [Parameter values by drug]({{ '/en/parameter-values/' | relative_url }})

## Preparing a run

1. Select route, dose, number of administrations and infusion duration.
2. Check the units and basis of CL and V from the source study and its definitions.
3. For oral dosing, specify KA, F1 and absorption lag. Distinguish reported values from assumptions.
4. Specify subject count, observation times, between-subject variability, residual error and seed.
5. Record selected values, conversions, sources and unresolved questions.

For reproducible runs, specify these inputs explicitly, including fields for which the runner has defaults.

## Model inputs

| Spec key | Meaning | Unit or range | Where used or default |
| --- | --- | --- | --- |
| `model.template` | Model structure | `pk1_oral_ode` or `pk1_iv_ode` | Match the route. |
| `model.theta.CL` | Clearance | L/h, positive | All routes. |
| `model.theta.V` | Distribution volume | L, positive | All routes. |
| `model.theta.KA` | First-order absorption rate constant | 1/h, positive | Oral only. |
| `model.theta.F1` | Fraction available from the dose compartment | 0–1 | Oral; default 1. |
| `model.theta.ALAG1` | Absorption lag | h, nonnegative | Oral; default 0. |
| `model.units.conc` | Output concentration unit | e.g. ng/mL, mg/L | Default ng/mL. |
| `model.units.mult` | Multiplier from mg/L | Positive | 1,000 for ng/mL, 1 for mg/L. Check against the declared unit. |

### Apparent parameters and oral F1

| Basis | theta.CL and theta.V | theta.F1 | Interpretation |
| --- | --- | --- | --- |
| Apparent | Reported CL/F and V/F | 1 | The parameterization incorporates F. The setting does not establish 100% absolute bioavailability. |
| Systemic | (CL/F) × F and (V/F) × F when converted from apparent values | Source-supported F | Record F, its source and both equations. Use consistent bases in spec and targets. |

Directly reported systemic values can be used with a separate oral F. Using actual F together with apparent CL and V would count F twice and underestimate concentration. An unknown basis requires review.

In one compartment, `ke = CL/V` and model elimination half-life is `ln(2) × V/CL`. When CL and V are independent inputs, use the reported half-life for comparison. The relationship constrains the three quantities. Record discrepancies rather than silently recalibrating from half-life.

## Dosing, subjects and time

| Setting | Meaning | Contract |
| --- | --- | --- |
| `study.id` | Study identifier | Identifies outputs. |
| `regimen.route` | Route | mrgsolve accepts oral/po, iv/iv_bolus and iv_infusion. |
| `regimen.units.dose` | Dose unit | Absolute mg only. Convert mg/kg or mg/m² with an explicit basis. |
| `regimen.arms.<arm>.dose_mg` | Amount per administration | mg, positive. |
| `regimen.arms.<arm>.n` | Subjects per arm | Positive integer; `--n-subjects` can override it. |
| `regimen.arms.<arm>.infusion_h` | Infusion duration | h, positive for infusion. The runner requires the same duration across arms. RATE = dose_mg/infusion_h. |
| `population.covariates.wt_kg` | Weight distribution | Uses median, CV and bounds for a truncated lognormal distribution. WT does not automatically scale CL/V. |
| `population.subject_source` | Reference to an external subject CSV | Optional. Supported tools and columns are described in the schema. This field does not make the R runner import a subject CSV. |
| `sampling.t_end_h` | End of observation | h, positive; must include the last dose. |
| `sampling.dt_h` | Grid interval | h, positive. |
| `sampling.include_t0` | Include observation at zero | true/false. |
| `--dose-count` | Number of administrations | Positive integer; 1 for a single dose. |
| `--interval-h` | Interval between doses | h, positive for repeated dosing. |
| `--seed` | Random seed | Positive integer; retain the value used for the run. |

The generated grid and the clinical sampling schedule have separate purposes. Record the time column and interpolation method when extracting samples. The runner processes observations before doses at tied times. Repeated-dose postprocessing uses `dosing_events.csv` as its dosing event record.

## Between-subject variability and residual error

| Spec key | Meaning | Interpretation in mrgsolve |
| --- | --- | --- |
| `iiv.eta.CL`, `V`, `KA` | Log-scale between-subject variability | Nonnegative **variances** for diagonal OMEGA. Convert an SD or CV before use. KA applies to oral runs. |
| `iiv.corr` | ETA correlations | Only false is supported. |
| `residual.type` | Residual error model | prop+add (prop_add is also accepted). |
| `residual.prop` | Proportional SD coefficient | Dimensionless, nonnegative. |
| `residual.add` | Additive SD coefficient | Output concentration unit, nonnegative. |

Individual CL is `CL_i = CL × exp(ETA_CL)`; V and KA follow the same form. The observation model uses `DV = IPRED × (1 + EPS_PROP × prop) + EPS_ADD × add`, with independent standard normal EPS values and negative DV limited to zero. OMEGA=0 removes that source of between-subject variability. `--no-residual` removes residual error.

Python's `analytical_demo` uses separate variability settings from its CLI/config. The R runner consumes the drug spec's IIV and residual model. Record which engine produced a dataset.

## Assays, comparisons and provenance

`assay.lloq: {value, unit}` controls downstream BLQ processing. Match concentration units and document the BLQ/CENS/LIMIT column convention. The ODE solver does not use LLOQ.

Half-life, Cmax, Tmax and AUC in `targets.yml` are comparison/QC values. Identify independent literature values and checks derived from the model. Preserve the original unit, reference body size and conversion formula when normalizing to 70 kg, using per-kg values or normalizing to BSA 1.73 m². Generating subject weights and normalizing a PK input are separate operations.

## Run a committed example

The example uses the existing dapagliflozin spec. A field's presence in the spec does not establish that KA, ALAG1, IIV or residual parameters were measured. [Dapagliflozin spec](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/drugs/dapagliflozin/spec_pk1_oral.yml)

```bash
Rscript tools/mrgsolve_runner.R \
  --spec drugs/dapagliflozin/spec_pk1_oral.yml \
  --out outputs/simulation_parameters/dapagliflozin/sim_full.csv \
  --seed 20260217

python3 -m tools.pk_fixture_cli parameter-provenance \
  --out-dir outputs/parameter_provenance

make harness-check
```

Retain the selected spec, engine, overrides, seed, output units, sources, conversions, basis, run manifest and validation results. Trace `pk_raw → pk_parsed → derived → spec theta` and check the review state in `value_provenance`. [Schema]({{ '/en/schema/' | relative_url }}) · [mrgsolve runner]({{ '/en/mrgsolve-runner/' | relative_url }}) · [Quickstart]({{ '/en/quickstart/' | relative_url }})
