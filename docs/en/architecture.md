---
layout: page
title: The CLI, AI agents and separately distributed Skills
permalink: /en/architecture/
lang: en
lang_pair: /architecture/
---

# The CLI, AI agents and separately distributed Skills

The public harness reads a configuration, generates and transforms synthetic PK data, and writes validation results and a record of the run. People and AI agents use the same CLI. [Run the demo]({{ '/en/guide/' | relative_url }})

## Responsibilities in the public repository

| Role | Entry point | What it does |
| --- | --- | --- |
| Operator or AI agent | A terminal | Selects the configuration, runs the commands and reviews the results. |
| Shared instructions for AI agents | `AGENTS.md`, also referenced by `CLAUDE.md` | Specifies how to preserve sources, units and consistency between files, and which checks to run after a change. |
| Execution | `python3 -m tools.pk_fixture_cli` | `run` executes a harness configuration. `simulate` runs the Python demo for selected drug specs. `workflow` checks existing concentration output, extracts samples and creates downstream inputs. |
| Concentration generation | Python's `analytical_demo` or R's `tools/mrgsolve_runner.R` | Generates concentrations and records the engine and configuration used. |

For each drug, `pk.yml` records the sources and adopted values, `targets.yml` records the comparison targets, and `spec_pk1_*.yml` defines the executable model and regimen. Check the study design and estimation method when interpreting CL and V, including values reported in labels for oral products. A conversion between apparent CL/F or V/F and systemic CL or V requires a value of F, a formula and a source. [Parameter schema]({{ '/en/schema/' | relative_url }}) · [Dose conditions and sources]({{ '/en/dose-sources/' | relative_url }}) · [CLI implementation](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/tools/pk_fixture_cli.py) · [Shared instructions](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/AGENTS.md)

## What each distribution provides

The current repository includes features from the 1 December 2026 patch. The earlier public commit and the separate archives have different entry points.

| Distribution | Included features | How to use them |
| --- | --- | --- |
| Current public repository | Unified CLI, R runner, agent instructions, and the patch's `simulate` command and introductory R tutorial | `simulate` uses the Python analytical solution. Start the R tutorial with `Rscript --vanilla scripts/first_pk.R`. Run checks explicitly. This release ships no workflow `SKILL.md` or automatic post-edit validation hook. |
| Earlier public commit `1861c8a` | `run`, `workflow`, the R runner and agent instructions | The 1 December patch added `simulate` and the introductory R tutorial to this version. |
| mrg-dummy v4.4 | A separately distributed Skill for generating synthetic data with mrgsolve | It uses its own spec format. You can also run the bundled `run_mrg_dummy.R` with Rscript. |
| mrgsolve_harness_ready proposal | Four Skills and five subagent definitions for managing drug evidence and templates | The Skills are `add-drug`, `revise-drug`, `run-eval` and `write-report`. The Python evaluation behind `make eval DRUG=<slug>` compares a half-life derived from CL and V with a reference value. The package does not include an mrgsolve concentration runner. |

On 2 December 2026, `simulate` was run for triazolam and tizanidine with three virtual subjects per drug. Both passed the numerical checks. The tizanidine AUC comparison uses bioavailability with systemic clearance. Each output row records the result of the numerical checks separately from the clinical assessment status.

The proposal's `.claude/settings.json` configures a `PostToolUse` hook that calls `validate_changed_drugs.py`. The distributed script prints the validation command. The operator or agent must run it to check the edited files. Automatic Skill discovery depends on installation in the local agent environment.

## Check the schema before using a separate Skill

| Setting | Public repository's spec and R runner | mrg-dummy v4.4 |
| --- | --- | --- |
| Spec version | `version: 0.1` | `version: 1` |
| Dosing arms | `regimen.arms` | `population.arms` |
| Proportional residual error | A standard-deviation coefficient multiplying unit-variance EPS | Entered as a variance |
| Runner | `tools/mrgsolve_runner.R` | `run_mrg_dummy.R` |

Use a spec written for the chosen runner. When converting a spec, map each arm to its dosing conditions and check both the units and the variance convention of the residual error. Changing only the version number leaves these differences unresolved. [Run the bundled R workflow]({{ '/en/guide/' | relative_url }}#r) · [Public aciclovir spec](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/drugs/aciclovir/spec_pk1_oral.yml) · [Public R implementation](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/tools/mrgsolve_runner.R)
