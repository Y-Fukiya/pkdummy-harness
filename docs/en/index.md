---
layout: default
title: Test an analysis workflow with synthetic PK data
description: Run a PK fixture, inspect synthetic concentrations and trace the dose and parameter inputs for 37 drugs.
permalink: /en/
home: true
lang: en
lang_pair: /
---

<div class="hero">
  <div class="frame hero-inner">
    <div>
      <h1>Test an analysis workflow with synthetic PK data</h1>
      <p>Sample simulated concentrations and generate SDTM-like domains, ADPC-like records and inputs for NCA and PopPK. Run the same commands from your terminal or through an AI agent.</p>
      <a class="action" href="{{ '/en/guide/' | relative_url }}">Run the CLI demo <span aria-hidden="true">→</span></a>
    </div>
    <div class="run-card">
      <div class="run-head">Example run <code>analytical_demo</code></div>
      <dl><div><dt>Drug</dt><dd>Triazolam, three subjects</dd></div>
      <div><dt>Sampling</dt><dd>Eight times per subject</dd></div>
      <div><dt>Analysis CSVs</dt><dd>24 ADPC rows and 27 PopPK input rows</dd></div></dl>
      <a href="{{ '/en/guide/' | relative_url }}#cli">Inspect the generated CSVs <span aria-hidden="true">→</span></a>
    </div>
  </div>
</div>
<section class="frame paths">
  <h2>What would you like to do?</h2>
  <div class="path-grid">
    <a class="path" href="{{ '/en/parameters/' | relative_url }}"><strong>Trace a drug’s PK inputs</strong><span>Find the source and units for CL and V, and the dose used for each of the 37 drugs.</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/samples/' | relative_url }}"><strong>Explore simulated concentrations</strong><span>View concentration–time profiles and individual samples for 50 simulated subjects per drug in Shinylive (Japanese interface).</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/en/guide/' | relative_url }}#ai"><strong>Run a fixture with AI</strong><span>Give Codex or Claude Code a reproducible task and inspect its run record.</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/en/guide/' | relative_url }}#r"><strong>Simulate concentrations in R</strong><span>Run one drug in mrgsolve and inspect its concentration CSV and settings.</span><b aria-hidden="true">→</b></a>
  </div>
</section>
<section class="frame resources">
  <h2>Features and evidence</h2>
  <div class="link-list">
    <a href="{{ '/en/process-flow/' | relative_url }}">View the workflow diagrams <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/features/' | relative_url }}">Compare features and choose an entry point <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/dose-sources/' | relative_url }}">Dose, route and source for each drug <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/dose-review/' | relative_url }}">Dose changes and verification results <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/architecture/' | relative_url }}">How the CLI, AI agents and separately distributed Skills fit together <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/parameter-values/' | relative_url }}">Parameter tables and CSV downloads <span aria-hidden="true">→</span></a>
    <a href="{{ '/en/reference/' | relative_url }}">Manuals, audit records and release notes <span aria-hidden="true">→</span></a>
  </div>
  <p class="scope">Use these fixtures to develop and test analysis programs. Clinical inference, patient dosing and regulatory model qualification are outside their scope.</p>
</section>
