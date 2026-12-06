---
layout: page
title: PK fixture harness user manual
permalink: /en/user-guide/
lang: en
lang_pair: /USER_GUIDE.html
---

# PK fixture harness user manual

Use this guide to generate synthetic datasets for testing the SDTM → ADaM → NCA / PopPK workflow.

The workflow uses literature-scale clearance, volume, half-life and AUC to create PK-shaped data for exercising analysis programs. Clinical inference and dose design require separate models and evidence.

Start with the [multi-drug quickstart]({{ '/en/quickstart/' | relative_url }}). This manual covers individual tools and the use of existing SDTM-like skeletons.

For examples of the output, inspect the versioned minimal fixtures for [aciclovir](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/examples/minimal_aciclovir) and [IV albuterol](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/examples/minimal_albuterol_iv).

## 1. Workflow overview

```mermaid
flowchart LR
    A["Literature, DailyMed and PubMed"] --> B["drugs/#lt;slug#gt;/pk.yml"]
    B --> C[spec_pk1_oral.yml / spec_pk1_iv.yml]
    B --> D[targets.yml]
    C --> E[Simulation runner]
    E --> F[raw/sim_full.csv]
    F --> W[run_workflow.py]
    D --> W
    W --> G[validation report]
    W --> I[clinical_samples.csv]
    W --> L[DM / VS / LB / EX / PC CSV]
    W --> O[ADPC-like / NCA / PopPK input CSV]
    W --> N[MANIFEST.yml / trace.log]
    O --> M[ADaM / NCA / PopPK workflow smoke test]
    O --> R[descriptive report / ggplot]
```

The repository maintains drug templates, validation tools, a collection and update path for source parameters, documentation and a comparison mrgsolve runner. A local model or external runner can join the workflow by implementing the spec and concentration CSV contracts.

## 2. Check the installation

Run the commands from the repository root.

```bash
python3 -m pip install -r requirements-dev.txt
make harness-check
```

A successful check covers library consistency, unit tests, index reproducibility and repository hygiene.

To run the checks individually, use the following commands.

```bash
make validate
make test
make regen-check
make examples-check
make doctor
python3 tools/validate_harness_config.py harness_examples/demo_set.yml
```

## 3. Choose a drug

Find drug names in `INDEX.csv`.

```bash
column -s, -t < INDEX.csv | less -S
```

Each drug has the following files.

```text
drugs/<slug>/
  pk.yml              # source/raw/parsed/derived PK summary
  targets.yml         # Targets for AUC and half-life checks
  spec_pk1_oral.yml   # Oral model
  spec_pk1_iv.yml     # Intravenous model
```

## 4. Standard workflow

### Step 1. Run the spec

For an oral drug, pass the oral spec to a compatible runner.

```bash
Rscript <mrgsolve-runner> drugs/<slug>/spec_pk1_oral.yml
```

For an IV drug, pass the IV spec.

```bash
Rscript <mrgsolve-runner> drugs/<slug>/spec_pk1_iv.yml
```

Substitute the mrgsolve runner installed at your site for `<mrgsolve-runner>`. These input templates describe the model and regimen to the runner.

You can also use the bundled `tools/mrgsolve_runner.R`.
The [mrgsolve guide]({{ '/en/mrgsolve-runner/' | relative_url }}) covers dependencies, single doses, IV infusions, repeated doses and the subsequent workflows for generating analysis inputs and ADNCA-like records.


Typical outputs include these files.

```text
outputs/<run>/
  raw/sim_full.csv
  nonmem/*.csv
  reports/*.md
```

### Step 2. Validate simulation output

To run all downstream steps together, use `run_workflow.py`. It checks the generated concentrations, samples clinical time points, generates SDTM-like CSVs, and writes the run-level manifest and trace.

```bash
python3 tools/run_workflow.py \
  --sim-full outputs/<run>/raw/sim_full.csv \
  --drug <slug> \
  --times 0,0.5,1,2,4,8,12,24 \
  --out-dir outputs/<run>/workflow
```

To fix the timestamp in the manifest and trace for an audit, add `--reproducible`.
It uses the UTC timestamp in `SOURCE_DATE_EPOCH` if set, falling back to the Unix epoch.

```bash
SOURCE_DATE_EPOCH=946684800 python3 tools/run_workflow.py \
  --sim-full outputs/<run>/raw/sim_full.csv \
  --drug <slug> \
  --times 0,0.5,1,2,4,8,12,24 \
  --out-dir outputs/<run>/workflow \
  --reproducible
```

By default, FAILED in `validate_simulation.py` stops generation of clinical samples and domains. Add `--allow-validation-failed` only when deliberately continuing a stress test.

For validation alone, run the comparison tool.

```bash
python3 tools/validate_simulation.py \
  outputs/<run>/raw/sim_full.csv \
  --pk drugs/<slug>/pk.yml \
  --targets drugs/<slug>/targets.yml \
  --out-md outputs/<run>/reports/simulation_validation.md
```

The tool recalculates `AUC0-inf`, `Cmax`, `Tmax` and terminal half-life from the concentration CSV. AUC and half-life are the principal metrics used for status decisions.
It reads units from columns such as `CP_UNIT`, `DV_UNIT`, `CONC_UNIT` and `PCSTRESU` for the report and clearance-derived AUC comparison. Each observation without a concentration unit uses `model.units.conc` from the spec, or `ng/mL` when the spec also omits it. All measurements must use the same concentration scale. Equivalent units such as `mg/L` and `µg/mL` can be combined.
The single-dose calculation uses observations at or after 0 h. An observed time zero is required for AUC0-inf. If the CSV includes a dosing event, its time must be 0 h. A declared `targets.auc.type` must describe AUC0-inf. The validator checks the positive `scenario.dose` in mg against any recorded `DOSE_MG` and dosing-event `AMT`. If subjects received different doses, it reports their NCA estimates and skips pooled exposure comparisons. Run each single-dose group separately to compare AUC and Cmax. A repeated-dose or steady-state regimen requires the repeated-dose workflow. The report records the relative error thresholds used for comparisons. A zero target requires an exact match in every unit.

