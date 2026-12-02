---
layout: page
lang: en
lang_pair: /EXTERNAL_TOOL_VALIDATION_GUIDE.html
title: External Tool Validation Guide
permalink: /en/external-tool-validation-guide/
---

# External Tool Validation Guide

Record how a local Phoenix, NONMEM or nlmixr2 installation handles the generated fixtures.

The test covers transfer of harness CSVs and templates to the external installation. Obtain the software, license and site SOP separately.

## Profiles

Default profile:

```text
external_validation/tool_profiles.yml
```

Windows example:

```text
external_validation/tool_profiles.windows.example.yml
```

Copy the example and enter the local paths, commands and expected `success_artifacts`.

## Probe

Without `--execute`, the script probes for commands and writes `EXTERNAL_TOOL_VALIDATION.yml`.

```bash
python tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_probe/minimal_aciclovir \
  --profile-yml external_validation/tool_profiles.yml
```

`SKIPPED` means that a profile exists but its executable was unavailable. Inspect the core workflow independently.

## Execute

Use `--execute` in a site environment authorized to run the external tool.

```bash
python tools/run_external_tool_validation.py \
  --downstream-dir outputs/downstream_smoke_check/minimal_aciclovir \
  --out-dir outputs/external_validation_execute/minimal_aciclovir \
  --profile-yml external_validation/tool_profiles.yml \
  --tools nonmem,nlmixr2 \
  --execute
```

## Tool-specific notes

| Tool | What to configure | Evidence |
| --- | --- | --- |
| Phoenix | automation command, project/template, NCA CSV input | log, imported dataset, optional project output |
| NONMEM | `nmfe75` path/version, control stream, working directory | `.lst` in success_artifacts |
| nlmixr2 | Rscript path, package library, parser or estimation script | stdout/stderr log, optional R output |

`success_artifacts` lists the files required for a successful execution, such as a NONMEM `.lst` or a Phoenix project output or import log.

## Manifest interpretation

Read `EXTERNAL_TOOL_VALIDATION.yml` as follows:

| Status | Meaning |
| --- | --- |
| `OK` | Probe or execution succeeded. |
| `WARN` | Review the result of an optional profile. |
| `SKIPPED` | An optional profile's executable was unavailable. |
| `FAILED` | A required profile, execution or required success artifact failed a check. |

The result documents an external-tool import check. Clinical inference and dose selection require separate scientific qualification.
