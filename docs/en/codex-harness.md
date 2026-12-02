---
layout: page
title: Operating and editing the harness with Codex
permalink: /en/codex-harness/
lang: en
lang_pair: /CODEX_HARNESS.html
---

# pkdummy-harness Codex Notes

These notes explain how contributors and agents work on the repository. For operating instructions, see the [user manual]({{ '/en/user-guide/' | relative_url }}).

Start with the [quickstart]({{ '/en/quickstart/' | relative_url }}) to run a demo. The manual covers individual commands, and this page covers repository maintenance.

The standard execution interface is the CLI with documentation. The [app decision]({{ '/en/app-decision/' | relative_url }}) describes the proposed scope of a future thin launcher or manifest viewer.

A Shiny Cloud, Tauri or CLI launcher can call `run_harness.py` and read `HARNESS_STATUS.json`. See the [launcher contract]({{ '/en/launcher-contract/' | relative_url }}).

The root `CLAUDE.md` points Claude Code to the same repository instructions in `AGENTS.md` that Codex uses.

## Scope

The harness generates reproducible synthetic PK fixtures for testing the SDTM → ADaM → NCA / PopPK workflow. Its scope excludes clinical model validation, dose design and regulatory qualification.

## Required Checks

After a routine change, run the consistency check.

```bash
make validate
```

After changing code, unit conversion, generation logic, a drug YAML or the index, run the full check.

```bash
make harness-check
```

The checks include the following.

- `make validate` checks the drug summaries, targets, specs and repository hygiene.
- `make test` runs unit tests for parsing, unit conversion, template generation and simulation validation.
- `make regen-index-check` checks that `INDEX.csv` can be reproduced from the drug files.

## File Responsibilities

| Path | Role | Edit policy |
| --- | --- | --- |
| `drugs/<slug>/pk.yml` | Source, raw, parsed and derived PK summary | For each numerical change record its basis, units and formula. |
| `drugs/<slug>/targets.yml` | AUC and half-life comparison targets | Keep targets consistent with the cited value or calculation. |
| `drugs/<slug>/spec_pk1_*.yml` | One-compartment spec | Use as a workflow fixture. |
| `tools/harvest_and_generate.py` | Collects DailyMed/PubMed material and generates templates | Maintain the source-based update path. |
| `tools/pk_fixture_cli.py` | The standalone module entry point `python -m tools.pk_fixture_cli` | Dispatch to existing tools, preserving the PK settings. |
| `tools/run_harness.py` | Runs a demo or post-simulation workflow from YAML | Preserve PK values regardless of the caller. |
| `tools/run_workflow.py` | Validates a concentration file, samples time points, generates domains and analysis inputs, and writes a trace | Operates downstream of the runner. |
| `tools/run_demo_set.py` | Generates analytical demo concentrations and invokes the workflow for each drug | Keep this path distinct from mrgsolve. |
| `tools/validate_harness_config.py` | Validates the harness configuration | Catch configuration errors before executing. |
| `tools/validate_simulation.py` | Recalculates AUC, Cmax, Tmax and half-life from `sim_full.csv` | Checks numerical results without fitting parameters. |
| `tools/sample_clinical_timepoints.py` | Extracts nominal clinical samples from dense output | Provides sparse records for downstream fixtures. |
| `tools/make_sdtm_like_domains.py` | Generates a limited set of DM/VS/LB/EX/PC CSVs and their manifest | These domain-shaped fixtures are for software testing. |
| `tools/make_analysis_inputs.py` | Generates ADPC-like, NCA and PopPK input CSVs and a manifest | Use the output for parser and control-stream tests. |
| `tools/make_downstream_adapters.py` | Maps analysis CSVs to R NCA, Phoenix, NONMEM and nlmixr2 conventions | Check the receiving tool's real data contract separately. |
| `tools/make_site_adapters.py` | Generates site-specific CSVs and `SITE_ADAPTER_MANIFEST.yml` from YAML mappings | Handles site-specific column requirements. |
| `tools/validate_downstream_adapters.py` | Tests the repository's adapter CSV contract | External tool qualification is separate. |
| `tools/run_downstream_smoke.py` | Exercises adapter generation, basic NCA and PopPK parser templates | Smoke tests use fixtures and do not invoke Phoenix, NONMEM or nlmixr2. |
| `tools/run_external_tool_validation.py` | Uses profiles for optional external tool validation | Probes availability unless `--execute` is supplied. Provide your own installed, licensed tools. |
| `tools/render_manifest_viewer.py` | Renders `MANIFEST.yml` as static HTML | Read-only viewer. |
| `tools/check_examples.py` | Regenerates versioned examples temporarily and checks for drift | Detects unexpected changes in columns or record counts. |
| `tools/doctor.py` | Checks Python, R, Quarto and simPop availability | Reports missing optional dependencies as warnings. |
| `tools/validate_manifest.py` | Checks required manifest fields and basic types | Supports artifact traceability. |
| `tools/report_pk_fixture.R` | Produces descriptive subject and concentration summaries and linear/log plots | Intended for fixture review. |
| `tools/render_pk_fixture_quarto.R` | Uses `templates/pk_fixture_report.qmd` to render a Word report | Keep the CSV, Markdown, PNG and manifest as the primary reproducible outputs. |
| `outputs/review/` | Review, calibration and validation notes | Retain as audit records, separate from canonical PK values. |

