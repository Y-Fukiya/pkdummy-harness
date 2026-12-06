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
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, Literal


if __package__:
    from .assay import is_censored_result, is_missing_observation, is_not_done
    from .nca_units import simulation_time_hours, simulation_time_scale
    from .pc_timing import dose_phase
    from .simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id
else:
    from assay import is_censored_result, is_missing_observation, is_not_done
    from nca_units import simulation_time_hours, simulation_time_scale
    from pc_timing import dose_phase
    from simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id


Method = Literal["exact", "nearest", "linear", "log-linear"]
DISCRETE_FIELDS = {
    "STUDYID", "SUBJID", "USUBJID", "ID", "ARM", "SEX", "SEX_CHAR",
    "CMT", "ROW_ORDER", "EVID", "MDV", "PCMDV", "PCSTAT", "PCREASND", "CENS", "BLQ", "DOSE_PHASE", "TPTNUM",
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
    return field.upper() in {"CP", "IPRED", "IPRED_0PLUS", "DV", "CONC", "PCSTRESN", "PCORRES", "AVAL"}


def _time_col(fieldnames: Iterable[str]) -> str:
    fields = list(fieldnames)
    if "time" in fields:
        return "time"
    if "TIME" in fields:
        return "TIME"
    if "TIME_H" in fields:
        return "TIME_H"
    raise ValueError("Input CSV must contain a `time`, `TIME` or `TIME_H` column.")


def _default_tpt(time_h: float) -> str:
    if abs(time_h) < 1e-12:
        return "0 h"
    return f"{_format_float(time_h)} h"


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


def _find_exact(rows: list[dict[str, str]], time_col: str, target_time: float) -> dict[str, str] | None:
    closest = None
    closest_distance = 1e-9
    for row in rows:
        row_time = float(row[time_col])
        if row_time == target_time:
            return row
        distance = abs(row_time - target_time)
        if min(row_time, target_time) > 0 and distance <= closest_distance:
            if closest is None or distance < closest_distance:
                closest, closest_distance = row, distance
    return closest


def _find_nearest(
    rows: list[dict[str, str]],
    time_col: str,
    target_time: float,
    max_window_h: float | None,
) -> dict[str, str]:
    nearest = min(rows, key=lambda row: abs(float(row[time_col]) - target_time))
    distance = abs(float(nearest[time_col]) - target_time)
    if max_window_h is not None and distance > max_window_h:
        raise ValueError(
            f"No source row within {max_window_h:g} h of requested time {target_time:g} h."
        )
    return nearest


def _bracket_rows(
    rows: list[dict[str, str]],
    time_col: str,
    target_time: float,
) -> tuple[dict[str, str], dict[str, str]]:
    exact = _find_exact(rows, time_col, target_time)
    if exact is not None:
        return exact, exact

    before: dict[str, str] | None = None
    after: dict[str, str] | None = None
    for row in rows:
        row_time = float(row[time_col])
        if row_time < target_time:
            before = row
        elif row_time > target_time:
            after = row
            break
    if before is None or after is None:
        first = float(rows[0][time_col])
        last = float(rows[-1][time_col])
        raise ValueError(
            f"Requested time {target_time:g} h is outside available range {first:g}-{last:g} h."
        )
    return before, after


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
    right_limit = _to_float(lower.get("IPRED_0PLUS"))
    if lower_time == 0 < target_time < upper_time and right_limit is not None:
        # Start a post-bolus interpolation at the modelled right limit. The
        # actual predose DV stays on its own observed row.
        lower = {**lower, **{f: str(right_limit) for f in ("CP", "IPRED", "DV") if f in lower}}
    nearest = lower if abs(target_time - lower_time) <= abs(upper_time - target_time) else upper

    row: dict[str, str] = {}
    for field in fieldnames:
        if field == time_col:
            row[field] = _format_float(target_time)
            continue
        if field.upper() in DISCRETE_FIELDS:
            row[field] = nearest.get(field, "")
            continue
        is_concentration = _is_concentration_field(field)
        if is_concentration and lower is upper:
            row[field] = lower.get(field, "")
            continue
        lower_value = _to_float(lower.get(field))
        upper_value = _to_float(upper.get(field))
        if lower_value is not None and upper_value is not None:
            if method == "log-linear" and is_concentration and lower_value > 0 and upper_value > 0:
                interpolated = math.exp(math.log(lower_value) + ratio * (math.log(upper_value) - math.log(lower_value)))
            else:
                interpolated = lower_value + ratio * (upper_value - lower_value)
            row[field] = f"{interpolated:.12g}" if is_concentration else _format_float(interpolated)
        else:
            row[field] = nearest.get(field, "")

    if lower_time != target_time or upper_time != target_time:
        if "IPRED_0PLUS" in row:
            row["IPRED_0PLUS"] = ""
        if "DOSE_PHASE" in row:
            row["DOSE_PHASE"] = "POSTDOSE" if target_time > 0 else ""
    for evid_col in ("evid", "EVID"):
        if evid_col in row:
            row[evid_col] = "0"
    for amount_col in ("amt", "AMT", "rate", "RATE"):
        if amount_col in row:
            row[amount_col] = "0"
    return row


def _sample_one(
    rows: list[dict[str, str]],
    *,
    time_col: str,
    fieldnames: list[str],
    target_time: float,
    method: Method,
    nearest_window_h: float | None,
) -> dict[str, str]:
    if method == "exact":
        exact = _find_exact(rows, time_col, target_time)
        if exact is None:
            raise ValueError(f"No exact source row at requested time {target_time:g} h.")
        return _merge_row(
            lower=exact,
            upper=exact,
            target_time=target_time,
            time_col=time_col,
            fieldnames=fieldnames,
            method=method,
        )
    if method == "nearest":
        eligible = rows
        if target_time > 0 and rows[0].get("IPRED_0PLUS"):
            eligible = [row for row in rows if float(row[time_col]) > 0]
            if not eligible:
                raise ValueError("No postdose observation available for nearest sampling after the IV bolus.")
        nearest = _find_nearest(eligible, time_col, target_time, nearest_window_h)
        return _merge_row(
            lower=nearest,
            upper=nearest,
            target_time=target_time,
            time_col=time_col,
            fieldnames=fieldnames,
            method=method,
        )
    if method in {"linear", "log-linear"}:
        lower, upper = _bracket_rows(rows, time_col, target_time)
        return _merge_row(
            lower=lower,
            upper=upper,
            target_time=target_time,
            time_col=time_col,
            fieldnames=fieldnames,
            method=method,
        )
    raise ValueError(f"Unsupported sampling method: {method}")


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
    # Older analytical exports have a post-bolus C(0+) at time zero. Identify
    # that version by its generator schema and the source spec's bolus arms.
    old_analytic = {"SEX_CHAR", "ARM", "evid", "amt", "CP", "IPRED", "DV", "DOSE_MG"}
    if "DOSE_PHASE" not in fieldnames and old_analytic.issubset(fieldnames) and legacy_bolus_arms:
        fieldnames.append("DOSE_PHASE")
        for row in rows:
            if row["ARM"] in legacy_bolus_arms:
                row["DOSE_PHASE"] = "POSTDOSE"
    # Earlier mrgsolve exports include numeric event ordering even without
    # phase labels. Resolve an observed tie from that order, regardless of DV.
    if "DOSE_PHASE" not in fieldnames and {"ROW_ORDER", "V_I", "CL_I", "EVID"}.issubset(fieldnames):
        dose_order = {
            (simulation_subject_id(r), _to_float(r[time_col])): _to_float(r["ROW_ORDER"])
            for r in rows if simulation_event_id(r) == 1
        }
        fieldnames.append("DOSE_PHASE")
        for row in rows:
            tie = dose_order.get((simulation_subject_id(row), _to_float(row[time_col])))
            order = _to_float(row["ROW_ORDER"])
            if simulation_event_id(row) == 0 and tie is not None and order is not None and order != tie:
                row["DOSE_PHASE"] = "PREDOSE" if order < tie else "POSTDOSE"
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
        actual_times: set[str] = set()
        for point in sampling_schedule:
            target_time = _actual_time(point.nominal_time_h, jitter_min=jitter_min, rng=rng)
            actual_time = _format_float(target_time)
            if actual_time in actual_times:
                raise ValueError(
                    f"Duplicate actual sampling time {actual_time} h for subject {subject_id!r}. "
                    "Check the sampling times and the jitter setting."
                )
            actual_times.add(actual_time)
            sampled = _sample_one(
                subject_rows,
                time_col=time_col,
                fieldnames=fieldnames,
                target_time=target_time,
                method=method,
                nearest_window_h=nearest_window_h,
            )
            sampled["NOMTIME_H"] = _format_float(point.nominal_time_h)
            sampled["TIME_H"] = actual_time
            source_phase = dose_phase(sampled.get("DOSE_PHASE"))
            label = point.tpt
            label_phase = dose_phase(label)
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
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Clinical sample CSV written: {result.out_csv}")
    print(f"Subjects: {result.n_subjects}")
    print(f"Nominal timepoints: {result.n_timepoints}")
    print(f"Rows: {result.n_rows}")
    print(f"Method: {result.method}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
