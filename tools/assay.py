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


def _column_texts(row: dict[str, Any], column: str) -> list[str]:
    return [str(value).strip() for field, value in row.items()
            if field.upper() == column and value is not None and str(value).strip()]


def _is_qualifier(text: str) -> bool:
    return text.upper() in {"BLQ", "BQL"} or text.startswith("<")


def original_qualifier(row: dict[str, Any]) -> tuple[str, str] | None:
    """PCORRESU describes this qualifier separately from the simulation values."""
    for text in _column_texts(row, "PCORRES"):
        if _is_qualifier(text):
            units = _column_texts(row, "PCORRESU")
            return text, units[0] if units else ""
    return None


def is_censored_result(row: dict[str, Any]) -> bool:
    """Recognize result qualifiers, including PCSTAT from older fixture exports."""
    for field, value in row.items():
        key = field.upper()
        if key == "PCSTAT" and str(value).strip().upper() == "BLQ":
            return True
        if key in {"CENS", "BLQ"} and _flag_is_set(value):
            return True
        if key in {"PCORRES", "PCSTRESC"} and _is_qualifier(str(value).strip()):
            return True
    return False


def is_not_done(row: dict[str, Any]) -> bool:
    return any(text.upper() == "NOT DONE" for text in _column_texts(row, "PCSTAT"))


def is_missing_observation(row: dict[str, Any]) -> bool:
    """Honor each declared missing flag, including those in an existing PC export."""
    return is_not_done(row) or any(_flag_is_set(value) for field, value in row.items()
                                   if field.upper() in {"PCMDV", "MDV"})


def nca_concentration(row: dict[str, Any], field: str) -> str:
    """Return only a quantifiable, included observation for an NCA input."""
    if is_missing_observation(row) or is_censored_result(row):
        return ""
    return row.get(field, "")


def pc_concentration(
    row: dict[str, Any], *, preferred: str | None = None, prefer_dv: bool = False,
) -> tuple[str | None, float | None]:
    """Return the chosen measurement and field. An explicit selector must exist."""
    fields = ("DV", "PCSTRESN", "PCSTRESC", "PCORRES") if prefer_dv else ("PCSTRESN", "PCSTRESC", "PCORRES", "DV")
    if preferred is not None:
        if preferred not in row:
            raise ValueError(f"Selected PC concentration column {preferred!r} is missing from the clinical samples.")
        fields = (preferred,)
    elif not any(field in row for field in fields):
        fields = ("CP", "IPRED")  # Legacy model-only CSV.
    for field in fields:
        raw = row.get(field)
        if raw is None or raw == "":
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if field == "PCORRES" and preferred != "PCORRES":
            original = str(row.get("PCORRESU") or "").strip()
            standard = str(row.get("PCSTRESU") or "").strip()
            if original and standard and original.casefold() != standard.casefold():
                if is_censored_result(row) or is_missing_observation(row):
                    return None, None
                if concentration_multiplier(original) != concentration_multiplier(standard):
                    raise ValueError(
                        f"Cannot use PCORRES in {original!r} as a standardized result in {standard!r}; "
                        "provide a numeric PCSTRESN in PCSTRESU."
                    )
        return field, value
    return None, None


def same_concentration_scale(left: str, right: str) -> bool:
    return concentration_multiplier(left) == concentration_multiplier(right)


def pc_result_unit(row: dict[str, Any], field: str | None) -> str:
    """Read the unit of the selected result, independent of other numeric columns."""
    if field is None:
        # A missing PC row can still carry its standard unit or the measured DV unit.
        columns = ["PCSTRESU", "DV_UNIT", "DVU"]
    elif field in {"PCSTRESC", "PCSTRESN"}:
        columns = ["PCSTRESU"]
    elif field == "PCORRES":
        columns = ["PCORRESU"]
    else:
        columns = [f"{field.upper()}_UNIT", f"{field.upper()}U"]
    columns.extend(["CONC_UNIT", "CONCU", "UNIT", "PCSTRESU"])
    if not original_qualifier(row):
        columns.append("PCORRESU")
    for column in columns:
        units = _column_texts(row, column)
        if units:
            if any(not same_concentration_scale(label, units[0]) for label in units[1:]):
                raise ValueError(f"Conflicting {column} units: {units}")
            return units[0]
    return ""


