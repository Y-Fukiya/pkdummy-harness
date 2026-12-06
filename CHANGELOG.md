# Changelog

All notable changes to pkdummy-harness are recorded here. The format is loosely
based on Keep a Changelog. Per-release narrative notes live under
`docs/releases/`; this file is the single chronological index. Because the
harness is a fixture generator whose value is reproducibility and auditability,
changes to the validation recalculation method (the trust anchor) and to the
drug library's derived semantics are called out explicitly.

## [Unreleased]

## [0.12.3] - 2026-12-07

- Reject ambiguous simulation observations, duplicate sampling times and non-finite validation or sampling settings. Preserve subject IDs, sample times and result qualifiers through the PC and analysis inputs.
- Check concentration units and visit matching when filling existing PC records. Check that repeated-dose trough requests refer to dose times or the final interval boundary.
- Preserve marked missing and censored PC records during sample matching. Exclude their concentrations from downstream NCA and order explicitly labeled predose observations before same-time doses.
- Apply missing-observation flags consistently during validation, sampling, and ADNCA generation. Harmonize declared concentration units in legacy inputs before downstream NCA.
- Use the same sample limits and assay unit conversions in validation and PC generation. Keep explicit post-dose samples out of the predose missing rule, and require matching phases when filling a PC skeleton.
- Preserve exact sample times when a PC skeleton stores a coarser timestamp. Replace old bolus right-limit values across PC column spellings, and use the measured profile's units when the predose concentration is missing.
- Retain intermediate precision during log-linear interpolation to avoid changing the quantification status near the assay limit.
- Require an eligible time-zero observation for single-dose ADNCA AUC0 and align the integration endpoint with TLAST.
- Retain single-dose ADNCA subjects whose concentration records are all missing, with zero observations and empty PK estimates.
- Preserve the original interpolation rule at unsampled partial-AUC boundaries. Retain decimal ordering for repeated observations and validate older steady-state fluctuation summaries within their recorded precision.
- Record the analytical simulator's concentration unit and use the spec's unit as a fallback for older CSVs without one. Read known subject ID aliases and hour columns in combined exports.
- Detect conflicts among concentration units, undeclared observation units resolved from the spec, and the scale recorded in a solver manifest.
- Convert external EX doses to mg in the analysis inputs and resolve dose times and infusion rates from documented exposure fields. Preserve small quantifiable concentrations and reconcile units and censoring limits before analysis.
- Check single-dose AUC comparisons against the recorded dose and supported AUC interval. Record the comparison thresholds and retain the time-zero observation for profiles with predose samples.
- Honor an explicit integer seed of zero in both simulation engines. Keep the repeated-dose mrgsolve CSV and its checksum beside the separate analysis fixture and its manifest.
- Keep existing catalog entries and provenance when gathering source candidates again. New specs require explicit concentration parameter units and evidence for the CL/V definitions.
- Retain the source text for harvested values and require coherent study, route and unit evidence when selecting clearance, volume or absolute bioavailability for a new spec.
- Keep the population and statistic attached to SPL table estimates. Retain identifiable parent-drug estimates and distinguish absolute bioavailability from formulation comparisons.
- Use CL and V from the same study conditions when a source reports multiple dose levels, study days, or coadministration groups.
- Check dose, coadministration and population context across source tables and prose before pairing CL and V. Keep comparator and baseline-relative bioavailability out of absolute F.
- Distinguish reported concentration ranges and per-unit tablet or capsule strengths from administered doses when selecting absolute bioavailability.
- Record clarithromycin's clearance definition as unconfirmed and retain the previous model inputs as fixture assumptions. Correct the source description for sildenafil.
- Keep Word reference documents selected by included Quarto metadata when preparing a report with `--no-render`.
- Refresh viewer metadata when its source inputs change, recalculate the sparse validation summary from the published samples, and cross-check the subject and row counts. The sample viewer supports English and Japanese through the same data.
- Preserve the verified sample, profile and metadata bytes in browser downloads. Document the test dependencies for Windows and require a build backend that supports the package's SPDX declaration.
- Verify binary payload encoding before updating the Shinylive export. Clarify the two Windows installation paths for running the same demo.

