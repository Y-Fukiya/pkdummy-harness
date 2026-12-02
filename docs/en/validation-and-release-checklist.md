---
layout: page
lang: en
lang_pair: /VALIDATION_AND_RELEASE_CHECKLIST.html
title: Validation And Release Checklist
permalink: /en/validation-and-release-checklist/
---

# Validation And Release Checklist

Use this checklist to track the remaining operational checks for release.

It applies to the CLI/config-driven synthetic PK fixture harness. Clinical inference, dose selection and regulatory model qualification require their own evidence.

## 1. README-only user test

Record the following observations when a third party works from the README alone.
[User test report template]({{ '/en/user-test-report-template/' | relative_url }})
[Outstanding readiness items]({{ '/READINESS_GAPS.html' | relative_url }})

| Item | Expected evidence |
| --- | --- |
| Setup | Python version, OS, shell, install command |
| Preflight | `python -m tools.pk_fixture_cli doctor` output |
| Core run | `python -m tools.pk_fixture_cli run harness_examples/demo_set.yml` |
| Harness check | `make harness-check` or `.\scripts\harness-check.ps1 -SkipExternalProbe` |
| Output review | `summary.md`, `MANIFEST.yml`, `ADPC.csv`, `NCA_INPUT.csv`, `POPPK_INPUT.csv` |
| Confusion points | README line or command that caused hesitation |

A tester should be able to generate the demo set without assistance and explain why workflow fixtures cannot establish clinical validity.

## 2. External Phoenix / NONMEM / nlmixr2 validation

External software and licenses are supplied by the site. Configure `external_validation/tool_profiles.yml` and retain `EXTERNAL_TOOL_VALIDATION.yml` as evidence.
[External tool validation guide]({{ '/en/external-tool-validation-guide/' | relative_url }})
The Windows example is `external_validation/tool_profiles.windows.example.yml`.

| Tool | What to confirm | Notes |
| --- | --- | --- |
| Phoenix | Import the adapter CSV and map columns to the NCA project template. | Follow the site SOP for GUI operations. |
| NONMEM | Check the site command (e.g. `nmfe75`), control stream and generated `.lst`. | Record Windows paths and license-server settings. |
| nlmixr2 | Import the package and run the parser/estimation script. | Compiled R packages on Windows may require Rtools. |

Probe only:

```bash
python tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_probe/minimal_aciclovir
```

Run the external tool:

```bash
python tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_probe/minimal_aciclovir \
  --tools nonmem,nlmixr2 \
  --execute
```

## 3. Site-specific dataset mapping

Copy `external_validation/site_adapter_template.yml` to maintain the site-specific mapping specification for ADaM/NCA/PopPK.
[Site adapter guide]({{ '/en/site-adapter-guide/' | relative_url }})

Check the following:

- source dataset: `ADPC.csv`, `NCA_INPUT.csv`, `POPPK_INPUT.csv`
- Required columns: identify fields that must contain a value at this site.
- constants: study-specific fixed values
- rename: site-specific column names
- output evidence: `SITE_ADAPTER_MANIFEST.yml`

The adapter records the site's final column mappings. Submission-ready ADaM and formal Phoenix or NONMEM datasets need additional qualification.

## 4. Windows / PowerShell / Rtools

On Windows, use the PowerShell script:

```powershell
.\scripts\harness-check.ps1 -SkipExternalProbe
.\scripts\acceptance-check.ps1 -SkipExternalProbe
```

R, Quarto and simPop support optional functions. On Windows, C/C++/Fortran compilation for simPop or certain other packages may require Rtools.

First establish that Python and the CSV workflow run without Rtools.

## 5. Public release / tag

Before tagging a public GitHub release, check:
[Release notes template]({{ '/RELEASE_NOTES_TEMPLATE.html' | relative_url }})

1. `make harness-check` on macOS/Linux
2. `.\scripts\harness-check.ps1 -SkipExternalProbe` on Windows PowerShell
3. GitHub Actions green on Ubuntu and Windows smoke
4. README-only user test result
5. Known limitations are unchanged and visible
6. `CITATION.cff`, `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, and `CODE_OF_CONDUCT.md` are current

Example tag:

```bash
git tag -a vX.Y.Z -m "Release vX.Y.Z PK fixture harness"
git push origin vX.Y.Z
```

The release notes should state that the generated data are for workflow testing and are unsuitable for clinical inference or dose selection.
