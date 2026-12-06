#!/usr/bin/env python3
"""Run a multi-drug demo set through the PK fixture workflow.

This tool creates deterministic demo-only `sim_full.csv` files from existing
1-compartment specs, then runs `tools/run_workflow.py` for each drug. It is a
smoke-test/demo harness for downstream SDTM-like -> ADPC/NCA/PopPK workflow
connections. It is not a replacement for an mrgsolve runner.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import __version__
from tools.cli_output import print_cli_message
from tools.nca_units import concentration_multiplier
from tools.validate_harness_config import DEFAULT_SIMULATION_SEED, parse_seed, validate_demo_assays
from tools.run_directory import reserve_run_directory
from tools.run_workflow import WorkflowResult, run_workflow
from tools.sample_clinical_timepoints import load_schedule_csv, parse_times, validate_sampling_times
from tools.validate_simulation import SimulationTolerances
from tools.export_fixture_context import CONTEXT_FIELDS, context_columns, load_manifest_fixture_context
from tools.dose_regimen import positive_number, validate_dose_reference


DEFAULT_DEMO_DRUGS = ["albuterol", "alprazolam", "aciclovir", "abciximab", "felodipine"]
DEFAULT_SAMPLE_TIMES_H = [0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 24.0]


@dataclass(frozen=True)
class DemoSetResult:
    out_dir: Path
    status: str
    files: dict[str, Path]
    counts: dict[str, int]
    workflows: dict[str, WorkflowResult]
    warnings: list[str]


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _write_yaml(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(obj, f, sort_keys=False, allow_unicode=True)


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _format_value(row.get(field, "")) for field in fieldnames})


def _format_number(value: float, digits: int = 12) -> str:
    if abs(value) < 1e-12:
        value = 0.0
    return f"{value:.{digits}g}"


def _format_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return _format_number(value)
    return str(value)


def _to_float(value: object, default: float | None = None) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _resolve_drug_files(drugs_dir: Path, slug: str) -> tuple[Path, Path, Path]:
    drug_dir = drugs_dir / slug
    pk_yml = drug_dir / "pk.yml"
    targets_yml = drug_dir / "targets.yml"
    spec_files = sorted(drug_dir.glob("spec_pk1_*.yml"))
    if not drug_dir.is_dir():
        raise ValueError(f"Drug directory not found: {drug_dir}")
    if not pk_yml.exists():
        raise ValueError(f"pk.yml not found: {pk_yml}")
    if not targets_yml.exists():
        raise ValueError(f"targets.yml not found: {targets_yml}")
    if len(spec_files) != 1:
        raise ValueError(f"Expected exactly one spec_pk1_*.yml in {drug_dir}, found {len(spec_files)}")
    return pk_yml, targets_yml, spec_files[0]


def _time_grid(spec: dict[str, Any]) -> list[float]:
    sampling = spec.get("sampling") or {}
    t_end = _to_float(sampling.get("t_end_h"), 24.0) or 24.0
    dt = _to_float(sampling.get("dt_h"), 0.5) or 0.5
    include_t0 = bool(sampling.get("include_t0", True))
    if dt <= 0:
        raise ValueError("sampling.dt_h must be positive.")
    times: list[float] = [0.0] if include_t0 else []
    current = dt
    while current <= t_end + 1e-9:
        times.append(round(current, 10))
        current += dt
    for arm in ((spec.get("regimen") or {}).get("arms") or {}).values():
        infusion_h = float(arm.get("infusion_h") or 0)
        if 0 < infusion_h <= t_end:
            times.append(infusion_h)
    if not times:
        raise ValueError("Sampling settings produced no time points.")
    return sorted(set(times))


def _arms(
    spec: dict[str, Any],
    *,
    n_subjects_override: int | None = None,
) -> list[tuple[str, int, float, float]]:
    regimen = spec.get("regimen") or {}
    route = str(regimen.get("route") or "").strip().lower()
    template = str(((spec.get("model") or {}).get("template")) or "").strip().lower()
    if route in {"oral", "po", "sublingual", "sl"} and template and "oral" not in template:
        raise ValueError("regimen.route is oral/po but model.template does not describe an oral model.")
    if route in {"iv", "iv_bolus", "iv_infusion", "intravenous"} and "oral" in template:
        raise ValueError("intravenous regimen.route conflicts with an oral model.template.")
    arm_blocks = list((regimen.get("arms") or {}).values())
    if route == "iv_infusion" and (not arm_blocks or not all((_to_float((block or {}).get("infusion_h"), 0.0) or 0.0) > 0 for block in arm_blocks)):
        raise ValueError("regimen.route=iv_infusion requires a positive infusion_h on every arm.")
    arms = regimen.get("arms") or {}
    if not arms:
        raise ValueError("regimen.arms must explicitly declare the dose for each arm.")
    reference_issues = validate_dose_reference(spec)
    if reference_issues:
        raise ValueError("; ".join(reference_issues))
    if n_subjects_override is not None:
        if isinstance(n_subjects_override, bool) or not isinstance(n_subjects_override, int) or n_subjects_override < 1:
            raise ValueError("n_subjects_override must be a positive integer.")
        if len(arms) != 1:
            raise ValueError(
                "n_subjects_override is ambiguous for multi-arm specs; "
                "provide arm-specific counts instead."
            )
    out: list[tuple[str, int, float, float]] = []
    for arm, block in arms.items():
        default_n = int(_to_float((block or {}).get("n"), (spec.get("population") or {}).get("n", 1)) or 1)
        n = n_subjects_override if n_subjects_override is not None else default_n
        if n < 1:
            raise ValueError(f"Arm {arm} must have a positive subject count.")
        dose = positive_number((block or {}).get("dose_mg"), f"Arm {arm} dose_mg")
        infusion_h = _to_float((block or {}).get("infusion_h"), 0.0) or 0.0
        if infusion_h < 0:
            raise ValueError(f"Arm {arm} infusion_h must be non-negative.")
        out.append((str(arm), n, dose, infusion_h))
    return out


def _is_oral(spec: dict[str, Any]) -> bool:
    route = str(((spec.get("regimen") or {}).get("route")) or "").strip().lower()
    return route in {"oral", "po", "sublingual", "sl"}


def _has_first_order_absorption(spec: dict[str, Any], route: str) -> bool:
    return route in {"oral", "po", "sublingual", "sl", "sc", "im", "subcutaneous", "intramuscular"}


def _is_iv_infusion(route: str, *, infusion_h: float) -> bool:
    return route in {"iv", "iv_infusion", "intravenous"} and infusion_h > 0


def _is_supported_demo_route(route: str) -> bool:
    return route in {"oral", "po", "sublingual", "sl", "sc", "im", "subcutaneous", "intramuscular", "iv", "iv_bolus", "iv_infusion", "intravenous"}


def _concentration_ng_ml(
    spec: dict[str, Any],
    *,
    dose_mg: float,
    time_h: float,
    cl_factor: float = 1.0,
    v_factor: float = 1.0,
    ka_factor: float = 1.0,
    infusion_h: float = 0.0,
) -> float:
    model = spec.get("model") or {}
    theta = model.get("theta") or {}
    units = model.get("units") or {}
    cl = (_to_float(theta.get("CL")) or 0.0) * cl_factor
    v = (_to_float(theta.get("V")) or 0.0) * v_factor
    mult = _to_float(units.get("mult"), 1000.0)
    if mult is None:
        mult = 1000.0
    if cl <= 0 or v <= 0:
        raise ValueError("model.theta.CL and model.theta.V must be positive for demo simulation.")
    ke = cl / v
    route = str(((spec.get("regimen") or {}).get("route")) or "").strip().lower()
    if not _is_supported_demo_route(route):
        raise ValueError(f"Unsupported demo route for analytic generator: {route or 'UNKNOWN'}")
    if _is_iv_infusion(route, infusion_h=infusion_h):
        if time_h <= 0:
            return 0.0
        t_inf = infusion_h
        if time_h <= t_inf:
            conc_mg_l = dose_mg / (cl * t_inf) * (1.0 - math.exp(-ke * time_h))
        else:
            conc_mg_l = dose_mg / (cl * t_inf) * (1.0 - math.exp(-ke * t_inf)) * math.exp(-ke * (time_h - t_inf))
        return max(0.0, conc_mg_l * mult)
    if _has_first_order_absorption(spec, route):
        ka = _to_float(theta.get("KA"), 1.0)
        if ka is None:
            ka = 1.0
        ka *= ka_factor
        if ka <= 0:
            raise ValueError("model.theta.KA must be positive for first-order absorption.")
        f1 = _to_float(theta.get("F1"), 1.0)
        if f1 is None:
            f1 = 1.0
        alag = _to_float(theta.get("ALAG1"), 0.0)
        if alag is None:
            alag = 0.0
        if f1 < 0 or f1 > 1:
            raise ValueError("model.theta.F1 must be between 0 and 1 for demo simulation.")
        if alag < 0:
            raise ValueError("model.theta.ALAG1 must be non-negative for demo simulation.")
        tau = time_h - alag
        if tau <= 0:
            return 0.0
        if abs(ka - ke) <= 1e-9:
            conc_mg_l = f1 * dose_mg / v * ka * tau * math.exp(-ke * tau)
        else:
            conc_mg_l = f1 * dose_mg * ka / (v * (ka - ke)) * (math.exp(-ke * tau) - math.exp(-ka * tau))
        return max(0.0, conc_mg_l * mult)
    return max(0.0, dose_mg / v * math.exp(-ke * time_h) * mult)


def _subject_row_values(study_id: str, subject_index: int, arm: str, dose_mg: float) -> dict[str, Any]:
    sex = "M" if subject_index % 2 else "F"
    wt = 70.0 + ((subject_index % 5) - 2) * 3.0
    age = 40 + (subject_index % 20)
    return {
        "ID": subject_index,
        "ARM": arm,
        "WT": wt,
        "AGE": age,
        "SEX_CHAR": sex,
        "DOSE_MG": dose_mg,
        "STUDYID": study_id,
        "USUBJID": f"{study_id}-{subject_index:03d}",
    }


def _variability_settings(variability: dict[str, Any] | None) -> dict[str, float | int]:
    variability = variability or {}
    return {
        "iiv_cv": float(variability.get("iiv_cv", 0.0) or 0.0),
        "residual_cv": float(variability.get("residual_cv", 0.0) or 0.0),
        "seed": parse_seed(variability.get("seed", DEFAULT_SIMULATION_SEED), "simulation.variability.seed"),
    }


def _lognormal_factor(rng: random.Random, cv: float) -> float:
    if cv <= 0:
        return 1.0
    sigma = math.sqrt(math.log(cv * cv + 1.0))
    return math.exp(rng.normalvariate(-0.5 * sigma * sigma, sigma))


def _residual_observation(rng: random.Random, ipred: float, residual_cv: float) -> float:
    if residual_cv <= 0 or ipred <= 0:
        return ipred
    return max(0.0, ipred * _lognormal_factor(rng, residual_cv))


def make_demo_sim_full(
    *,
    spec_yml: Path | str,
    out_csv: Path | str,
    variability: dict[str, Any] | None = None,
    n_subjects_override: int | None = None,
) -> Path:
    spec_path = Path(spec_yml)
    out_path = Path(out_csv)
    spec = _load_yaml(spec_path)
    units = (spec.get("model") or {}).get("units") or {}
    concentration_unit = str(units.get("conc") or "ng/mL").strip()
    expected = concentration_multiplier(concentration_unit)
    multiplier = positive_number(units.get("mult", 1000), "model.units.mult")
    if not math.isclose(multiplier, expected, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError(f"model.units.mult={multiplier:g} is inconsistent with {concentration_unit} (expected {expected:g})")
    study_id = str(((spec.get("study") or {}).get("id")) or spec_path.parent.name)
    var = _variability_settings(variability)
    rng = random.Random(int(var["seed"]))
    rows: list[dict[str, Any]] = []
    subject_index = 1
    for arm, n_subjects, dose_mg, infusion_h in _arms(spec, n_subjects_override=n_subjects_override):
        for _ in range(n_subjects):
            subject = _subject_row_values(study_id, subject_index, arm, dose_mg)
            reference_weight = ((spec.get("regimen") or {}).get("dose_reference") or {}).get("reference_weight_kg")
            if reference_weight is not None:
                subject["WT"] = float(reference_weight)
            cl_factor = _lognormal_factor(rng, float(var["iiv_cv"]))
            v_factor = _lognormal_factor(rng, float(var["iiv_cv"]))
            route = str(((spec.get("regimen") or {}).get("route")) or "").strip().lower()
            ka_factor = _lognormal_factor(rng, float(var["iiv_cv"])) if _has_first_order_absorption(spec, route) else 1.0
            for time_h in _time_grid(spec):
                ipred = _concentration_ng_ml(
                    spec,
                    dose_mg=dose_mg,
                    time_h=time_h,
                    cl_factor=cl_factor,
                    v_factor=v_factor,
                    ka_factor=ka_factor,
                    infusion_h=infusion_h,
                )
                # The closed form gives C(0+) for a bolus. The sampled time-zero
                # row precedes the first dose, as in the mrgsolve event stream.
                bolus_at_zero = time_h == 0 and route in {"iv", "iv_bolus", "intravenous"} and infusion_h == 0
                right_limit = ipred if bolus_at_zero else None
                # Consume the historic 0+ residual draw to keep the seeded
                # positive-time observations and subsequent subjects repeatable.
                dv = _residual_observation(rng, ipred, float(var["residual_cv"]))
                if bolus_at_zero:
                    ipred = dv = 0.0
                rows.append(
                    {
                        **subject,
                        "time": time_h,
                        "ROUTE": route.upper(),
                        "DOSE_PHASE": "PREDOSE" if time_h == 0 else "POSTDOSE",
                        "IPRED_0PLUS": right_limit,
                        "evid": 0,
                        "MDV": 0,
                        "amt": 0,
                        "CONC_UNIT": concentration_unit,
                        "CP": ipred,
                        "IPRED": ipred,
                        "DV": dv,
                    }
                )
            subject_index += 1
    _write_csv(
        out_path,
        rows,
        [
            "ID",
            "time",
            "ROUTE",
            "DOSE_PHASE",
            "IPRED_0PLUS",
            "evid",
            "MDV",
            "amt",
            "CONC_UNIT",
            "CP",
            "IPRED",
            "DV",
            "ARM",
            "WT",
            "AGE",
            "SEX_CHAR",
            "DOSE_MG",
            "STUDYID",
            "USUBJID",
        ],
    )
    return out_path


def _summary_row(slug: str, workflow: WorkflowResult, fixture_context: dict[str, Any]) -> dict[str, Any]:
    return {
        "drug": slug,
        "workflow_status": workflow.status,
        "validation_status": workflow.validation_status,
        "clinical_sample_rows": workflow.counts.get("clinical_sample_rows", ""),
        "sdtm_like_pc_rows": workflow.counts.get("sdtm_like_pc_rows", ""),
        "analysis_adpc_rows": workflow.counts.get("analysis_adpc_rows", ""),
        "analysis_nca_rows": workflow.counts.get("analysis_nca_rows", ""),
        "analysis_poppk_rows": workflow.counts.get("analysis_poppk_rows", ""),
        "warnings_n": len(workflow.warnings),
        "warnings": " | ".join(workflow.warnings),
        "run_dir": workflow.out_dir,
        **context_columns(fixture_context),
    }


def _write_summary_md(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = [
        "# Multi-drug Demo Summary",
        "",
        "These outputs are workflow smoke-test fixtures. They are not clinical validation outputs.",
        "Workflow and Validation report technical checks. Clinical assessment and dose purpose are separate.",
        "",
        "| Drug | Workflow | Validation | Clinical | Clinical use | Dose purpose | Clinical dose verified | ADPC rows | NCA rows | PopPK rows | Warnings |",
        "| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        lines.append(
            "| {drug} | {workflow_status} | {validation_status} | {CLINICAL_ASSESSMENT} | "
            "{CLINICAL_USE} | {DOSE_PURPOSE} | {CLINICAL_DOSE_VERIFIED} | {analysis_adpc_rows} | "
            "{analysis_nca_rows} | {analysis_poppk_rows} | {warnings_n} |".format(**row)
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_demo_set(
    *,
    drugs: list[str],
    out_dir: Path | str,
    drugs_dir: Path | str = "drugs",
    sample_times_h: list[float] | None = None,
    schedule_csv: Path | str | None = None,
    warn_rel: float = 0.25,
    fail_rel: float = 0.50,
    sampling_method: str = "linear",
    predose_mdv1: bool = False,
    allow_validation_failed: bool = True,
    variability: dict[str, Any] | None = None,
    assays: dict[str, dict[str, Any]] | None = None,
    n_subjects_override: int | None = None,
) -> DemoSetResult:
    if not drugs:
        raise ValueError("At least one drug slug is required.")
    out_path = Path(out_dir)
    drugs_path = Path(drugs_dir)
    if schedule_csv is not None and sample_times_h is not None:
        raise ValueError("Choose either sample_times_h or schedule_csv.")
    if len(set(drugs)) != len(drugs):
        raise ValueError("Drug slugs must be unique.")
    if assays is not None:
        issues = validate_demo_assays(assays, drugs)
        if issues:
            raise ValueError("; ".join(issues))
    SimulationTolerances(warn_rel=warn_rel, fail_rel=fail_rel)
    if schedule_csv is None:
        times = DEFAULT_SAMPLE_TIMES_H if sample_times_h is None else sample_times_h
        validate_sampling_times(times)
    else:
        times = None
        load_schedule_csv(Path(schedule_csv))
    variability = _variability_settings(variability)
    reserve_run_directory(out_path)
    workflows: dict[str, WorkflowResult] = {}
    fixture_contexts: dict[str, dict[str, Any]] = {}
    summary_rows: list[dict[str, Any]] = []
    all_warnings: list[str] = []

    for slug in drugs:
        _, _, spec_yml = _resolve_drug_files(drugs_path, slug)
        drug_out = out_path / slug
        if assays and slug in assays:
            spec = _load_yaml(spec_yml)
            spec["assay"] = assays[slug]
            spec_yml = drug_out / "inputs" / spec_yml.name
            _write_yaml(spec_yml, spec)
        sim_full = drug_out / "raw" / "sim_full.csv"
        make_demo_sim_full(
            spec_yml=spec_yml,
            out_csv=sim_full,
            variability=variability,
            n_subjects_override=n_subjects_override,
        )
        workflow = run_workflow(
            sim_full_csv=sim_full,
            out_dir=drug_out / "workflow",
            drug=slug,
            spec_yml=spec_yml,
            drugs_dir=drugs_path,
            times_h=times,
            schedule_csv=schedule_csv,
            warn_rel=warn_rel,
            fail_rel=fail_rel,
            method=sampling_method,
            predose_mdv1=predose_mdv1,
            allow_validation_failed=allow_validation_failed,
        )
        workflows[slug] = workflow
        fixture_contexts[slug] = load_manifest_fixture_context(workflow.files["manifest"])
        summary_rows.append(_summary_row(slug, workflow, fixture_contexts[slug]))
        all_warnings.extend(f"{slug}: {warning}" for warning in workflow.warnings)

    summary_csv = out_path / "summary.csv"
    summary_md = out_path / "summary.md"
    manifest = out_path / "DEMO_MANIFEST.yml"
    summary_fields = [
        "drug",
        "workflow_status",
        "validation_status",
        "clinical_sample_rows",
        "sdtm_like_pc_rows",
        "analysis_adpc_rows",
        "analysis_nca_rows",
        "analysis_poppk_rows",
        "warnings_n",
        "warnings",
        "run_dir",
        *CONTEXT_FIELDS,
    ]
    _write_csv(summary_csv, summary_rows, summary_fields)
    _write_summary_md(summary_md, summary_rows)

    if any(workflow.status == "FAILED" for workflow in workflows.values()):
        status = "FAILED"
    elif any(workflow.status == "WARN" or workflow.validation_status != "OK" for workflow in workflows.values()):
        status = "WARN"
    else:
        status = "OK"

    files = {
        "summary_csv": summary_csv,
        "summary_md": summary_md,
        "manifest": manifest,
    }
    counts = {
        "drugs": len(drugs),
        "ok_workflows": sum(1 for workflow in workflows.values() if workflow.status == "OK"),
        "warn_workflows": sum(1 for workflow in workflows.values() if workflow.status == "WARN"),
        "failed_workflows": sum(1 for workflow in workflows.values() if workflow.status == "FAILED"),
    }
    if n_subjects_override is not None:
        counts.update(
            {
                "requested_subjects": n_subjects_override * len(drugs),
                "generated_subjects": sum(
                    int(workflow.counts.get("clinical_sample_subjects", 0)) for workflow in workflows.values()
                ),
                "clinical_sample_rows": sum(
                    int(workflow.counts.get("clinical_sample_rows", 0)) for workflow in workflows.values()
                ),
                "sdtm_like_dm_rows": sum(
                    int(workflow.counts.get("sdtm_like_dm_rows", 0)) for workflow in workflows.values()
                ),
                "sdtm_like_ex_rows": sum(
                    int(workflow.counts.get("sdtm_like_ex_rows", 0)) for workflow in workflows.values()
                ),
                "sdtm_like_pc_rows": sum(
                    int(workflow.counts.get("sdtm_like_pc_rows", 0)) for workflow in workflows.values()
                ),
            }
        )
    _write_yaml(
        manifest,
        {
            "purpose": "multi_drug_demo_set",
            "harness_version": __version__,
            "status": status,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "drugs": drugs,
            "fixture_contexts": fixture_contexts,
            "settings": {
                "drugs_dir": str(drugs_path),
                "sample_times_h": times,
                **({"assays": assays} if assays else {}),
                "time_zero_observation": "predose",
                "iv_bolus_right_limit": "IPRED_0PLUS",
                "schedule_csv": str(schedule_csv) if schedule_csv is not None else None,
                "warn_rel": warn_rel,
                "fail_rel": fail_rel,
                "sampling_method": sampling_method,
                "predose_mdv1": predose_mdv1,
                "n_subjects_override": n_subjects_override,
                "allow_validation_failed": allow_validation_failed,
                "demo_simulator": "analytical_1comp_fixture_generator_not_mrgsolve",
                "variability": variability,
            },
            "outputs": {key: str(value) for key, value in files.items()},
            "counts": counts,
            "warnings": all_warnings,
            "notes": [
                "Demo sim_full.csv files are generated from existing spec theta values for workflow smoke testing.",
                "This tool does not modify pk.yml, targets.yml, or spec files.",
                "Use an external mrgsolve runner for production-like simulation demos.",
            ],
        },
    )
    return DemoSetResult(
        out_dir=out_path,
        status=status,
        files=files,
        counts=counts,
        workflows=workflows,
        warnings=all_warnings,
    )


def _parse_drugs(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "POPPK_INPUT.csv uses dose CMT=1 and observation CMT=2 for every route. For another model, "
        "run the make-analysis subcommand on the generated sdtm_like directory with --dose-cmt and --observation-cmt."
    ))
    parser.add_argument("--drugs", default=",".join(DEFAULT_DEMO_DRUGS), help="Comma-separated drug slugs")
    parser.add_argument("--drugs-dir", type=Path, default=Path("drugs"))
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/demo_set_milestone7"))
    parser.add_argument("--times", default=",".join(_format_number(t) for t in DEFAULT_SAMPLE_TIMES_H))
    parser.add_argument("--method", choices=["exact", "nearest", "linear", "log-linear"], default="linear")
    parser.add_argument("--predose-mdv1", action="store_true", help="Mark nominal predose samples as MDV=1")
    parser.add_argument("--n-subjects", type=int, default=None, help="Override subject count for a single-arm spec")
    parser.add_argument(
        "--stop-on-validation-failed",
        action="store_true",
        help="Do not continue run_workflow outputs when validation is FAILED.",
    )
    parser.add_argument("--iiv-cv", type=float, default=0.0, help="Optional demo-only lognormal IIV CV for CL/V/KA")
    parser.add_argument("--residual-cv", type=float, default=0.0, help="Optional demo-only lognormal residual CV for DV")
    parser.add_argument("--variability-seed", type=int, default=DEFAULT_SIMULATION_SEED, help="Seed for demo-only variability")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        result = run_demo_set(
            drugs=_parse_drugs(args.drugs),
            drugs_dir=args.drugs_dir,
            out_dir=args.out_dir,
            sample_times_h=parse_times(args.times),
            sampling_method=args.method,
            predose_mdv1=args.predose_mdv1,
            allow_validation_failed=not args.stop_on_validation_failed,
            variability={"iiv_cv": args.iiv_cv, "residual_cv": args.residual_cv, "seed": args.variability_seed},
            n_subjects_override=args.n_subjects,
        )
    except Exception as exc:
        print_cli_message(f"ERROR: {exc}")
        return 1

    print_cli_message(f"Demo set: {result.status}")
    print_cli_message(f"Output directory: {result.out_dir}")
    print_cli_message(f"summary_csv: {result.files['summary_csv']}")
    print_cli_message(f"summary_md: {result.files['summary_md']}")
    for warning in result.warnings:
        print_cli_message(f"WARNING: {warning}")
    return 1 if result.status == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