[English release notes](docs/en/release-0.12.3.md) · [日本語のリリースノート](docs/releases/v0.12.3.ja.md)

## [0.12.2] - 2026-12-03

- Newly generated Markdown validation reports show the arithmetic mean and median terminal half-life side by side. The report explains which statistic is compared with the configured target and why the source-derived checks use the median. PK calculations and comparison thresholds are unchanged.
- The Japanese v0.12.1 release note clarifies the aciclovir example: one pre-treatment baseline per subject, three in total.

[English release notes](docs/en/release-0.12.2.md) · [日本語のリリースノート](docs/releases/v0.12.2.ja.md)

## [0.12.1] - 2026-12-03

- SDTM-like PC records a measured BLQ result in `PCORRES` and `PCSTRESC`, leaves the numeric result and completion-status fields empty, and uses `PCBLFL` for the pre-treatment baseline. Downstream BLQ processing preserves quantifiable baseline results.
- Terminal half-life comparisons honor the population statistic declared in the target. The 37-drug sample viewer explicitly selects the median for its cross-drug comparison. The validation report records the statistic and how it was selected.
- The analysis-input instructions describe dose and observation compartment numbers for oral, IV bolus and infusion models.

[English release notes](docs/en/release-0.12.1.md) · [日本語のリリースノート](docs/releases/v0.12.1.ja.md)

## [0.12.0] - 2026-12-03

See the [English release notes](docs/en/release-0.12.0.md) or [日本語のリリースノート](docs/releases/v0.12.0.ja.md). The version applies to newly generated outputs. Historical audit files keep their original dates and methods.

### Numerical checks and examples

- Terminal half-life checks use a fitted post-peak window above the numerical and assay limits; each report describes the retained points and the summary used for comparison. AUC extrapolation and terminal estimation coverage are recorded for each run.
- Single-dose IV bolus records distinguish the pre-dose observation from the model's right-hand limit at time zero.
- The 37-drug viewer identifies its mrgsolve calculation and the separate historical Python audit. The atlas and parameter tables identify the shared absorption assumptions.
- The entry examples now use alprazolam. A separate aciclovir example uses a published plasma assay limit to exercise BLQ handling.
- New run manifests record the harness version; the CLI reports it with `--version`.

### Added
- `value_provenance_summary.metadata_present_fields` and
  `value_provenance_summary.source_checked_fields` now separate metadata
  presence from value-to-source review completion; `checked_fields` remains as a
  legacy alias for manifest compatibility.
- `source_verification.fixture_value_decision` and `decision_reason` document
  unresolved exact-source cases such as `inulin.t_half_h` without inferring a
  `source_id`; `check_value_provenance.py --report` now summarizes those
  decisions via fixture value decision counts and entries.

### Changed
- `alfentanil` canonical half-life was updated from the prior 3.25 h fixture
  value to 1.675 h based on DailyMed `source_1` reporting a 90-111 minute
  terminal elimination half-life range; the value provenance records the
  midpoint conversion and keeps t_half as a check-only target.

### Fixed
- Workflow manifest validation now ensures legacy `checked_fields` stays aligned
  with `metadata_present_fields`, avoiding ambiguous provenance summaries.
- Workflow manifests no longer emit YAML anchors for the legacy `checked_fields`
  alias when it mirrors `metadata_present_fields`, making generated manifests
  easier to read and friendlier to simple downstream parsers.

## [0.11.0] - 2026-06-24

### Added
- `tools/check_derived_drift.py`: diagnoses divergence between committed pk.yml
  `derived` blocks and `derive_quantities`; `--strict` is wired into
  `make harness-check` as a regression lock.
- `tools/regen_derived.py`: deterministic regeneration of `derived` from
  `pk_parsed` (`--write`) with a dry-run unified diff.
