"""Validate the dose and its source before a simulation is started."""

from __future__ import annotations

import math
import re
from typing import Any


def positive_number(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be a finite positive number.")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be explicitly specified as a positive number.") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be a finite positive number.")
    return number


CITATION_FIELDS = ("source_quote", "source_title", "source_population", "context_ja", "evidence_kind")
BASE_FIELDS = ("source_url", "source_locator", "source_context", "selection_reason", "checked_date")
EVIDENCE_KINDS = ("US_label_regimen", "label_PK_study", "human_PK_study", "product_component")
HTTPS_URL = re.compile(r"https://(?:[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?|\[[a-fA-F0-9:]+\])(?::[0-9]+)?(?:[/?#][^\s]*)?")
MG_PER_UNIT = {"mg": 1.0, "ug": 0.001, "g": 1000.0, "mg/kg": 1.0, "ug/kg": 0.001}


def validate_dose_reference(spec: dict[str, Any], *, require_citation: bool = False) -> list[str]:
    """Check a declared reference; old custom specs can still declare an explicit dose."""
    regimen = spec.get("regimen") or {}
    reference = regimen.get("dose_reference")
    if reference is None:
        return ["regimen.dose_reference is required"] if require_citation else []
    if not isinstance(reference, dict):
        return ["regimen.dose_reference must be a mapping"]
    issues = []
    required = BASE_FIELDS
    has_citation = require_citation or "citation_version" in reference or any(k in reference for k in CITATION_FIELDS)
    if has_citation:
        version = reference.get("citation_version")
        if type(version) is not int or version != 1:
            issues.append("regimen.dose_reference.citation_version must be integer 1")
        if reference.get("evidence_kind") not in EVIDENCE_KINDS:
            issues.append("regimen.dose_reference.evidence_kind must be one of " + ", ".join(EVIDENCE_KINDS))
        required += CITATION_FIELDS
    for field in required:
        if not isinstance(reference.get(field), str) or not reference[field].strip():
            issues.append(f"regimen.dose_reference.{field} must be specified")
    if not HTTPS_URL.fullmatch(str(reference.get("source_url") or "")):
        issues.append("regimen.dose_reference.source_url must be an https URL")
    if reference.get("status") != "source_checked":
        issues.append("regimen.dose_reference.status must be source_checked")
    route = str(regimen.get("route") or "").strip().lower()
    normalized_route = {"po": "oral", "sl": "sublingual", "intravenous": "iv"}.get(route, route)
    arms = regimen.get("arms")
    if not isinstance(arms, dict) or not arms:
        return issues + ["regimen.arms must be a nonempty mapping"]
    unit_default = None if has_citation else "mg"
    if str((regimen.get("units") or {}).get("dose", unit_default)).strip().lower() != "mg":
        issues.append("source-referenced execution requires regimen.units.dose in absolute mg")
    try:
        dose = positive_number(reference.get("source_dose"), "dose_reference.source_dose")
        # Keep the original spelling in the manifest; normalize only for arithmetic.
        unit = str(reference.get("source_unit")).replace("µg", "ug").replace("μg", "ug").replace("mcg", "ug")
        if unit not in MG_PER_UNIT:
            raise ValueError("dose_reference.source_unit must be mg, ug, g, mg/kg, or ug/kg (including microgram aliases)")
        expected = dose * MG_PER_UNIT[unit]
        if unit.endswith("/kg"):
            weight = positive_number(reference.get("reference_weight_kg"), "dose_reference.reference_weight_kg")
            expected *= weight
            wt = ((spec.get("population") or {}).get("covariates") or {}).get("wt_kg") or {}
            lower = positive_number(wt.get("min", 40), "population.covariates.wt_kg.min")
            upper = positive_number(wt.get("max", 120), "population.covariates.wt_kg.max")
            if wt.get("median") != weight or wt.get("cv") != 0 or not (lower <= weight <= upper and lower < upper):
                issues.append("weight-based reference doses require the declared fixed reference weight")
        expected_infusion = nonnegative_hours(reference.get("infusion_h"))
        for name, arm in arms.items():
            if not isinstance(arm, dict):
                issues.append(f"regimen.arms.{name} must be a mapping")
                continue
            actual = positive_number(arm.get("dose_mg"), f"regimen.arms.{name}.dose_mg")
            if not math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12):
                issues.append(f"regimen.arms.{name}.dose_mg disagrees with dose_reference")
            infusion = nonnegative_hours(arm.get("infusion_h"))
            if not math.isclose(infusion, expected_infusion, rel_tol=1e-9, abs_tol=1e-12):
                issues.append(f"regimen.arms.{name}.infusion_h disagrees with dose_reference")
            actual_route = normalized_route
            if normalized_route == "iv":
                actual_route = "iv_infusion" if infusion > 0 else "iv_bolus"
            if (infusion > 0) != (actual_route == "iv_infusion") or reference.get("route") != actual_route:
                issues.append(f"regimen.route disagrees with dose_reference for arm {name}")
    except (TypeError, ValueError) as exc:
        issues.append(str(exc))
    return issues


def nonnegative_hours(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, bool):
        raise ValueError("infusion_h must be nonnegative finite hours")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError("infusion_h must be nonnegative finite hours")
    return number
