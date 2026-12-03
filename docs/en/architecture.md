---
layout: page
title: Run the harness from the CLI, with AI or in R
permalink: /en/architecture/
lang: en
lang_pair: /architecture/
---

# Run the harness from the CLI, with AI or in R

The entry point in this repository is `python3 -m tools.pk_fixture_cli`. Run it in a terminal or ask Codex or Claude Code to execute the same commands. For concentration simulation in R, use the bundled mrgsolve runner.

| Task | Entry point | What to inspect |
| --- | --- | --- |
| Generate analysis CSVs for selected drugs | Use `simulate` to choose drugs and a subject count. It uses the Python analytical solution. | Sampled concentrations, SDTM-like and ADPC-like records, NCA and PopPK inputs, and results for each drug. [CLI guide]({{ '/en/guide/' | relative_url }}#cli) |
| Reproduce a configured demo | Pass the YAML path to `run`. The configuration specifies the engine, dosing and sampling. | The run manifest records the settings, outputs and checks. [Quickstart]({{ '/en/quickstart/' | relative_url }}) |
| Simulate concentrations with R and mrgsolve | Start with `Rscript --vanilla scripts/first_pk.R`. To simulate a particular drug, pass the execution spec to `tools/mrgsolve_runner.R`. | The concentration time series and run record. For single-dose results, use CLI `workflow` to check, sample and transform the output. [R guide]({{ '/en/guide/' | relative_url }}#r) |
| Ask an AI agent to run it | Specify the drug, subject count and output directory. The agent follows `AGENTS.md` and runs the same CLI. | Ask for the command, input YAML, output location and check results. [Sample request]({{ '/en/guide/' | relative_url }}#ai) |

## Trace the inputs and results

For each drug, `pk.yml` records the sources, original text and adopted values. The execution spec `spec_pk1_*.yml` defines the model parameters and regimen, and `targets.yml` stores the comparison targets. Determine from the original study design and estimation method whether CL and V are systemic or apparent (CL/F and V/F). [Drug atlas]({{ '/en/parameters/' | relative_url }}) · [Configuration schema]({{ '/en/schema/' | relative_url }})

After changing a configuration, including through an agent, run `make harness-check` in a terminal to check the drug data and the harness. Separate Skills are optional. The CLI, AI-assisted and R workflows on this page all run from the public checkout. [Shared project instructions](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/AGENTS.md)
