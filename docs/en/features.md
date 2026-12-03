---
layout: page
title: Choose a feature
lang: en
lang_pair: /features/
permalink: /en/features/
---

# Choose a feature

Explore the published settings and results for 37 drugs in your browser. To generate new data with different drugs or sampling times, run the harness in a local checkout.

## Look something up in your browser

| Question | Where to look |
| --- | --- |
| How were CL and V selected for one drug? | Search by name or filter by route. The drug record gives the selected values, units, systemic or apparent basis, sources and reasons for a clinical hold. [Drug atlas]({{ '/en/parameters/' | relative_url }}) |
| What do the simulated concentrations look like? | Explore the concentration–time profile for each of the 37 drugs, select one of 50 simulated subjects, or download the sampling records as CSV. <a href="{{ '/samples/' | relative_url }}">Shinylive sample explorer (Japanese interface)</a> |
| How do the settings compare across drugs? | Use the parameter table. For your own analysis, download CSVs for value provenance, selection rules and drug-level assessments. [Parameter table and CSVs]({{ '/en/parameter-values/' | relative_url }}) |
| Why does the simulation use this dose? | Follow the quoted passage to its source. Check the product, route and study population, then see which administration the simulation represents. [Dose sources]({{ '/en/dose-sources/' | relative_url }}) |
| What did the checks establish? | See the cross-engine dose-event comparison, Python PK checks and clinical holds. Download the audit table for the result for each drug. [Verification of the 37 fixtures]({{ '/en/dose-review/' | relative_url }}) |

## Run something locally

| Task | Entry point and output |
| --- | --- |
| Generate analysis inputs | Use the shared CLI’s `simulate` to select drugs or `run` to reproduce a YAML configuration. Outputs include sampled concentrations, SDTM-like and ADPC-like records, NCA and PopPK inputs, and run manifests. [Run the CLI]({{ '/en/guide/' | relative_url }}#cli) |
| Simulate concentrations in R | The bundled mrgsolve runner writes `sim_full.csv`. For a single dose, use CLI `workflow` for numerical checks, sampling and format conversion. Repeated dosing has a dedicated configuration that separates dose events from observations. [Run with R]({{ '/en/guide/' | relative_url }}#r) · [50-subject repeated-dose example]({{ '/en/demo-repeated-oral-trough-ss-50-spec/' | relative_url }}) |
| Ask an AI agent to run the harness | Codex or Claude Code can follow the repository instructions and invoke the same CLI commands. Separately distributed Skills have their own procedures and input specifications. [Sample request]({{ '/en/guide/' | relative_url }}#ai) · [CLI, agents and R]({{ '/en/architecture/' | relative_url }}) |
| Connect an external tool | `downstream-smoke` checks reading and conversion of NCA and PopPK inputs. To execute Phoenix, NONMEM or nlmixr2, install the tool and configure a local profile. The default `external-validation` command probes availability. Use `--execute` to record an actual run. [External tool validation]({{ '/en/external-tool-validation-guide/' | relative_url }}) |
| Inspect reference DM and EX columns | The optional CDISC Dataset Generator API adapter downloads reference CSVs to compare column structures. The local PK demo generates its own DM, EX and PC. [CDISC API adapter]({{ '/en/cdisc-api-supplement/' | relative_url }}) |

## Interpret a run

In the `summary.md` table for the single-dose demo (`demo_set`), **Workflow** reports completion, **Validation** reports numerical comparisons, and **Clinical** records the model assessment. For example, running the three-subject demo for alprazolam gives `OK` in both Workflow and Validation, while Clinical reads `not_assessed`. Check the column and the comparison behind it when interpreting a result. [Read run results]({{ '/en/guide/' | relative_url }}#results)

The single-dose alprazolam example for 50 subjects produces 400 PC and 450 PopPK records. A separate strict example stops at the apixaban half-life check, before generating analysis CSVs. The 50-subject repeated-dose example checks dose events and final-interval NCA and generates 1,400 PopPK input rows. Read the repeated-dose numerical validation result in `<drug>/workflow/reports/simulation_validation.md`. [Single-dose results]({{ '/en/demo-dm-ex-pc-50-spec/' | relative_url }}) · [Repeated-dose checks]({{ '/en/demo-repeated-oral-trough-ss-50-spec/' | relative_url }})

## Test BLQ handling with aciclovir
{: #blq}

Run the following command from the repository root. It applies an assay's lower limit of quantification (LLOQ) to seven sampling times for each of three simulated subjects after one 200 mg oral dose.

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_aciclovir_blq.yml
```

Yu and colleagues reported an LLOQ of 0.05 µg/mL for a reversed-phase HPLC assay of aciclovir in 0.5 mL of human plasma. This example converts the limit to 50 ng/mL and compares it with each sampled simulated measurement (DV). The threshold is specific to this assay. The 37 default sample sets have no assay LLOQ. All concentrations in the exercise are synthetic. [Original assay study (PMID 18540483)](https://pubmed.ncbi.nlm.nih.gov/18540483/)

Open `outputs/demo_aciclovir_blq/aciclovir/workflow/`. With the supplied seed, 11 of the 21 samples are BLQ (three pre-dose, two at 8 h, three at 12 h and three at 24 h). Ten are quantifiable.

| Output | What to check |
| --- | --- |
| `raw/clinical_samples.csv` and `sdtm_like/PC.csv` | The former preserves the underlying simulated DV. For all 11 BLQ results, PCORRES and PCSTRESC both read `<50`, PCLLOQ is 50 and PCSTRESN is blank. All 21 samples were measured, so PCSTAT and PCREASND are blank. Only the three pre-first-dose samples have PCBLFL=Y. A value equal to 50 is quantifiable. |
| `analysis_inputs/ADPC.csv` and `NCA_INPUT.csv` | All samples remain traceable. BLQ rows have blank concentrations, `BLQ=1` and `MDV=1`. This exercise excludes the 11 BLQ rows from NCA and does not impute zero or LLOQ/2. |
| `analysis_inputs/POPPK_INPUT.csv` | The file has 24 rows including the three doses. BLQ observations carry `EVID=0`, `CENS=1`, `LIMIT=50`, `MDV=1` and blank DV. This supports exclusion and preserves censoring information. An M3 likelihood requires a model implementation. |
