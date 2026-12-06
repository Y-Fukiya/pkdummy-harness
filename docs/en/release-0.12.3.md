---
layout: page
title: "v0.12.3 release notes"
lang: en
lang_pair: /releases/v0.12.3/
permalink: /en/releases/v0.12.3/
---

# v0.12.3 release notes

Released 7 December 2026. This release fixes defects in observation import, noncompartmental analysis (NCA), source extraction, and Word reports. [Fixes and regression tests in PR #28](https://github.com/Y-Fukiya/pkdummy-harness/pull/28)

## Observations and analysis inputs

- Overwriting an existing PC record carries the updated IV bolus right limit, `IPRED_0PLUS`, into the ADPC, NCA, and PopPK inputs. When the predose observation is blank, validation uses the concentration unit of the observed profile.
- PC records with timestamps rounded to minutes retain the precise time of their matched samples in analysis inputs. Log-linear interpolation carries extra precision through the calculation to preserve classification near the lower limit of quantification.

## NCA

- A partial AUC split at an unsampled time keeps the interpolation rule of the original observation interval. Cmax and Tmax also use the corrected peak when observations have mixed units and same-time replicates.
- Validation of `FLUCT_PCT_SS` accounts for the rounding of concentrations in older repeated-dose NCA exports.

## Source extraction and reports

- Selection of absolute bioavailability (F) distinguishes blood concentrations and per-tablet or per-capsule strengths from the administered dose.
- The clarithromycin clearance definition is recorded as unconfirmed. Its existing model inputs are documented as fixture assumptions. The sildenafil CL and Vss source description now points to the EMA product information.
- Preparing a Quarto report with `--no-render` preserves the Word reference document selected by an included settings file.

The Shinylive samples for all 37 drugs were revalidated with this version, and their validation records carry the new version. [Sample viewer](https://y-fukiya.github.io/pkdummy-harness/samples/?lang=en)

Use the synthetic fixtures to verify PK workflows. Use qualified clinical data and methods for clinical inference and dose selection.
