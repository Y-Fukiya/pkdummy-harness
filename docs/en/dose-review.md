---
layout: page
title: Dose changes and validation results for 37 drugs
permalink: /en/dose-review/
lang: en
lang_pair: /dose-review/
---

# Dose changes and validation results for 37 drugs

The December 2, 2026 revision records the dose evidence in the executable YAML for all 37 drugs. Each record includes a quotation, the document title and location, the source population, and the conditions selected for the single-dose simulation. [Doses and sources by drug]({{ '/en/dose-sources/' | relative_url }})

Commit [`a35869e`](https://github.com/Y-Fukiya/pkdummy-harness/commit/a35869e773412ba0771b0a53a58cebf69facd1c2) published the revised regimens and the dose-event audit. Commit [`4e6ccaa`](https://github.com/Y-Fukiya/pkdummy-harness/commit/4e6ccaa11ee47d056e6e00cbf1fced82c5381ab0) updated the dose-source register and the explanation of the half-life results.
{% if site.github.build_revision %}
This page was published from commit <a href="https://github.com/Y-Fukiya/pkdummy-harness/commit/{{ site.github.build_revision }}"><code>{{ site.github.build_revision | slice: 0, 7 }}</code></a>.
{% endif %}

## Compare the sample viewer with the validation record
{: #sample-validation}

The December 2 Python audit checked dose events and PK for two identical typical subjects per drug, with individual variation and residual error switched off. The current Python column recalculates one typical subject using the registered drug settings. The mrgsolve column uses each of 50 simulated subjects’ model predictions over the full calculation grid, including individual variation. Both current columns use the same terminal-slope method and check for extrapolated AUC. For the half-life target, the viewer explicitly compares the median across the 50 subjects. A regular CLI run uses the statistic specified in the drug’s target file.

For each subject, extrapolated AUC (%) is 100 × (AUC₀–∞ − AUC₀–last) / AUC₀–∞. The median and the count above 20% use subjects with estimable AUC₀–∞. The viewer samples all drugs from 0 to 72 h. The full calculation grid ends at the time specified for the drug, rounded up to the next grid point when necessary. When follow-up is short relative to the half-life, agreement with Dose/CL alone tells us little about observed exposure. The fixture flags cases above 20% and cases with an unestimable AUC separately and accounts for them in the overall check.

Before exporting this table, the checker recalculates the 0–72 h IPRED summary from each drug’s sample CSV. Each drug records SHA-256 hashes for the sample and profile CSVs produced from its raw R output. At shared time points, the checker compares the median and the 5th and 95th percentiles. It also checks the number of subjects against the run manifest. To verify the entire grid against the raw output, rerun R with the recorded seed and settings.

{% include sample_validation_table.html lang="en" %}

For tizanidine, the current mrgsolve median terminal half-life is 2.74 h against a target of 2.5 h (OK). For omeprazole, the median is 0.610 h and agrees with the model terminal half-life calculated from each subject’s CL, V and KA. The absorption-limited terminal half-life still differs from the elimination half-life derived from CL and V, so the overall result remains FAILED. For motavizumab YTE, all 50 subjects exceed 20% extrapolated AUC, with a median of 97.63%.

<a href="https://raw.githubusercontent.com/Y-Fukiya/pkdummy-harness/{{ site.github.build_revision | default: 'main' }}/docs/_data/sample_validation.csv">Open the comparison CSV</a> · <a href="{{ '/samples/' | relative_url }}?lang=en">Inspect the drug-level checks and sampling data</a>

### Compare the motavizumab groups over the same window

The registered grids end at 72 h for YTE and 168 h for MEDI-524. These settings, including the much longer CDA1 grid, do not target a common fraction of the terminal phase. The last column in the table uses only the same ten sampling times for each drug and recalculates the extrapolated fraction from model predictions.

To isolate the effect of follow-up, we simulated one typical subject per group without interindividual or residual variability on a 15-minute grid. The longer window of 10,200 h is five times the longer of the two target half-lives (2,040 h). Extending follow-up from 72 to 10,200 h lowered the extrapolated fraction from 97.59% to 3.13% for YTE and from 90.48% to 0.0000684% for MEDI-524. This sensitivity calculation uses the existing model parameters. Choosing a sampling schedule for an actual study requires separate evidence.

```sh
for drug in motavizumab_yte motavizumab_medi_524; do
  for end in 72 10200; do
    out="outputs/window_comparison/${drug}_${end}"
    Rscript --vanilla tools/mrgsolve_runner.R --spec "drugs/$drug/spec_pk1_iv.yml" \
      --out "$out/sim_full.csv" --n-subjects 1 --no-iiv --no-residual --dt-h 0.25 --t-end-h "$end"
    python3 -m tools.validate_simulation "$out/sim_full.csv" --spec "drugs/$drug/spec_pk1_iv.yml" \
      --pk "drugs/$drug/pk.yml" --targets "drugs/$drug/targets.yml" --out-md "$out/check.md"
  done
done
```

## Which doses changed?

In release `1861c8a`, 28 drugs had a dose of 100 mg per administration. The December 2 revision changed 26 of those doses. Albuterol also changed from 1 mg to 0.4 mg, bringing the total to 27 changes. The cited sources support the retained 100 mg doses for metoprolol and moclobemide.

For all 37 drugs, compare `baseline_1861c8a_mg` with `expected_mg` in the audit. The 27 rows with `dose_changed=True` identify the revised amounts. [Download the dose comparison and event audit]({{ '/parameters/DOSE_EVENT_AUDIT_20261202.csv' | relative_url }}) · [Earlier regimens](https://github.com/Y-Fukiya/pkdummy-harness/tree/1861c8a56ecbf484cd2f6df0a39d6e7b98b93d38/drugs)

| Drug | Earlier → revised (mg per administration) | What the simulation represents |
| --- | ---: | --- |
| Ethinylestradiol | 100 → 0.02 | The white combination tablet contains 20 µg of this component. Tablets from other phases have different amounts. |
| Albuterol | 1 → 0.4 | The healthy-volunteer group received 400 µg intravenously over 5 minutes. The simulation represents the initial loading dose only. |
| Tefibazumab | 100 → 700 | The 10 mg/kg group included 4 patients with end-stage renal disease requiring dialysis. The simulation uses a reference weight of 70 kg and a 30-minute infusion. |
| Metoprolol | 100 → 100 | The US label describes the extended-release formulation for adults with angina and gives the equivalent amount of the salt. |
| Moclobemide | 100 → 100 | Healthy men received repeated 100 mg oral doses in the PK study. The simulation covers the first dose. |

The 10 drugs whose amounts stayed the same also have citations. For example, the apixaban simulation uses one 10 mg dose from the adult regimen for initial treatment of deep vein thrombosis or pulmonary embolism. The source regimen specifies 10 mg twice daily for the first 7 days. [US apixaban label, section 2.1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=095a08ac-cf0e-497e-a682-ddef38d6b29c)

## Jurisdiction, product and study population

Of the 37 regimens, 21 use US prescribing information for dosage and administration, 2 use PK studies described in a drug label, 13 use original human studies, and 1 uses the amount of a specific component in a combination tablet. The 4 investigational antibodies use doses from the original studies. A Japanese dosing scenario requires the corresponding Japanese product and indication. For example, the US fluvoxamine label specifies a 50 mg starting dose once at bedtime for adults with obsessive-compulsive disorder. The Japanese Luvox label specifies a starting dose of 50 mg/day in 2 divided doses. [US label, section 2.1](https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=35b377d9-5b7a-4d8e-b6c1-4291d02f5dae) · [Japanese prescribing information, section 6](https://www.pmda.go.jp/PmdaSearch/iyakuDetail/ResultDataSetPDF/112130_1179039F1036_3_17)

Each specification identifies its source population in `regimen.dose_reference.source_population`. The tefibazumab source enrolled patients receiving dialysis. The cimetidine source studied patients with gastric or duodenal ulcers. The harness generates synthetic subjects, and reproducing the source patients’ characteristics and organ function would require explicit modelling. The montelukast specification retains PK values from an older-adult group.

## What each check establishes

- **Dose evidence.** Each record preserves the original unit, any conversion from µg or g to mg, any conversion from a weight-based dose to an absolute amount at 70 kg, and the infusion duration and its basis.
- **Dose events.** Python and R read the route, amount per administration and duration of input from the same specification. The output manifest preserves the dose evidence in `dose_reference` or `fixture_context.dose_reference`.
- **PK validity.** External validation of clearance (CL), volume of distribution (V), absorption and interindividual variability requires additional evidence. An AUC calculated as dose/CL or F × dose/CL checks arithmetic consistency. A comparison with independent published data requires matching the dose, formulation, population and sampling interval. [Reading the run results]({{ '/en/guide/' | relative_url }}#results)

Current Python and R IV bolus output records a predose observation at time zero (`DOSE_PHASE=PREDOSE`). Its `CP` and `IPRED` are predose predictions and its `DV` is the simulated predose measurement. The individual prediction immediately after the bolus (0+) is stored separately in `IPRED_0PLUS` on the same row. PopPK input orders the predose observation before the dose event. In the December 2 audit, the older analytical output represented 0+ and the R output represented predose. Concentrations were compared at matching positive times.

## Run record for December 2, 2026

All 37 drugs used one arm, A. Each drug was administered once to each of 2 subjects, giving **37 drugs × 2 subjects × 1 administration = 74 dose events** in each engine, Python and R/mrgsolve. The audit has one row per drug. The field `n_per_engine` gives the number of subjects in each engine. Amount, route, infusion duration and infusion rate agreed for all 37 drugs.

The audit also compared predicted concentrations from Python and R at common post-dose times. Python performed the numerical PK checks, including the half-life checks. All 37 records have `r_pk_validation_status=NOT_RUN` because the audit did not run a separate numerical PK check in R.

### Interpreting the Python PK results for 24 OK, 7 WARN and 6 FAILED drugs

These drug-level results come from the December 2 Python run with interindividual variability and residual error switched off. The checks compare values derived from concentrations, including half-life and AUC, with the values in each specification. To assess how independent the half-life check was, we joined the event audit and the assessment register by drug. [Assessment register for all 37 drugs (FIXTURE_GOVERNANCE.csv)]({{ '/parameters/FIXTURE_GOVERNANCE.csv' | relative_url }})

| Basis of the half-life comparison in the register | OK | WARN | FAILED | Total |
| --- | ---: | ---: | ---: | ---: |
| A derivation links CL, V and half-life (`circular=True`) | 16 | 0 | 0 | 16 |
| The register records no such derivation (`circular=False`) | 8 | 7 | 6 | 21 |
| Total | 24 | 7 | 6 | 37 |

For 16 drugs with an OK result, the half-life ratio close to 1 checks internal consistency. For example, a source half-life was used to derive V, and V and CL were then used to recalculate the half-life. The other 8 drugs had a half-life from a publication or label for comparison. They were `alprazolam`, `atazanavir`, `cda1`, `mefenamic_acid`, `moclobemide`, `motavizumab_medi_524`, `tefibazumab` and `verapamil`. Atazanavir and moclobemide used reported point estimates. The remaining 6 used midpoints of reported ranges. Some comparisons use summary statistics from the same study. External validation with concentration data from independent patients remains outstanding.

### Which half-life comparisons failed?

For 5 of the 6 drugs with a FAILED result, the simulated terminal half-life failed the comparison with the target in the specification. The ratio divides the numerator by the denominator. Relative error is the absolute difference divided by the denominator, expressed as a percentage.

| Drug | Terminal half-life after oral or IV administration (h) | Target half-life (h) | Terminal / target | Relative error |
| --- | ---: | ---: | ---: | ---: |
| Abciximab | 6.36332 | 0.416667 | 15.27 | 1,427.2% |
| Apixaban | 4.41094 | 12 | 0.37 | 63.2% |
| Clarithromycin | 2.052 | 5 | 0.41 | 59.0% |
| Felodipine | 5.39114 | 24.5 | 0.22 | 78.0% |
| Sildenafil | 1.77513 | 4 | 0.44 | 55.6% |

#### Three half-life comparisons for omeprazole

For the sixth drug, omeprazole, the target of **0.75 h** is the midpoint of the label’s plasma half-life range of 0.5–1 h in healthy adults. The elimination half-life is ln(2)/ke. The oral terminal half-life comes from the terminal slope of the simulated concentration curve. [US prescribing information used for the half-life range](https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=d8b466e0-a35e-4fba-9d43-4e6c0122e7ad&type=display)

| Comparison | Numerator (h) | Denominator (h) | Ratio | Relative error | Result |
| --- | ---: | ---: | ---: | ---: | --- |
| Oral terminal half-life vs target | Terminal 0.577623 | Target 0.75 | 0.770 | 23.0% | OK. Absorption limits the terminal phase in this model, bringing the oral terminal half-life within the target tolerance. The elimination half-life is 0.397 times the target. |
| Oral terminal half-life vs elimination half-life | Terminal 0.577623 | Elimination 0.298068 | 1.938 | 93.8% | This Python comparison returns FAIL. The drug-level result is FAILED. |
| Elimination half-life from CL and V vs target | Elimination 0.298068 | Target 0.75 | 0.397 | 60.3% | The register’s `half_life_ratio` flags an automatic hold candidate. |

The model uses KA = 1.2 h⁻¹ for absorption and ke = CL/V = 37.44/16.1 = 2.3255 h⁻¹ for elimination. Because KA < ke, slower absorption determines the terminal phase after oral administration (flip-flop kinetics). Reproducing Python’s typical-value concentration calculation and fitting the log concentrations at the last 3 time points gives a terminal half-life of 0.577623 h. This agrees with the absorption half-life, ln(2)/KA. KA is an assumption in this teaching model. Absorption-limited kinetics in patients or with the actual formulation remain unverified. [Review of flip-flop pharmacokinetics](https://pubmed.ncbi.nlm.nih.gov/21837267/)

### Clinical assessments in the December 2 audit and subsequent review

A `clinical_assessment` of `clinical_hold` records a clinical review of the source population, formulation, provenance of the PK parameters and model limitations. Each drug’s `pk.yml` gives its reasons. The table below shows the December 2 assessment, with 7 drugs on hold and 30 unassessed.

The automatic flag `hold_candidate=True` applies when the half-life ratio **(ln(2) × V/CL) / adopted half-life** is strictly below 2/3 or above 1.5. Both boundary values are excluded. The Python numerical PK checks use relative error for each comparison, with a warning above 25% and a failure above 50%.

| Recorded clinical assessment | Automatic hold candidate | Count | Drugs |
| --- | --- | ---: | --- |
| clinical_hold | True | 6 | abciximab, apixaban, felodipine, montelukast, omeprazole, sildenafil |
| clinical_hold | False | 1 | triazolam |
| not_assessed | True | 4 | aciclovir, cimetidine, clarithromycin, dapagliflozin |
| not_assessed | False | 26 | The remaining 26 drugs |

The subsequent review placed clarithromycin on clinical hold, bringing the current counts to 8 on hold and 29 unassessed. The original study and clearance definition for the review’s upper bound of 58.1 L/h remain unverified. V/F of 172 L comes from a separate repeated oral study. The teaching model retains its inputs, and the register withholds systemic CL and V conversions. The December 2 terminal half-life error of 59.0% and the ten automatic hold candidates are unchanged. [Clearance review](https://pubmed.ncbi.nlm.nih.gov/10589373/) · [V/F study](https://doi.org/10.1128/AAC.01193-08)

For montelukast, the model gives a terminal half-life of 3.64 h against a 6.7 h target from healthy older adults, producing a WARN result in Python. The clinical hold records the use of PK values from older adults, the mismatch between that population and the synthetic subjects, and the one-compartment model’s discrepancy with the target half-life. For triazolam, V was derived from the half-life, giving a ratio of 1 and an OK numerical PK result. The clinical hold reflects the use of different sources for CL/F and the half-life. [Assessment criteria and rationale]({{ '/en/fixture-governance/' | relative_url }})

### Audit columns and reuse of the December 2 results

The field `clinical_dose_verified` records whether the model has been validated for selecting doses for individual patients. That validation is outstanding for all 37 drugs (`False`). All 37 executable specifications record `regimen.dose_reference.status` as `source_checked`. The dose-source CSV provides the quotation and its location for each drug.

The `revision_spec_sha256` field gives the hash of the complete `spec_pk1_*.yml` file used for each drug in the December 2 run. By December 3, edits to the source descriptions, quotations, verification dates or classification of infusion-duration evidence changed the file hashes for 12 drugs. The edit to the mexiletine `targets.yml` changed its notes only. [December 2 specifications for verifying the hashes](https://github.com/Y-Fukiya/pkdummy-harness/tree/a35869e773412ba0771b0a53a58cebf69facd1c2/drugs)

For all 37 drugs, the dose, route, infusion duration and rate, body weight, population settings and concentration-model parameters match those used on December 2. The dose-event audit retains the December 2 results. The mrgsolve column in the [37-drug comparison](#sample-validation) comes from a separate December 3 run of 50 subjects per drug.

The SHA-256 of the event audit is `1bfd86fdebd5919894505e01370318fabd1c886c03195bf910154c3e0b0d7acf`. In a checkout with Git history, run `python3 tools/check_dose_review.py` to verify the earlier and revised doses, counts and archived specifications.

The SHA-256 of this revision’s dose-source CSV is `dc271112e117616f9ebe58c5a4a48da4a39d5f86e23e4e31d090c3d3e9cf3199`. To verify the published download, compare the SHA-256 of the CSV from the sources page with this value. [Doses and sources by drug]({{ '/en/dose-sources/' | relative_url }})
