---
layout: page
title: "How a fixture moves through the harness"
lang: en
lang_pair: /PROCESS_FLOW.html
permalink: /en/process-flow/
---

# How a fixture moves through the harness

Start with a concentration curve in `sim_full.csv`. The harness checks the curve, extracts nominal samples and prepares inputs for downstream programs. The two editable diagrams cover the [processing steps]({{ '/assets/pk-harness-process.drawio' | relative_url }}) and the [end-to-end workflow]({{ '/assets/pk-fixture-end-to-end-workflow.drawio' | relative_url }}).

## From configuration to sampled concentrations

The configuration selects the execution path. Once the workflow can proceed past validation, it extracts concentrations at the scheduled sampling times.

```mermaid
flowchart TD
    accTitle: Configuration, concentration validation and sampling
    A["Run configuration (YAML)"] --> B["run_harness.py"]
    B --> C["Analytical demo simulation"]
    D["Concentrations from mrgsolve or another runner"] --> E["sim_full.csv"]
    C --> E
    B --> F["run_workflow.py"]
    E --> F
    F --> G["Validate concentrations"]
    G --> H["Validation report"]
    G -->|If processing continues| I["Extract scheduled samples"]
    I --> J["clinical_samples.csv"]
```

## From samples to analysis inputs and reports

```mermaid
flowchart TD
    accTitle: Sampled concentrations, analysis inputs and reports
    A["clinical_samples.csv"] --> B["SDTM-like DM / VS / LB / EX / PC"]
    B --> C["ADPC / NCA_INPUT / POPPK_INPUT"]
    C --> D["Downstream adapter CSVs"]
    C --> E["NCA and PopPK smoke checks"]
    C --> F["Summary statistics and plots in R"]
    F --> G["Optional Quarto Word report"]
    H["Run MANIFEST.yml"] --> I["Static HTML manifest viewer"]
```

## Programs and outputs

| Stage | Program | What to inspect |
| --- | --- | --- |
| Start a run | `run_harness.py` | The YAML selects the analytical demo or post-processing of an existing simulation. The R runner can supply a full concentration CSV. |
| Check and sample | `run_workflow.py`, `validate_simulation.py`, `sample_clinical_timepoints.py` | Read the validation report before using `clinical_samples.csv`. Sampling supports exact, nearest, linear and log-linear methods. |
| Build records | `make_sdtm_like_domains.py`, `make_analysis_inputs.py` | Create or fill DM/VS/LB/EX/PC, then create ADPC, NCA_INPUT and POPPK_INPUT. Check CMT, RATE, predose MDV and BLQ/censoring fields. |
| Exercise a downstream program | `make_downstream_adapters.py`, `run_downstream_smoke.py` | Inspect adapter CSVs, simple NCA summaries and PopPK parser templates. |
| Describe the run | `report_pk_fixture.R`, `render_pk_fixture_quarto.R` | Review subject characteristics, concentration summaries and plots. Quarto can render a Word report. |
| Trace inputs and decisions | `MANIFEST.yml`, `trace.log`, `render_manifest_viewer.py` | Identify warnings, processing order and output files. The optional viewer reads a completed manifest. |

Validation records OK, WARN or FAILED. The post-processing workflow preserves the canonical inputs. Source updates pass through harvesting and review. Calibration results are kept separately. The synthetic domains and reports are for workflow testing. [Run the demo]({{ '/en/guide/' | relative_url }}).
