---
layout: page
title: "Independent quality check of the consolidated audit"
permalink: /en/research/2026-10-02-all-drug-audit/qc/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/QC.html
---

# Independent quality check of the consolidated audit

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

On October 2, 2026, an AI subagent independent of the person or agent assembling the results conducted a read-only consistency check. Human clinical-pharmacology sign-off was outside its scope.

- The library and the consolidated JSON each contained all 37 drugs. The CSV had 148 entries, 4 per drug, with none missing.
- Recomputed SHA-256 hashes of all 111 input YAML files matched the values at the start of the audit.
- Verdict totals were 24 numerical values verified, 46 qualified, 14 contradictions, 5 unverified, 42 fixture assumptions and 17 derived.
- The 10 priority findings had drug-specific rationales, source locators and URLs. The check did not repeat a full-text audit beyond its assignment.
- Key doses, administration durations and observation windows were checked against the audited YAML. For CDA1, observation ended at 3938.4 h.
- The pytest XML matched the report, with 1002 tests, 701 passed, 301 skipped and 0 failures.
- The report documented that all 37 drugs were on hold for clinical modelling, that passing software tests has a different scope from clinical validation, and that 3 failures on Python 3.10 remained unresolved.
- The record states which sources were retrieved, the extent of access and the outstanding gaps. It makes no claim of universal numerical correctness or specialist approval.

The independent check found no new inconsistencies requiring a correction to the consolidated report. Scientific issues identified in the individual drug reviews remained open.
