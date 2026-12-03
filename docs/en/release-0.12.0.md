---
layout: page
title: "v0.12.0 release notes"
lang: en
lang_pair: /releases/v0.12.0/
permalink: /en/releases/v0.12.0/
---

# v0.12.0 release notes

Released on 3 December 2026. The first three-subject and 50-subject examples now use alprazolam. Its half-life check compares the model estimate with 12.5 h, the midpoint of a published 9–16 h range. The 50-subject run produces 400 PC and 450 PopPK input rows. The original single-dose apixaban configuration remains available to demonstrate a strict check stopping the workflow. [Run guide]({{ '/en/guide/' | relative_url }}#fifty-subjects)

## Interpreting the 37-drug viewer

- The viewer distinguishes its 50-subject mrgsolve checks from the historical Python audit of 2 December 2026. Terminal half-life estimation selects a log-linear post-peak window above both the numerical floor and any applicable assay limit.
- The report shows the percentage of AUC extrapolated beyond the last quantifiable point. Check how many subjects exceed the 20% review threshold and how many have an estimable terminal phase. For IV bolus dosing, the time-zero pre-dose sample and the predicted concentration immediately after administration are identified separately.
- The atlas and parameter tables identify the common absorption rate and lag time for 25 oral and sublingual fixtures. To exercise BLQ handling, run the separate aciclovir configuration in `harness_examples/demo_aciclovir_blq.yml`.

## Identify the version behind a result

Run `python3 -m tools.pk_fixture_cli --version` at the repository root to display `0.12.0`. New harness, demo and workflow manifests record `harness_version`. The numerical PK validation summary also identifies its calculation method in `nca_recalc_method`. The 2 December dose-event audit retains the inputs and numerical checks used for that run. [37-drug audit]({{ '/en/dose-review/' | relative_url }})