## Safe Editing Rules

- Require evidence for each numerical PK value.
- Preserve the relationships between `pk_raw`, `sources`, `pk_parsed` and `derived`.
- Establish the basis of CL and V from the study design, calculation and source definition for each value. An oral product label can report IV-derived values. Mark an unresolved basis as unverified.
- When converting to systemic CL or V, record F, its source and the conversion formula.
- Use simPop only to generate optional subject characteristics. Establish the basis for PK variability separately.
- Investigate WARN or FAILED from `validate_simulation.py`, retaining the original values during review.
- Use an input column or `--pc-conc-unit` to specify the PC concentration unit. The fixture fallback for a missing unit is `ng/mL`.
- Set `--dose-cmt` and `--observation-cmt`, or adjust the site adapter/control stream, to match the actual model's compartment definitions.

## PK Value Governance

| Component | Allowed | Not allowed |
| --- | --- | --- |
| `run_workflow.py` | Generate workflow artifacts, manifest and trace | Updating PK summaries, targets or specs |
| `validate_simulation.py` | Classify comparisons and report WARN/FAILED | Automatic PK optimization |
| `harvest_and_generate.py` | Propose updates from labels and publications | Inventing a reference value to match a simulation |
| `drugs/<slug>/pk.yml` | Canonical updates preserving source/raw/parsed/derived consistency | Inserting calibration values or values without evidence |
| Calibration artifact | Separate review, demo or stress-test record | Automatic merge into the canonical PK library |

```mermaid
flowchart LR
    A[Source review] --> B[pk.yml candidate]
    B --> C[pk.yml]
    C --> D[simulation spec / targets]
    D --> E[sim_full.csv]
    E --> F[run_workflow.py]
    F --> G[validation / manifest / trace]
    G --> H[calibration artifact]
    H -. never auto-merge .-> C
```

## Common Codex Requests

### Harness sanity check

```text
Read AGENTS.md. Run make harness-check and explain the cause of each failure.
```

To check the CLI entry point, use this prompt.

```text
Run python3 -m tools.pk_fixture_cli --help and python3 -m tools.pk_fixture_cli doctor --json. Check that the CLI dispatches to the expected tools.
```

### Parameter update from literature

```text
Read AGENTS.md and docs/HARVEST.md. Review the sources for <drug>. Update supported PK values in pk.yml, explain the source/raw/parsed/derived mapping, units and conversions, then run make harness-check.
```

### Simulation output validation

```text
Validate <run_dir>/raw/sim_full.csv with tools/validate_simulation.py and save AUC and half-life results in reports. Investigate WARN/FAILED and preserve pk.yml during this check.
```

### Post-simulation workflow

```text
Use tools/run_workflow.py on <run_dir>/raw/sim_full.csv to validate, sample time points, generate SDTM-like domains and create analysis inputs. Keep the run-level MANIFEST.yml and trace.log. On FAILED, proceed downstream only if --allow-validation-failed was explicitly set.
```

