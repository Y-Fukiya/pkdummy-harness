---
layout: page
title: "v0.12.1 release notes"
lang: en
lang_pair: /releases/v0.12.1/
permalink: /en/releases/v0.12.1/
---

# v0.12.1 release notes

Released 3 December 2026.

## BLQ results and pre-treatment baselines

In the aciclovir example, 11 of 21 samples are below the assay limit. All 11 have `<50` in `PCORRES` and `PCSTRESC`, a `PCLLOQ` of 50 ng/mL, and empty `PCSTRESN`, `PCSTAT` and `PCREASND` fields. The three pre-treatment baseline samples carry `PCBLFL=Y`. The eight post-dose BLQ samples have an empty baseline flag. The PC examples in SDTMIG v3.4 illustrate reporting the numeric limit with a less-than sign in both character results. [BLQ exercise]({{ '/en/features/' | relative_url }}#blq) · [CDISC SDTMIG v3.4](https://www.cdisc.org/standards/foundational/sdtmig/sdtmig-v3-4)

## Population statistic for terminal half-life

A regular validation run uses the arithmetic mean, median, geometric mean or harmonic mean declared in `targets.t_half.summary` in `targets.yml`. The 50-subject alprazolam demo compares the arithmetic mean of 10.30 h with the target of 12.5 h. The median for the same subjects is 9.99 h. Set `targets.t_half.comparison_statistic` to compare a different statistic. The validation report records the statistic and how it was selected. [Run guide]({{ '/en/guide/' | relative_url }}#fifty-subjects)

The 37-drug sample viewer explicitly requests the median at run time to compare all 50-subject cohorts on the same basis. [37-drug comparison]({{ '/en/dose-review/' | relative_url }}#sample-validation)

## Compartments in PopPK input

The default CMT is 1 for doses and 2 for observations. For an IV bolus or infusion in a model with absorption in compartment 1 and central concentration in compartment 2, select 2 for both. For a single central compartment numbered 1, use 1 for both.
