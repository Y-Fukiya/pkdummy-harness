"""Generate pk.yml / targets.yml / spec files in the same schema as v0.3."""

from __future__ import annotations

import re
from tempfile import TemporaryDirectory
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

try:
    from dose_regimen import positive_number, validate_dose_reference
except ModuleNotFoundError:
    from tools.dose_regimen import positive_number, validate_dose_reference

SUBJECT_CSV_REQUIRED_COLUMNS = ["ID", "ARM", "DOSE_MG", "WT", "AGE", "SEX"]
SUBJECT_CSV_OPTIONAL_COLUMNS = ["USUBJID", "STUDYID", "HEIGHT_CM"]


def make_simpop_subject_source(path: str = "subjects.csv") -> Dict[str, Any]:
    """Return an optional external subject-covariate source block.

    This deliberately records simPop as a demographic covariate generator only.
    PK inter-individual variability remains controlled by the model/iiv blocks.
    """
    return {
        "type": "external_csv",
        "path": path,
        "generator": "simPop",
        "required_columns": list(SUBJECT_CSV_REQUIRED_COLUMNS),
        "optional_columns": list(SUBJECT_CSV_OPTIONAL_COLUMNS),
        "notes": [
            "Optional subject-level covariate input. If omitted or unavailable, runners should use population.covariates as the fallback.",
            "simPop is used only to generate demographic covariates; PK IIV remains defined in iiv/model.",
        ],
    }


def slugify(name: str) -> str:
    s = name.strip().lower()
    # Historical job names for the two distinct, registered motavizumab variants.
    if s == "motavizumab (medi-524)":
        return "motavizumab_medi_524"
    if s == "medi524yte":
        return "motavizumab_yte"
    s = re.sub(r"\(.*?\)", "", s)  # remove parenthetical
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "drug"

def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)

def normalize_route(route: str) -> str:
    """Return repository route code: po, sl, or iv."""
    r = (route or "").strip().lower()
    if r in {"po", "oral", "p.o.", "per os"} or r.startswith("oral"):
        return "po"
    if r in {"sl", "s.l.", "sublingual"} or r.startswith("subling"):
        return "sl"
    if r in {"iv", "i.v.", "intravenous"} or r.startswith("iv") or r.startswith("intraven"):
        return "iv"
    raise ValueError(f"Unsupported route: {route!r}; expected oral/po, sublingual/sl, or iv")

def _cl_to_abs(cl: Dict[str, Any], wt_kg: float) -> float:
    if cl["unit"] == "L/h":
        return float(cl["value"])
    if cl["unit"] == "L/h/kg":
        return float(cl["value"]) * wt_kg
    raise ValueError(f"Unsupported normalized clearance unit: {cl['unit']!r}; expected L/h or L/h/kg")

def _v_to_abs(v: Dict[str, Any], wt_kg: float) -> float:
    if v["unit"] == "L":
        return float(v["value"])
    if v["unit"] == "L/kg":
        return float(v["value"]) * wt_kg
    raise ValueError(f"Unsupported normalized volume unit: {v['unit']!r}; expected L or L/kg")

def derive_quantities(pk_parsed: Dict[str, Any], wt_kg: float = 70.0) -> Dict[str, Any]:
    notes: List[str] = []
    cl = pk_parsed.get("clearance")
    v = pk_parsed.get("volume")
    f = pk_parsed.get("bioavailability_frac")

    cl_basis = (pk_parsed.get("clearance_basis") or "unknown").lower()
    v_basis = (pk_parsed.get("volume_basis") or "unknown").lower()

    cl_abs = _cl_to_abs(cl, wt_kg) if cl else None
    v_abs = _v_to_abs(v, wt_kg) if v else None

    derived: Dict[str, Any] = {
        "ke_1_per_h": None,
        "CL_abs_L_per_h_at_70kg": cl_abs,
        "V_abs_L_at_70kg": v_abs,
        "CL_apparent_L_per_h_at_70kg": None,
        "V_apparent_L_at_70kg": None,
        "CL_systemic_L_per_h_at_70kg": None,
        "V_systemic_L_at_70kg": None,
        "notes": [],
    }

    if cl_abs and v_abs and v_abs > 0:
        derived["ke_1_per_h"] = cl_abs / v_abs

    use_f = pk_parsed.get("bioavailability_for_basis_conversion", True)
    if not isinstance(use_f, bool):
        raise ValueError("bioavailability_for_basis_conversion must be true or false")
    for parameter, units, value, basis in (
        ("CL", "L_per_h_at_70kg", cl_abs, cl_basis),
        ("V", "L_at_70kg", v_abs, v_basis),
    ):
        if value is None:
            continue
        if basis not in {"apparent", "systemic"}:
            notes.append(f"{parameter} is retained as extracted. Its source basis is unconfirmed.")
            continue
        derived[f"{parameter}_{basis}_{units}"] = value
        notes.append(f"Source basis for {parameter}: {basis}.")
        if not use_f or f is None or f <= 0:
            continue
        if basis == "apparent":
            derived[f"{parameter}_systemic_{units}"] = value * f
            notes.append(f"Systemic {parameter} was calculated as apparent {parameter} × F ({f:g}).")
        else:
            derived[f"{parameter}_apparent_{units}"] = value / f
            notes.append(f"Apparent {parameter} was calculated as systemic {parameter} / F ({f:g}).")
    if not use_f:
        notes.append("Bioavailability is retained as context only. Cross-basis conversions are withheld.")
    derived["notes"] = notes
    return derived

