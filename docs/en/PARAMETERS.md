---
layout: page
title: Simulation parameters by drug
permalink: /en/parameter-values/
lang: en
lang_pair: /parameter-values/
---

# Simulation parameters by drug

These are the values used by the execution specifications. CL is in L/h, V in L, KA in 1/h and ALAG1 in hours. F1 is dimensionless. The basis column identifies systemic and apparent estimates. None of the 37 models has been qualified for clinical use.

25 fixtures use the same absorption assumptions, KA = 1.2 h⁻¹ and ALAG1 = 0.5 h. These settings supply no drug- or formulation-specific evidence for absorption. In the omeprazole model, KA is lower than CL/V, so absorption determines the oral terminal half-life (flip-flop). [Omeprazole comparisons](https://y-fukiya.github.io/pkdummy-harness/en/dose-review/)

Theta and dose values are rounded to at most six significant digits for display. The execution YAML and CSV downloads retain the underlying values.

[Search the drug atlas](https://y-fukiya.github.io/pkdummy-harness/en/parameters/) · [Source corrections and limitations](https://y-fukiya.github.io/pkdummy-harness/en/parameter-corrections/)

The last column gives the single administration used in the simulation. Each specification records the cited source amount, the conversion and the conditions it supports. The half-life ratio compares ln(2) × V/CL with the selected reference half-life.

| Drug | Route | CL | V | KA | F1 | ALAG1 | CL basis / V basis | Clinical assessment | Half-life ratio and screen | Simulated dose |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| abciximab | iv_bolus | 10.98 | 100.8 | — | — | — | systemic / systemic | clinical_hold | 15.272 hold candidate | A: 17.5 mg · cited single dose |
| aciclovir | oral | 19.62 | 46.6667 | 1.2 | 0.1 | 0.5 | systemic / systemic | not_assessed | 0.659 hold candidate | A: 200 mg · cited single dose |
| albuterol | iv_infusion | 28.8 | 160.382 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 0.4 mg · cited single dose |
| alfentanil | iv_bolus | 21 | 70 | — | — | — | systemic / systemic | not_assessed | 1.379 within screening limits | A: 0.35 mg · cited single dose |
| alprazolam | oral | 6.3 | 91 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.801 within screening limits | A: 1 mg · cited single dose |
| amikacin | iv_infusion | 6 | 24 | — | — | — | systemic / systemic | not_assessed | 1.386 within screening limits | A: 500 mg · cited single dose |
| apixaban | oral | 3.3 | 21 | 1.2 | 0.5 | 0.5 | systemic / systemic | clinical_hold | 0.368 hold candidate | A: 10 mg · cited single dose |
| atazanavir | oral | 12.9 | 88.3 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.031 within screening limits | A: 400 mg · cited single dose |
| buprenorphine | iv_infusion | 54 | 806 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 0.3 mg · cited single dose |
| carbamazepine | oral | 4.8 | 100.412 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 200 mg · cited single dose |
| cda1 | iv_infusion | 0.00588 | 4.9 | — | — | — | systemic / systemic | not_assessed | 0.843 within screening limits | A: 70 mg · cited single dose |
| cimetidine | oral | 29.7 | 56 | 1.2 | 0.6 | 0.5 | systemic / systemic | not_assessed | 0.653 hold candidate | A: 200 mg · cited single dose |
| clarithromycin | oral | 58.1 | 172 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.410 hold candidate | A: 250 mg · cited single dose |
| dapagliflozin | oral | 12.42 | 118 | 1.2 | 0.78 | 0.5 | systemic / systemic | not_assessed | 0.511 hold candidate | A: 10 mg · cited single dose |
| efavirenz | oral | 13.9 | 1163.1 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 600 mg · cited single dose |
| erythromycin | iv_infusion | 37.1 | 123.105 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 125 mg · cited single dose |
| ethinylestradiol | oral | 25.7 | 632.167 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 0.02 mg · cited single dose |
| felodipine | oral | 90 | 700 | 1.2 | 0.15 | 0.5 | systemic / systemic | clinical_hold | 0.220 hold candidate | A: 5 mg · cited single dose |
| fluconazole | iv_infusion | 0.966 | 41.8093 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 200 mg · cited single dose |
| fluvoxamine | oral | 65.568 | 1750 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 50 mg · cited single dose |
| inulin | iv_infusion | 5.61 | 13 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 5000 mg · cited single dose |
| itraconazole | oral | 16.68 | 700 | 1.2 | 0.55 | 0.5 | systemic / systemic | not_assessed | 1.322 within screening limits | A: 200 mg · cited single dose |
| mefenamic_acid | oral | 21.13 | 74.2 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 0.811 within screening limits | A: 500 mg · cited single dose |
| metoprolol | oral | 48 | 346.247 | 1.2 | 0.5 | 0.5 | systemic / systemic | not_assessed | 1.000 within screening limits | A: 100 mg · cited single dose |
| mexiletine | oral | 30.8766 | 490 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 200 mg · cited single dose |
| moclobemide | oral | 39.4 | 84.3 | 1.2 | 0.56 | 0.5 | systemic / systemic | not_assessed | 0.927 within screening limits | A: 100 mg · cited single dose |
| montelukast | oral | 1.848 | 9.7 | 1.2 | 0.61 | 0.5 | systemic / systemic | clinical_hold | 0.543 hold candidate | A: 10 mg · cited single dose |
| motavizumab_medi_524 | iv_infusion | 0.0102292 | 7.35 | — | — | — | systemic / systemic | not_assessed | 0.783 within screening limits | A: 21 mg · cited single dose |
| motavizumab_yte | iv_infusion | 0.00229167 | 6.7446 | — | — | — | systemic / systemic | not_assessed | 1.000 within screening limits | A: 21 mg · cited single dose |
| omeprazole | oral | 37.44 | 16.1 | 1.2 | 0.35 | 0.5 | systemic / systemic | clinical_hold | 0.397 hold candidate | A: 20 mg · cited single dose |
| raltegravir | oral | 60.2 | 677.432 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 400 mg · cited single dose |
| sildenafil | oral | 41 | 105 | 1.2 | 0.41 | 0.5 | systemic / systemic | clinical_hold | 0.444 hold candidate | A: 50 mg · cited single dose |
| sufentanil | sublingual | 108 | 2087.87 | 1.2 | 1 | 0.5 | apparent / apparent | not_assessed | 1.000 within screening limits | A: 0.03 mg · cited single dose |
| tefibazumab | iv_infusion | 0.012 | 7.3 | — | — | — | systemic / systemic | not_assessed | 1.004 within screening limits | A: 700 mg · cited single dose |
| tizanidine | oral | 46.5795 | 168 | 1.2 | 0.4 | 0.5 | systemic / systemic | not_assessed | 1.000 within screening limits | A: 2 mg · cited single dose |
| triazolam | oral | 31.56 | 159.36 | 1.2 | 1 | 0.5 | apparent / apparent | clinical_hold | 1.000 within screening limits | A: 0.25 mg · cited single dose |
| verapamil | oral | 30.0384 | 175.7 | 1.2 | 0.2247 | 0.5 | systemic / systemic | not_assessed | 0.795 within screening limits | A: 120 mg · cited single dose |

## Sources, conversions and downloads

- [Assessment and dose selection policy](https://y-fukiya.github.io/pkdummy-harness/en/fixture-governance/)
- [Source doses, excerpts and conversions (CSV)](https://y-fukiya.github.io/pkdummy-harness/parameters/DOSE_CITATIONS.csv)
- [Assessment and execution doses for all 37 drugs (CSV)](https://y-fukiya.github.io/pkdummy-harness/parameters/FIXTURE_GOVERNANCE.csv)
- [Parameter selection rules (CSV)](https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_SELECTIONS.csv)
- [Parameter provenance (CSV)](https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_PROVENANCE.csv)
- [Source URLs (CSV)](https://y-fukiya.github.io/pkdummy-harness/parameters/SOURCES.csv)
- [Parameter-level evidence and status](https://y-fukiya.github.io/pkdummy-harness/en/parameters/PARAMETER_PROVENANCE.html)

For models using apparent CL/F and V/F, F1=1 is a model convention. Absolute bioavailability can differ from one.
Read the source mapping, derivations, fixture assumptions and outstanding review status together.
