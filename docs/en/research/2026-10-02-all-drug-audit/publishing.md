---
layout: page
title: "Publication scope and verification"
permalink: /en/research/2026-10-02-all-drug-audit/publishing/
lang: en
lang_pair: /research/2026-10-02-all-drug-audit/PUBLISHING.html
---

# Publication scope and verification

This archived page describes the October 2, 2026 audit snapshot. [Current dose evidence and validation results]({{ '/en/dose-review/' | relative_url }})

Publication date: October 2, 2026.

The publication commit added this audit directory only. Other drug data, implementation files and existing uncommitted changes remained outside the commit.

## Inputs at the time of the audit

- HEAD in the original checkout was `55b3a840d2d5e5931b63a1dcd54b5549c708ac27`.
- Of the 111 audited YAML files, 73 had local changes relative to that HEAD. The SHA-256 hashes in `input-manifest.json` identify the actual inputs.
- Implementation files, tests and the Makefile also had local changes. The 1002 tests (701 passes and 301 skips) describe that audit environment. The publication commit had its own test run below.
- The input snapshot was not bundled. In a fresh GitHub clone, `audit_internal.py` stops at the hash check, preventing use of the audit against different inputs.
- Run `python3 docs/research/2026-10-02-all-drug-audit/consolidate.py` to aggregate the stored audit results. This does not retrieve new evidence or reconstruct the input snapshot.

## Separate checks before publication

A separate worktree based on the then-current `origin/main` (`903bfae4326ed996f1bed7604a3b65048cb06cfc`) received only the audit artifacts.

- `make validate` exited with code 0. The canonical destination branch had 13 existing half-life warnings. The audited snapshot had 11.
- `make harness-check` exited with code 0 under Python 3.12.2.
- pytest ran **242 tests, with 241 passes, 1 skip and 0 failures**. The skip was the PKNCA/rpy2 differential comparison.
- External validation had `execute=false`. The nlmixr2 check was a probe. NONMEM and Phoenix executables were unavailable.
- [Publication harness log]({{ '/research/2026-10-02-all-drug-audit/publish-harness-check.log' | relative_url }}) and [publication pytest XML]({{ '/research/2026-10-02-all-drug-audit/publish-test-results.xml' | relative_url }}) record this separate run. Other logs in this directory cover the audit snapshot.

Prepublication checks covered credential patterns, links to untracked documents outside the directory, file counts, the 37 drugs and 148 parameters in the CSV/JSON, and whitespace in the changes. Full source texts and the temporary virtual environment were excluded from the commit.

The team standardized generated CSV line endings to LF and removed trailing whitespace from logs and XML for publication. Parsed CSV values and test counts were preserved. SHA-256 hashes for captured sources refer to the original downloads.
