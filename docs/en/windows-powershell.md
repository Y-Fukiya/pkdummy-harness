---
layout: page
lang: en
lang_pair: /WINDOWS_POWERSHELL.html
title: Windows PowerShell Guide
permalink: /en/windows-powershell/
---

# Windows PowerShell Guide

Run the PK fixture harness on Windows using PowerShell.

The harness generates synthetic inputs for testing SDTM/ADaM/NCA/PopPK workflows. Clinical inference, dose selection and regulatory model qualification are outside its scope.

## 1. Set up Python

Open PowerShell in the repository root.

```powershell
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If your installation uses `python` instead of the Python launcher, create the virtual environment with:

```powershell
python -m venv .venv
```

If PowerShell prevents activation or script execution, the following command sets the execution policy for the current session:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

## 2. Check the CLI

Check that the entry point is available and run the preflight:

```powershell
python -m tools.pk_fixture_cli --help
python -m tools.pk_fixture_cli doctor
python -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

After an editable install you can also run:

```powershell
python -m pip install -e .
python -m tools.pk_fixture_cli doctor
python -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

## 3. Run the checks without Make

The PowerShell checks use pytest. In the virtual environment from step 1, install the test dependencies and run the script.

```powershell
python -m pip install -r requirements-dev.txt
.\scripts\harness-check.ps1
```

To test the core workflow and skip the external Phoenix/NONMEM/nlmixr2 probe:

```powershell
.\scripts\harness-check.ps1 -SkipExternalProbe
```

To run doctor after the harness checks as part of a README-only acceptance exercise:

```powershell
.\scripts\acceptance-check.ps1 -SkipExternalProbe
```

To select the Python launcher explicitly:

```powershell
.\scripts\harness-check.ps1 -Python py -PythonArgs "-3.11" -SkipExternalProbe
```

## 4. R / Quarto / simPop

Python handles the core CLI and CSV generation. If doctor warns about `simPop`, the fallback subject fixture can still generate `DM/VS/LB/EX/PC`.

R supports the following optional steps:

| Optional feature | Requirement |
| --- | --- |
| ggplot report | R, ggplot2 |
| Quarto DOCX report | R, ggplot2, Quarto |
| simPop subject CSV | R, simPop |

R packages that compile C, C++ or Fortran on Windows may require Rtools. If setup for simPop or Rtools is incomplete, use `python -m tools.pk_fixture_cli run ...` and `.\scripts\harness-check.ps1 -SkipExternalProbe` to check the Python workflow first.

## 5. External tools on Windows

Use a site installation and appropriate licenses to test Phoenix, NONMEM or nlmixr2. Copy or edit `external_validation/tool_profiles.yml` to match your Windows command names or absolute paths.

Example:

```powershell
python tools/run_external_tool_validation.py `
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir `
  --out-dir outputs/external_validation_probe/minimal_aciclovir `
  --tools nonmem,nlmixr2
```

Add `--execute` when you intend to run the external tool.

```powershell
python tools/run_external_tool_validation.py `
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir `
  --out-dir outputs/external_validation_probe/minimal_aciclovir `
  --tools nonmem,nlmixr2 `
  --execute
```

`SKIPPED` means the executable was unavailable. Check the Python fixture workflow separately.

## 6. Suggested order on Windows

1. `python -m tools.pk_fixture_cli --help`
2. `python -m tools.pk_fixture_cli doctor`
3. `python -m tools.pk_fixture_cli run harness_examples/demo_set.yml`
4. `.\scripts\harness-check.ps1 -SkipExternalProbe`
5. If your site has the external tool installed, run `run_external_tool_validation.py --execute`.

This sequence isolates Python/CSV issues from R, Quarto, simPop or licensed tool setup.
