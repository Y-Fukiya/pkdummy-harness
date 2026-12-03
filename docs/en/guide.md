---
layout: page
title: Run the PK fixture harness
description: Run a five-drug demonstration, choose a drug, run mrgsolve, and interpret the workflow and validation results.
permalink: /en/guide/
lang: en
lang_pair: /guide/
---

# Run the PK fixture harness

[Run the CLI demo](#cli) · [Choose drugs](#select) · [Ask an AI agent](#ai) · [Read the results](#results) · [Generate concentrations in R](#r)

Use [`simulate`](#cli) to choose drugs and subjects, [`run`](#five-drugs) to reproduce a saved YAML configuration, or [`workflow`](#r) to turn an existing single-dose `sim_full.csv` into sampled records and analysis inputs. Run `doctor` to check your environment. For individual processing steps and optional integrations, run `python3 -m tools.pk_fixture_cli --help-all`.

## Set up your working directory
{: #setup}

Install Git and Python 3.10 or later. Clone the repository and run the remaining commands from its root.

```sh
git clone https://github.com/Y-Fukiya/pkdummy-harness.git
cd pkdummy-harness
```

On macOS or Linux, create a virtual environment and install the dependencies.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
```

On Windows with the Python 3.11 launcher, run the following in PowerShell. You can call the virtual environment's interpreter directly without activating it. Use `.\.venv\Scripts\python.exe` in place of `python3` in the examples below. Enter multiline shell examples on one line, omitting the trailing backslashes. [PowerShell guide]({{ '/en/windows-powershell/' | relative_url }})

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Generate your first analysis CSVs for one drug
{: #cli}

After [setup](#setup), generate three synthetic subjects given alprazolam with Python.

```sh
python3 -m tools.pk_fixture_cli simulate --drugs alprazolam --n-subjects 3 --out-dir outputs/first_pk
```

Open `outputs/first_pk/alprazolam/workflow/analysis_inputs/`. Both `ADPC.csv` and `NCA_INPUT.csv` have 24 rows (three subjects at eight sampling times). `POPPK_INPUT.csv` adds three dose rows for a total of 27. In `outputs/first_pk/summary.md`, Workflow and Validation are OK and Clinical is `not_assessed`. Choose a fresh output directory for each run.

The half-life target is 12.5 h, the midpoint of the published 9–16 h range after a 1 mg oral dose. CL and V were specified separately from this target. This configuration uses `targets.t_half.summary: arithmetic_mean` to compare the arithmetic mean of the subjects’ half-lives with the target. The first command uses zero between-subject and residual variability, giving 10.01 h for each of the three subjects and for their mean. The AUC check uses a target calculated from dose and clearance. Clinical performance has not been assessed. [Published PK summary](https://pubmed.ncbi.nlm.nih.gov/8513649/) · [Comparison sources]({{ '/en/dose-review/' | relative_url }})

## Generate DM, EX and PC for 50 subjects
{: #fifty-subjects}

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_alprazolam_50.yml
```

In `outputs/demo_alprazolam_50/alprazolam/workflow/`, DM and EX have 50 rows each. PC, ADPC and NCA input have 400 rows each, and PopPK input has 450. With between-subject and residual variability, the arithmetic mean half-life was **10.30 h** against the 12.5 h target (17.6% difference, OK). The median of those same 50 subjects was 9.99 h. The largest extrapolated AUC fraction was 2.18%. The separate apixaban configuration illustrates a strict half-life check stopping the workflow. [50-subject specification and failure example]({{ '/en/demo-dm-ex-pc-50-spec/' | relative_url }})

The viewer runs its own 50-subject mrgsolve simulation and explicitly compares the median. For alprazolam, the median used there is 10.98 h. The engine, variability settings and comparison statistic differ from the Python demo above. [Viewer methods and results]({{ '/en/dose-review/' | relative_url }}#sample-validation)

## Explore warnings and failures in the five-drug demo
{: #five-drugs}

After [setup](#setup), run the two commands below. The YAML configuration selects the drugs, sampling times and output directory. This demo uses the Python analytical solution (`analytical_demo`) to calculate concentrations.

```sh
python3 -m tools.pk_fixture_cli doctor
python3 -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

`doctor` reports the available tools. R packages are optional for the Python demo. Look in `outputs/demo_set_config/` for the results. To repeat the run, set a fresh `out_dir` in a copy of the configuration.

## Choose drugs and inspect their regimens
{: #select}

Pass drug names and the number of virtual subjects to `simulate`. This example generates concentration CSVs for three subjects per drug.

```sh
python3 -m tools.pk_fixture_cli simulate --drugs triazolam,tizanidine \
  --n-subjects 3 --out-dir outputs/source_dose_demo
```

Each drug's spec records its dose in `regimen.arms.A.dose_mg`. Check which product, route and population the source describes, and which part of a repeated-dose or combination regimen the simulation represents. [Doses and sources for all 37 drugs]({{ '/en/dose-sources/' | relative_url }})

## Ask an AI agent to run the same demo
{: #ai}

Open the repository in Codex or Claude Code with terminal access. Complete [setup](#setup). The public repository supplies the instructions and CLI needed for this example. You can use the following prompt.

```text
Read AGENTS.md and run make validate.
Use the Python CLI to run doctor, then run harness_examples/demo_set.yml.
Show the Workflow, Validation and Clinical results for each drug.
Use summary.md and the drug-specific validation reports to explain each WARN or FAILED.
List the commands, configuration and output directory. Preserve the drug PK values.
```

`CLAUDE.md` points to the shared instructions in `AGENTS.md`. You can rerun the agent's commands with the same inputs in your terminal. [How the CLI, R runner and AI instructions fit together]({{ '/en/architecture/' | relative_url }})

## Read the run results
{: #results}

Open `outputs/demo_set_config/summary.md` and find the row for your drug. In the same output directory, open `<drug>/workflow/reports/simulation_validation.md` to find the calculated estimate, comparator and reason for each warning.

| File or field | What it tells you |
| --- | --- |
| `status` in `HARNESS_STATUS.json` | The status of the whole run and its warnings. The demo sets `validation.allow_failed: true`, so later steps can run after a numerical check fails. |
| Workflow and Validation in `summary.md` | Whether processing completed for each drug and how the metrics recalculated from its concentrations compared with their targets. |
| Clinical, Clinical use and Dose purpose in the same table | The clinical assessment status, intended use and purpose of the regimen. The doses are inputs to synthetic fixtures for testing software. Patient dose selection is outside their scope. |

The bundled five-drug demo exited with code 0 and an overall **WARN**. Albuterol and alprazolam had **OK** numerical validation, aciclovir had **WARN**, and abciximab and felodipine had **FAILED**. For the last two, the one-compartment model's terminal half-life differed from the source value. The run produced sampled concentrations and analysis CSVs for all five drugs.

For aciclovir 200 mg, the AUC check using systemic clearance and bioavailability (F × Dose / CL) passed. Comparison with the source half-life returned WARN. Where the spec uses apparent clearance (CL/F), the AUC target is Dose / (CL/F). These checks measure numerical consistency.

The 37-drug comparison on 2 December checked 74 dosing events per engine and compared Python and R concentration predictions at matching post-dose times. The **24 OK, 7 WARN and 6 FAILED** results come from Python's numerical checks, including half-life. Of the 24 drugs marked OK, 16 had a half-life comparison against a target derived from the fixture settings and eight used an adopted literature value. Standalone R numerical PK validation was recorded as `NOT_RUN` for all 37. [Results and half-life comparisons]({{ '/en/dose-review/' | relative_url }})

The sampled records are in `<drug>/workflow/raw/clinical_samples.csv`. Analysis CSVs are in `<drug>/workflow/analysis_inputs/`. The SDTM-like and ADPC-like data let you exercise downstream analysis code. [Detailed output specification]({{ '/en/user-guide/' | relative_url }})

## Generate concentrations for one drug with R
{: #r}

Alongside the [repository and Python environment](#setup), install R, a C++ compiler and the R packages `yaml` and `mrgsolve`. Install the packages once from the R console with `install.packages(c("yaml", "mrgsolve"))`. The command below simulates a single oral dose of aciclovir 200 mg in four virtual subjects. The fixture takes one administration from the repeated regimen in the US label for initial genital herpes. [Aciclovir dose source]({{ '/en/dose-sources/' | relative_url }})

```sh
Rscript --vanilla tools/mrgsolve_runner.R \
  --spec drugs/aciclovir/spec_pk1_oral.yml \
  --out outputs/first_r/raw/sim_full.csv \
  --n-subjects 4 --seed 20260217
```

Open `sim_full.csv.manifest.yml` beside the concentration file. Check `engine: mrgsolve`, the subject count and the seed. In the CSV, `IPRED` is the individual predicted concentration. `DV` includes residual error. To sample the generated concentrations and run the numerical checks, use the following command.

```sh
python3 -m tools.pk_fixture_cli workflow \
  --sim-full outputs/first_r/raw/sim_full.csv --drug aciclovir \
  --times 0,1,2,4,8,12,24 --out-dir outputs/first_r/workflow
```

In this four-subject run, R generated the concentration CSV and the workflow exited with code 0, writing the samples and analysis inputs. Numerical validation returned **WARN**. The geometric mean AUC was 1,347.13 ng·h/mL against an F × Dose / CL target of 1,019.37 ng·h/mL, a difference of about 32%. Each subject’s estimated half-life contributes to the comparison with the 2.5 h reference. The estimates are in `outputs/first_r/workflow/reports/simulation_validation.md`. The four subjects serve as an operational example.

For a repeated-dose run, use the event-aware configuration so doses, troughs and steady-state sampling intervals are identified correctly.

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_repeated_oral_trough_ss_50_mrgsolve.yml
```

[R runner and repeated-dose handling]({{ '/en/mrgsolve-runner/' | relative_url }})

To see how individual variability and residual error change the curves, work through the [four-stage mrgsolve tutorial]({{ '/en/mrgsolve-first-run/' | relative_url }}).