def compute_auc_ng_h_per_ml(dose_mg: float, cl_L_per_h: float) -> float:
    # AUC = Dose/CL in ng*h/mL
    # mg -> ng: *1e6 ; L -> mL: *1000 => factor 1000
    return (dose_mg * 1000.0) / cl_L_per_h

def write_yaml(path: Path, obj: Any) -> None:
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(obj, f, sort_keys=False, allow_unicode=True)

def make_pk_yml(
    name: str,
    route_inferred: str,
    sources: List[Dict[str, Any]],
    pk_raw: Dict[str, Any],
    pk_parsed: Dict[str, Any],
    wt_kg: float = 70.0,
) -> Dict[str, Any]:
    pk_parsed = dict(pk_parsed)
    pk_parsed.setdefault("weight_ref_kg_for_abs", wt_kg)
    derived = derive_quantities(pk_parsed, wt_kg)
    return {
        "id": f"OSP_{slugify(name)}",
        "name": name,
        "route_inferred": normalize_route(route_inferred),
        "sources": sources,
        "pk_raw": pk_raw,
        "pk_parsed": pk_parsed,
        "derived": derived,
        "simulation_validity": {"status": "not_assessed", "reasons": []},
    }

def make_targets_yml(
    name: str,
    route: str,
    dose_mg: float,
    half_life_h: Optional[float],
    cl_for_auc_L_per_h: float,
    *,
    clearance_basis: Optional[str] = None,
    bioavailability_frac: Optional[float] = None,
) -> Dict[str, Any]:
    route_code = normalize_route(route)
    basis = str(clearance_basis or "").strip().lower()
    f = float(bioavailability_frac) if bioavailability_frac is not None else None
    if route_code in {"po", "sl"} and basis not in {"apparent", "systemic"}:
        raise ValueError("Oral targets require a confirmed clearance basis.")
    if route_code in {"po", "sl"} and basis == "systemic":
        if f is None or not 0 < f <= 1:
            raise ValueError("Systemic-basis oral targets require bioavailability_frac in (0, 1].")
        auc = compute_auc_ng_h_per_ml(dose_mg * f, cl_for_auc_L_per_h)
        auc_basis = "f_dose_over_cl"
        target_basis = "f_dose_over_cl_systemic_not_literature_auc"
        source_value = "CL_systemic_L_per_h_at_70kg"
        auc_summary = "fixture_consistency_check"
    else:
        auc = compute_auc_ng_h_per_ml(dose_mg, cl_for_auc_L_per_h)
        auc_basis = "dose_over_cl"
        target_basis = "dose_over_cl_not_literature_auc"
        source_value = "CL_abs_L_per_h_at_70kg"
        auc_summary = "geometric_mean"
    targets = {
        "auc": {
            "type": "AUC0-inf",
            "value": float(auc),
            "unit": "ng*h/mL",
            "summary": auc_summary,
            "variability": {"type": "gcv_percent", "value": 35},
            "basis": auc_basis,
            "target_basis": target_basis,
            "independent_literature_target": False,
            "source_value": source_value,
            "role": "consistency_check",
        }
    }
    if f is not None:
        targets["auc"]["bioavailability_frac"] = f
    if half_life_h is not None:
        targets["t_half"] = {
            "phase": "terminal",
            "value": float(half_life_h),
            "unit": "h",
            "summary": "arithmetic_mean",
            "variability": {"type": "sd", "value": 1.0},
        }
    return {
        "scenario": {
            "id": f"{slugify(name)}_dose{dose_mg:g}mg_{route_code}_single",
            "route": route_code,
            "regimen": "single",
            "purpose": "computational_stress_test",
            "clinical_dose_verified": False,
            "dose": {"value": float(dose_mg), "unit": "mg"},
            "population": {"species": "human", "group": "adult_healthy"},
        },
        "targets": targets,
        "notes": [
            "AUC is a fixture integration-consistency target, not an independent literature AUC. For oral apparent CL/F, use Dose/CL_apparent; for oral systemic CL, use F*Dose/CL_systemic.",
            "Variability fields are placeholders unless you replace them with drug-specific PopPK values.",
        ],
    }