BOLUS_RIGHT_LIMIT_UNIT_FIELDS = ("IPRED_0PLUS_UNIT", "IPRED_0PLUSU")
IPRED_UNIT_FIELDS = ("IPRED_UNIT", "IPREDU")


def bolus_right_limit_unit(row: dict[str, Any], *, inherited_field: str = "IPRED") -> str:
    """Use an explicit C(0+) unit before the surrounding concentration unit."""
    for fields in (BOLUS_RIGHT_LIMIT_UNIT_FIELDS, IPRED_UNIT_FIELDS):
        units = [value for field in fields for value in _column_texts(row, field)]
        if units:
            if any(not same_concentration_scale(unit, units[0]) for unit in units[1:]):
                raise ValueError(f"Conflicting {fields[0]} units: {units}")
            return units[0]
    return pc_result_unit(row, inherited_field)


def bolus_right_limit_text(row: dict[str, Any], unit: str, *, inherited_field: str = "IPRED") -> str:
    """Express the optional C(0+) value in the result column's unit."""
    values = _column_texts(row, "IPRED_0PLUS")
    if not values or values[0].upper() in {"NA", "NAN", "NULL", "."}:
        return ""
    source = bolus_right_limit_unit(row, inherited_field=inherited_field)
    if source and unit and not same_concentration_scale(source, unit):
        return measurement_text(converted_concentration(float(values[0]), source, unit))
    return values[0]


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


def pc_limit(
    row: dict[str, Any], unit: str, *, assay_limit: float | None = None, result_field: str | None = None,
    planned_limit: bool = False,
) -> float | None:
    """Reconcile sample limits and qualifiers in the reported concentration unit."""
    limits = []
    for key in ("PCLLOQ", "LLOQ", "LIMIT"):
        if key == "LIMIT" and not (planned_limit or is_censored_result(row)):
            continue
        for value in _column_texts(row, key):
            if key != "PCLLOQ" and re.fullmatch(r"\+?(?:0+(?:\.0*)?|\.0+)(?:e[+-]?\d+)?", value, re.I):
                continue  # Unused legacy LIMIT/LLOQ on an analysis record.
            limit = positive_number(value, key)
            # PCLLOQ follows the standardized PC result. Legacy LLOQ/LIMIT
            # accompanies the selected measurement, including a missing DV.
            source = unit
            if key == "PCLLOQ" and _column_texts(row, "PCSTRESU"):
                source = pc_result_unit(row, "PCSTRESN")
            elif key != "PCLLOQ" and result_field:
                source = pc_result_unit(row, result_field) or unit
            if source != unit:
                limit = converted_concentration(limit, source, unit)
            limits.append(limit)
    if limits and any(not math.isclose(value, limits[0], rel_tol=1e-12, abs_tol=0) for value in limits[1:]):
        raise ValueError(f"Conflicting PC censoring limits: {limits} {unit}")
    sample_limit = measured_limit(row, unit, limits[0] if limits else None)
    return sample_limit if sample_limit is not None else assay_limit


def measured_limit(row: dict[str, Any], unit: str, declared: float | None = None) -> float | None:
    """Reconcile numeric original/standard censoring qualifiers in the standardized unit."""
    limits = [] if declared is None else [declared]
    for result, unit_field in (("PCSTRESC", "PCSTRESU"), ("PCORRES", "PCORRESU")):
        qualifiers = [text for text in _column_texts(row, result) if _is_qualifier(text)]
        if not qualifiers:
            continue
        units = _column_texts(row, unit_field)
        if len({concentration_multiplier(label) for label in units}) > 1:
            raise ValueError(f"Conflicting {unit_field} units: {units}")
        source = units[0] if units else unit
        for qualifier in qualifiers:
            if not qualifier.startswith("<") or qualifier[1:].strip().upper() in {"LOQ", "LLOQ"}:
                continue
            limit = positive_number(qualifier[1:].strip(), f"{result} censored result limit")
            if source != unit:
                limit = converted_concentration(limit, source, unit)
            limits.append(limit)
    if limits and any(not math.isclose(limit, limits[0], rel_tol=1e-12, abs_tol=0) for limit in limits[1:]):
        raise ValueError(f"Censored result disagrees with the sample LLOQ or another qualifier: {limits} {unit}")
    return limits[0] if limits else None
