---
layout: page
lang: en
lang_pair: /atlas-output-semantics/
title: Reading atlas cards and generated assessment fields
permalink: /en/atlas-output-semantics/
---

# Reading atlas cards and generated assessment fields

[Drug atlas]({{ '/en/parameters/' | relative_url }}) · [Assessment, doses and selection rules]({{ '/en/fixture-governance/' | relative_url }})

## Reading a card

The atlas displays a reference/check half-life alongside the model half-life calculated from CL and V. Some reference values come from fixture calculations. Only values obtained independently can support an independent comparison.

Small positive clearances use three significant digits. Examples include motavizumab-YTE at `0.00229 L/h`, CDA1 at `0.00588 L/h`, motavizumab at `0.0102 L/h` and tefibazumab at `0.0120 L/h`. The AUC used for a consistency check such as Dose/CL also displays three significant digits. The underlying values retain their stored precision.

All 37 fixtures lack approval for clinical model use. Following the review of the clarithromycin clearance definition, eight have a recorded clinical hold and 29 are unassessed. The symmetric 1.5-fold screen flags ten candidates. A citation check on a mechanism of action applies to that statement. A matched parameter-source record means that the recorded citation or derivation inputs were reconciled. Clinical assessment has a separate field.

## Why abciximab is on hold

The historical FDA label describes free plasma concentrations with an initial half-life under 10 min and a second phase of about 30 min. Platelet-bound drug remains observable for 15 days or longer. The label links the rapid decline in plasma to binding to platelet GPIIb/IIIa. The review used this historical label for its PK observations. [ReoPro label, printed p. 2, Clinical Pharmacology / Pharmacokinetics](https://www.accessdata.fda.gov/drugsatfda_docs/label/2013/103575s5126lbl.pdf)

The adopted CL of 183 mL/min comes from a steady-state study in healthy adults. The adopted Vss of 1.44 L/kg comes from a conference abstract on 52 patients with stable angina, which describes a triexponential decline in free drug. [CL study, PMID 11907493](https://pubmed.ncbi.nlm.nih.gov/11907493/) · [Vss conference abstract](https://ascpt.onlinelibrary.wiley.com/doi/abs/10.1016/j.clpt.2003.11.342)

One fixed linear compartment cannot separately represent free plasma and platelet-bound drug. The chosen CL, V and short plasma half-life also come from different studies, populations and summaries. The fixture retains `clinical_hold` and its numerical inputs. The comparison does not establish a particular target-mediated model or preclude every linear approximation.

The 2 October 2026 audit recorded V as unconfirmed. On 28 October the review recovered 1.44 L/kg from a search-indexed copy of the conference abstract associated with the same publisher URL. Direct access returned HTTP 403. The provenance now records the date and access route, and the atlas displays them next to the historical audit. The evidence remains at abstract level.

## EX, ADPC and manifests

A successful workflow records its technical execution status separately from the `fixture_context` in each stage manifest.

| Field | Interpretation |
| --- | --- |
| `clinical_use: not_approved` | Clinical model use has no approval. |
| `simulation_validity` | Clinical hold or unassessed, with supporting reasons. |
| `dose_purpose: source_referenced_simulation` | The source provides the conditions for one simulation administration. |
| `dose_reference.status: source_checked` | The record cites the dose, route and administration duration. |
| `dose_purpose: computational_stress_test` | Historical computational dose setting. |
| `clinical_dose_verified: false` | Suitability as a clinical dose has not been verified. |
| `half_life_check` | Candidate status under the 1.5-fold screen and independence of the comparison. |
| `context_source` | Spec, PK and target inputs from which the context came. |

The CSVs carry `CLINICAL_ASSESSMENT`, `CLINICAL_USE`, `HOLD_REASONS`, `DOSE_PURPOSE`, `CLINICAL_DOSE_VERIFIED` and `HOLD_CANDIDATE`. Concentration, time and dose retain their numerical columns.

When the spec is known, the workflow reads the explicitly supplied canonical records or those in the same directory. A standalone spec without canonical evidence defaults to unassessed. A hold recoverable from the PK record is retained. Downstream steps reject inputs that disagree about approval in the CSV and manifest.

Rerun the updated workflow to include these fields in newly generated outputs. The three bundled minimal examples retained their original columns, rows and values, gained the assessment fields and had their analysis outputs regenerated. Their inputs lack canonical assessment provenance and therefore use the unassessed and unapproved defaults. The example checks detect differences in these fields. [Top-level summaries and CSV limits]({{ '/en/top-level-context/' | relative_url }})
