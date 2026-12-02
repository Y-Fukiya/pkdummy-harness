---
layout: page
title: "Application design decision"
lang: en
lang_pair: /APP_DECISION.html
permalink: /en/app-decision/
---

# Application design decision

The project chose a CLI and a handbook for running fixtures. The public drug atlas provides interactive browsing. Simulations run in the user's Python or R environment.

## What the CLI already covers

The quickstart demonstrates a multi-drug run. The harness records status per drug, a validation report, a manifest and a trace. It produces ADPC, NCA and PopPK inputs and can fill supplied DM/VS/LB/PC skeletons. Small examples, configuration validation, downstream adapters, optional variability, Quarto reports, environment checks and a static manifest viewer were implemented before the project considered a hosted launcher.

## When to revisit a launcher

The original decision specified two or more signals for reconsideration. These include regular use by people who find a CLI difficult, frequent drug selection or review of summaries, repeated uploads of existing skeletons, stable downstream adapter requirements and a stable way to call an external mrgsolve runner. A hosted program would also need to manage file handling, job state, R/Python dependencies, testing and governance of parameter updates.

| Option | Suitable use |
| --- | --- |
| CLI and documentation | Reproducible execution and audit trails |
| Static HTML report or atlas | Inspect completed runs or browse published data |
| Shiny | A future R or mrgsolve-oriented launcher |
| Streamlit | A future launcher for the Python workflow |

## Proposed scope

A future launcher would select a drug, a harness configuration and optional skeleton files, invoke `run_harness.py` and present `summary.md`, `MANIFEST.yml`, the validation report and CSV downloads. Canonical PK edits, source review and approval of calibration changes remain separate activities. Workflow status describes synthetic fixtures. This design decision does not provide a hosted simulation endpoint. [Launcher contract]({{ '/en/launcher-contract/' | relative_url }}).
