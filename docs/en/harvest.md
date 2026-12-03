---
layout: page
title: "Harvest PK sources and generate candidate templates"
lang: en
lang_pair: /HARVEST.html
permalink: /en/harvest/
---

# Harvest PK sources and generate candidate templates

The current `INDEX.csv` registers 37 drugs. The repository’s `EXCLUDED.csv` contains a header and zero excluded records. Use the [drug atlas]({{ '/en/parameters/' | relative_url }}) to look up a registered drug’s values, units and sources. To generate sample data, follow the [run guide]({{ '/en/guide/' | relative_url }}).

To investigate a new source, create a job for the drug. The harvester reads DailyMed SPL and PubMed/PMC text and extracts candidate clearance, volume, half-life and bioavailability values. It can write a drug summary, executable specification and targets using the existing schema. An abstract may omit CL and V. Record a specific source or curate the missing value when the required text is unavailable.

## Dependencies and jobs

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py --help
```

A jobs file accepts a list or a `jobs` key containing a list. Supply a registered slug to reuse its source-referenced dose. For an unregistered drug, supply an explicit, source-supported `dose_mg`. The following example uses the project's aciclovir entry.

```yaml
jobs:
  - name: aciclovir
    route: oral
    weight_ref_kg_for_abs: 70
    param_basis: auto
    dailymed: true
    pubmed: false
```

Select a specific label with `dailymed.setid`:

```yaml
- name: simvastatin
  route: oral
  dailymed:
    setid: fdbfe194-b845-42c5-bb87-a48118bc72e7
  pubmed: false
```

You may select an article with `pubmed.pmid` or specify a search query:

```yaml
- name: caffeine
  pubmed:
    query: 'caffeine[Title/Abstract] AND (clearance OR "volume of distribution")'
  dailymed: true
```

## Run and review exclusions

Save the jobs as `jobs.yml` and run the command from a working copy. The harvester writes drug files and updates the exclusion ledger in the directory specified by `--repo`.

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs.yml --repo .
```

Successful generation writes `drugs/<slug>/pk.yml`, `spec_*.yml` and `targets.yml`. Inspect `reports/harvest_report.json` before adopting the output. `EXCLUDED.csv` records the drug, slug, inferred route, status, missing fields, a semicolon-delimited `reason`, structured diagnostics in `reason_json` and a remediation hint. Rebuild the index with `python tools/rebuild_index.py`.

## How candidate extraction works

SPL extraction starts in clinical pharmacology/PK sections, then checks other sections. Row-wise table text, inferred unit headers and direct parsing of normalized `PKROW:` lines expand coverage. When a half-life and one of CL/V are available, a fallback can derive the other under the assumption that the half-life is described by a one-compartment elimination rate of ln(2)/half-life. Review this assumption, especially for oral terminal half-lives. Unit conversions to L/h, L/h/kg, L or L/kg are recorded in `derived.notes`.

`param_basis` ranks candidates. In `auto`, oral jobs prefer apparent values and IV jobs prefer systemic values. `apparent` or `systemic` fixes the preference. `any` ranks by text proximity and section. Confirm the actual basis from the source's study design and method. Oral product labels can report systemic values from IV studies. Oral templates using apparent values use F1=1 as a modeling convention.

If a field is missing, inspect the reason codes, try the correct formulation/SETID, look for accessible full text by PMCID or enter a reviewed source manually.

## Replay the historical 22 exclusions

The v0.1 selection rules accepted 15 records from its input CSV and excluded 22. Of those 22 historical jobs, 19 drugs now appear in the 37-drug index. Use this replay to investigate the old candidates.

The CSV job and summary scripts require pandas (`python -m pip install -e ".[harvest,jobs]"`). The original `all_pk_parameters_combined.csv` is not bundled. If you have it, regenerate the historical jobs with the command below. Otherwise pass the supplied `jobs/jobs_excluded22_v01.yml` to the harvest command’s `--jobs` option.

```bash
python tools/make_jobs_from_csv_v01.py --in all_pk_parameters_combined.csv --out jobs_excluded22.yml
```

The 19 registered entries use their current source-referenced regimens. S-Mephenytoin, dAb2 and BAY794620 require an explicit dose. By default the job records `UNRESOLVED_REGIMEN`, continues and exits with code 2 if any remain. A `--default-dose-mg` override applies to every unspecified dose in the batch.

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs_excluded22.yml --repo .

python tools/rebuild_index.py

python tools/summarize_excluded.py --excluded EXCLUDED.csv --out-md reports/excluded_summary.md
```

With the original CSV, you can run the combined command. If the harvester exits with code 2, inspect `reports/harvest_report.json` and `EXCLUDED.csv`. The combined command stops before rebuilding the index or summarizing exclusions.

```bash
python tools/run_excluded22_flow.py --csv all_pk_parameters_combined.csv --repo .
```
