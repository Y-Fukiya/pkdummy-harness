---
layout: page
title: "Launcher inputs, outputs and status"
lang: en
lang_pair: /LAUNCHER_CONTRACT.html
permalink: /en/launcher-contract/
---

# Launcher inputs, outputs and status

A CLI, Shiny or desktop front end can use the same YAML to start the harness. A launcher selects the inputs, invokes the command and reads the output files.

Use a new or empty output directory for each run. An occupied destination returns an error before any files are written. Launchers must check the exit code before reading results from that path. For single-dose `demo_set` and `post_simulation`, select either `sampling.times_h` or `sampling.schedule_csv`. The CSV requires `NOMTIME_H` and optionally accepts `TPT` and `TPTNUM`. Both modes apply `validation.warn_rel` and `validation.fail_rel` to the numerical checks.

## Run

```bash
python3 -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

The equivalent script entry is:

```bash
python3 tools/run_harness.py harness_examples/demo_set.yml
```

## Input configurations

One YAML configuration describes the job. The first example selects the demo engine and sampling schedule. The second starts post-processing from an existing concentration file.

```yaml
version: "0.1"
mode: demo_set
drugs_dir: drugs
out_dir: outputs/demo_set_config
drugs:
  - albuterol
  - alprazolam
simulation:
  engine: analytical_demo
sampling:
  times_h: [0, 0.5, 1, 2, 4, 8, 12, 24]
validation:
  allow_failed: true
```

```yaml
version: "0.1"
mode: post_simulation
out_dir: outputs/<run>/workflow
inputs:
  sim_full_csv: outputs/<run>/raw/sim_full.csv
  drug: aciclovir
  drugs_dir: drugs
sampling:
  times_h: [0, 0.5, 1, 2, 4, 8, 12, 24]
validation:
  allow_failed: false
```

To fill existing domain skeletons, add the following input paths:

```yaml
existing_domains:
  dm_csv: existing/DM.csv
  vs_csv: existing/VS.csv
  lb_csv: existing/LB.csv
  pc_csv: existing/PC_skeleton.csv
```

## Read the outputs

Look for `HARNESS_STATUS.json` and `HARNESS_MANIFEST.yml` at the output root. The status object contains the run mode, overall status, warnings, counts and paths to the summaries. Follow the paths in the actual run. The example below illustrates the schema.

```json
{
  "schema": "pk_fixture_harness_status_v0.1",
  "mode": "demo_set",
  "status": "WARN",
  "out_dir": "outputs/demo_set_config",
  "warnings_n": 3,
  "outputs": {
    "summary_csv": "outputs/demo_set_config/summary.csv",
    "summary_md": "outputs/demo_set_config/summary.md"
  },
  "counts": {
    "drugs": 5,
    "ok_workflows": 2,
    "warn_workflows": 3,
    "failed_workflows": 0
  }
}
```

| Outcome | Exit code | Handling |
| --- | ---: | --- |
| OK | 0 | Preview or download the generated CSVs. |
| WARN | 0 | Show warnings alongside previews and downloads. |
| FAILED | 1 | Display the reason and check which outputs exist before downstream use. |
| Configuration, I/O or runtime error | 1 | Inspect logs and any status or manifest written before the failure. |

## Optional reports

Create a read-only HTML view of a manifest:

```bash
python3 tools/render_manifest_viewer.py outputs/<run>/workflow/MANIFEST.yml \
  --out-html outputs/<run>/workflow/manifest_viewer.html
```

Generate subject and timepoint summaries and linear/log concentration plots:

```bash
Rscript tools/report_pk_fixture.R \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/reports/pk_fixture_report \
  --title "<slug> PK fixture report"
```

The R report produces `REPORT.md`, subject and concentration summary CSVs, two PNG plots and `REPORT_MANIFEST.yml`. A Quarto wrapper produces `pk_fixture_report.docx`, its QMD and `QUARTO_REPORT_MANIFEST.yml`. Pass a Word style reference through `--reference-doc` if required.

```bash
Rscript tools/render_pk_fixture_quarto.R \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/reports/pk_fixture_quarto \
  --title "<slug> PK fixture report"
```

## Integration boundaries

A launcher uses the canonical configuration and exposes the trace, manifest, warnings and outputs. Keep calibration and evidence review separate from workflow execution. The analytical demo is a smoke-test engine. Descriptive reports and SDTM-like/ADPC-like outputs serve development and parser tests.

For a Shiny or Posit deployment, verify the R/mrgsolve dependencies on the target runtime and define retention and access for uploaded data. A Tauri client can call the Python runtime locally and show status, summaries, manifests and previews. Rtools is needed only for relevant R workflows on Windows.

External execution is optional. Configure tool locations and licenses in `external_validation/tool_profiles.yml` before requesting execution.

```bash
python3 tools/run_external_tool_validation.py \
  --downstream-dir outputs/<run>/workflow/downstream_smoke \
  --out-dir outputs/<run>/workflow/external_tool_validation \
  --tools nonmem,nlmixr2 \
  --execute
```
