---
layout: page
lang: en
lang_pair: /felodipine-label-review/
title: Felodipine plasma clearance and formulation-specific half-life
permalink: /en/felodipine-label-review/
---

# Felodipine plasma clearance and formulation-specific half-life

The 28 October 2026 review compared the felodipine fixture at `8d108eb` with the public sources below. The label supplies a systemic **plasma** CL directly. More evidence is needed to choose a coherent one-compartment model and lift the clinical hold. The review retained the fixture's inputs and hold.

## Findings from the sources

| Source and section | Clearance and matrix | Volume | Half-life and formulation | Bioavailability |
| --- | --- | --- | --- | --- |
| Label, Clinical Pharmacology, Pharmacokinetics and Metabolism, paragraphs 1–3 and 7. [DailyMed](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=db3fb41e-ed00-4fa9-b725-b8d9ba731de1) | Young healthy subjects: **systemic plasma CL about 0.8 L/min** | About 10 L/kg, described as apparent volume of distribution. Vss, Vz and V/F are not distinguished. | Triexponential decline after IV dosing, with mean phase half-lives of 4.8 min, 1.5 h and 9.1 h. Multiexponential decline after an **immediate-release oral dose**, with mean terminal half-life **11–16 h**. | Systemic bioavailability about **20%** |
| Edgar et al., 1987, abstract. [PMID 3327676](https://pubmed.ncbi.nlm.nih.gov/3327676/) | **Blood CL 1–1.5 L/min** | About 10 L/kg. The abstract does not distinguish Vss from Vz. | Mean elimination half-life about **25 h**, with a triphasic plasma curve. The abstract alone does not assign that half-life exclusively to either formulation. | About **15%** |
| Dunselman and Edgar, 1991, opening and closing sentences of the abstract. [PMID 1782737](https://pubmed.ncbi.nlm.nih.gov/1782737/) | No value in the retrieved abstract | No value in the retrieved abstract | The authors relate a mean **24 h** elimination half-life and extended-release formulation to the suitability of once-daily dosing. | **15%** irrespective of oral formulation |

The DailyMed record is the Bryant Ranch Prepack repackager's extended-release tablet label. It also describes IV and immediate-release PK. Its official history listed version 105, published 7 August 2026, at the time of the review. The reviewer checked the values in the distributed text. [SPL version history](https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/db3fb41e-ed00-4fa9-b725-b8d9ba731de1/history.json)

The two papers are reviews. This assessment retrieved their NLM bibliographic records and abstracts. Full text, underlying trials and concentration time series were unavailable for this assessment. The sources do not establish that the 24–25 h values reflect absorption-limited extended-release kinetics. [NLM XML records](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=3327676,1782737&retmode=xml)

## Illustrative calculation using the label

For illustration only, insert the label summaries into the one-compartment equation. The 70 kg reference weight is the repository's convention. The study's measured mean weight was not established.

```text
CL = 0.8 L/min × 60 min/h = 48 L/h
V  = 10 L/kg × 70 kg = 700 L
t½ = ln(2) × V / CL
   = ln(2) × 700 L / (48 L/h) ≈ 10.1 h
```

This gives 10.1 h, closer to the immediate-release range of 11–16 h than the approximately 5.39 h obtained with the historical CL of 90 L/h. Numerical proximity cannot establish that the clearance, volume and terminal half-life were estimated together in the same subjects. Using a volume from a multiphasic description in a one-compartment model is an approximation.

Back-calculating V from a chosen half-life guarantees algebraic agreement with that half-life. An independent check then requires other data. The fixture F of 0.15 and label F of approximately 0.20 come from different sources. Clearance, F and absorption assumptions must match the intended formulation and population. The label describes linearity up to 20 mg. The historical 100 mg computational stress dose evaluated in October lay outside that range. [DailyMed, same section, first paragraph](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=db3fb41e-ed00-4fa9-b725-b8d9ba731de1) · [Current dose and citation]({{ '/en/dose-sources/' | relative_url }})

## Evidence needed to revise the fixture

1. Specify formulation (immediate or extended release), study population, dose and the intended plasma concentration prediction. Identify an original study in those conditions.
2. Track the definition and source of CL, V, F and absorption inputs individually. Document cross-study combinations and derived values. A directly reported plasma CL has its own source and does not require conversion from the older review's blood CL.
3. Use an independent plasma concentration time series to evaluate AUC, peak, terminal phase and repeated-dose troughs. Establish whether a single compartment suffices and whether formulation-specific absorption is necessary.

The label resolves the lack of a candidate plasma clearance source. Reconstructing a coherent set of parameters and verifying its predictions remain prerequisites for reconsidering the hold.
