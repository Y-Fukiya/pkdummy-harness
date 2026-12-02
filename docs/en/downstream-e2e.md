---
layout: page
lang: en
lang_pair: /DOWNSTREAM_E2E.html
title: Downstream E2E Smoke Checks
permalink: /en/downstream-e2e/
---

# Downstream E2E Smoke Checks

Use these smoke checks to test the handoff from `analysis_inputs/` to downstream NCA and PopPK tools.

The checks exercise CSV parsing, a simple NCA calculation and generation of PopPK control/template files. Formal validation of Phoenix, NONMEM and nlmixr2 requires separate testing in each installation.

## Command

```bash
python3 tools/run_downstream_smoke.py \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --out-dir outputs/<run>/workflow/downstream_smoke
```

`make harness-check` runs this check and the external-profile probe on the versioned examples.

```bash
make downstream-check
make external-validation-probe
```

## What It Does

```mermaid
flowchart LR
    A["analysis_inputs/ADPC.csv"] --> B["make_downstream_adapters.py"]
    A --> C["simple NCA smoke"]
    D["analysis_inputs/POPPK_INPUT.csv"] --> B
    D --> E["PopPK parser smoke"]
    B --> F["validate_downstream_adapters.py"]
    C --> G["NCA_SUMMARY.csv"]
    E --> H["NONMEM / nlmixr2 parser templates"]
    F --> I["DOWNSTREAM_SMOKE_MANIFEST.yml"]
    G --> I
    H --> I
```

## Outputs

| Output | Meaning |
| --- | --- |
| `adapters/` | R NCA / Phoenix-like / NONMEM-like / nlmixr2-like adapter CSVs |
| `nca_smoke/NCA_SUMMARY.csv` | simple linear-trapezoidal `CMAX`, `TMAX_H`, `AUCLAST` summary |
| `poppk_smoke/POPPK_PARSE_SUMMARY.yml` | dose/observation row counts and parser readiness checks |
| `poppk_smoke/nonmem_parser_template.ctl` | NONMEM parser smoke control template |
| `poppk_smoke/nlmixr2_parser_template.R` | nlmixr2 parser smoke model template |
| `DOWNSTREAM_SMOKE_MANIFEST.yml` | status, counts, warnings, limitations |

## Interpretation

| Status | Meaning |
| --- | --- |
| `OK` | Adapter CSVs have expected columns and simple NCA/PopPK parser smoke checks pass |
| `WARN` | Outputs were generated but some rows or summaries need review |
| `FAILED` | Adapter contract or required parser-ready structure is broken |

## Boundary

This check improves workflow confidence, but it does not replace:

- Phoenix project validation
- NONMEM execution
- nlmixr2 estimation
- model-specific dataset requirements
- clinical pharmacology validation

For formal tool use, treat the generated files as **starting fixtures** and add tool/project-specific control files, metadata, and validation outside this harness.

The `CMT` convention in `POPPK_INPUT.csv` defaults to 1 for dose rows and 2 for observation rows in the parser smoke fixture. To match a particular NONMEM/nlmixr2 model, specify `--dose-cmt` and `--observation-cmt` in `make_analysis_inputs.py` or `run_workflow.py`.

## Site-specific Adapter Layer

For site-specific column names, constants and required fields, generate the site CSV directly from `analysis_inputs/`.

```bash
python3 tools/make_site_adapters.py \
  --analysis-dir outputs/<run>/workflow/analysis_inputs \
  --spec-yml external_validation/site_adapter_template.yml \
  --out-dir outputs/<run>/workflow/site_adapters
```

Copy `external_validation/site_adapter_template.yml` and map it to the site's NCA/PopPK dataset specification.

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
    required_nonblank: [SUBJECT, TIME, CONC]
```

Outputs:

```text
site_nca.csv
site_poppk.csv
SITE_ADAPTER_MANIFEST.yml
```

The site mapping is available for repository review. Submission-ready ADaM and official Phoenix/NONMEM imports require separate verification.

## Optional External Tool Validation In This Repo

Sites with Phoenix, NONMEM or nlmixr2 installed can call them through the repository's optional validation layer.

```bash
python3 tools/run_external_tool_validation.py \
  --profile-yml external_validation/tool_profiles.yml \
  --downstream-dir outputs/<run>/workflow/downstream_smoke \
  --out-dir outputs/<run>/workflow/external_tool_validation \
  --tools nonmem,nlmixr2 \
  --execute
```

Without `--execute`, the command only checks that the executable is available.

```bash
python3 tools/run_external_tool_validation.py \
  --downstream-dir outputs/<run>/workflow/downstream_smoke \
  --out-dir outputs/<run>/workflow/external_tool_validation
```

[Default external-tool profiles](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/external_validation/tool_profiles.yml)

| Profile | Default behavior |
| --- | --- |
| `phoenix` | Placeholder for the site's Phoenix automation command. |
| `nonmem` | Assumes `nmfe75` and the generated `nonmem_parser_template.ctl`. |
| `nlmixr2` | Uses `Rscript` to load nlmixr2 and the generated template. |

Outputs:

```text
EXTERNAL_TOOL_VALIDATION.yml
<tool>/stdout.log
<tool>/stderr.log
```

Install external tools and licenses at the site. Normal CI and `make harness-check` can complete without executing them.
