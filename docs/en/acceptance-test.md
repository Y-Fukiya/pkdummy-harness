---
layout: page
lang: en
lang_pair: /ACCEPTANCE_TEST.html
title: README-only Acceptance Test
permalink: /en/acceptance-test/
---

# README-only Acceptance Test

Use this acceptance test with a third party starting from the repository README.

The goal is to reproduce the synthetic PK fixture workflow from the repository and make site-specific settings reviewable. Formal validation in Phoenix, NONMEM and nlmixr2 is a separate site exercise.

## 1. Fresh Setup

```bash
python3 -m pip install -r requirements-dev.txt
make validate
```

Expected results:

- `validate_library.py` passes.
- `codex_harness_check.py` passes.
- The required files, drug library, examples and documentation are present.

## 2. Full Repository Check

```bash
make acceptance-check
```

On Windows, use the [PowerShell guide]({{ '/en/windows-powershell/' | relative_url }}).

```powershell
.\scripts\acceptance-check.ps1 -SkipExternalProbe
```

This target runs the following checks:

| Step | Purpose |
| --- | --- |
| `make harness-check` | Checks library consistency, pytest, index reproducibility, example regeneration, downstream smoke tests and the site adapter smoke test. |
| `make doctor` | Reports local Python, R, Quarto, simPop and related availability. |
| `python3 -m tools.pk_fixture_cli doctor --json` | Confirms that the standalone entry point dispatches to the preflight check. |

Missing optional dependencies can yield a `WARN` in doctor. You can use the core CLI and CSV generation without Quarto or simPop when their own checks pass.

After an editable install, the same entry point is available as:

```bash
python -m tools.pk_fixture_cli doctor
python -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

## 3. Downstream Tool Boundary

If the site has the external software, edit this profile for the local installation:

```text
external_validation/tool_profiles.yml
```

Probe command:

```bash
python3 tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_probe/minimal_aciclovir
```

Add `--execute` only in a configured execution environment:

```bash
python3 tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_probe/minimal_aciclovir \
  --tools nonmem,nlmixr2 \
  --execute
```

Interpret the result:

| Result | Meaning |
| --- | --- |
| `OK` | The profile command probe or optional execution passed. |
| `WARN` | A tool is unavailable, an optional profile is unconfigured or its result needs review. |
| `FAILED` | A required profile or an execution artifact failed a check. |

Obtain Phoenix, NONMEM and nlmixr2 installations, the necessary licenses and site projects/control streams separately.

## 4. Site-specific Dataset Mapping

Copy the following template and set the site's column names and requirements:

```text
external_validation/site_adapter_template.yml
```

Check the mapping:

```bash
python3 tools/make_site_adapters.py \
  --analysis-dir examples/minimal_aciclovir/workflow/analysis_inputs \
  --spec-yml external_validation/site_adapter_template.yml \
  --out-dir outputs/site_adapter_check/minimal_aciclovir
```

Outputs:

```text
outputs/site_adapter_check/minimal_aciclovir/
  site_nca_example.csv
  site_poppk_example.csv
  SITE_ADAPTER_MANIFEST.yml
```

This adapter maps CSVs to a site's NCA/PopPK specification. Submission-ready ADaM and formal Phoenix or NONMEM imports require additional checks.

## 5. Pass Criteria

Accept the repository workflow when:

- `make acceptance-check` passes.
- `python3 -m tools.pk_fixture_cli --help` lists the principal commands.
- `external_validation/tool_profiles.yml` can record the external commands and execution policy used at the site.
- A copy of `external_validation/site_adapter_template.yml` produces CSVs with the site's field names and required columns.
- `SITE_ADAPTER_MANIFEST.yml`, `DOWNSTREAM_SMOKE_MANIFEST.yml` and `EXTERNAL_TOOL_VALIDATION.yml` explain the `OK/WARN/FAILED` outcomes.

Items to verify separately at the site:

- Import into a real Phoenix project.
- For NONMEM, the command (e.g. `nmfe75`), control stream and resulting `.lst`.
- Parsing and estimation in a real nlmixr2 installation.
- Final ADaM/NCA/PopPK mappings against the site's dataset specification.
- Observations from an independent tester using only the README.

Keep the configuration and evidence in the repository alongside the site SOP and external software procedures.
[Validation and release checklist]({{ '/en/validation-and-release-checklist/' | relative_url }})
