---
layout: page
lang: en
lang_pair: /SITE_ADAPTER_GUIDE.html
title: Site Adapter Guide
permalink: /en/site-adapter-guide/
---

# Site Adapter Guide

Map CSV columns to the site's ADaM/NCA/PopPK dataset specification.

Start from this template:

```text
external_validation/site_adapter_template.yml
```

A site adapter defines the names, fixed values and nonblank fields for a local dataset. Submission conformance and formal Phoenix/NONMEM import qualification require separate validation.

## Mapping fields

| Field | Meaning |
| --- | --- |
| `source` | Input dataset: `ADPC`, `NCA_INPUT` or `POPPK_INPUT`. |
| `output` | Output CSV filename. |
| `columns.name` | Output column name. |
| `columns.source` | Input column name. |
| `columns.value` | Fixed value. |
| `required_nonblank` | Output columns that must contain a value. |

## Review workflow

1. Copy `external_validation/site_adapter_template.yml` for your site.
2. Set column names to those required by the downstream tool, such as Phoenix, NONMEM or nlmixr2.
3. Enter the site's required columns under `required_nonblank`.
4. Run `tools/make_site_adapters.py`.
5. Review inputs, outputs, row counts and warnings in `SITE_ADAPTER_MANIFEST.yml`.
6. Document the actual import result in the site's validation record.

Example:

```bash
python tools/make_site_adapters.py \
  --analysis-dir examples/minimal_aciclovir/workflow/analysis_inputs \
  --spec-yml external_validation/site_adapter_template.yml \
  --out-dir outputs/site_adapter_check/minimal_aciclovir
```

## Minimum review checklist

| Check | Expected |
| --- | --- |
| Subject ID | Matches the site's subject key. |
| Time | Name and unit match expectations in the NCA/PopPK tool. |
| Concentration | The value and unit fields agree. |
| Dose | The relationship between dose rows and concentration rows is documented. |
| CMT/EVID/MDV | Matches the NONMEM or nlmixr2 control stream. |
| Manifest | `SITE_ADAPTER_MANIFEST.yml` was retained. |

The adapter makes final column mappings reviewable. Clinical pharmacology model qualification and validated regulatory datasets require their own evidence.
