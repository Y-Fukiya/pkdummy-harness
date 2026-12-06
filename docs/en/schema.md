---
layout: page
title: "PK template and workflow schema"
lang: en
lang_pair: /SCHEMA.html
permalink: /en/schema/
---

# PK template and workflow schema

This reference describes the PK summary, executable one-compartment specification, numerical targets and run manifest. [Quickstart]({{ '/en/quickstart/' | relative_url }}).

## Drug summary in `drugs/<slug>/pk.yml`

Keep the drug `id`, `name` and `route_inferred` together with the source URLs. `pk_raw` preserves the original values, ranges and units. `pk_parsed` extracts half-life in hours, clearance with units, volume with units and bioavailability as a fraction. `derived` records the values used at the reference weight and, where supported, systemic CL and V. `ke_1_per_h = CL_abs / V_abs` requires a matching basis. The implied half-life is ln(2)/ke. A reported half-life remains a separate comparison.

The suffix `_abs` means absolute units (L/h or L). Review the source study and method to determine whether values are systemic or apparent. Conversion requires a supported absolute F: CL = (CL/F) × F and V = (V/F) × F. When modeling oral input with apparent values, F1=1 is a computational convention. Preserve an unknown basis as unknown.

### Value-level provenance

The first review covered 13 drugs with one-compartment attainability warnings. Required fields were `CL_abs_L_per_h_at_70kg`, `V_abs_L_at_70kg` and `t_half_h`. Each entry can record raw and normalized values, units, source mapping, conversion, assumptions, role and review decisions.

```yaml
value_provenance:
  CL_abs_L_per_h_at_70kg:
    source_id: null
    source_field: pk_parsed.clearance
    value_basis: derived_from_reported
    raw_value: 19.62
    raw_unit: L/h
    normalized_value: 19.62
    normalized_unit: L/h
    conversion:
      method: direct
      formula: pk_parsed.clearance.value
      assumptions: {}
    role: simulation_parameter
    source_review_status: needs_source_review
    fixture_limitation_status: not_applicable
    reviewer_status: needs_source_review
    reviewer_note: >
      Clearance is used as a deterministic fixture model parameter.
```

The validator checks `value_basis`, `conversion.method`, `role`, `source_review_status`, `fixture_limitation_status` and legacy `reviewer_status` against enumerated values. A non-null `source_id` must match `sources[].id`. Retain null and keep a field in the review queue if a direct source cannot be identified.

Optional `source_verification` documents the sources checked, blocker, next action, fixture decision and reason. A `no_exact_public_source_match` entry retains a null source ID. Separate the source review status from acknowledgement of a model limitation. Use `python tools/check_value_provenance.py --help` for the CLI, including reporting options. The report lists resolved and unresolved mappings by field and drug, reasons, coverage, priorities and a review queue with candidate source references.

## Executable specification

The included R runner reads `spec_pk1_oral.yml` or `spec_pk1_iv.yml`. The separately distributed mrg-dummy v4.4 uses a different specification. [Run the bundled harness]({{ '/en/architecture/' | relative_url }}).

| Field | Meaning |
| --- | --- |
| `population` | Sample size, covariates and optional external subject source. |
| `regimen.route`, `regimen.arms.<arm>.dose_mg` | Route and absolute amount in mg for one administration. |
| `regimen.dose_reference` | Original dose and unit, route, population, quotation, URL and location. `evidence_kind` distinguishes US labeled regimen, label PK study, human PK study and product component. Record reference weight for conversions and the chosen administration. [Drug-specific dose evidence]({{ '/en/dose-sources/' | relative_url }}). |
| `arms.<arm>.infusion_h` | For a supported IV infusion, positive duration in hours determines RATE = dose_mg / infusion_h. |
| `sampling`, `model.theta`, `model.notes` | Observation times, model inputs (CL/V and, for oral input, KA/F1/ALAG1) and decisions about parameter pairs or warnings. |
| `iiv`, `residual` | The mrgsolve runner uses these variability specifications. The analytical demo has separate lightweight variability options. |

### Quantification limits and sampling

```yaml
assay:
  lloq:
    value: 10
    unit: ng/mL
```

New files should use `assay.lloq`. Older files can specify `lloq`, `model.assay.lloq` or `model.lloq`. The analytical generator supports oral/po, sublingual/sl, sc/subcutaneous, im/intramuscular, iv, iv_bolus, iv_infusion and intravenous. SC/IM use a first-order absorption approximation. Unsupported routes raise an error.

`sample_clinical_timepoints.py` supports exact, nearest, linear and log-linear methods. Log-linear interpolation applies to positive concentrations. Other numeric columns use linear interpolation. Set `sampling.predose_mdv1: true` or `--predose-mdv1` to mark a predose time-zero observation MDV=1 in the PopPK fixture. Current IV bolus runs mark the time-zero observation `DOSE_PHASE=PREDOSE` and store the modelled right limit separately in `IPRED_0PLUS`. Interpolation at positive times starts at that right limit. External CSVs without phase information normally label time zero as `0 h`.

