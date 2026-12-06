"""Read the concentration limit used by a fixture's assay."""

from __future__ import annotations

import re
from typing import Any

if __package__:
    from .dose_regimen import positive_number
else:
    from dose_regimen import positive_number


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
    limit, limit_unit = lloq or (None, "")
    if limit_unit and limit_unit.casefold() != unit.casefold():
        raise ValueError(f"Assay LLOQ unit {limit_unit!r} differs from concentration unit {unit!r}.")
    return limit


def is_censored_result(row: dict[str, Any]) -> bool:
    """Recognize result qualifiers, including PCSTAT from older fixture exports."""
    if str(row.get("PCSTAT") or row.get("pcstat") or "").strip().upper() == "BLQ":
        return True
    for key in ("BLQ", "CENS"):
        flag = str(row.get(key) or row.get(key.lower()) or "").strip().upper()
        if flag in {"Y", "TRUE"} or re.fullmatch(r"0*1(?:\.0*)?", flag):
            return True
    for key in ("PCORRES", "PCSTRESC"):
        result = str(row.get(key) or row.get(key.lower()) or "").strip().upper()
        if result in {"BLQ", "BQL"} or re.fullmatch(r"<\s*(?:L?LOQ|[+]?(?:[0-9]*\.[0-9]+|[0-9]+)(?:E[+-]?[0-9]+)?)", result):
            return True
    return False
