"""Units used for the fixture NCA inputs and comparisons."""

from __future__ import annotations

import math
import re
from decimal import Decimal
from typing import Any


def normalize_unit(unit: str) -> str:
    return unit.strip().lower().replace("µ", "u").replace("μ", "u").replace("mcg", "ug")


def concentration_multiplier(unit: str) -> float:
    """Numeric concentration units per mg/L."""
    scales = {
        "ng/ml": 1000.0, "ug/ml": 1.0, "mg/l": 1.0, "mg/ml": 0.001,
        "ug/l": 1000.0, "ng/l": 1e6, "g/l": 0.001, "g/ml": 1e-6,
    }
    key = normalize_unit(unit).replace(" ", "")
    if key not in scales:
        raise ValueError(f"Unsupported concentration unit {unit!r}")
    return scales[key]


def hours_per_unit(unit: str) -> float:
    token = normalize_unit(unit)
    if token in {"h", "hr", "hrs", "hour", "hours"}:
        return 1.0
    if token in {"min", "mins", "minute", "minutes"}:
        return 1 / 60
    if token in {"s", "sec", "secs", "second", "seconds"}:
        return 1 / 3600
    if token in {"d", "day", "days"}:
        return 24.0
    raise ValueError(f"Unsupported time unit {unit!r}")


def auc_multiplier(unit: str) -> float:
    """Numeric AUC units per mg*h/L; require one time and one mass/volume."""
    normalized = re.sub(r"[·⋅.]", "*", normalize_unit(unit))
    normalized = re.sub(r"\s*([*/])\s*", r"\1", normalized)
    normalized = re.sub(r"\s+", "*", normalized)
    for pattern in (
        r"(?P<mass>[a-z]+)\*(?P<time>[a-z]+)/(?P<vol>[a-z]+)",
        r"(?P<mass>[a-z]+)/(?P<vol>[a-z]+)\*(?P<time>[a-z]+)",
        r"(?P<time>[a-z]+)\*(?P<mass>[a-z]+)/(?P<vol>[a-z]+)",
    ):
        match = re.fullmatch(pattern, normalized)
        if match:
            parts = match.groupdict()
            try:
                return concentration_multiplier(f"{parts['mass']}/{parts['vol']}") / hours_per_unit(parts["time"])
            except ValueError:
                continue
    raise ValueError(f"Unsupported AUC unit {unit!r}")

def _finite_time(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _recorded_hours(value: Any, factor: float) -> float | None:
    number = _finite_time(value)
    if number is None or factor == 1:
        return number
    # Convert the recorded decimal before rounding to hours. A rounded binary
    # minutes-to-hours multiplier, for example, puts 111 min just before 1.85 h.
    decimal_time = Decimal(value.strip()) if isinstance(value, str) else Decimal(str(number))
    if factor in (1 / 60, 1 / 3600):
        return float(decimal_time / (60 if factor == 1 / 60 else 3600))
    return float(decimal_time * Decimal(str(factor)))


def simulation_time_hours(row: dict[str, Any], factor: float) -> float | None:
    times = [value for key in ("time", "TIME") if (value := row.get(key)) is not None
             and str(value).strip().upper() not in {"", "NA", "NAN", "NULL", "."}]
    recorded = _recorded_hours(times[0], factor) if times else None
    if len(times) == 2:
        alternate = _recorded_hours(times[1], factor)
        if recorded is None or alternate is None or not math.isclose(
            recorded, alternate, rel_tol=1e-9, abs_tol=1e-10,
        ):
            raise ValueError(f"Conflicting simulation time/TIME values: {times[0]!r} and {times[1]!r}")
    hours = _finite_time(row.get("TIME_H"))
    converted = recorded if recorded is not None else hours
    if hours is not None and converted is not None and not math.isclose(hours, converted, rel_tol=1e-9, abs_tol=1e-10):
        raise ValueError("TIME_H conflicts with the recorded time and TIME_UNIT")
    return converted


def simulation_time_scale(rows: list[dict[str, Any]]) -> float:
    keys = [k for k in rows[0] if k.upper() in {"TIME_UNIT", "TIMEU"}] if rows else []
    units = {str(row[k]).strip() for row in rows for k in keys if row.get(k)}
    scales = {hours_per_unit(unit) for unit in units}
    if len(scales) > 1:
        raise ValueError(f"Mixed time units in simulation CSV: {sorted(units)}")
    return next(iter(scales), 1.0)
