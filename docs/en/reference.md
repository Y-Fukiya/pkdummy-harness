---
layout: page
title: Documentation and reference
permalink: /en/reference/
lang: en
lang_pair: /reference/
---

# Documentation and reference

Choose an entry point for browsing a drug, running a simulation locally or passing a CSV to an external tool. [Feature guide]({{ '/en/features/' | relative_url }})

## Running the harness

- [Run the CLI, AI and R examples]({{ '/en/guide/' | relative_url }}) · [Quickstart]({{ '/en/quickstart/' | relative_url }}) · [User manual]({{ '/en/user-guide/' | relative_url }})
- [How to run the harness from the CLI, with AI or in R]({{ '/en/architecture/' | relative_url }})
- [Trace the workflow from inputs to outputs]({{ '/en/process-flow/' | relative_url }}) · [Workflow diagram (draw.io)]({{ '/assets/pkdummy-workflow.drawio' | relative_url }}) · [PNG]({{ '/assets/pkdummy-workflow.png' | relative_url }})
- [50-subject single-dose DM/EX/PC example]({{ '/en/demo-dm-ex-pc-50-spec/' | relative_url }}) · [50-subject repeated-dose, trough and steady-state NCA example]({{ '/en/demo-repeated-oral-trough-ss-50-spec/' | relative_url }})
- [Windows PowerShell instructions]({{ '/en/windows-powershell/' | relative_url }})
- [Learn mrgsolve with four concentration curves]({{ '/en/mrgsolve-first-run/' | relative_url }}) · [R runner reference]({{ '/en/mrgsolve-runner/' | relative_url }})

## Drugs, doses and evidence

- [Doses, routes, populations, sources and conversions for 37 drugs]({{ '/en/dose-sources/' | relative_url }})
- [Browse or search the drug atlas]({{ '/en/parameters/' | relative_url }}) · [Download parameter tables and CSVs]({{ '/en/parameter-values/' | relative_url }})
- [Dose event verification and half-life comparisons]({{ '/en/dose-review/' | relative_url }})
- [Simulation parameters and units]({{ '/en/simulation-parameters/' | relative_url }}) · [YAML schema]({{ '/en/schema/' | relative_url }}) · [Collect source information from DailyMed and PubMed]({{ '/en/harvest/' | relative_url }})
- [Drug assessments and fixture governance]({{ '/en/fixture-governance/' | relative_url }}) · [Parameter correction history]({{ '/en/parameter-corrections/' | relative_url }})

## Development and releases

- [Acceptance tests]({{ '/en/acceptance-test/' | relative_url }}) · [Release and validation checklist]({{ '/en/validation-and-release-checklist/' | relative_url }})
- [Downstream integration checks]({{ '/en/downstream-e2e/' | relative_url }}) · [External tool validation]({{ '/en/external-tool-validation-guide/' | relative_url }}) · [Site-specific adapters]({{ '/en/site-adapter-guide/' | relative_url }})
- [CDISC API supplement]({{ '/en/cdisc-api-supplement/' | relative_url }}) · [Launcher input and output contract]({{ '/en/launcher-contract/' | relative_url }})
- [Instructions for Codex and other contributors]({{ '/en/codex-harness/' | relative_url }})
- [v0.12.3 (7 December 2026)]({{ '/en/releases/v0.12.3/' | relative_url }}) · [v0.12.2]({{ '/en/releases/v0.12.2/' | relative_url }}) · [v0.12.1]({{ '/en/releases/v0.12.1/' | relative_url }}) · [v0.12.0]({{ '/en/releases/v0.12.0/' | relative_url }}) · [v0.11.0 changelog (24 June)](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/CHANGELOG.md#0110---2026-06-24)
- [Release notes template]({{ '/RELEASE_NOTES_TEMPLATE.html' | relative_url }}) · [v0.10.2]({{ '/releases/v0.10.2.html' | relative_url }}) · [v0.10.3]({{ '/releases/v0.10.3.html' | relative_url }}) · [v0.10.4]({{ '/releases/v0.10.4.html' | relative_url }})

<details><summary>Browse all English technical documents by title</summary>
{% assign documents = site.pages | where: 'lang', 'en' | sort: 'title' %}
<ul>
{% for doc in documents %}
  {% if doc.title and doc.path contains '.md' and doc.url != page.url %}
    <li><a href="{{ doc.url | relative_url }}">{{ doc.title | escape }}</a></li>
  {% endif %}
{% endfor %}
</ul>
</details>