Sampling schedules use hours. If `TIME_UNIT` or `TIMEU` gives the units of `time` or `TIME`, the sampler converts to hours first (60 minutes equals 1 hour). `TIME_H` always denotes hours.

Nearest sampling uses dose-phase information from `DOSE_PHASE`, `TPT` or `PCTPT` and recorded dose events (`EVID=1` or `4`) to restrict candidates. When a nominal time matches a dose event and the schedule omits the phase, the sampler compares the selected observation's original time with that dose. The command reports an input error if jitter reverses the requested phase or the allowed window contains no compatible candidate. Linear and log-linear interpolation require points that bracket the requested time within the same dosing interval.

The workflow reads the route from the spec when the CSV omits it. A reset-and-dose event (`EVID=4`) limits the interpolation interval.

For a measured BLQ sample, PCORRES and PCSTRESC give the result in their respective units (both `<50` when the original and standard units are ng/mL), PCLLOQ records the limit, and PCSTRESN, PCSTAT and PCREASND are blank. PCBLFL=Y identifies the last measured pre-first-dose result per subject and analyte. A sample tied with the first dose requires explicit pre-dose timing. ADPC AVAL, NCA CONC and PopPK DV are blank. BLQ observations have MDV=1, and PopPK carries CENS=1 and LIMIT=LLOQ. An M3 model must explicitly handle censoring and record inclusion. [Run the aciclovir assay example]({{ '/en/features/' | relative_url }}#blq).

A numeric limit on the sample row, including a result written as `<value`, takes precedence over the default `assay.lloq`. Multiple limits on the same row must agree after unit conversion. When the original and standard BLQ units differ, `PCORRES` and `PCORRESU` retain the original result and unit. `PCSTRESC` and `PCLLOQ` use the standard unit. A numeric result equal to the limit is quantifiable. The single-dose validator leaves Cmax and Tmax missing for subjects without quantifiable results.

PC and ADPC carry scheduled study hours in `NOMTIME_H` and actual collection hours in `TIME_H`. NCA and PopPK use the actual time. A blank PC skeleton row can match a sample by subject and nominal time. For older PC files without a nominal time, ADPC retains its historical fallback to the actual time.

When filling concentrations in an existing PC row, any supplied `PCORRESU` and `PCSTRESU` must each match the sample concentration unit. This check applies with and without an LLOQ. An explicit `--pc-conc-unit` must also agree with any unit declared by the sample. Filling a concentration requires a unique collection. Even when the visit number matches, the supplied nominal and actual times must agree with their respective source times when available.

A source `CENS=1` or `BLQ=1` marks the observation as censored even if a numeric placeholder is present. The PC character result records the limit (for example, `<50`) or `BLQ` when the limit is unknown. Numeric concentrations stay blank in NCA and PopPK. Generated `PCELTM` is elapsed time from the first dose, including when the first dose occurs after study hour zero.

Existing PC records can express `PCELTM` in hours, minutes or seconds. For example, `-PT15M` means 15 minutes before the reference time. A repeated-dose collection can identify its reference by `PCRFTDTC` or by a `DOSESEQ_REF` that matches one exposure sequence (`EXSEQ`) for that subject. An existing measurement with an unresolved reference keeps its analysis time and baseline flag blank. Filling a missing concentration requires a resolvable reference when the skeleton supplies `PCELTM`.

### External subject table

```yaml
population:
  n: 100
  covariates:
    wt_kg:
      dist: lognormal
      median: 70.0
      cv: 0.25
      min: 40
      max: 120
  subject_source:
    type: external_csv
    path: subjects/aciclovir_subjects.csv
    generator: simPop
    required_columns: [ID, ARM, DOSE_MG, WT, AGE, SEX]
    optional_columns: [USUBJID, STUDYID, HEIGHT_CM]
```

An external CSV provides subject characteristics. Specify PK random effects in the model/IIV block. If present, HEIGHT_CM enters the VS height, BMI and BSA derivations. The fixture uses a generated height when the column is absent.

## Targets in `targets.yml`

An AUC target can be calculated or reported. The underlying formula is Dose/CL for systemic IV, F × Dose/CL for extravascular input with systemic CL, or Dose/(CL/F) with apparent clearance. `basis`, `source_value`, `role` and `independent_literature_target` record how the value was obtained. A reported AUC and CL/F may come from the same label, as for sufentanil. Check the source population before inferring independent external validation.

The half-life record identifies its `role`, whether it was used to calibrate CL/V, and any `structural_mismatch.acknowledged`. Preserve the derivation, unit conversions, review rationale and simplifications in the notes. Passing a Dose/CL comparison shows integration consistency.

<a id="poppk-cmt"></a>

The half-life target can declare one of four population statistics in `targets.t_half.summary`, `arithmetic_mean`, `geometric_mean`, `harmonic_mean` or `median`. To compare a different statistic, set the sibling field `comparison_statistic`, for example to `median`. The command-line option `--half-life-comparison-statistic` takes precedence over both YAML fields. If no population statistic is specified, including when the source only gives a `range_midpoint_fixture` or `reported_approximate` value, the report records the use of the default median.

## Compartment numbers in PopPK input

By default, `POPPK_INPUT.csv` uses compartment 1 for dose records (`EVID=1`) and compartment 2 for blood concentration observations (`EVID=0`) on every route. Choose the numbers that the receiving model assigns to those compartments.

| Route | Compartments in the receiving model | `--dose-cmt` | `--observation-cmt` |
| --- | --- | ---: | ---: |
| Oral | Depot 1, central 2 | 1 | 2 |
| IV bolus or infusion | Depot 1, central 2 | 2 | 2 |
| IV bolus or infusion | Central 1 only | 1 | 1 |

The R runner records its own model's compartment numbers in `sim_full.csv`. The `workflow` and `make-analysis` commands generate PopPK input with the specified numbers. After a `simulate` or YAML `run`, you can use `make-analysis` on the drug's `sdtm_like/` directory and write the converted files to a separate output directory. To use the bundled IV CSVs with a central-only model, run this from the repository root.

```sh
python3 -m tools.pk_fixture_cli make-analysis \
  --sdtm-like-dir examples/minimal_albuterol_iv/sdtm_like \
  --dose-cmt 1 --observation-cmt 1 --out-dir outputs/albuterol_central1
```

## Run manifest

`MANIFEST.yml` records inputs, outputs, counts, the target basis and model limitations. Detected and acknowledged discrepancies are distinct. The example below preserves the values from an earlier schema example. For the current aciclovir parameters, see the [parameter table]({{ '/en/parameter-values/' | relative_url }}).

```yaml
target_metadata:
  parameter_pair_policy: spec_theta_uses_pk_yml_derived_cl_v_abs
  clearance_basis: systemic
  volume_basis: systemic
  auc:
    basis: dose_over_cl
    target_basis: dose_over_cl_not_literature_auc
    independent_literature_target: false
    value: 5096.83995922528
    unit: ng*h/mL
    summary: geometric_mean
  t_half:
    basis: literature_target_retained_as_check
    value: 2.5
    unit: h
    summary: arithmetic_mean
    pk_parsed_half_life_h: 2.5
    target_half_life_h: 2.5
    cl_v_implied_half_life_h: 1.4838
    relative_error: 0.406
    warning_threshold: 0.25
    attainability_status: WARN
    detected_structural_mismatch: true
    acknowledged_structural_mismatch: true
    structural_mismatch_reason: one_compartment_fixture_approximation
```

The output checksums cover generated CSVs and reports. The manifest itself, trace and subordinate tool manifests are excluded from this hash list. With `--reproducible`, `SOURCE_DATE_EPOCH` supplies the UTC timestamp (Unix epoch by default).

```yaml
output_checksums:
  clinical_samples_csv: 75b0...
  simulation_validation_md: f319...
  dm_csv: 9c2e...
  pc_csv: 5d44...
  adpc_csv: 8805...
  nca_input_csv: 03aa...
  poppk_input_csv: c75c...
```

`value_provenance_summary` records required fields, metadata presence, checked and outstanding evidence, IDs and acknowledged mismatches. The legacy `checked_fields` alias must match `metadata_present_fields`. The second example illustrates an entry outside the required review scope.

```yaml
value_provenance_summary:
  scope: value_provenance_present
  provenance_required: true
  required_fields:
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  metadata_present_fields:
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  source_checked_fields:
    - t_half_h
  checked_fields:  # legacy alias for metadata_present_fields; validator requires it to match
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  fields_needing_review:
    - CL_abs_L_per_h_at_70kg
  source_ids: []
  mismatch_acknowledged_fields:
    - t_half_h
```

```yaml
value_provenance_summary:
  scope: warning_drugs_only
  provenance_required: false
  required_fields: []
  metadata_present_fields: []
  source_checked_fields: []
  checked_fields: []
  fields_needing_review: []
  source_ids: []
  mismatch_acknowledged_fields: []
```

## Programs that consume the schema

Use `validate_library.py`, `validate_subjects_csv.py`, `validate_harness_config.py`, `check_examples.py` and `validate_manifest.py` for library, subject, configuration, regression and manifest checks respectively. `rebuild_index.py` refreshes the index. Run jobs through the shared CLI and inspect available subcommands using `python3 -m tools.pk_fixture_cli --help`. The [process flow]({{ '/en/process-flow/' | relative_url }}) identifies the sampling, domain, adapter and reporting tools. The [feature guide]({{ '/en/features/' | relative_url }}) distinguishes them from optional external execution.