The current check fits a terminal slope to a contiguous post-peak interval. It excludes negative and BLQ values, concentrations below a specified assay LLOQ, and values at or below the subject-specific numerical floor. Among candidate intervals of at least three points ending at the last eligible concentration, it selects a negative log slope by adjusted R². The report counts estimable subjects and subjects with more than 20% extrapolated AUC. [Compare follow-up and extrapolation for all 37 drugs]({{ '/en/dose-review/' | relative_url }}#sample-validation).

By default, the half-life check uses the statistic in `targets.t_half.summary` from `targets.yml`. It supports arithmetic, geometric and harmonic means and the median. When the target omits a statistic or describes a source value such as `reported_approximate`, it uses the median among subjects with estimable half-lives. Set `targets.t_half.comparison_statistic` to specify a different statistic for the comparison. The public sample viewer selects the median for the `targets.t_half` comparison. The additional checks against `pk_parsed.half_life_h` and the half-life implied by `derived.ke_1_per_h` also use the median of the individual estimates.

After the [50-subject alprazolam demo]({{ '/en/guide/' | relative_url }}#fifty-subjects), use the following command to compare the median for the same simulation in a separate report. The command-line option takes precedence over the YAML settings.

```sh
python3 -m tools.pk_fixture_cli validate-simulation \
  outputs/demo_alprazolam_50/alprazolam/raw/sim_full.csv \
  --pk drugs/alprazolam/pk.yml --targets drugs/alprazolam/targets.yml \
  --spec drugs/alprazolam/spec_pk1_oral.yml --half-life-comparison-statistic median \
  --out-md outputs/demo_alprazolam_50/alprazolam/median-check.md
```

The default report compares the arithmetic mean of 10.30 h with the 12.5 h target. This second report compares the median of 9.99 h with the same target.

`tools/validate_library.py` raises a one-compartment attainability warning when CL, V and half-life differ substantially from `t1/2 = ln(2) * V / CL`. In that case a half-life WARN/FAILED may reflect a structural inconsistency among the adopted targets.

Each `targets.yml` and spec records which parameters are independent. The demo uses CL and V as independent inputs, with half-life as a comparison target. Many AUC targets derive from dose and clearance. Agreement then checks integration, units and processing. To compare with independent literature AUC, document the source, raw value, parsing, derivation and units for the adopted `targets.auc.value/unit/summary`.

The run-level `MANIFEST.yml` records these decisions in `target_metadata`. Inspect the following fields before using downstream output.

| Field | Meaning |
| --- | --- |
| `target_metadata.auc.basis` | `dose_over_cl` identifies an integration consistency target derived from dose and clearance. |
| `target_metadata.auc.independent_literature_target` | `false` means that passing the AUC check supplies no independent evidence of clinical validity. |
| `target_metadata.t_half.detected_structural_mismatch` | `true` indicates a numerical conflict between the adopted CL, V and half-life in the one-compartment model. |
| `target_metadata.t_half.acknowledged_structural_mismatch` | `true` means the mismatch was reviewed and recorded as a fixture limitation. |
| `target_metadata.t_half.relative_error` | Relative error between the half-life implied by CL/V and `pk_parsed.half_life_h`. |

The initial provenance review covered 13 drugs with attainability warnings. Their `value_provenance` in `pk.yml` records the basis of the CL, V and half-life used, unit normalization, conversions and review status.

```bash
python tools/check_value_provenance.py .
python tools/check_value_provenance.py . --report
```

The run manifest includes `value_provenance_summary`. The complete provenance record stays with the drug.
The manifest's `output_checksums` contain a SHA-256 digest for each covered CSV or report.
It excludes the manifest itself, trace log and subordinate manifests to avoid self-reference and timestamp differences.

| Field | Meaning |
| --- | --- |
| `value_provenance_summary.required_fields` | Core PK fields audited in the run |
| `value_provenance_summary.metadata_present_fields` | Fields with provenance metadata consistent with the canonical value |
| `value_provenance_summary.source_checked_fields` | Fields with a non-null source ID and completed source review |
| `value_provenance_summary.checked_fields` | Legacy alias. For new audits, use `metadata_present_fields`. |
| `value_provenance_summary.fields_needing_review` | Fields needing review, such as direct source mapping |
| `value_provenance_summary.source_ids` | Non-null source IDs referenced by this summary |
| `value_provenance_summary.mismatch_acknowledged_fields` | Fields where a mismatch was reviewed as a fixture limitation |

The report covers resolved and unresolved entries, source-review and limitation statuses, mapping coverage by drug/field/priority, decision counts, blockers and next actions. It groups warning drugs as fully, partly or unmapped. Check the per-drug `source_review_queue` for unresolved fields, source IDs and URLs, coverage, priority and next action. `unresolved_entry_details` and `next_review_details` record sources or queries checked, blockers and fixture decisions when available. The validator requires `source_id: null` for `status: no_exact_public_source_match` and requires `source_verification` for unresolved `t_half_h`. Suggested source references are ranked by category (label, PubMed, journal, DrugBank, PubChem, Wikipedia, secondary). Link a value's `source_id` to `sources[].id` only after verifying the source.
Use `source_review_status` for source mapping and `fixture_limitation_status` for acknowledged limitations. The combined `reviewer_status` is a legacy summary.

### Step 3. Select clinical sampling times

Extract a sparse dataset for the nominal sampling times from the dense simulation.

```bash
python3 tools/sample_clinical_timepoints.py \
  outputs/<run>/raw/sim_full.csv \
  --times 0,0.5,1,2,4,8,12,24 \
  --out outputs/<run>/raw/clinical_samples.csv
```

The output retains the original columns and adds these fields.

| Column | Meaning |
| --- | --- |
| `NOMTIME_H` | Nominal sampling time in hours |
| `TIME_H` | Actual sampling time in hours |
| `TPT` | Time-point name |
| `TPTNUM` | Time-point number |
| `SAMPLE_METHOD` | `linear`, `log-linear`, `exact`, `nearest` |

### Step 4. Connect to SDTM, ADaM, NCA and PopPK

Use `clinical_samples.csv` as the sparse input for transformations to SDTM PC/PP, ADPC, NCA and PopPK data.

Alongside limited SDTM-like domains, `run_workflow.py` creates `analysis_inputs/` with ADPC-like, NCA and PopPK parser/control-stream smoke-test CSVs.

## 5. Specify a sampling schedule in CSV

To match a study's time-point names, create a schedule CSV.

```csv
NOMTIME_H,TPT,TPTNUM
0,Pre-dose,1
0.5,30 min,2
1,1 h,3
2,2 h,4
4,4 h,5
8,8 h,6
12,12 h,7
24,24 h,8
```

Sample the specified times.

```bash
python3 tools/sample_clinical_timepoints.py \
  outputs/<run>/raw/sim_full.csv \
  --schedule-csv schedule.csv \
  --out outputs/<run>/raw/clinical_samples.csv
```

To add variation in actual sample times, use jitter.

```bash
python3 tools/sample_clinical_timepoints.py \
  outputs/<run>/raw/sim_full.csv \
  --schedule-csv schedule.csv \
  --jitter-min 5 \
  --seed 20260217 \
  --out outputs/<run>/raw/clinical_samples.csv
```

`--jitter-min 5` varies `TIME_H` within five minutes of the nominal time. The pre-dose time of zero stays at zero.

## 6. Choose a sampling method

| Method | Use case |
| --- | --- |
| `linear` | Interpolate linearly between dense observations at the requested time. |
| `log-linear` | Interpolate positive concentrations on their log scale, for example in a terminal phase. Other numeric columns use linear interpolation. |
| `exact` | Use when the requested time is present in the CSV. |
| `nearest` | Use the nearest observation without interpolation. |

Linear and log-linear sampling reject an interval when either endpoint carries `MDV=1`, `PCMDV=1`, `PCSTAT=NOT DONE` or a censoring flag. Exact and nearest sampling carry the selected row’s missing status into PC and the analysis tables.

With `linear`, concentrations are interpolated on their original scale. With `log-linear`, positive values in concentration columns such as `CP`, `IPRED`, `DV`, `CONC`, `PCSTRESN`, `PCORRES` and `AVAL` use log-linear interpolation. Covariates such as weight retain linear interpolation. Specify interpolation, lambda-z selection and AUC methods separately in the downstream NCA tool.

To use log-linear interpolation, run the following example.

```bash
python3 tools/sample_clinical_timepoints.py \
  outputs/<run>/raw/sim_full.csv \
  --times 0,1,2,4 \
  --method nearest \
  --nearest-window-h 0.25 \
  --out outputs/<run>/raw/clinical_samples.csv
```

## 7. Interpret the results

```mermaid
flowchart TD
    A[validate_simulation.py] --> B{Status}
    B -->|OK| C[Standard workflow fixture]
    B -->|WARN| D[Review the demo or test a boundary case]
    B -->|FAILED| E[Stress test or source review]
    D --> F[Keep canonical values intact]
    E --> F
```

| Status | Recommended handling |
| --- | --- |
| `OK` | Use as an ordinary synthetic fixture. |
| `WARN` | Keep the report and use as a reviewed boundary case. |
| `FAILED` | Investigate source/model assumptions or explicitly use as a stress case. |

Out-of-range fixtures can test how software handles difficult data. Each result describes a numerical comparison, not clinical qualification.

## 8. Generate SDTM-like domains

Generate a limited set of `DM`, `VS`, `LB`, `EX` and `PC` CSVs from `clinical_samples.csv`.

```bash
python3 tools/make_sdtm_like_domains.py \
  --clinical-samples outputs/<run>/raw/clinical_samples.csv \
  --spec drugs/<slug>/spec_pk1_oral.yml \
  --out-dir outputs/<run>/sdtm_like
```

The command writes the following files.

| File | Scope |
| --- | --- |
| `DM.csv` | Subject ID, age, sex and arm |
| `VS.csv` | HEIGHT, WEIGHT, BMI and BSA |
| `LB.csv` | CREAT only |
| `EX.csv` | Dosing information from the spec and subject data |
| `PC.csv` | Sampled concentrations and time points |
| `MANIFEST.yml` | Inputs, settings, counts and warnings |

These CSV fixtures exercise the SDTM → ADaM → NCA / PopPK processing chain. Preparing submission-ready SDTM/XPT requires additional mappings and validation.

With `--subjects-csv`, a difference between subject IDs and PC IDs produces a warning in the manifest and standard output. Enable `--strict-subject-match` if such a difference must stop the run.

By default the tool reads `DV` or a recorded PC result. An empty measurement stays missing. Legacy files without measurement columns can supply `CP` or `IPRED`. With `--pc-conc-col`, the named column must exist and blank cells in that column stay missing. In the manifest, `settings.pc_conc_col: null` records automatic selection. To replay it, omit `--pc-conc-col`. Missing concentrations in every row cause an error. Partly missing concentrations produce a warning.

The tool reads the unit of the selected column, such as `DV_UNIT` or `PCORRESU`. When both `PCORRES` and `PCSTRESN` are supplied, quantified results retain their respective original and standard units. The sample limit `PCLLOQ` uses `PCSTRESU`. The legacy `LLOQ` and, for censored rows, `LIMIT` use the selected measurement’s unit. A specimen limit on an empty PC skeleton supersedes the study assay default. When both the skeleton and the collected sample specify limits, they must agree after unit conversion. An explicit `--pc-conc-unit` accepts equivalent units such as `µg/mL` and `mg/L`.

```bash
python3 tools/run_workflow.py \
  --sim-full outputs/<run>/raw/sim_full.csv \
  --drug <slug> \
  --times 0,0.5,1,2,4,8,12,24 \
  --pc-conc-unit ng/mL \
  --out-dir outputs/<run>/workflow
```

When neither an input unit nor an explicit unit is present, the fixture default is `ng/mL`.
ADPC and NCA input CSVs inherit the same units.

### Reuse existing DM/LB/VS/PC skeletons

Preserve existing DM, VS and LB files and populate a PC skeleton with simulated concentrations.

```bash
python3 tools/run_workflow.py \
  --sim-full outputs/<run>/raw/sim_full.csv \
  --drug <slug> \
  --times 0,0.5,1,2,4,8,12,24 \
  --dm-csv existing/DM.csv \
  --vs-csv existing/VS.csv \
  --lb-csv existing/LB.csv \
  --pc-csv existing/PC_skeleton.csv \
  --out-dir outputs/<run>/workflow
```

The PC match uses `USUBJID + PCTPTNUM` first, then `USUBJID + PCTPT`, then `USUBJID + PCELTM/TIME`. Existing nonblank concentrations are preserved unless `--overwrite-existing-pc-conc` is set.

The following minimum columns are checked.

| Domain | Required columns |
| --- | --- |
| `DM` | `USUBJID` |
| `VS` | `USUBJID`, `VSTESTCD`, `VSSTRESN` |
| `LB` | `USUBJID`, `LBTESTCD`, `LBSTRESN` |
| `EX` | `USUBJID`, `EXTRT`, `EXDOSE`, `EXROUTE` |
| `PC` | `USUBJID` plus at least one of `PCTPTNUM`, `PCTPT`, `PCELTM`, `TIME_H`, `TIME`, `time` |

These checks cover the inputs needed to fill concentrations and produce analysis fixtures.

## 9. Generate ADPC, NCA and PopPK inputs

Analysis input generation requires `EXDOSU` on external dose records (g, mg, µg or ng). Analysis doses are in mg and IV infusion rates in mg/h. Infusion duration comes from `EXINFH` or the difference between the start and end timestamps. When both are present, they must agree. Doses and collections share a study clock. Standalone domains mixing dose timestamps with numeric collection hours need a paired timestamp and hour in EX or PC, or a timestamp for study start.

ADPC retains reported concentration units. NCA and PopPK retain a single declared unit and convert mixed concentrations, quantitation limits and predictions to ng/mL. Both record the analysis unit in `CONC_UNIT`. Numeric qualifiers on existing PC results such as `<5` supply the censoring limit.

Existing `PCSTAT=BLQ`, `BLQ`, `CENS` and `MDV`/`PCMDV` flags are honored even when the result field is empty. NCA excludes censored and missing observations. When a collection and dose share a timestamp, an explicit pre-dose label places it before administration and a post-dose label places it after administration.

After generating the domains, `run_workflow.py` writes the following files.

```text
outputs/<run>/workflow/analysis_inputs/
  ADPC.csv
  NCA_INPUT.csv
  POPPK_INPUT.csv
  MANIFEST.yml
```

| File | Intended use | Important limitation |
| --- | --- | --- |
| `ADPC.csv` | ADPC-like concentration analysis input | A development fixture |
| `NCA_INPUT.csv` | NCA pipeline smoke test | Use adapters for specific NCA tools |
| `POPPK_INPUT.csv` | NONMEM-like parser/control-stream smoke test | Check the actual model's control stream separately |
| `MANIFEST.yml` | Counts, warnings and input mapping | Review warnings before use downstream |

To start from an existing SDTM-like directory, run this step independently.

```bash
python3 tools/make_analysis_inputs.py \
  --sdtm-like-dir outputs/<run>/workflow/sdtm_like \
  --out-dir outputs/<run>/workflow/analysis_inputs
```

This checks the connection from domains to analysis inputs. If all PC concentrations are missing, processing stops. Partly missing values produce a manifest warning and `MDV=1` in the PopPK input.

The default PopPK convention uses CMT 1 for doses and 2 for observations. Set both explicitly to match a NONMEM or nlmixr2 model.

```bash
python3 tools/make_analysis_inputs.py \
  --sdtm-like-dir outputs/<run>/workflow/sdtm_like \
  --out-dir outputs/<run>/workflow/analysis_inputs \
  --dose-cmt 1 \
  --observation-cmt 2
```

The same `--dose-cmt` and `--observation-cmt` options are available through `run_workflow.py`.

### Create a descriptive report

Use `analysis_inputs/ADPC.csv` to summarize subject characteristics and concentrations by time point, and plot concentration profiles with ggplot2.

```bash
Rscript tools/report_pk_fixture.R \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/reports/pk_fixture_report \
  --title "<slug> PK fixture report"
```

The command writes the following files.

| File | Content |
| --- | --- |
| `REPORT.md` | Descriptive report in Markdown |
| `subject_numeric_summary.csv` | Summaries of AGE, WT, HEIGHT_CM, BMI, BSA, CREAT_MG_DL and DOSE_MG |
| `subject_categorical_summary.csv` | Counts for SEX, ARM, ACTARM and ROUTE |
| `concentration_summary.csv` | Count, mean, SD, CV, geometric mean, median and other metrics by TIME_H |
| `concentration_profile_linear.png` | Concentrations on the original scale |
| `concentration_profile_log.png` | Log10 plot omitting nonpositive concentrations |
| `REPORT_MANIFEST.yml` | Inputs, outputs, counts and safeguards |

The concentration table groups values by sampling time and reported unit. Rows flagged as missing or below quantification count as missing and are excluded from means and plots, even when an external ADPC retains a numeric result. When several supported mass concentration units occur, the plots convert each observation to `ng/mL` before calculating the mean curve. An entirely unlabelled profile omits the unit from its axis label. A partially labelled profile or an unsupported combination of units causes an error.

This report supports fixture review. It does not provide a submission-ready ADaM report, a VPC/GOF analysis or clinical model qualification.

### Create ADNCA-like data and plots

For single doses, `tools/make_adnca.R` recalculates from `ADPC.csv`. For repeated doses it reads `NCA_SS_SUMMARY.csv` and `TROUGH_SUMMARY.csv`. In both modes it plots the individual profiles in ADPC on linear and log scales. Repeated-dose plots additionally show the steady-state interval in `NCA_SS_INPUT.csv`. Each row supplies its own `CONC_UNIT`. Mixed units are converted to ng/mL. If all units are absent, the plot uses the ADPC profile unit. Partially labelled input raises an error.

For repeated doses, the report checks observation times and quantification flags in `NCA_SS_INPUT.csv`. When the Python `REPEATED_NCA_MANIFEST.yml` and the R package `yaml` are available, it also checks the planned sample times and partial AUC intervals. The ADNCA manifest records the file used under `inputs.repeated_nca_manifest_yml`. This field is `null` when the check uses only CSV data.

When ADPC contains several concentration units (`AVALU`), the script converts values to ng/mL, matching `NCA_INPUT.csv`, before averaging observations at the same time, computing single-dose NCA, and plotting ADPC profiles. It preserves a single reported unit. Legacy ADPC files with no units on any quantified rows default to ng/mL. A missing unit on only some quantified rows is an error. Both single-dose NCA and the ADPC plots exclude rows with `MDV=1`, `BLQ=1`, or `PCSTAT=NOT DONE` and retain measured zero concentrations. Older PC exports can also declare exclusions through `PCMDV`, `CENS`, `PCSTAT=BLQ`, or a below-quantification qualifier in the reported PC result.

Single-dose `AUC0TL` spans the included concentration at dosing (0 h) through the last positive concentration (`TLAST`). Subsequent zero measurements add no area. When the 0 h concentration is unavailable, `AUC0TL`, `AUC0INF`, and `AUCEXTRAP` are empty. Cmax, Tmax, and terminal half-life use the available postdose measurements. Negative-time measurements appear in the plots and are excluded from the single-dose estimates.

The single-dose long and wide tables and subject count include everyone with a concentration record. Subjects with all measurements missing or censored have `N_OBS=0` and blank PK estimates. Plots use only included measurements. If no subject has a usable concentration, the script reports an error.

A rerun removes obsolete steady-state plots or Word outputs only when their checksums match the previous manifest. Files from older manifests without checksums and files replaced after generation are kept.

```bash
# Single dose
Rscript tools/make_adnca.R \
  --analysis-dir outputs/<single-run>/workflow/analysis_inputs \
  --out-dir outputs/<single-run>/workflow/adnca \
  --mode single \
  --title "single-dose ADNCA fixture"

# Repeated oral doses. The auto mode can select repeated mode from summary CSVs.
Rscript tools/make_adnca.R \
  --analysis-dir outputs/<repeated-run>/workflow/analysis_inputs \
  --out-dir outputs/<repeated-run>/workflow/adnca \
  --mode repeated \
  --title "repeated-dose ADNCA fixture"
```

The command writes the following files.

| File | Content |
| --- | --- |
| `ADNCA.csv` | Long-format NCA-like records by USUBJID and PARAMCD |
| `ADNCA_WIDE.csv` | One row per subject for review |
| `concentration_profile_linear.png` / `_log.png` | Linear/log plots using all sample times |
| `steady_state_profile_linear.png` / `_log.png` | Repeated-dose steady-state interval |
| `ADNCA_REPORT.md` / `ADNCA_MANIFEST.yml` | Record of inputs, counts, limitations and outputs |

Single-dose parameters include AUC0TL, CMAX, TMAX, CLAST, AUC0INF, LAMZ and HL_LAMZ. Repeated-dose outputs include AUC0_4SS, AUC4_12SS, AUCTAUSS, CMAXSS, TMAXSS, CPREDOSES, CTROUGHS, CAVGSS, FLUCTSS and TRG* parameters. The time-zero baseline trough is retained with ANL01FL=N and excluded from the analysis. NCA_METHOD records the calculation or input source. AUC units are normalized to forms such as `ng*h/mL` from concentration units. Align methods and metadata with the analysis specification before using a formal NCA tool or preparing CDISC ADaM.

Use the optional Quarto wrapper to distribute the report as a Word document with the same underlying output.

```bash
Rscript tools/render_pk_fixture_quarto.R \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/reports/pk_fixture_quarto \
  --title "<slug> PK fixture report"
```

The wrapper writes these files.

| File | Content |
| --- | --- |
| `pk_fixture_report.qmd` | Quarto source embedding the generated Markdown and PNGs |
| `pk_fixture_report.docx` | Word report |
| `QUARTO_REPORT_MANIFEST.yml` | Template, inputs, outputs and render status |

To customize Word styles, pass `--reference-doc reference.docx`. A reference document controls styling. Computations remain in the QMD and input CSVs.
A starter document is available at `templates/pk_fixture_reference.docx`.

### Generate NCA and PopPK tool adapters

Generate tool-specific NCA and PopPK adapter CSVs from `analysis_inputs/`.

```bash
python3 tools/make_downstream_adapters.py \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/adapters
```

| File | Intended use |
| --- | --- |
| `nca_r.csv` | R NCA parser smoke test |
| `nca_phoenix.csv` | Phoenix-style NCA import |
| `poppk_nonmem.csv` | NONMEM-style control-stream parser |
| `poppk_nlmixr2.csv` | nlmixr2-style parser |
| `MANIFEST.yml` | Adapter outputs, counts and notes |

The R and Phoenix NCA CSVs and the downstream smoke check exclude censored and missing concentrations, including when they read legacy inputs. If the usable concentrations have different units, these outputs use ng/mL.

The adapters map column names and minimum fields. Check each tool's model-specific analysis dataset and control-stream requirements separately.

### Run the downstream end-to-end smoke check

This check combines adapter generation, basic NCA and PopPK parser template creation.

```bash
python3 tools/run_downstream_smoke.py \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/downstream_smoke
```

The check produces these files.

| File | Content |
| --- | --- |
| `DOWNSTREAM_SMOKE_MANIFEST.yml` | status, counts, warnings, limitations |
| `nca_smoke/NCA_SUMMARY.csv` | simple linear-trapezoidal `CMAX`, `TMAX_H`, `AUCLAST` |
| `poppk_smoke/POPPK_PARSE_SUMMARY.yml` | dose/observation row counts |
| `poppk_smoke/nonmem_parser_template.ctl` | NONMEM parser smoke template |
| `poppk_smoke/nlmixr2_parser_template.R` | nlmixr2 parser smoke template |

This exercises the parser and control templates with fixtures. It does not invoke Phoenix, NONMEM or nlmixr2.

If Phoenix, NONMEM or nlmixr2 is installed, configure a repository external validation profile for it.

```bash
python3 tools/run_external_tool_validation.py \
  --downstream-dir outputs/<run>/workflow/downstream_smoke \
  --out-dir outputs/<run>/workflow/external_tool_validation \
  --tools nonmem,nlmixr2 \
  --execute
```

Without `--execute`, this probes command availability only. Configure the [tool profiles](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/external_validation/tool_profiles.yml) for your site.

### Match a site's CSV specification

Use `make_site_adapters.py` for a site's column names and required fields. `make_downstream_adapters.py` builds the standard smoke-test adapters.

```bash
python3 tools/make_site_adapters.py \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --spec-yml external_validation/site_adapter_template.yml \
  --out-dir outputs/<run>/workflow/site_adapters
```

Copy `external_validation/site_adapter_template.yml` and specify output names, input sources, constant values and fields that must be nonblank.

```yaml
adapters:
  site_nca:
    source: ADPC
    output: site_nca.csv
    columns:
      - name: SUBJECT
        source: USUBJID
      - name: TIME
        source: TIME_H
      - name: CONC
        source: AVAL
      - name: DATASET_PURPOSE
        value: workflow_fixture_not_submission_ready
    required_nonblank: [SUBJECT, TIME, CONC]
```

The mapping generates these outputs.

| File | Content |
| --- | --- |
| `site_nca_example.csv` | NCA CSV defined by the site mapping |
| `site_poppk_example.csv` | PopPK CSV defined by the site mapping |
| `SITE_ADAPTER_MANIFEST.yml` | Inputs, mapping spec, outputs, counts and warnings |

This conversion step helps test site imports. The site is responsible for formal ADaM, Phoenix or NONMEM specifications.

## 10. Build a multi-drug demo

The standard five-drug demonstration includes cases with successful comparisons, warnings and model limitations.

```bash
python3 tools/run_harness.py harness_examples/demo_set.yml
```

To use the standalone CLI, run the equivalent command below.

```bash
python3 -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

Look for these outputs.

```text
outputs/demo_set_config/
  DEMO_MANIFEST.yml
  summary.csv
  summary.md
  <drug>/
    raw/sim_full.csv
    workflow/
      reports/simulation_validation.md
      raw/clinical_samples.csv
      sdtm_like/
      analysis_inputs/
```

The per-drug `summary.csv` includes `workflow_status`, `validation_status`, `analysis_adpc_rows`, `analysis_nca_rows`, `analysis_poppk_rows` and `warnings_n`.

The following details affect interpretation.

- Run `python -m tools.pk_fixture_cli` to dispatch to an existing tool.
- `run_harness.py` dispatches from a YAML configuration. A future Shiny Cloud or Tauri launcher could use this interface or `python -m tools.pk_fixture_cli run`.
- `run_demo_set.py` generates the demo's `sim_full.csv` using analytical equations.
- It reads theta from the existing spec and preserves the original `pk.yml`, `targets.yml` and spec.
- The drug-specific parameters used by this Python demo primarily come from `model.theta`. The spec's `iiv` and `residual` blocks serve the mrgsolve runner. Any further implementation must specify whether a value such as `iiv.eta` is a variance or a CV before transforming it.
- The default oral pre-dose value is DV=0/MDV=0. Set `--predose-mdv1` in `run_workflow.py` or `sample_clinical_timepoints.py` to retain the observation at nominal zero while flagging it MDV=1 in PopPK.
- Set `assay.lloq` in new specs. A top-level `lloq` and the compatibility keys `model.assay.lloq` and `model.lloq` are also read. The PC fixture records the assay limit in PCLLOQ. PopPK BLQ rows carry BLQ=1, MDV=1, CENS=1 and LIMIT=LLOQ. The NONMEM/nlmixr2 adapters pass CENS and LIMIT to the external model. Verify the likelihood and selection of censored records in the receiving control stream.
- The assay limit is converted to the reported concentration unit using supported mass-per-volume units. Positive limits in `PCLLOQ`, `LLOQ` and, for censored rows, `LIMIT` must agree within the same sample. Legacy zero values in `LLOQ` and `LIMIT` indicate an unspecified limit.
- For a measured BLQ sample, PCORRES and PCSTRESC give the result in the original and standard units. In the aciclovir example both are `<50` ng/mL. PCSTRESN, PCSTAT and PCREASND are blank. PCBLFL=Y identifies the pre-first-dose baseline. The default PopPK record has blank DV and MDV=1 with CENS and LIMIT retained. Adapt observation inclusion and the likelihood to the receiving model before M3 estimation. [Aciclovir BLQ example]({{ '/en/features/' | relative_url }}#blq).
- The demo generator accepts oral/po/sc/im/iv/iv_bolus/iv_infusion. SC and IM use the same simplified first-order absorption as oral dosing. Unsupported routes raise an error.
- For independently simulated concentrations, pass the runner's `sim_full.csv` to the appropriate post-simulation workflow.
- WARN and FAILED identify numerical limits or boundary cases for the fixture. Clinical assessment is recorded separately.

## 11. Execution interface and app design

Run the harness from the CLI, with the quickstart and this manual as its supported guides. The [app decision]({{ '/en/app-decision/' | relative_url }}) records the reasoning and the possible scope of a future launcher.

A proposed thin launcher would call `run_harness.py` and display the summary, manifest and validation report. Direct editing of `pk.yml` and automatic adoption of calibration results stay outside that interface.

A launcher reads `HARNESS_STATUS.json` and can display the harness manifest, summary, validation report or CSVs. See the [launcher contract]({{ '/en/launcher-contract/' | relative_url }}).

## 12. Supply a subject characteristics CSV

In this example, 100 subjects in arm A receive a single 200 mg oral fixture dose, matching `drugs/aciclovir/spec_pk1_oral.yml`. For another drug, use the arm and amount per administration recorded in that spec's `regimen.arms`.

```bash
Rscript -e 'install.packages("simPop", repos="https://cloud.r-project.org")'
Rscript tools/make_simpop_subjects.R \
  --out subjects/subjects.csv \
  --n 100 \
  --dose-mg 200 \
  --seed 20260217

python3 tools/validate_subjects_csv.py subjects/subjects.csv \
  --expected-n 100 \
  --allowed-arm A
```

When generating EX from a source-referenced spec, the workflow checks dose and arm in subject and sampling records, and the reference weight of a fixed-weight scenario, against the spec. The example generates different weights by subject. For a fixed-weight scenario, supply subjects with its specified weight.

Use simPop for characteristics such as age, sex and weight. It supplies no evidence for PK variation, CL, V, KA or ETA.

`make_simpop_subjects.R` also writes optional HEIGHT_CM. When `--subjects-csv` is passed to `make_sdtm_like_domains.py`, this contributes to height, BMI and BSA in VS.

The built-in subjects are for lightweight workflow tests. Supply `subjects_csv` or simPop to change the demographics. WT, AGE, SEX and CREAT reach the SDTM-like and analysis inputs. The analytical PK model does not use them to predict CL, V, KA or F.

```bash
python3 tools/make_sdtm_like_domains.py \
  --clinical-samples outputs/<run>/raw/clinical_samples.csv \
  --spec drugs/<slug>/spec_pk1_oral.yml \
  --subjects-csv subjects/subjects.csv \
  --out-dir outputs/<run>/sdtm_like
```

## 13. Update parameters from source material

Source collection and parameter updates are a separate workflow. See the [source collection guide]({{ '/en/harvest/' | relative_url }}).

```mermaid
flowchart LR
    A[Literature / Label sources] --> B[harvest_and_generate.py]
    B --> C{PK update candidate}
    C -->|source/raw/unit/formula review| D["drugs/#lt;slug#gt;/pk.yml"]
    D --> E[spec_pk1_*.yml / targets.yml]
    E --> F[Simulation runner]
    F --> G[raw/sim_full.csv]
    G --> H[run_workflow.py]
    H --> I[validation report / MANIFEST / trace]
    H --> J[clinical_samples.csv / SDTM-like CSV]
    H --> L[ADPC-like / NCA / PopPK input CSV]
    I --> K[calibration or review artifact]
    K -. not merged automatically .-> D
```

| Component | Role | Guardrail |
| --- | --- | --- |
| `run_workflow.py` | Validate and sample concentrations, generate domains and analysis inputs | Preserves `pk.yml` |
| `validate_simulation.py` | Reports OK, WARN or FAILED | Does not automatically fit or optimize parameters |
| `harvest_and_generate.py` | Proposes parameter updates from sources | Maintains source, raw, parsed and derived mapping |
| `pk.yml` | Canonical PK summary | Exclude unsupported estimates and calibration artifacts |
| Calibration artifact | Demo, calibration and review results | Store separately from canonical values |

Example commands are shown below.

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs.yml \
  --repo .

python tools/rebuild_index.py .
make harness-check
```

Apply the following source-handling rules.

- Retain the source URL and raw text.
- Preserve links between `pk_raw`, `pk_parsed` and `derived`.
- Document unit conversions and derivations.
- Determine the basis of each CL and V value from the original study design, calculation and definition. An oral product label can include systemic values from an IV study. Record uncertainty when the basis remains unresolved.
- Keep calibration output separate from canonical `pk.yml`.

## 14. Command reference

| Purpose | Command |
| --- | --- |
| Full harness check | `make harness-check` |
| Library consistency | `make validate` |
| Unit tests | `make test` |
| Reproducibility check | `make regen-check` |
| Regenerate examples | `make examples-check` |
| Environment check | `make doctor` |
| Standalone CLI help | `python3 -m tools.pk_fixture_cli --help` |
| Validate a manifest | `python3 tools/validate_manifest.py outputs/<run>/workflow/MANIFEST.yml` |
| Run a harness configuration | `python3 tools/run_harness.py harness_examples/demo_set.yml` |
| Post-simulation workflow | `python3 tools/run_workflow.py --sim-full outputs/<run>/raw/sim_full.csv --drug <slug> --times 0,0.5,1,2,4,8,12,24 --out-dir outputs/<run>/workflow` |
| Set concentration units | `python3 tools/run_workflow.py --sim-full outputs/<run>/raw/sim_full.csv --drug <slug> --times 0,0.5,1,2,4,8,12,24 --pc-conc-unit ng/mL --out-dir outputs/<run>/workflow` |
| Multi-drug demo | `python3 tools/run_harness.py harness_examples/demo_set.yml` |
| Use existing SDTM-like skeletons | `python3 tools/run_workflow.py --sim-full outputs/<run>/raw/sim_full.csv --drug <slug> --times 0,0.5,1,2,4,8,12,24 --dm-csv existing/DM.csv --vs-csv existing/VS.csv --lb-csv existing/LB.csv --pc-csv existing/PC_skeleton.csv --out-dir outputs/<run>/workflow` |
| Validate a simulation | `python3 tools/validate_simulation.py outputs/<run>/raw/sim_full.csv --pk drugs/<slug>/pk.yml --targets drugs/<slug>/targets.yml --out-md outputs/<run>/reports/simulation_validation.md` |
| Extract sample times | `python3 tools/sample_clinical_timepoints.py outputs/<run>/raw/sim_full.csv --times 0,0.5,1,2,4,8,12,24 --out outputs/<run>/raw/clinical_samples.csv` |
| Generate SDTM-like CSVs | `python3 tools/make_sdtm_like_domains.py --clinical-samples outputs/<run>/raw/clinical_samples.csv --spec drugs/<slug>/spec_pk1_oral.yml --out-dir outputs/<run>/sdtm_like` |
| Generate analysis inputs | `python3 tools/make_analysis_inputs.py --sdtm-like-dir outputs/<run>/workflow/sdtm_like --out-dir outputs/<run>/workflow/analysis_inputs` |
| Set PopPK compartment conventions | `python3 tools/make_analysis_inputs.py --sdtm-like-dir outputs/<run>/workflow/sdtm_like --out-dir outputs/<run>/workflow/analysis_inputs --dose-cmt 1 --observation-cmt 2` |
| Generate NCA/PopPK adapters | `python3 tools/make_downstream_adapters.py --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/adapters` |
| Downstream end-to-end check | `python3 tools/run_downstream_smoke.py --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/downstream_smoke` |
| Probe external tools | `python3 tools/run_external_tool_validation.py --downstream-dir outputs/<run>/workflow/downstream_smoke --out-dir outputs/<run>/workflow/external_tool_validation` |
| Generate site adapter CSVs | `python3 tools/make_site_adapters.py --analysis-dir outputs/<run>/workflow/analysis_inputs --spec-yml external_validation/site_adapter_template.yml --out-dir outputs/<run>/workflow/site_adapters` |
| Validate adapter contracts | `python3 tools/validate_downstream_adapters.py outputs/<run>/workflow/downstream_smoke/adapters` |
| Render the manifest viewer | `python3 tools/render_manifest_viewer.py outputs/<run>/workflow/MANIFEST.yml --out-html outputs/<run>/workflow/manifest_viewer.html` |
| Generate a descriptive report | `Rscript tools/report_pk_fixture.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/reports/pk_fixture_report --title "<slug> PK fixture report"` |
| Generate ADNCA-like data and plots | `Rscript tools/make_adnca.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/adnca --mode auto --title "<slug> ADNCA fixture"` |
| Render a Quarto Word report | `Rscript tools/render_pk_fixture_quarto.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/reports/pk_fixture_quarto --title "<slug> PK fixture report"` |
| Validate the subject CSV | `python3 tools/validate_subjects_csv.py subjects/subjects.csv --expected-n 100 --allowed-arm A` |

## 15. Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Simulation validation returns WARN | Half-life or AUC differs from its target | Keep and review the report with the fixture |
| Simulation validation returns FAILED | One-compartment limit, clearance/volume basis or conflict between reference values | Inspect attainability warnings and review the source before use, or explicitly designate a stress test |
| Sampling reports a time out of range | The requested time falls outside the simulation horizon | Extend `sampling.t_end_h` and rerun, or select times within the existing horizon |
| Exact sampling fails | The CSV has no row for the requested time | Use linear, log-linear or nearest when appropriate |
| Domain generation cannot read concentrations | DV is missing from `clinical_samples.csv` | Set `--pc-conc-col CP` or the actual concentration column name |
| Unexpected concentration unit | Input unit is missing or differs from the site's unit | Specify `--pc-conc-unit` or check DV_UNIT, DVU, CONC_UNIT or PCSTRESU |
| Concentrations are missing in an existing PC skeleton | Subject and PCTPTNUM/PCTPT/PCELTM keys do not match | Check the time-point keys in the skeleton |
| Analysis input generation stops | All PC concentrations are missing | Check PCSTRESN, PCORRES, DV, CP or IPRED |
| PopPK CMT differs from the control stream | Fixture defaults follow the smoke-test parser's convention | Set `--dose-cmt` and `--observation-cmt` to match the actual model |
| R descriptive report cannot find ggplot2 | R package is missing | Install with `install.packages("ggplot2")`. The main harness runs independently. |
| Quarto wrapper cannot render Word | Quarto CLI is missing or restricted | Install Quarto or use the Markdown, PNG and CSV outputs from `report_pk_fixture.R` |
| A skeleton is missing required columns | The generator lacks the minimum domain fields | Check the requirements for DM/VS/LB/EX/PC |
| Need to check all manifests | Output schema needs verification | Run `python3 tools/validate_manifest.py --recursive outputs/<run>` |
| The demo reports WARN | Differences among theta, targets and PK summaries, one-compartment limitations or engine differences | Review the summaries and drug-specific reports before changing a source parameter |
| Site adapter reports a missing source column | The mapping names a column absent from ADPC, NCA_INPUT or POPPK_INPUT | Check the actual column names in the analysis inputs and edit the site mapping |
| Subject and PC IDs do not match | IDs differ between the subjects CSV and clinical samples | Inspect manifest warnings. Use `--strict-subject-match` to stop on a mismatch. |
| simPop is unavailable | Package missing or environment-dependent error | Use the default population settings for a run without simPop |

## 16. Explain the workflow to reviewers

Suggested description for reviewers

> This harness generates literature-scale PK-like synthetic data for SDTM/ADaM/NCA/PopPK workflow testing. It is not intended for clinical inference, dose selection, or regulatory model qualification.

Share the following materials as applicable.

- `docs/USER_GUIDE.md`
- The drug's `drugs/<slug>/pk.yml`
- The drug's `targets.yml`
- The `spec_pk1_*.yml` used for the run
- `outputs/<run>/reports/simulation_validation.md`
- The sampled `clinical_samples.csv`
- The generated SDTM-like domain CSVs if applicable
- The SDTM-like `MANIFEST.yml`
- `outputs/<run>/workflow/analysis_inputs/*.csv`
- `outputs/<run>/workflow/analysis_inputs/MANIFEST.yml`
- `outputs/<run>/workflow/site_adapters/SITE_ADAPTER_MANIFEST.yml` for a site adapter run
- `outputs/<run>/workflow/reports/pk_fixture_report/REPORT.md` for a descriptive report
- `outputs/<run>/workflow/reports/pk_fixture_quarto/pk_fixture_report.docx` if sharing Word output
- `outputs/demo_set_config/summary.csv` and `summary.md` for the standard multi-drug run
- `docs/APP_DECISION.md` when discussing the execution interface
- `docs/LAUNCHER_CONTRACT.md` when integrating a launcher

## 17. Before sharing the output

```text
[ ] Selected a drug from INDEX.csv
[ ] Ran the selected spec with the intended runner
[ ] Located raw/sim_full.csv
[ ] Produced the validation report, sampled concentrations, domains, analysis inputs, manifest and trace
[ ] Checked concentration units and PopPK compartments against the receiving site's specification
[ ] Recorded the interpretation of OK, WARN and FAILED
[ ] Used the ADPC, NCA and PopPK CSVs in the downstream workflow
[ ] Generated the tool-specific adapter if needed
[ ] Matched site column names and required fields with make_site_adapters.py if needed
[ ] Generated descriptive subject and concentration summaries with report_pk_fixture.R if needed
[ ] Generated the Word report with render_pk_fixture_quarto.R if needed
[ ] Reviewed summary.csv and summary.md for all drugs in a multi-drug demonstration
```