def _default_population(wt_kg: float, subject_source: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    population: Dict[str, Any] = {
        "n": 100,
        "covariates": {
            "wt_kg": {"dist": "lognormal", "median": float(wt_kg), "cv": 0.25, "min": 40, "max": 120}
        },
    }
    if subject_source is not None:
        population["subject_source"] = subject_source
    return population


def make_spec_oral(
    name: str,
    cl_L_per_h: float,
    v_L: float,
    dose_mg: float,
    wt_kg: float = 70.0,
    subject_source: Optional[Dict[str, Any]] = None,
    *,
    clearance_basis: Optional[str] = None,
    bioavailability_frac: Optional[float] = None,
) -> Dict[str, Any]:
    basis = str(clearance_basis or "").strip().lower()
    if basis not in {"apparent", "systemic"}:
        raise ValueError("Oral specs require a confirmed clearance basis.")
    if basis == "systemic":
        if bioavailability_frac is None or not 0 < float(bioavailability_frac) <= 1:
            raise ValueError("Systemic-basis oral specs require bioavailability_frac in (0, 1].")
        f1 = float(bioavailability_frac)
        basis_note = "Systemic CL/V parameterization: theta.F1 is the extracted bioavailability; exposure is F*Dose/CL_systemic."
    else:
        f1 = 1.0
        basis_note = "Apparent CL/F,V/F parameterization: theta.F1=1; exposure is Dose/CL_apparent."
    return {
        "version": 0.1,
        "study": {
            "id": f"OSP_{slugify(name)}",
            "title": f"{name} (template from label/PopPK source)",
        },
        "population": _default_population(wt_kg, subject_source),
        "regimen": {
            "route": "oral",
            "units": {"dose": "mg"},
            "arms": {"A": {"n": 100, "dose_mg": float(dose_mg)}},
        },
        "sampling": {"t_end_h": 72.0, "dt_h": 0.5, "include_t0": True},
        "model": {
            "template": "pk1_oral_ode",
            "units": {"conc": "ng/mL", "mult": 1000},
            "theta": {"CL": float(cl_L_per_h), "V": float(v_L), "KA": 1.2, "F1": f1, "ALAG1": 0.5},
            "notes": [
                basis_note,
                "Do not interpret this deterministic one-compartment fixture as a clinically validated model; source population, formulation, renal/hepatic status, and absorption conditions remain part of the evidence review."
            ],
        },
        "iiv": {"eta": {"CL": 0.09, "V": 0.04, "KA": 0.16}, "corr": False},
        "residual": {"type": "prop+add", "prop": 0.25, "add": 0.0},
        "output": {"include": ["IPRED", "DV", "CP", "AUC"], "format": "csv"},
        "meta": {"generated_by": "tools/template_gen.py"},
    }

def make_spec_iv(
    name: str,
    cl_L_per_h: float,
    v_L: float,
    dose_mg: float,
    wt_kg: float = 70.0,
    subject_source: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    return {
        "version": 0.1,
        "study": {
            "id": f"OSP_{slugify(name)}",
            "title": f"{name} (template from label/PopPK source)",
        },
        "population": _default_population(wt_kg, subject_source),
        "regimen": {
            "route": "iv",
            "units": {"dose": "mg"},
            "arms": {"A": {"n": 100, "dose_mg": float(dose_mg), "infusion_h": 1.0}},
        },
        "sampling": {"t_end_h": 72.0, "dt_h": 0.5, "include_t0": True},
        "model": {
            "template": "pk1_iv_ode",
            "units": {"conc": "ng/mL", "mult": 1000},
            "theta": {"CL": float(cl_L_per_h), "V": float(v_L)},
        },
        "iiv": {"eta": {"CL": 0.09, "V": 0.04}, "corr": False},
        "residual": {"type": "prop+add", "prop": 0.25, "add": 0.0},
        "output": {"include": ["IPRED", "DV", "CP", "AUC"], "format": "csv"},
        "meta": {"generated_by": "tools/template_gen.py"},
    }

def require_matching_pk_basis(pk_parsed: dict, route: str) -> str:
    cl_basis = pk_parsed.get("clearance_basis")
    v_basis = pk_parsed.get("volume_basis")
    if cl_basis not in {"systemic", "apparent"} or v_basis != cl_basis:
        raise ValueError(f"CL/V require matching confirmed source definitions (CL: {cl_basis}, V: {v_basis}).")
    if normalize_route(route) == "iv" and cl_basis != "systemic":
        raise ValueError("IV generation requires systemic CL and V.")
    return cl_basis


def generate_drug_folder(
    out_root: Path,
    name: str,
    route: str,
    dose_mg: float,
    pk_text: str,
    sources: List[Dict[str, Any]],
    pk_parsed: Dict[str, Any],
    wt_kg: float = 70.0,
    subject_source: Optional[Dict[str, Any]] = None,
    dose_reference: Optional[Dict[str, Any]] = None,
) -> Path:
    dose_mg = positive_number(dose_mg, "dose_mg")
    route_code = normalize_route(route)
    slug = slugify(name)
    ddir = out_root / "drugs" / slug
    basis = require_matching_pk_basis(pk_parsed, route_code)

    pk_yml = make_pk_yml(
        name=name,
        route_inferred=route_code,
        sources=sources,
        pk_raw={"text": pk_text[:5000]},
        pk_parsed=pk_parsed,
        wt_kg=wt_kg,
    )

    # The stored CL/V pair is expressed on the confirmed source basis.
    derived = pk_yml["derived"]
    cl_L_per_h = derived["CL_abs_L_per_h_at_70kg"]
    v_L = derived["V_abs_L_at_70kg"]
    if cl_L_per_h is None or v_L is None:
        raise ValueError("Cannot generate spec: missing CL or V (even after rescue).")

    if route_code in {"po", "sl"}:
        spec = make_spec_oral(
            name,
            cl_L_per_h,
            v_L,
            dose_mg,
            wt_kg,
            subject_source,
            clearance_basis=basis,
            bioavailability_frac=pk_parsed.get("bioavailability_frac"),
        )
        if route_code == "sl":
            spec["regimen"]["route"] = "sublingual"
            spec["model"]["notes"].insert(
                0,
                "Sublingual route is represented by the same first-order extravascular depot as this workflow fixture; it is not interchangeable with GI oral absorption and is not clinically validated.",
            )
        spec_name = "spec_pk1_oral.yml"
        targets = make_targets_yml(
            name,
            route=route_code,
            dose_mg=dose_mg,
            half_life_h=pk_parsed.get("half_life_h"),
            cl_for_auc_L_per_h=cl_L_per_h,
            clearance_basis=basis,
            bioavailability_frac=pk_parsed.get("bioavailability_frac"),
        )
    else:
        spec = make_spec_iv(name, cl_L_per_h, v_L, dose_mg, wt_kg, subject_source)
        spec_name = "spec_pk1_iv.yml"
        targets = make_targets_yml(
            name,
            route=route_code,
            dose_mg=dose_mg,
            half_life_h=pk_parsed.get("half_life_h"),
            cl_for_auc_L_per_h=cl_L_per_h,
            clearance_basis=basis,
            bioavailability_frac=pk_parsed.get("bioavailability_frac"),
        )

    if dose_reference is not None:
        spec["regimen"]["dose_reference"] = dict(dose_reference)
        if route_code == "iv":
            spec["regimen"]["arms"]["A"]["infusion_h"] = float(dose_reference.get("infusion_h") or 0)
        if dose_reference.get("reference_weight_kg") is not None:
            wt = spec["population"]["covariates"]["wt_kg"]
            wt["median"] = dose_reference["reference_weight_kg"]
            wt["cv"] = 0.0
        issues = validate_dose_reference(spec)
        if issues:
            raise ValueError("; ".join(issues))
        targets["scenario"]["purpose"] = "source_referenced_simulation"
        if dose_reference.get("citation_version") == 1:
            targets["scenario"]["population"]["group"] = "synthetic_adults"
    if ddir.exists():
        raise FileExistsError(f"Drug record already exists: {ddir}")
    _ensure_dir(ddir.parent)
    with TemporaryDirectory(dir=out_root) as temp:
        staged = Path(temp) / slug
        staged.mkdir()
        write_yaml(staged / "pk.yml", pk_yml)
        write_yaml(staged / spec_name, spec)
        write_yaml(staged / "targets.yml", targets)
        staged.rename(ddir)
    return ddir