- Independent closed-form ground-truth tests for the NCA recalculation
  (`tests/test_nca_recalc_ground_truth.py`), an optional PKNCA differential hook
  (skipped unless rpy2 is present).
- Harmonic-mean (and geometric-mean) summary support for terminal half-life;
  `summary: harmonic_mean` / `geometric_mean` are now honored instead of silently
  falling back to the arithmetic mean.
- `harness_version` and `nca_recalc_method` are stamped into every validation
  summary so a fixture self-describes the version and method that produced it.
- Coverage for the ug/mL (biologic) AUC unit path and a days-scale terminal
  half-life fixture.
- Library-validation warning for oral drugs whose source clearance uses a
  systemic-style unit but was treated as apparent; silence per drug with
  `pk_parsed.clearance_basis_source: confirmed`.
- `tools/make_calibrated_oral_spec.py` + `profiles/<slug>_oral_systemic_basis.yml`:
  F-corrected oral profiles for the nine systemic-basis drugs (theta.F1 set to
  label bioavailability so exposure is F*Dose/CL_systemic). Profiles live under
  `profiles/` (outside `drugs/`) so they never collide with the one-spec-per-drug
  rule; `--check` is wired into `make harness-check` as a drift lock. Still fixture
  templates, not clinically validated. See `docs/CALIBRATED_PROFILES.md`.
- Lint gate: added ruff (rules E, F, W; E501 line-length and E402 are not
  enforced — E402 is expected from the sys.path bootstrap). Cleaned up unused
  imports/variables and a few style nits across tools/ and tests/. `make lint`
  and a dedicated CI `lint` job run `ruff check .`; harness-check stays
  dependency-light (PyYAML + pytest) and does not require ruff.
- CI now runs the Ubuntu harness on Python 3.10, 3.11, 3.12, and 3.13.

### Changed
- Treated as a git-checkout / Makefile tool (not pip-distributed): removed the
  `pk-fixture` console script; the CLI is invoked as `python -m tools.pk_fixture_cli`
  from the repository root. README/docs/help updated; pyproject documents that the
  wheel ships `tools/` only (no drug-library data).
- Dependency hygiene: core runtime is PyYAML only; requests/lxml (harvest) and
  pandas (jobs) moved to optional extras; requirements.txt slimmed and
  requirements-dev.txt de-duplicated; CI installs requirements-dev.txt; pyproject
  version is dynamic from tools.__version__; Python 3.11-3.13 classifiers added.
- Canonical ke is now CL/V. `validate_library` checks `derived.ke == CL_abs/V_abs`
  (the convention the simulator obeys); the t_half-vs-CL/V discrepancy remains a
  1-compartment attainability warning. See `docs/DERIVED_DRIFT_DECISIONS.md`.
- All 37 `pk.yml` `derived` blocks regenerated under the CL/V convention with an
  explicit, persisted `clearance_basis` (route-auto default: oral -> apparent,
  iv -> systemic). `CL_systemic` values are unchanged where bioavailability is
  known; `ke` now reflects CL/V and `CL_apparent`/`V_apparent` are populated.

### Fixed
- Oral CL basis worklist resolved: the nine oral drugs whose source clearance
  used a mL/min-family unit (aciclovir, alprazolam, cimetidine, felodipine,
  itraconazole, montelukast, omeprazole, triazolam, verapamil) are re-labelled
  `clearance_basis: systemic` (provenance `unit_inferred`). `CL_systemic` now
  holds the source value instead of the inverted `CL_abs*F`, and `CL_apparent =
  CL/F` is populated. Specs are untouched, so fixture profiles are unchanged;
  only the basis metadata is corrected. `validate_library` consistency checks are
  now basis-aware (systemic vs apparent). See `docs/BASIS_WORKLIST_RESOLUTION.md`.

## [0.10.4] and earlier

See `docs/releases/` for prior per-release notes.
