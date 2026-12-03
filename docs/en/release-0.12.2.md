---
layout: page
title: "v0.12.2 release notes"
lang: en
lang_pair: /releases/v0.12.2/
permalink: /en/releases/v0.12.2/
---

# v0.12.2 release notes

Released 3 December 2026. Newly generated validation reports show both the arithmetic mean and the median terminal half-life in the summary table.

In the 50-subject alprazolam demo, the target YAML selects the arithmetic mean of **10.3028 h**, a 17.6% difference from the 12.5 h target. The source and CL/V checks use the median to describe a typical subject and limit the influence of extreme individual estimates. The median is **9.98858 h**, a 20.1% difference from the same 12.5 h source value. The report explains the choice of statistic before the comparisons table. [50-subject demo]({{ '/en/guide/' | relative_url }}#fifty-subjects)

The Japanese v0.12.1 notes now specify that the aciclovir example has one pre-treatment baseline per subject, three in total. [v0.12.1 Japanese release notes]({{ '/releases/v0.12.1/' | relative_url }}) · [CDISC SDTMIG v3.4](https://www.cdisc.org/standards/foundational/sdtmig/sdtmig-v3-4)

To reproduce just the report and documentation corrections on v0.12.1, apply the patch below. The v0.12.2 tag already includes these changes. [Download the patch]({{ '/releases/pkdummy-v0.12.1-report-clarifications.patch' | relative_url }})
