"""Read the concentration limit used by a fixture's assay."""

from __future__ import annotations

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
