"""Read the concentration limit used by a fixture's assay."""

from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Any

if __package__:
    from .dose_regimen import positive_number
    from .nca_units import concentration_multiplier
else:
    from dose_regimen import positive_number
    from nca_units import concentration_multiplier


def spec_lloq(spec: dict[str, Any]) -> tuple[float, str] | None:
    """Return the analytical limit and unit, including legacy scalar specifications."""
    assay = spec.get("assay") or {}
    model = spec.get("model") or {}
    model_assay = model.get("assay") or {}
    for value in (
        assay.get("lloq"),
        spec.get("lloq"),
        model_assay.get("lloq"),
        model.get("lloq"),
    ):
        if value is None:
            continue
        if isinstance(value, dict):
            return positive_number(value.get("value"), "assay LLOQ"), str(value.get("unit") or "").strip()
        return positive_number(value, "assay LLOQ"), ""
    return None


def lloq_for_unit(lloq: tuple[float, str] | None, unit: str) -> float | None:
    if lloq is None:
        return None
    limit, limit_unit = lloq
    return converted_concentration(limit, limit_unit or unit, unit)


def _flag_is_set(value: Any) -> bool:
    text = str(value or "").strip().upper()
    return text in {"Y", "TRUE"} or bool(re.fullmatch(r"0*1(?:\.0*)?", text))


def is_censored_result(row: dict[str, Any]) -> bool:
    """Recognize result qualifiers, including PCSTAT from older fixture exports."""
    if str(row.get("PCSTAT") or row.get("pcstat") or "").strip().upper() == "BLQ":
        return True
    for key in ("BLQ", "CENS"):
        if _flag_is_set(row.get(key) or row.get(key.lower())):
            return True
    for key in ("PCORRES", "PCSTRESC"):
        result = str(row.get(key) or row.get(key.lower()) or "").strip().upper()
        if result in {"BLQ", "BQL"} or re.fullmatch(r"<\s*(?:L?LOQ|[+]?(?:[0-9]*\.[0-9]+|[0-9]+)(?:E[+-]?[0-9]+)?)", result):
            return True
    return False


def is_not_done(row: dict[str, Any]) -> bool:
    return any(str(row.get(key) or "").strip().upper() == "NOT DONE" for key in ("PCSTAT", "pcstat"))


def is_missing_observation(row: dict[str, Any]) -> bool:
    """Honor each declared missing flag, including those in an existing PC export."""
    return is_not_done(row) or any(_flag_is_set(row.get(key)) for key in ("PCMDV", "pcmdv", "MDV", "mdv"))


def nca_concentration(row: dict[str, Any], field: str) -> str:
    """Return only a quantifiable, included observation for an NCA input."""
    if is_missing_observation(row) or is_censored_result(row):
        return ""
    return row.get(field, "")


def measurement_text(value: float) -> str:
    """Write a finite observation using its shortest round-trip decimal representation."""
    if not math.isfinite(value):
        raise ValueError(f"Non-finite measurement {value!r}")
    return str(value).removesuffix(".0")


def converted_concentration(value: float, source: str, target: str) -> float:
    source_scale = concentration_multiplier(source)
    target_scale = concentration_multiplier(target)
    result = value
    if source_scale != target_scale:
        # Reported decimals and these metric unit factors scale in base ten.
        # Convert before returning a float so a value exactly at LLOQ stays there.
        result = float(Decimal(str(value)) * Decimal(str(target_scale)) / Decimal(str(source_scale)))
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise ValueError(f"Concentration {value} cannot be represented in {target}")
    return result


def pc_limit(row: dict[str, Any], unit: str, *, assay_limit: float | None = None) -> float | None:
    """Reconcile sample limits and qualifiers in the reported concentration unit."""
    limits = []
    for key in ("PCLLOQ", "LLOQ", "LIMIT"):
        if key == "LIMIT" and not is_censored_result(row):
            continue
        for field in (key, key.lower()):
            value = row.get(field)
            if value is None or not str(value).strip():
                continue
            if key != "PCLLOQ" and re.fullmatch(r"\+?(?:0+(?:\.0*)?|\.0+)(?:e[+-]?\d+)?", str(value).strip(), re.I):
                continue  # Unused legacy LIMIT/LLOQ on an analysis record.
            limits.append(positive_number(value, field))
    if limits and any(not math.isclose(value, limits[0], rel_tol=1e-12, abs_tol=0) for value in limits[1:]):
        raise ValueError(f"Conflicting PC censoring limits: {limits} {unit}")
    sample_limit = measured_limit(row, unit, limits[0] if limits else None)
    return sample_limit if sample_limit is not None else assay_limit


def measured_limit(row: dict[str, Any], unit: str, declared: float | None = None) -> float | None:
    """Reconcile numeric original/standard censoring qualifiers in the standardized unit."""
    limits = [] if declared is None else [declared]
    for result, unit_field in (("PCSTRESC", "PCSTRESU"), ("PCORRES", "PCORRESU")):
        qualifier = str(row.get(result) or row.get(result.lower()) or "").strip()
        if not qualifier.startswith("<"):
            continue
        text = qualifier[1:].strip()
        if text.upper() in {"LOQ", "LLOQ"}:
            continue
        limit = positive_number(text, f"{result} censored result limit")
        source = str(row.get(unit_field) or row.get(unit_field.lower()) or unit).strip()
        if source.casefold() != unit.casefold():
            limit = converted_concentration(limit, source, unit)
        limits.append(limit)
    if limits and any(not math.isclose(limit, limits[0], rel_tol=1e-12, abs_tol=0) for limit in limits[1:]):
        raise ValueError(f"Censored result disagrees with the sample LLOQ or another qualifier: {limits} {unit}")
    return limits[0] if limits else None
