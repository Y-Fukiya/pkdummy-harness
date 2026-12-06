---
layout: page
title: Quickstart for the PK fixture harness
permalink: /en/quickstart/
lang: en
lang_pair: /QUICKSTART.html
---

# Quickstart: PK-like Dummy Data Harness

For a first run, [generate CSVs for one drug and three subjects]({{ '/en/guide/' | relative_url }}#cli). This walkthrough uses five drugs to explore warnings and failures.

Run a multi-drug demo and inspect the SDTM-like, ADPC-like, NCA and PopPK outputs.

The harness produces synthetic PK datasets for developing and testing SDTM → ADaM → NCA / PopPK workflows. Clinical inference and dose design are outside its scope.

For a 50-subject run, use `python3 -m tools.pk_fixture_cli run harness_examples/demo_alprazolam_50.yml`. [Alprazolam configuration and expected row counts]({{ '/en/guide/' | relative_url }}#fifty-subjects)

## 1. What You Will Run

```mermaid
flowchart LR
    A["harness_examples/demo_set.yml"] --> B["run_harness.py"]
    B --> C["run_demo_set.py"]
    C --> D["raw/sim_full.csv"]
    D --> E["run_workflow.py"]
    E --> F["clinical_samples.csv"]
    E --> G["SDTM-like DM/VS/LB/EX/PC"]
    E --> H["ADPC.csv / NCA_INPUT.csv / POPPK_INPUT.csv"]
    E --> I["MANIFEST.yml / trace.log / summary"]
```

`run_demo_set.py` uses the theta values in the selected specs and a Python analytical solution to generate a demonstration `sim_full.csv`. It runs without an external mrgsolve installation.

`run_harness.py` reads a configuration and dispatches the underlying tools. Different launchers can use the same configuration.

The standalone CLI is `tools/pk_fixture_cli.py`. Run `python3 -m tools.pk_fixture_cli ...` from the repository root after cloning it. Use `--help` for the main workflows and `--help-all` for every command, including optional integrations.

See the [launcher input and output contract]({{ '/en/launcher-contract/' | relative_url }}) when integrating a UI.

The [detailed workflow diagram]({{ '/assets/pk-harness-process.drawio' | relative_url }}) is editable in draw.io. A second diagram covers single and repeated doses, mrgsolve and ADNCA. [draw.io]({{ '/assets/pkdummy-workflow.drawio' | relative_url }}) · [PNG]({{ '/assets/pkdummy-workflow.png' | relative_url }}) · [Process flow]({{ '/en/process-flow/' | relative_url }})

To inspect example output first, open the small versioned fixtures for [aciclovir](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/examples/minimal_aciclovir) and [intravenous albuterol](https://github.com/Y-Fukiya/pkdummy-harness/tree/main/examples/minimal_albuterol_iv).

## 2. Install And Check

Run these commands from the repository root.

```bash
python3 -m pip install -r requirements.txt
make validate
```

A successful `make validate` checks that the harness can read the drug templates and required files and that the repository structure passes its checks.

To check which dependencies are available, run either command.

```bash
make doctor
python3 -m tools.pk_fixture_cli doctor
```

To regenerate the versioned examples and compare them with the committed files, run this check.

```bash
make examples-check
```

To check whether a third party can reproduce the run using the README, run the acceptance check.

```bash
python3 -m pip install -r requirements-dev.txt
make acceptance-check
```

To validate the configuration alone, run this command.

```bash
python3 tools/validate_harness_config.py harness_examples/demo_set.yml
```

## 3. Run Multi-drug Demo

The standard demo includes successful comparisons, warnings and examples that expose model limitations.

```bash
python3 tools/run_harness.py harness_examples/demo_set.yml
```

The standalone CLI runs the same configuration.

```bash
python3 -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

The main outputs are shown below.

```text
outputs/demo_set_config/
  HARNESS_MANIFEST.yml
  HARNESS_STATUS.json
  DEMO_MANIFEST.yml
  summary.csv
  summary.md
  albuterol/
    raw/sim_full.csv
    workflow/
      MANIFEST.yml
      reports/simulation_validation.md
      raw/clinical_samples.csv
      sdtm_like/
        DM.csv
        VS.csv
        LB.csv
        EX.csv
        PC.csv
      analysis_inputs/
        ADPC.csv
        NCA_INPUT.csv
        POPPK_INPUT.csv
        MANIFEST.yml
```

## 4. Read The Summary

```bash
cat outputs/demo_set_config/summary.md
```

Read the columns together.

| Column | Meaning |
| --- | --- |
| `Workflow` | Processing status across the downstream steps |
| `Validation` | Numerical checks on AUC, half-life and other PK metrics |
| `ADPC rows` | Row count for the ADPC-like output |
| `NCA rows` | Row count for the NCA input |
| `PopPK rows` | Row count for the NONMEM-like input |
| `Warnings` | Discrepancies with the literature target or spec theta, for example |

Inspect WARN and FAILED cases to test how downstream software handles an out-of-range result. They also describe limits on interpreting the simulated profiles.

## 5. Check Downstream Inputs

Check the files in each drug's `analysis_inputs` directory.

```bash
head outputs/demo_set_config/albuterol/workflow/analysis_inputs/ADPC.csv
head outputs/demo_set_config/albuterol/workflow/analysis_inputs/NCA_INPUT.csv
head outputs/demo_set_config/albuterol/workflow/analysis_inputs/POPPK_INPUT.csv
cat outputs/demo_set_config/albuterol/workflow/analysis_inputs/MANIFEST.yml
```

| File | Intended use | Limitation |
| --- | --- | --- |
| `ADPC.csv` | ADPC-like parser and ADaM workflow smoke tests | A synthetic fixture for development |
| `NCA_INPUT.csv` | NCA pipeline smoke tests | Use an adapter for tool-specific columns |
| `POPPK_INPUT.csv` | NONMEM-like parser and control-stream smoke tests | Adapt the data to the model you intend to run |
| `MANIFEST.yml` | Check inputs, counts and warnings | Inspect warnings before passing files downstream |

## 6. Generate A Descriptive Report

The R report reads the ADPC-like output to summarize subject characteristics and concentrations by time point and to plot concentration profiles with ggplot2.

```bash
Rscript tools/report_pk_fixture.R \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --out-dir outputs/demo_set_config/albuterol/workflow/reports/pk_fixture_report \
  --title "albuterol PK fixture report"
```

The report creates these files.

| File | Content |
| --- | --- |
| `REPORT.md` | Subject characteristics, concentration summaries and linear/log plots |
| `subject_numeric_summary.csv` | Age, weight, height, BMI, body surface area, creatinine and other numerical variables |
| `subject_categorical_summary.csv` | Sex, arm, route and other categories |
| `concentration_summary.csv` | Count, mean, SD, CV, geometric mean and median at each `TIME_H` |
| `concentration_profile_linear.png` | Linear concentration plot |
| `concentration_profile_log.png` | Log10 concentration plot, omitting nonpositive values |

This descriptive report helps you inspect fixtures. It does not qualify a clinical model or produce a submission-ready ADaM report.

## 6.1 Generate ADNCA-like Records and Concentration Plots

For a single dose, the analysis reads `ADPC.csv`, uses the linear-up/log-down trapezoidal rule, finds Cmax and Tmax, and estimates terminal lambda-z when a suitable decreasing tail is available. For repeated doses it reads `NCA_SS_SUMMARY.csv`, `TROUGH_SUMMARY.csv` and `NCA_SS_INPUT.csv` to produce steady-state NCA, troughs and concentration plots over the steady-state interval.

The single-dose example uses albuterol from the five-drug demo above. The separate 50-subject, single-dose apixaban configuration stops before downstream generation when its half-life check fails in strict mode. To prepare the repeated-dose inputs, run the dedicated configuration shown below.

```bash
# Single dose
Rscript tools/make_adnca.R \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --out-dir outputs/demo_set_config/albuterol/workflow/adnca \
  --title "Albuterol single-dose ADNCA fixture"

# Repeated oral doses. The auto mode detects the summary CSV and selects repeated mode.
python3 -m tools.pk_fixture_cli run harness_examples/demo_repeated_oral_trough_ss_50.yml
Rscript tools/make_adnca.R \
  --analysis-dir outputs/demo_repeated_oral_trough_ss_50/apixaban/workflow/analysis_inputs \
  --out-dir outputs/demo_repeated_oral_trough_ss_50/apixaban/workflow/adnca \
  --title "Apixaban repeated-dose ADNCA fixture"
```

The outputs include `ADNCA.csv` (long format), `ADNCA_WIDE.csv` (one row per subject), `ADNCA_REPORT.md`, `ADNCA_MANIFEST.yml`, and linear/log plots. Repeated-dose mode also writes `steady_state_profile_linear.png` and `steady_state_profile_log.png`. It retains the baseline trough at time zero with `ANL01FL=N` and excludes it from the analysis. These ADNCA-like outputs exercise an analysis pipeline.

To share a Word version, render the same inputs with Quarto.

```bash
Rscript tools/render_pk_fixture_quarto.R \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --out-dir outputs/demo_set_config/albuterol/workflow/reports/pk_fixture_quarto \
  --title "albuterol PK fixture report"
```

The outputs are `pk_fixture_report.qmd`, `pk_fixture_report.docx` and `QUARTO_REPORT_MANIFEST.yml`. To apply Word styles, pass `--reference-doc reference.docx`.
A starter reference document is included at `templates/pk_fixture_reference.docx`.

## 7. Generate Tool-specific Adapter CSVs

Generate tool-specific NCA and PopPK adapter CSVs from the analysis inputs.

```bash
python3 tools/make_downstream_adapters.py \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --out-dir outputs/demo_set_config/albuterol/workflow/adapters
```

The adapters have the following purposes.

| File | Intended use |
| --- | --- |
| `nca_r.csv` | Smoke-test an R NCA parser |
| `nca_phoenix.csv` | Check Phoenix-style NCA imports |
| `poppk_nonmem.csv` | Check a NONMEM-style control-stream parser |
| `poppk_nlmixr2.csv` | Check an nlmixr2-style parser |

The adapters map columns. Verify the requirements of the analysis and the installed tool before use.

To match site-specific column names and requirements, run the mapping tool.

```bash
python3 tools/make_site_adapters.py \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --spec-yml external_validation/site_adapter_template.yml \
  --out-dir outputs/demo_set_config/albuterol/workflow/site_adapters
```

Copy `external_validation/site_adapter_template.yml` and edit it to match your site's NCA/PopPK data specification.

To run adapter generation, basic NCA and PopPK parser template generation together, use the smoke check.

```bash
python3 tools/run_downstream_smoke.py \
  --analysis-dir outputs/demo_set_config/albuterol/workflow/analysis_inputs \
  --out-dir outputs/demo_set_config/albuterol/workflow/downstream_smoke
```

Review `DOWNSTREAM_SMOKE_MANIFEST.yml` for the results. This tests the end-to-end connection. Official Phoenix, NONMEM and nlmixr2 validation requires the corresponding external tool.

## 8. Two Input Patterns

Choose the path that matches your inputs.

| Pattern | Command path | What happens |
| --- | --- | --- |
| Generate domain files | `sim_full.csv` → `run_workflow.py` | Creates `clinical_samples.csv`, SDTM-like domains and analysis inputs |
| Use existing DM/LB/VS/PC skeletons | `run_workflow.py --dm-csv --vs-csv --lb-csv --pc-csv` | Preserves existing DM/VS/LB and fills concentrations in the PC skeleton |

To use existing skeletons, supply their paths.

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

Specify each nominal sample time once in `--times`, `sampling.times_h`, or a schedule CSV. An external `sim_full.csv` requires one concentration observation (`EVID=0`) per subject and time. A dose event (`EVID=1`) may share the observation's time.

PC records are matched using subject plus time point. Matching prefers `USUBJID + PCTPTNUM`, then `USUBJID + PCTPT`, then `USUBJID + PCELTM/TIME`.
Before the run, the tool checks for the minimum columns. DM requires `USUBJID`, VS requires `USUBJID/VSTESTCD/VSSTRESN`, LB requires `USUBJID/LBTESTCD/LBSTRESN`, and PC requires `USUBJID` plus its time-point matching columns.

## 9. External Runner Pattern

To use your own mrgsolve runner, generate `sim_full.csv` locally and run the post-simulation steps through the harness.

The repository also includes a runner for comparative testing.

```bash
Rscript tools/mrgsolve_runner.R \
  --spec drugs/apixaban/spec_pk1_oral.yml \
  --out outputs/mrgsolve_demo/apixaban/raw/sim_full.csv \
  --n-subjects 50 --seed 20260217
```

The [mrgsolve runner guide]({{ '/en/mrgsolve-runner/' | relative_url }}) covers `tools/mrgsolve_runner.R`, IV infusion, repeated doses and comparison with Python's `analytical_demo`.

The two generators provide independent ways to exercise the workflow.

For repeated oral doses, use the dedicated configuration. It separates dosing events and observations before downstream analysis.


```bash
python3 tools/run_harness.py \
  harness_examples/demo_repeated_oral_trough_ss_50_mrgsolve.yml
```

```bash
Rscript <mrgsolve-runner> drugs/<slug>/spec_pk1_oral.yml

python3 tools/run_workflow.py \
  --sim-full outputs/<run>/raw/sim_full.csv \
  --drug <slug> \
  --times 0,0.5,1,2,4,8,12,24 \
  --out-dir outputs/<run>/workflow
```

## 10. What To Show Reviewers

For review by clinical pharmacologists, statisticians or programmers, share the files that link settings and results.

```text
drugs/<slug>/pk.yml
drugs/<slug>/targets.yml
drugs/<slug>/spec_pk1_*.yml
outputs/<run>/workflow/reports/simulation_validation.md
outputs/<run>/workflow/reports/pk_fixture_report/REPORT.md
outputs/<run>/workflow/reports/pk_fixture_quarto/pk_fixture_report.docx
outputs/<run>/workflow/MANIFEST.yml
outputs/<run>/workflow/trace.log
outputs/<run>/workflow/sdtm_like/MANIFEST.yml
outputs/<run>/workflow/analysis_inputs/MANIFEST.yml
```

Start a multi-drug review with `outputs/demo_set_config/summary.md`.
The run-level `MANIFEST.yml` records SHA-256 `output_checksums` for generated CSVs and reports.
For an audit run with a fixed timestamp, use `run_workflow.py --reproducible` and `SOURCE_DATE_EPOCH`.


## 11. Completion Checklist

```text
[ ] make validate passed
[ ] Checked the environment with make doctor if needed
[ ] Checked versioned output formats with make examples-check
[ ] run_harness.py completed
[ ] Reviewed OK, WARN and FAILED in summary.md
[ ] Inspected the ADPC, NCA and PopPK inputs for at least one drug
[ ] Generated a descriptive report with report_pk_fixture.R if needed
[ ] Generated a Word report with render_pk_fixture_quarto.R if needed
[ ] Generated tool-specific adapter CSVs with make_downstream_adapters.py if needed
[ ] Ran the downstream E2E check with run_downstream_smoke.py if needed
[ ] Checked MANIFEST.yml with validate_manifest.py if needed
[ ] Retained MANIFEST.yml and trace.log
[ ] Verified that no step automatically changed pk.yml
```

For individual options, examples and troubleshooting, see the [user manual]({{ '/en/user-guide/' | relative_url }}).
