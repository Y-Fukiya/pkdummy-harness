---
layout: page
lang: en
lang_pair: /CDISC_API_SUPPLEMENT.html
title: Optional CDISC Dataset Generator API adapter
permalink: /en/cdisc-api-supplement/
---

# Optional CDISC Dataset Generator API adapter

`tools/fetch_cdisc_reference.py` downloads reference DM/EX CSVs so you can inspect their column structure. [Dataset Generator API](https://cdiscdataset.com/api-docs)

```bash
python3 -m tools.pk_fixture_cli cdisc-reference \
  --out-dir outputs/cdisc_reference/cardio_50 \
  --domains DM,EX \
  --num-subjects 50 \
  --therapeutic-area Cardiology
```

The outputs are `DM.csv`, `EX.csv` and `CDISC_API_MANIFEST.yml`. The manifest records request settings, retrieval URL, row and subject counts, and SHA-256.

## Relationship to the local harness

The adapter is optional. The local PK demo in `run_harness.py` uses the following data path:

```text
pkdummy analytical_demo → sim_full.csv → clinical_samples.csv → DM / EX / PC
```

Use the PC concentrations produced by the same pkdummy simulation. The adapter neither joins an external DM/EX to PK concentrations automatically nor overwrites existing DM/EX. API-generated EX can include multiple doses or different dosing times; reusing it as a single-dose EX could make the dosing history inconsistent with the concentrations.

## Working with API data

- The local demo in `harness_examples/demo_dm_ex_pc_50.yml` can run when the API is unavailable.
- Responses are generated randomly. If you use one as a comparison fixture, store the downloaded files and their SHA-256.
- The service returns download paths under `/download/...`; the API docs also mention `/api/download/...`. The adapter resolves relative URLs against the service's origin.
- Use the files as educational or research reference fixtures. Their presence does not establish submission conformance or CDISC certification.
- The adapter sends generation requests. Keep real patient data and confidential information out of these requests.