If the site specifies concentration units or compartments, set `--pc-conc-unit`, `--dose-cmt` and `--observation-cmt`.

### Clinical sampling extraction

```text
Use tools/sample_clinical_timepoints.py to extract the requested nominal times from <run_dir>/raw/sim_full.csv and save clinical_samples.csv. Preserve the source parameters and spec.
```

### SDTM-like fixture generation

```text
Use tools/make_sdtm_like_domains.py to create DM/VS/LB/EX/PC from <run_dir>/raw/clinical_samples.csv and the spec used. Restrict LB to CREAT and VS to HEIGHT/WEIGHT/BMI/BSA. Derive EX from the spec and PC from the samples.
```

With `--subjects-csv`, add `--strict-subject-match` if PC and subject IDs must match exactly. Keep warnings in `MANIFEST.yml`.

For existing skeletons, pass `--dm-csv`, `--vs-csv`, `--lb-csv` and `--pc-csv`. Preserve the PC layout and fill its missing concentrations. Overwriting populated concentrations requires `--overwrite-existing-pc-conc`.

The workflow inherits units from columns such as `DV_UNIT`, `DVU`, `CONC_UNIT`, `PCSTRESU` or `PCORRESU`. Use `--pc-conc-unit` to specify the site convention.

### Analysis input smoke fixture generation

```text
Run tools/make_analysis_inputs.py on <run_dir>/workflow/sdtm_like/ to produce ADPC.csv, NCA_INPUT.csv and POPPK_INPUT.csv. Record in MANIFEST.yml that these files exercise downstream workflows. Submission-ready ADaM and a model-specific NONMEM dataset require separate specifications.
```

The PopPK defaults are CMT 1 for doses and 2 for observations. Set `--dose-cmt` and `--observation-cmt` if the site's control stream uses different values.

### Descriptive PK fixture report

```text
Run tools/report_pk_fixture.R on <run_dir>/workflow/analysis_inputs/ADPC.csv. Generate descriptive subject summaries, concentrations by time point, linear/log ggplot2 plots and REPORT.md. Explain their scope as fixture checks.
```

### Optional Quarto DOCX report

```text
If a Word report is needed, use tools/render_pk_fixture_quarto.R and templates/pk_fixture_report.qmd to render pk_fixture_report.docx. Retain the original report, CSVs and PNGs. Use --reference-doc if a Word style reference is needed.
```

### Multi-drug demo set

```text
Run python3 tools/run_harness.py harness_examples/demo_set.yml for albuterol, alprazolam, aciclovir, abciximab and felodipine. Review summary.csv, summary.md, DEMO_MANIFEST.yml and HARNESS_MANIFEST.yml. Explain any WARN/FAILED while preserving pk.yml. Identify the engine as the Python analytical demo.
```

Use `simulation.variability` or `run_demo_set.py --iiv-cv --residual-cv` only when generic between-subject variation or residual error is needed in a demo. These settings affect the appearance of fixtures and carry no drug-specific variability claims.

### Downstream adapter generation

```text
Run tools/make_downstream_adapters.py on <run_dir>/workflow/analysis_inputs/ to produce nca_r.csv, nca_phoenix.csv, poppk_nonmem.csv and poppk_nlmixr2.csv. Explain that the files test parser integration and that tool-specific requirements need separate verification.
```

### Site-specific adapter generation

```text
Use tools/make_site_adapters.py and external_validation/site_adapter_template.yml to map <run_dir>/workflow/analysis_inputs/ to site CSVs. Define column names, constants and required nonblank fields in the mapping and retain SITE_ADAPTER_MANIFEST.yml. Describe the files as site import fixtures.
```

## Known Limitations

- Drugs without structured Cmax/Tmax targets lack objective comparisons for `KA`, `ALAG1` and `F1`.
- Many drugs use generic fixture settings for IIV and residual error.
- The one-compartment specs cannot reproduce TMDD, distinctly multiphasic kinetics or nonlinear PK.
- Evaluate improvements against the workflow-testing purpose of the harness.
