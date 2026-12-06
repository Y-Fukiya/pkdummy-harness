#!/usr/bin/env python3
"""Sample dense simulation output at clinical nominal time points.

This is a post-processing tool for workflow dummy data. It does not change the
model or PK parameters. It takes a dense `raw/sim_full.csv` and writes a sparse
CSV with one observation per subject per requested nominal sampling time.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from typing import Iterable, Literal


if __package__:
    from .cli_output import print_cli_message
    from .assay import bolus_right_limit_unit, converted_concentration, is_censored_result, is_missing_observation, is_not_done, measurement_text, pc_result_unit
    from .nca_units import simulation_time_hours, simulation_time_scale
    from .pc_timing import dose_phase
    from .simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id
else:
    from cli_output import print_cli_message
    from assay import bolus_right_limit_unit, converted_concentration, is_censored_result, is_missing_observation, is_not_done, measurement_text, pc_result_unit
    from nca_units import simulation_time_hours, simulation_time_scale
    from pc_timing import dose_phase
    from simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id


Method = Literal["exact", "nearest", "linear", "log-linear"]
ResetOrders = dict[float, list[float | None]]
DISCRETE_FIELDS = {
    "STUDYID", "SUBJID", "USUBJID", "ID", "ARM", "SEX", "SEX_CHAR",
    "CMT", "ROW_ORDER", "EVID", "MDV", "PCMDV", "PCSTAT", "PCREASND", "CENS", "BLQ", "DOSE_PHASE", "TPTNUM",
    "PCLLOQ", "LLOQ", "LIMIT",
}


@dataclass(frozen=True)
class SchedulePoint:
    nominal_time_h: float
    tpt: str
    tptnum: Decimal | int


@dataclass(frozen=True)
class SamplingResult:
    out_csv: Path
    n_subjects: int
    n_timepoints: int
    n_rows: int
    method: str


def _to_float(value: object) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_float(value: float) -> str:
    if abs(value) < 1e-12:
        value = 0.0
    return f"{value:.12g}"


def _is_concentration_field(field: str) -> bool:
    return field.upper() in {"CP", "IPRED", "IPRED_0PLUS", "DV", "CONC", "PCSTRESN", "PCSTRESC", "PCORRES", "AVAL"}


def _time_col(fieldnames: Iterable[str]) -> str:
    fields = list(fieldnames)
    if "time" in fields:
        return "time"
    if "TIME" in fields:
        return "TIME"
    if "TIME_H" in fields:
        return "TIME_H"
    raise ValueError("Input CSV must contain a `time`, `TIME` or `TIME_H` column.")


def _format_hours(time_h: float) -> str:
    return "0" if time_h == 0 else measurement_text(time_h)


def _default_tpt(time_h: float) -> str:
    return f"{_format_hours(time_h)} h"


def validate_sampling_times(times_h: list[float]) -> None:
    if not times_h:
        raise ValueError("At least one sampling time is required.")
    seen: set[float] = set()
    for time in times_h:
        if isinstance(time, bool) or not isinstance(time, (int, float)) or not math.isfinite(time) or time < 0:
            raise ValueError(f"Sampling times must be finite non-negative numbers in hours. Got {time!r}.")
        if time in seen:
            raise ValueError(f"Duplicate nominal sampling time {time:g} h.")
        seen.add(time)


def validate_sampling_options(jitter_min: float, nearest_window_h: float | None) -> None:
    for name, value in (("jitter_min", jitter_min), ("nearest_window_h", nearest_window_h)):
        if name == "nearest_window_h" and value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative number.")


def schedule_from_times(times_h: list[float]) -> list[SchedulePoint]:
    validate_sampling_times(times_h)
    return [
        SchedulePoint(nominal_time_h=t, tpt=_default_tpt(t), tptnum=i)
        for i, t in enumerate(sorted(times_h), start=1)
    ]


def parse_times(value: str) -> list[float]:
    try:
        times = [float(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise ValueError(f"Could not parse --times value {value!r}; expected comma-separated hours.") from exc
    validate_sampling_times(times)
    return times


def load_schedule_csv(path: Path) -> list[SchedulePoint]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"Schedule CSV is empty: {path}")
        if "NOMTIME_H" not in reader.fieldnames:
            raise ValueError("Schedule CSV must contain NOMTIME_H.")
        points: list[SchedulePoint] = []
        times: set[float] = set()
        numbers: set[Decimal] = set()
        for i, row in enumerate(reader, start=1):
            nominal = _to_float(row.get("NOMTIME_H"))
            if nominal is None or not math.isfinite(nominal) or nominal < 0:
                raise ValueError(f"Schedule row {i} has invalid NOMTIME_H: {row.get('NOMTIME_H')!r}")
            tpt = (row.get("TPT") or _default_tpt(nominal)).strip()
            tptnum_raw = row.get("TPTNUM")
            try:
                tptnum = Decimal(tptnum_raw) if tptnum_raw not in (None, "") else Decimal(i)
            except InvalidOperation as exc:
                raise ValueError(f"Schedule row {i} has invalid TPTNUM: {tptnum_raw!r}") from exc
            if not tptnum.is_finite():
                raise ValueError(f"Schedule row {i} has invalid TPTNUM: {tptnum_raw!r}")
            if nominal in times:
                raise ValueError(f"Schedule row {i} has duplicate NOMTIME_H: {nominal}")
            if tptnum in numbers:
                raise ValueError(f"Schedule row {i} has duplicate TPTNUM: {tptnum}")
            times.add(nominal)
            numbers.add(tptnum)
            points.append(SchedulePoint(nominal_time_h=nominal, tpt=tpt, tptnum=tptnum))
    if not points:
        raise ValueError(f"Schedule CSV has no rows: {path}")
    return sorted(points, key=lambda p: (p.nominal_time_h, p.tptnum))


def _read_sim_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"Input CSV is empty: {path}")
        return list(reader.fieldnames), list(reader)


def _group_observations(
    rows: list[dict[str, str]],
    *,
    time_col: str,
) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for subject_id, _, row in simulation_observations(rows, 1.0):
        grouped.setdefault(subject_id, []).append(row)
    for subject_rows in grouped.values():
        subject_rows.sort(key=lambda r: float(r[time_col]))
    if not grouped:
        raise ValueError("Input CSV contains no observation rows with usable ID and time.")
    return grouped


def _find_exact(
    rows: list[dict[str, str]], time_col: str, target_time: float, doses: list[float], requested_phase: str,
) -> dict[str, str] | None:
    closest = None
    closest_distance = 1e-9
    for row in rows:
        row_time = float(row[time_col])
        if row_time == target_time:
            return row
        distance = abs(row_time - target_time)
        if min(row_time, target_time) > 0 and distance <= closest_distance:
            if _crosses_dose(row_time, row.get("DOSE_PHASE", ""), target_time, requested_phase, doses):
                continue
            if closest is None or distance < closest_distance:
                closest, closest_distance = row, distance
    return closest


def _crosses_dose(
    from_h: float, from_phase: str, to_h: float, to_phase: str, doses: list[float],
) -> bool:
    if from_h == to_h:
        return False
    if from_h > to_h:
        from_h, to_h = to_h, from_h
        from_phase, to_phase = to_phase, from_phase
    # A dose at the earlier endpoint intervenes only when that collection is
    # pre-dose. A dose at the later endpoint intervenes when it is post-dose.
    first = bisect_left(doses, from_h) if from_phase == "PREDOSE" else bisect_right(doses, from_h)
    stop = bisect_right(doses, to_h) if to_phase == "POSTDOSE" else bisect_left(doses, to_h)
    return first < stop


def _collection_phase(time: float, phase: str, reference: float | None) -> str:
    if reference is None or time == reference:
        return phase
    return "PREDOSE" if time < reference else "POSTDOSE"


def _with_collection_phase(row: dict[str, str], phase: str) -> dict[str, str]:
    reported = dose_phase(row.get("PCTPT"))
    if not phase or (phase == row.get("DOSE_PHASE") and (not reported or reported == phase)):
        return row
    result = {**row, "DOSE_PHASE": phase}
    if reported and reported != phase:
        result["PCTPT"] = "Pre-dose" if phase == "PREDOSE" else "Post-dose"
    return result


def _find_nearest(
    rows: list[dict[str, str]], time_col: str, target_time: float, max_window_h: float | None,
    requested_phase: str, doses: list[float], nominal_dose: float | None,
) -> dict[str, str]:
    best = None
    best_key = (True, math.inf)
    for row in rows:
        source_time = float(row[time_col])
        distance = abs(source_time - target_time)
        if max_window_h is not None and distance > max_window_h:
            continue
        phase = row.get("DOSE_PHASE", "")
        collection_phase = _collection_phase(source_time, phase, nominal_dose)
        if nominal_dose is not None and source_time != nominal_dose:
            # An interval sample is post-dose relative to its preceding dose and
            # pre-dose relative to its following dose. At the dose itself the
            # explicitly recorded ordering, including an unknown order, applies.
            if phase == "POSTDOSE" and not bisect_right(doses, source_time):
                continue
            if phase == "PREDOSE" and bisect_left(doses, source_time) == len(doses):
                continue
        if requested_phase and collection_phase in {"PREDOSE", "POSTDOSE"} and collection_phase != requested_phase:
            continue
        if _crosses_dose(source_time, phase, target_time, requested_phase, doses):
            continue
        # An unlabelled exact observation stays eligible. For off-grid
        # candidates prefer one explicitly on the requested side of the dose.
        key = (bool(distance and requested_phase and collection_phase != requested_phase), distance)
        if key < best_key:
            best_key, best = key, row
    if best is None:
        window = f" within {max_window_h:g} h" if max_window_h is not None else ""
        raise ValueError(f"No compatible source row{window} for nearest sampling at {target_time:g} h.")
    if nominal_dose is not None:
        phase = requested_phase or _collection_phase(float(best[time_col]), best.get("DOSE_PHASE", ""), nominal_dose)
        return _with_collection_phase(best, phase)
    return best


def _bracket_rows(
    rows: list[dict[str, str]],
    time_col: str,
    target_time: float,
    requested_phase: str,
    doses: list[float],
    nominal_dose: float | None,
    continuous_times: set[float],
) -> tuple[dict[str, str], dict[str, str]]:
    exact = _find_exact(rows, time_col, target_time, doses, requested_phase)
    if exact is not None:
        return exact, exact

    before: dict[str, str] | None = None
    after: dict[str, str] | None = None
    for row in rows:
        row_time = float(row[time_col])
        phase = row.get("DOSE_PHASE", "")
        if row_time in doses:
            # Continuous central concentrations can use either endpoint side.
            # A bolus needs its observed side or a documented right limit.
            right_limit = row_time == 0 < target_time and _to_float(row.get("IPRED_0PLUS")) is not None
            if row_time in continuous_times or right_limit:
                phase = ""
        side = _collection_phase(row_time, phase, nominal_dose)
        if requested_phase and side in {"PREDOSE", "POSTDOSE"} and side != requested_phase:
            continue
        if _crosses_dose(row_time, phase, target_time, requested_phase, doses):
            continue
        if row_time < target_time:
            before = row
        elif row_time > target_time:
            after = row
            break
    if before is None or after is None:
        first, last = float(rows[0][time_col]), float(rows[-1][time_col])
        if not first <= target_time <= last:
            raise ValueError(f"Requested time {target_time:g} h is outside available range {first:g}-{last:g} h.")
        raise ValueError(f"No observations bracket {target_time:g} h on the same side of the dose.")
    if bisect_right(doses, float(before[time_col])) < bisect_left(doses, float(after[time_col])):
        raise ValueError(f"Cannot interpolate across a dosing event at the requested time {target_time:g} h.")
    return before, after


def _concentration_endpoints(
    field: str, lower: dict[str, str], upper: dict[str, str], nearest: dict[str, str],
    right_limit: float | None, limit_unit: str,
) -> tuple[float, float] | None:
    if field.upper() == "IPRED_0PLUS":
        return None  # The right limit applies at the bolus itself.
    left = _to_float(lower.get(field))
    right = _to_float(upper.get(field))
    use_limit = right_limit is not None and (
        field.upper() in {"CP", "IPRED"} or (left is not None and math.isfinite(left))
    )
    if use_limit:
        # A modelled right limit cannot supply an absent measured baseline.
        left = right_limit
    if left is None or right is None or not math.isfinite(left) or not math.isfinite(right):
        return None

    lower_unit = pc_result_unit(lower, field.upper())
    upper_unit = pc_result_unit(upper, field.upper())
    output_unit = lower_unit if nearest is lower else upper_unit
    source_unit = limit_unit if use_limit else lower_unit
    if bool(source_unit) != bool(upper_unit) or bool(source_unit) != bool(output_unit):
        raise ValueError(f"Cannot interpolate {field} with a missing concentration unit at one endpoint.")
    if source_unit != output_unit:
        left = converted_concentration(left, source_unit, output_unit)
    if upper_unit != output_unit:
        right = converted_concentration(right, upper_unit, output_unit)
    return left, right


def _merge_row(
    *,
    lower: dict[str, str],
    upper: dict[str, str],
    target_time: float,
    time_col: str,
    fieldnames: list[str],
    method: Method,
) -> dict[str, str]:
    lower_time = float(lower[time_col])
    upper_time = float(upper[time_col])
    if lower is upper:
        ratio = 0.0
    else:
        for endpoint in (lower, upper):
            if is_missing_observation(endpoint) or is_censored_result(endpoint):
                raise ValueError(
                    f"Cannot interpolate at {target_time:g} h across a missing or censored observation "
                    f"at {float(endpoint[time_col]):g} h."
                )
        ratio = (target_time - lower_time) / (upper_time - lower_time)
    right_limit = _to_float(lower.get("IPRED_0PLUS")) if lower_time == 0 < target_time < upper_time else None
    limit_unit = bolus_right_limit_unit(lower) if right_limit is not None else ""
    nearest = lower if abs(target_time - lower_time) <= abs(upper_time - target_time) else upper

    row: dict[str, str] = {}
    for field in fieldnames:
        if field in {"time", "TIME", "TIME_H"}:
            row[field] = _format_hours(target_time)
            continue
        if field.upper() in DISCRETE_FIELDS:
            row[field] = nearest.get(field, "")
            continue
        is_concentration = _is_concentration_field(field)
        if is_concentration and lower is upper:
            row[field] = lower.get(field, "")
            continue
        if is_concentration:
            values = _concentration_endpoints(field, lower, upper, nearest, right_limit, limit_unit)
            if values is None:
                row[field] = ""
                continue
            lower_value, upper_value = values
        else:
            lower_value = _to_float(lower.get(field))
            upper_value = _to_float(upper.get(field))
        if lower_value is not None and upper_value is not None:
            if method == "log-linear" and is_concentration and lower_value > 0 and upper_value > 0:
                # Round once, after interpolation. Intermediate rounding can cross an assay limit.
                with localcontext() as context:
                    context.prec = 50
                    start = Decimal(str(lower_time))
                    weight = (Decimal(str(target_time)) - start) / (Decimal(str(upper_time)) - start)
                    left_log = Decimal(str(lower_value)).ln()
                    right_log = Decimal(str(upper_value)).ln()
                    interpolated = float((left_log + weight * (right_log - left_log)).exp())
                # Floating-point interpolation must stay within its measured endpoints.
                lower_bound, upper_bound = sorted((lower_value, upper_value))
                interpolated = min(upper_bound, max(lower_bound, interpolated))
            else:
                interpolated = lower_value + ratio * (upper_value - lower_value)
            row[field] = measurement_text(interpolated) if is_concentration else _format_float(interpolated)
        else:
            row[field] = nearest.get(field, "")

    if lower_time != target_time or upper_time != target_time:
        if "IPRED_0PLUS" in row:
            row["IPRED_0PLUS"] = ""
        if lower is not upper and "DOSE_PHASE" in row:
            if lower.get("DOSE_PHASE") == upper.get("DOSE_PHASE") and dose_phase(lower.get("DOSE_PHASE")):
                row["DOSE_PHASE"] = lower["DOSE_PHASE"]
            else:
                row["DOSE_PHASE"] = "POSTDOSE" if target_time > 0 else ""
    if lower is upper and lower.get("DOSE_PHASE"):
        row["DOSE_PHASE"] = lower["DOSE_PHASE"]
    for evid_col in ("evid", "EVID"):
        if evid_col in row:
            row[evid_col] = "0"
    for amount_col in ("amt", "AMT", "rate", "RATE"):
        if amount_col in row:
            row[amount_col] = "0"
    return row


def _reset_interval_rows(
    rows: list[dict[str, str]], time_col: str, target_time: float, resets: ResetOrders, method: Method,
) -> list[dict[str, str]]:
    """Keep observations in the same state interval after an EVID=3 reset."""
    lower = max((time for time in resets if time <= target_time), default=-math.inf)
    upper = min((time for time in resets if time >= target_time), default=math.inf)
    eligible = []
    for row in rows:
        time = float(row[time_col])
        if time == target_time or lower < time < upper:
            eligible.append(row)
        elif time in (lower, upper):
            # Pre/post-dose labels do not order a collection against a pure reset.
            order = _to_float(row.get("ROW_ORDER"))
            if order is None or not math.isfinite(order):
                continue
            orders = resets[time]
            if time < target_time and all(reset is not None and order > reset for reset in orders):
                eligible.append(row)
            elif time > target_time and all(reset is not None and order < reset for reset in orders):
                eligible.append(row)
    if not eligible:
        raise ValueError(f"No observation available in the same reset interval at {target_time:g} h.")
    if method in {"linear", "log-linear"} and float(rows[0][time_col]) <= target_time <= float(rows[-1][time_col]):
        if not float(eligible[0][time_col]) <= target_time <= float(eligible[-1][time_col]):
            raise ValueError(f"No observations bracket {target_time:g} h in the same reset interval.")
    return eligible


def _sample_one(
    rows: list[dict[str, str]],
    *,
    time_col: str,
    fieldnames: list[str],
    target_time: float,
    method: Method,
    nearest_window_h: float | None,
    requested_phase: str,
    doses: list[float],
    nominal_dose: float | None,
    continuous_times: set[float],
    unordered_events: set[float],
) -> dict[str, str]:
    if unordered_events:
        # An observation tied to a reset+dose or several boluses has an unknown side when
        # neither the source label nor event order resolves it. Keep the timed
        # result itself. Only a modelled 0+ limit may anchor later interpolation.
        eligible = []
        for row in rows:
            source = float(row[time_col])
            if source in unordered_events and source != target_time:
                right_limit = _to_float(row.get("IPRED_0PLUS"))
                if not (method in {"linear", "log-linear"} and source == 0 < target_time
                        and right_limit is not None and math.isfinite(right_limit) and right_limit >= 0):
                    continue
            eligible.append(row)
        if not eligible:
            raise ValueError(f"No eligible source observation at {target_time:g} h; dosing event order is unknown.")
        if method in {"linear", "log-linear"} and float(rows[0][time_col]) <= target_time <= float(rows[-1][time_col]):
            if not float(eligible[0][time_col]) <= target_time <= float(eligible[-1][time_col]):
                raise ValueError(f"Cannot bracket {target_time:g} h because the coincident observation has unknown event order.")
        rows = eligible
    if nominal_dose is not None and requested_phase and _crosses_dose(nominal_dose, requested_phase, target_time, "", doses):
        raise ValueError(f"Actual sampling time {target_time:g} h crosses the requested {requested_phase} dose at {nominal_dose:g} h.")
    if method == "exact":
        observed = _find_exact(rows, time_col, target_time, doses, requested_phase)
        if observed is None:
            raise ValueError(f"No exact source row at requested time {target_time:g} h.")
        lower = upper = observed
    elif method == "nearest":
        eligible = rows
        if target_time > 0 and rows[0].get("IPRED_0PLUS"):
            eligible = [row for row in rows if float(row[time_col]) > 0]
            if not eligible:
                raise ValueError("No postdose observation available for nearest sampling after the IV bolus.")
        lower = upper = _find_nearest(eligible, time_col, target_time, nearest_window_h, requested_phase, doses, nominal_dose)
    elif method in {"linear", "log-linear"}:
        lower, upper = _bracket_rows(rows, time_col, target_time, requested_phase, doses, nominal_dose, continuous_times)
    else:
        raise ValueError(f"Unsupported sampling method: {method}")

    sampled = _merge_row(lower=lower, upper=upper, target_time=target_time, time_col=time_col,
                        fieldnames=fieldnames, method=method)
    if method == "nearest":
        return sampled  # The selected source was already referenced to the dose.
    if lower is upper:
        phase = _collection_phase(float(lower[time_col]), sampled.get("DOSE_PHASE", ""), nominal_dose)
    else:
        phase = requested_phase or _collection_phase(target_time, sampled.get("DOSE_PHASE", ""), nominal_dose)
    return _with_collection_phase(sampled, phase)


def _actual_time(
    nominal_time_h: float,
    *,
    jitter_min: float,
    rng: random.Random,
) -> float:
    if jitter_min <= 0 or abs(nominal_time_h) < 1e-12:
        return nominal_time_h
    jitter_h = rng.uniform(-jitter_min / 60.0, jitter_min / 60.0)
    return max(0.0, nominal_time_h + jitter_h)


def _observed_route(row: dict[str, str]) -> str:
    route = (row.get("ROUTE") or "").strip() or (row.get("EXROUTE") or "").strip()
    return route.upper().replace("_", " ")


def _continuous_at_dose(
    row: dict[str, str], events: list[tuple[str, float | None]], regimen_route: str, infusion_arms: set[str],
) -> bool:
    routes = {route for route, _ in events if route}
    if observation_route := _observed_route(row):
        routes.add(observation_route)
    infusing = bool(events) and all(rate is not None and rate > 0 for _, rate in events)
    if not routes:
        if infusing:
            return True
        # A generic IV specification can contain arms with different administration durations.
        routes = {"IV" if regimen_route == "IV INFUSION" else regimen_route}
    continuous_routes = {
        "PO", "ORAL", "SL", "SUBLINGUAL", "SC", "SUBCUTANEOUS", "IM", "INTRAMUSCULAR",
        "IV INFUSION", "INTRAVENOUS INFUSION",
    }
    known_infusion_arm = row.get("ARM") in infusion_arms and all(rate is None or rate > 0 for _, rate in events)
    if infusing or known_infusion_arm:
        continuous_routes.update({"", "IV", "INTRAVENOUS"})
    return routes <= continuous_routes


def _prepare_dose_phases(
    rows: list[dict[str, str]], fieldnames: list[str], time_col: str, legacy_bolus_arms: set[str] | None,
    infusion_arms: set[str], regimen_route: str,
) -> tuple[dict[str, list[float]], dict[str, set[float]], dict[str, set[float]], dict[str, ResetOrders]]:
    doses: dict[str, set[float]] = defaultdict(set)
    state_resets: dict[str, ResetOrders] = defaultdict(dict)
    tied_orders: dict[tuple[str, float], list[float]] = defaultdict(list)
    events: dict[tuple[str, float], list[tuple[str, float | None]]] = defaultdict(list)
    continuous_times: dict[str, set[float]] = defaultdict(set)
    resets: set[tuple[str, float]] = set()
    unordered_events: dict[str, set[float]] = defaultdict(set)
    for row in rows:
        event = simulation_event_id(row)
        if event in {1, 3, 4}:
            subject = simulation_subject_id(row)
            time = _to_float(row[time_col])
            if subject and time is not None and math.isfinite(time):
                if event in {3, 4}:
                    resets.add((subject, time))
                order = _to_float(row.get("ROW_ORDER"))
                if order is not None and not math.isfinite(order):
                    order = None
                if event == 3:
                    state_resets[subject].setdefault(time, []).append(order)
                    continue
                doses[subject].add(time)
                events[subject, time].append((_observed_route(row), _to_float(row.get("RATE") or row.get("rate"))))
                if order is not None:
                    tied_orders[subject, time].append(order)

    # Earlier analytical IV bolus exports contain post-bolus C(0+) at zero.
    legacy_fields = {"SEX_CHAR", "ARM", "evid", "amt", "CP", "IPRED", "DV", "DOSE_MG"}
    old_analytic = "DOSE_PHASE" not in fieldnames and legacy_fields.issubset(fieldnames)
    has_phase = "DOSE_PHASE" in fieldnames
    for row in rows:
        if simulation_event_id(row) != 0:
            continue
        subject = simulation_subject_id(row)
        time = _to_float(row[time_col])
        if not subject or time is None:
            continue
        if (time == 0 or time in doses.get(subject, set())) and (subject, time) not in resets:
            if _continuous_at_dose(row, events.get((subject, time), []), regimen_route, infusion_arms):
                continuous_times[subject].add(time)
        explicit = {dose_phase(row.get(field)) for field in ("DOSE_PHASE", "TPT", "PCTPT")} - {""}
        order = _to_float(row.get("ROW_ORDER"))
        dose_orders = tied_orders.get((subject, time))
        administrations = events.get((subject, time), [])
        order_conflict = False
        if dose_orders and order is not None and math.isfinite(order):
            first, last = min(dose_orders), max(dose_orders)
            order_conflict = ("PREDOSE" in explicit and order > first) or ("POSTDOSE" in explicit and order < last)
            # An order inferred for the entire tied group needs every administration.
            if len(dose_orders) == len(administrations):
                if order < first:
                    explicit.add("PREDOSE")
                elif order > last:
                    explicit.add("POSTDOSE")
        if len(explicit) > 1 or order_conflict:
            raise ValueError(f"Conflicting pre/post-dose source labels or event order for subject {subject!r} at {time:g} h.")
        phase = next(iter(explicit), "")
        discontinuous_group = len(administrations) > 1 and time not in continuous_times.get(subject, ())
        if not phase and ((subject, time) in resets or discontinuous_group):
            if administrations:
                unordered_events[subject].add(time)
        elif not phase and old_analytic and legacy_bolus_arms and row["ARM"] in legacy_bolus_arms:
            phase = "POSTDOSE"
        if phase:
            row["DOSE_PHASE"] = phase
            has_phase = True
    if has_phase and "DOSE_PHASE" not in fieldnames:
        fieldnames.append("DOSE_PHASE")
    return {subject: sorted(times) for subject, times in doses.items()}, continuous_times, unordered_events, state_resets


def sample_clinical_timepoints(
    sim_csv: Path | str,
    out_csv: Path | str,
    *,
    times_h: list[float] | None = None,
    schedule: list[SchedulePoint] | None = None,
    method: Method = "linear",
    nearest_window_h: float | None = None,
    jitter_min: float = 0.0,
    seed: int = 20260217,
    predose_mdv1: bool = False,
    legacy_bolus_arms: set[str] | None = None,
    infusion_arms: set[str] | None = None,
    regimen_route: str = "",
) -> SamplingResult:
    sim_path = Path(sim_csv)
    out_path = Path(out_csv)
    validate_sampling_options(jitter_min, nearest_window_h)
    if schedule is None:
        sampling_schedule = schedule_from_times(times_h or [])
    else:
        if times_h is not None:
            raise ValueError("Choose either times_h or schedule.")
        validate_sampling_times([point.nominal_time_h for point in schedule])
        sampling_schedule = schedule
    fieldnames, rows = _read_sim_csv(sim_path)
    time_col = _time_col(fieldnames)
    if not {"ID", "id", "USUBJID"}.intersection(fieldnames):
        raise ValueError("Input CSV must contain an `ID`, `id`, or `USUBJID` column.")
    unit_columns = [key for key in fieldnames if key.upper() in {"TIME_UNIT", "TIMEU"}]
    scale = simulation_time_scale(rows)
    if unit_columns or "TIME_H" in fieldnames or {"time", "TIME"}.issubset(fieldnames):
        time_columns = [key for key in ("time", "TIME", "TIME_H") if key in fieldnames]
        for row in rows:
            hours = simulation_time_hours(row, scale)
            for key in time_columns:
                row[key] = "" if hours is None else str(hours)
            for key in unit_columns:
                row[key] = "h"
    doses_by_subject, continuous_by_subject, unordered_by_subject, state_resets = _prepare_dose_phases(
        rows, fieldnames, time_col, legacy_bolus_arms, infusion_arms or set(), regimen_route.strip().upper().replace("_", " "),
    )
    grouped = _group_observations(rows, time_col=time_col)

    rng = random.Random(seed)
    extra_fields = ["NOMTIME_H", "TIME_H", "TPT", "TPTNUM", "SAMPLE_METHOD"]
    mdv_fields = [key for key in fieldnames if key.upper() == "MDV"]
    if not mdv_fields and (predose_mdv1 or any(key.upper() in {"PCMDV", "PCSTAT"} for key in fieldnames)):
        mdv_fields = ["MDV"]
        extra_fields.append("MDV")
    out_fields = list(fieldnames) + [field for field in extra_fields if field not in fieldnames]

    out_rows: list[dict[str, str]] = []
    # Numeric-looking subject IDs sort before longer text IDs while keeping stable lexical order.
    for subject_id in sorted(grouped, key=lambda v: (len(v), v)):
        subject_rows = grouped[subject_id]
        recorded_doses = doses_by_subject.get(subject_id, [])
        doses = recorded_doses
        # With no event rows, a declared collection at the single-dose origin
        # still identifies the zero-hour boundary for nearest sampling.
        if not doses and 0 not in state_resets.get(subject_id, {}) and any(
            float(row[time_col]) == 0 and dose_phase(row.get("DOSE_PHASE")) for row in subject_rows
        ):
            doses = [0.0]
        actual_times: set[str] = set()
        for point in sampling_schedule:
            target_time = _actual_time(point.nominal_time_h, jitter_min=jitter_min, rng=rng)
            actual_time = _format_hours(target_time)
            if actual_time in actual_times:
                raise ValueError(
                    f"Duplicate actual sampling time {actual_time} h for subject {subject_id!r}. "
                    "Check the sampling times and the jitter setting."
                )
            actual_times.add(actual_time)
            label_phase = dose_phase(point.tpt)
            reference = next((time for time in (point.nominal_time_h, target_time) if time in recorded_doses), None)
            candidates = subject_rows
            if subject_id in state_resets:
                candidates = _reset_interval_rows(subject_rows, time_col, target_time, state_resets[subject_id], method)
            sampled = _sample_one(
                candidates,
                time_col=time_col,
                fieldnames=fieldnames,
                target_time=target_time,
                method=method,
                nearest_window_h=nearest_window_h,
                requested_phase=label_phase,
                doses=doses,
                nominal_dose=reference,
                continuous_times=continuous_by_subject.get(subject_id, set()),
                unordered_events=unordered_by_subject.get(subject_id, set()),
            )
            sampled["NOMTIME_H"] = _format_hours(point.nominal_time_h)
            sampled["TIME_H"] = actual_time
            source_phase = dose_phase(sampled.get("DOSE_PHASE"))
            label = point.tpt
            if label_phase and source_phase and label_phase != source_phase:
                raise ValueError(f"Schedule label {label!r} conflicts with DOSE_PHASE={source_phase} at {target_time:g} h")
            phase = source_phase or label_phase
            if phase and "DOSE_PHASE" in sampled:
                sampled["DOSE_PHASE"] = phase
            if target_time == 0 and label == "0 h":
                if phase == "PREDOSE" or (not phase and predose_mdv1):
                    label = "Pre-dose"
                elif phase == "POSTDOSE":
                    label = "Post-dose"
            sampled["TPT"] = label
            sampled["TPTNUM"] = str(point.tptnum)
            sampled["SAMPLE_METHOD"] = method
            missing = is_missing_observation(sampled)
            if missing:
                not_done = is_not_done(sampled)
                predose = (phase or dose_phase(label)) == "PREDOSE"
                for field, value in sampled.items():
                    if field.upper() in {"DV", "CONC", "AVAL", "PCSTRESN", "PCSTRESC", "PCORRES"}:
                        number = _to_float(value)
                        if not_done or (number is not None and not (predose and number == 0)):
                            sampled[field] = ""
            if missing or (predose_mdv1 and point.nominal_time_h == 0 and phase != "POSTDOSE"):
                for field in mdv_fields:
                    sampled[field] = "1"
            out_rows.append(sampled)

    if "DOSE_PHASE" not in out_fields and any("DOSE_PHASE" in row for row in out_rows):
        out_fields.append("DOSE_PHASE")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(out_rows)

    return SamplingResult(
        out_csv=out_path,
        n_subjects=len(grouped),
        n_timepoints=len(sampling_schedule),
        n_rows=len(out_rows),
        method=method,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sim_csv", help="Dense raw/sim_full.csv from a simulation run.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--times", help="Comma-separated nominal sampling times in hours, e.g. 0,0.5,1,2,4,8,12,24.")
    group.add_argument("--schedule-csv", help="CSV with NOMTIME_H and optional TPT/TPTNUM columns.")
    parser.add_argument("--out", required=True, help="Output sparse clinical-sampling CSV.")
    parser.add_argument("--method", choices=["exact", "nearest", "linear", "log-linear"], default="linear")
    parser.add_argument("--nearest-window-h", type=float, default=None, help="Maximum allowed distance for --method nearest.")
    parser.add_argument("--jitter-min", type=float, default=0.0, help="Uniform actual-time jitter in +/- minutes.")
    parser.add_argument("--seed", type=int, default=20260217, help="Random seed for actual-time jitter.")
    parser.add_argument("--predose-mdv1", action="store_true", help="Mark nominal predose samples as MDV=1 while keeping the row for stress fixtures.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    try:
        schedule = load_schedule_csv(Path(args.schedule_csv)) if args.schedule_csv else None
        times = parse_times(args.times) if args.times else None
        result = sample_clinical_timepoints(
            args.sim_csv,
            args.out,
            times_h=times,
            schedule=schedule,
            method=args.method,
            nearest_window_h=args.nearest_window_h,
            jitter_min=args.jitter_min,
            seed=args.seed,
            predose_mdv1=args.predose_mdv1,
        )
    except Exception as exc:
        print_cli_message(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print_cli_message(f"Clinical sample CSV written: {result.out_csv}")
    print_cli_message(f"Subjects: {result.n_subjects}")
    print_cli_message(f"Nominal timepoints: {result.n_timepoints}")
    print_cli_message(f"Rows: {result.n_rows}")
    print_cli_message(f"Method: {result.method}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
