#!/usr/bin/env python3
"""Create trough and steady-state partial-NCA fixture outputs.

This adapter is intentionally small and deterministic.  It consumes the sparse
clinical sample fixture plus the repeated-dose reference time and does not
claim to be a submission-ready NCA engine.
"""

from __future__ import annotations

import argparse
import csv
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

import yaml

try:
    from assay import converted_concentration, is_censored_result, is_missing_observation, is_not_done, measurement_text, pc_limit
    from export_fixture_context import CONTEXT_FIELDS, attach_context, inherit_fixture_context, validate_context
    from nca_units import concentration_multiplier
except ModuleNotFoundError:
    from tools.assay import converted_concentration, is_censored_result, is_missing_observation, is_not_done, measurement_text, pc_limit
    from tools.export_fixture_context import CONTEXT_FIELDS, attach_context, inherit_fixture_context, validate_context
    from tools.nca_units import concentration_multiplier


TIME_TOLERANCE_H = 1e-9


@dataclass(frozen=True)
class RepeatedNcaResult:
    out_dir: Path
    status: str
    files: dict[str, Path]
    counts: dict[str, int]
    warnings: list[str]


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV is empty: {path}")
        return list(reader.fieldnames), list(reader)


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _format_value(field, row.get(field, "")) for field in fieldnames})


def _write_yaml(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(obj, handle, sort_keys=False, allow_unicode=True)


def _to_float(value: object) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_number(value: float, digits: int = 12) -> str:
    return "0" if value == 0 else f"{value:.{digits}g}"


def _format_value(field: str, value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if (
            field in {"DV", "IPRED", "CMAX_SS", "CMIN_SS", "CPREDOSE_SS", "CTROUGH_SS", "TMAX_SS_H"}
            or field.startswith(("DV_TROUGH_", "IPRED_TROUGH_"))
        ):
            return measurement_text(value)
        return _format_number(value)
    return str(value)


def _norm(value: object) -> str:
    return str(value or "").strip()


def _time_key(value: float) -> str:
    return _format_number(value)


def _groups(rows: Iterable[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        usubjid = _norm(row.get("USUBJID"))
        if usubjid:
            grouped.setdefault(usubjid, []).append(row)
    return grouped


def _row_time(row: dict[str, str]) -> float:
    parsed = _to_float(row.get("TIME_H") or row.get("NOMTIME_H"))
    if parsed is None or not math.isfinite(parsed):
        raise ValueError(f"Clinical sample is missing a finite TIME_H: {row}")
    return parsed


def _row_conc(row: dict[str, str], column: str) -> float:
    parsed = _to_float(row.get(column))
    if parsed is None or not math.isfinite(parsed):
        raise ValueError(f"Clinical sample is missing a finite numeric {column}: {row}")
    if parsed < 0:
        raise ValueError(f"Clinical sample has negative {column}: {row}")
    return parsed


def _concentration_unit(row: dict[str, str], column: str) -> str:
    return _norm(row.get(f"{column.upper()}_UNIT")) or _norm(row.get("CONC_UNIT")) or _norm(row.get("DV_UNIT"))


def _observed_concentration(
    row: dict[str, str], column: str, unit: str, *, baseline: bool = False,
) -> tuple[float | None, bool]:
    if is_not_done(row):
        return None, False
    source = _concentration_unit(row, column) or unit
    limit = pc_limit(row, source)
    if is_censored_result(row):
        return None, True
    # Keep the legacy 0 h synthetic zero for display, with MDV=1.
    display_zero = baseline and _to_float(row.get(column)) == 0
    if (is_missing_observation(row) and not display_zero) or not _norm(row.get(column)):
        return None, False
    value = _row_conc(row, column)
    if limit is not None and value < limit:
        return None, True
    return converted_concentration(value, source, unit), False


def _prediction(row: dict[str, str], unit: str) -> float:
    source = _concentration_unit(row, "IPRED") or unit
    return converted_concentration(_row_conc(row, "IPRED"), source, unit)


def _boundary_index(times: list[float], target: float) -> int | None:
    index = min(range(len(times)), key=lambda i: abs(times[i] - target))
    return index if abs(times[index] - target) <= TIME_TOLERANCE_H else None


def linear_up_log_down_area(dt: float, first: float, last: float) -> float:
    if 0 < last < first:
        change = first - last
        relative_change = change / last
        # log1p resolves near-equal concentrations. The log difference also
        # covers ratios too large to represent as a floating-point number.
        log_ratio = math.log1p(relative_change) if math.isfinite(relative_change) else math.log(first) - math.log(last)
        return (change / log_ratio) * dt
    return (first + (last - first) / 2.0) * dt


def _integrate(interval: list[tuple[float, float | None]]) -> float | None:
    if interval[0][1] is None or interval[-1][1] is None:
        return None
    selected = [(time, conc) for time, conc in interval if conc is not None]
    total = 0.0
    for (time1, conc1), (time2, conc2) in zip(selected, selected[1:]):
        total += linear_up_log_down_area(time2 - time1, conc1, conc2)
    return total


def _flagged(row: dict[str, str], field: str) -> bool:
    return _norm(row.get(field)).upper() in {"Y", "1", "TRUE"}


def _time_label(time_h: float) -> str:
    return f"{_time_key(time_h).replace('.', 'P')}H"


def _auc_unit(concentration_unit: str) -> str:
    unit = _norm(concentration_unit) or "ng/mL"
    parts = unit.split("/", 1)
    if len(parts) == 2:
        return f"{parts[0]}*h/{parts[1]}"
    return f"{unit}*h"


def _auc_paramcd(start: float, end: float) -> str:
    return f"AUC{_time_key(start).replace('.', 'P')}_{_time_key(end).replace('.', 'P')}_SS"


def make_repeated_nca(
    *,
    clinical_samples_csv: Path | str,
    out_dir: Path | str,
    analysis_dose_time_h: float,
    interval_h: float = 12.0,
    trough_times_h: list[float] | None = None,
    ss_times_after_dose_h: list[float] | None = None,
    partial_intervals_h: list[tuple[float, float]] | None = None,
    concentration_col: str = "DV",
    stable_rel_threshold: float = 0.05,
    fixture_context: dict[str, Any] | None = None,
) -> RepeatedNcaResult:
    if not math.isfinite(analysis_dose_time_h):
        raise ValueError("analysis_dose_time_h must be finite.")
    if not math.isfinite(interval_h) or interval_h <= 0:
        raise ValueError("interval_h must be finite and positive.")
    if not math.isfinite(stable_rel_threshold) or stable_rel_threshold < 0:
        raise ValueError("stable_rel_threshold must be finite and non-negative.")
    trough_times = sorted(trough_times_h or [0, 24, 48, 72, 96, 120, 144, 156])
    if not all(math.isfinite(t) for t in trough_times) or len({_time_label(t) for t in trough_times}) != len(trough_times):
        raise ValueError("Scheduled trough times must be finite and have distinct output column labels.")
    ss_times = sorted(set(ss_times_after_dose_h or [0, 0.5, 1, 2, 3, 4, 6, 8, 12]))
    partials = partial_intervals_h or [(0.0, 4.0), (4.0, 12.0)]
    partials = sorted((float(start), float(end)) for start, end in partials)
    if not all(math.isfinite(t) for t in ss_times) or not all(math.isfinite(t) for pair in partials for t in pair):
        raise ValueError("Steady-state times and partial-AUC boundaries must be finite.")
    if not {120.0, 144.0}.issubset({float(value) for value in trough_times}):
        raise ValueError("trough_times_h must include 120 and 144 h for predicted stability QC.")
    if abs(ss_times[0]) > TIME_TOLERANCE_H or abs(ss_times[-1] - interval_h) > TIME_TOLERANCE_H:
        raise ValueError("ss_times_after_dose_h must start at 0 and end at interval_h.")
    if any(value < 0 or value > interval_h for value in ss_times):
        raise ValueError("ss_times_after_dose_h must be within the NCA interval.")
    if any(start < -TIME_TOLERANCE_H or end > interval_h + TIME_TOLERANCE_H or end <= start for start, end in partials):
        raise ValueError("partial NCA intervals must be within 0-interval_h and have end > start.")
    if not partials or abs(partials[0][0]) > TIME_TOLERANCE_H or abs(partials[-1][1] - interval_h) > TIME_TOLERANCE_H:
        raise ValueError("partial NCA intervals must cover the complete interval.")
    if any(abs(partials[index][1] - partials[index + 1][0]) > TIME_TOLERANCE_H for index in range(len(partials) - 1)):
        raise ValueError("partial NCA intervals must be contiguous and cover the complete interval.")
    for start, end in partials:
        first, last = _boundary_index(ss_times, start), _boundary_index(ss_times, end)
        if first is None or last is None or first >= last:
            raise ValueError(f"NCA interval {start:g}-{end:g} h is missing an exact boundary point.")

    _, rows = _read_csv(Path(clinical_samples_csv))
    if not rows:
        raise ValueError("clinical_samples.csv has no rows.")
    context = validate_context(fixture_context) if fixture_context is not None else inherit_fixture_context(Path(clinical_samples_csv).parent, rows)
    attach_context(rows, context)
    grouped = _groups(rows)
    if not grouped:
        raise ValueError("clinical_samples.csv has no USUBJID values.")
    units = {_concentration_unit(row, concentration_col) for row in rows}
    labelled = units - {""}
    if "" in units and any(concentration_multiplier(label) != concentration_multiplier("ng/mL") for label in labelled):
        raise ValueError("Specify a concentration unit for each sample when using units other than ng/mL.")
    unit = next(iter(labelled)) if len(labelled) == 1 else "ng/mL"

    trough_input: list[dict[str, Any]] = []
    ss_input: list[dict[str, Any]] = []
    trough_summary: list[dict[str, Any]] = []
    nca_summary: list[dict[str, Any]] = []
    warnings: list[str] = []

    trough_fields = [
        "STUDYID",
        "USUBJID",
        "TIME_H",
        "STUDY_DAY",
        "DOSESEQ_NEXT",
        "DV",
        "IPRED",
        "CONC_UNIT",
        "MDV",
        "BLQ",
        "TROUGHFL",
    ]
    ss_fields = [
        "STUDYID",
        "USUBJID",
        "ABS_TIME_H",
        "TIME_H",
        "TAD_H",
        "DV",
        "IPRED",
        "CONC_UNIT",
        "MDV",
        "BLQ",
        "SSNCAFL",
        "DOSESEQ_REF",
    ]
    trough_label_fields = []
    for time_h in trough_times:
        trough_label_fields.extend([f"DV_TROUGH_{_time_label(time_h)}", f"IPRED_TROUGH_{_time_label(time_h)}"])

    for usubjid in sorted(grouped):
        subject_rows = sorted(grouped[usubjid], key=_row_time)
        trough_rows = [row for row in subject_rows if _flagged(row, "TROUGHFL")]
        ss_rows = [row for row in subject_rows if _flagged(row, "SSNCAFL")]
        if not trough_rows:
            trough_rows = [row for row in subject_rows if any(abs(_row_time(row) - target) <= TIME_TOLERANCE_H for target in trough_times)]
        if not ss_rows:
            ss_rows = [
                row
                for row in subject_rows
                if analysis_dose_time_h - TIME_TOLERANCE_H <= _row_time(row) <= analysis_dose_time_h + interval_h + TIME_TOLERANCE_H
            ]
        if len(trough_rows) != len(trough_times):
            raise ValueError(f"{usubjid} has {len(trough_rows)} trough rows; expected {len(trough_times)}.")
        if len(ss_rows) != len(ss_times):
            raise ValueError(f"{usubjid} has {len(ss_rows)} SS NCA rows; expected {len(ss_times)}.")

        study_id = _norm(subject_rows[0].get("STUDYID"))
        trough_row_map = {}
        for row in trough_rows:
            time_h = _row_time(row)
            matches = [target for target in trough_times if abs(time_h - target) <= TIME_TOLERANCE_H]
            if not matches:
                raise ValueError(f"{usubjid} has an unscheduled trough time {time_h:g} h.")
            if len(matches) != 1 or matches[0] in trough_row_map:
                raise ValueError(f"{usubjid} has an ambiguous or duplicate trough at {time_h:g} h.")
            trough_row_map[matches[0]] = row
        summary: dict[str, Any] = {"STUDYID": study_id, "USUBJID": usubjid}
        for target in trough_times:
            row = trough_row_map[target]
            conc, blq = _observed_concentration(row, concentration_col, unit, baseline=target == 0)
            ipred = _prediction(row, unit)
            summary[f"DV_TROUGH_{_time_label(target)}"] = conc
            summary[f"IPRED_TROUGH_{_time_label(target)}"] = ipred
            trough_input.append(
                {
                    "STUDYID": study_id,
                    "USUBJID": usubjid,
                    "TIME_H": target,
                    "STUDY_DAY": target / 24.0 + 1.0,
                    "DOSESEQ_NEXT": row.get("DOSESEQ_NEXT") or "",
                    "DV": conc,
                    "IPRED": ipred,
                    "CONC_UNIT": unit,
                    "MDV": "1" if conc is None or is_missing_observation(row) else "0",
                    "BLQ": "1" if blq else "0",
                    "TROUGHFL": "Y",
                }
            )
        ipred_120 = summary["IPRED_TROUGH_120H"]
        ipred_144 = summary["IPRED_TROUGH_144H"]
        rel_change = abs(ipred_144 - ipred_120) / ipred_144 if ipred_144 > 0 else float("inf")
        summary["PRED_TROUGH_REL_CHANGE_120_144"] = rel_change
        summary["PRED_TROUGH_STABLE_QC"] = "PASS" if rel_change <= stable_rel_threshold else "FAIL"
        if rel_change > stable_rel_threshold:
            warnings.append(f"{usubjid}: predicted trough relative change {rel_change:.6g} exceeds {stable_rel_threshold:.6g}")
        if any(summary[f"DV_TROUGH_{_time_label(target)}"] is None for target in trough_times if target > 0):
            warnings.append(f"{usubjid}: some observed trough concentrations are not quantifiable.")
        trough_summary.append(summary)

        scheduled: list[tuple[float, float | None]] = []
        for row in sorted(ss_rows, key=_row_time):
            abs_time = _row_time(row)
            elapsed = abs_time - analysis_dose_time_h
            tad = _to_float(row["TAD_H"]) if _norm(row.get("TAD_H")) else elapsed
            if tad is None or not math.isclose(tad, elapsed, rel_tol=0, abs_tol=TIME_TOLERANCE_H):
                raise ValueError(f"{usubjid}: TAD_H differs from the sample time minus the analysis dose time ({elapsed:g} h).")
            if tad < -TIME_TOLERANCE_H or tad > interval_h + TIME_TOLERANCE_H:
                raise ValueError(f"{usubjid} has SS NCA TAD outside 0-{interval_h:g} h: {tad}")
            conc, blq = _observed_concentration(row, concentration_col, unit)
            scheduled.append((tad, conc))
            relative_time = measurement_text(tad)
            ss_input.append(
                {
                    "STUDYID": study_id,
                    "USUBJID": usubjid,
                    "ABS_TIME_H": measurement_text(abs_time),
                    "TIME_H": relative_time,
                    "TAD_H": relative_time,
                    "DV": conc,
                    "IPRED": _prediction(row, unit),
                    "CONC_UNIT": unit,
                    "MDV": "1" if conc is None else "0",
                    "BLQ": "1" if blq else "0",
                    "SSNCAFL": "Y",
                    "DOSESEQ_REF": row.get("DOSESEQ_REF") or "",
                }
            )
        scheduled.sort(key=lambda point: point[0])
        actual_ss_times = [time for time, _ in scheduled]
        if any(abs(actual - planned) > TIME_TOLERANCE_H for actual, planned in zip(actual_ss_times, ss_times)):
            raise ValueError(f"{usubjid} has SS NCA times that differ from ss_times_after_dose_h.")
        if len(set(actual_ss_times)) != len(actual_ss_times):
            raise ValueError("NCA points must be strictly increasing within a subject.")
        aucs = []
        for start, end in partials:
            first, last = _boundary_index(actual_ss_times, start), _boundary_index(actual_ss_times, end)
            if first is None or last is None or first >= last:
                raise ValueError(f"{usubjid}: NCA interval {start:g}-{end:g} h is missing an exact boundary point.")
            aucs.append(_integrate(scheduled[first:last + 1]))
        auc_tau = sum(auc for auc in aucs if auc is not None) if None not in aucs else None
        points = [(time, conc) for time, conc in scheduled if conc is not None]
        cmax_time, cmax = max(points, key=lambda item: (item[1], -item[0]), default=(None, None))
        cmin = min((conc for _, conc in points), default=None)
        c_predose = scheduled[0][1]
        c_trough = scheduled[-1][1]
        cavg = auc_tau / interval_h if auc_tau is not None else None
        if len(points) < len(ss_times):
            warnings.append(f"{usubjid}: {len(points)}/{len(ss_times)} steady-state samples are quantifiable.")
        summary = {
            "STUDYID": study_id,
            "USUBJID": usubjid,
            "AUCTAU_SS": auc_tau,
            "CMAX_SS": cmax,
            "TMAX_SS_H": cmax_time,
            "CPREDOSE_SS": c_predose,
            "CTROUGH_SS": c_trough,
            "CMIN_SS": cmin,
            "CAVG_SS": cavg,
            "FLUCT_PCT_SS": (cmax - cmin) / cavg * 100.0 if cavg and cmax is not None and cmin is not None else "",
            "N_POINTS": len(points),
            "AUC_UNIT": _auc_unit(unit),
        }
        for partial, auc in zip(partials, aucs):
            summary[_auc_paramcd(*partial)] = auc
        nca_summary.append(summary)

    output = Path(out_dir)
    files = {
        "TROUGH_INPUT": output / "TROUGH_INPUT.csv",
        "TROUGH_SUMMARY": output / "TROUGH_SUMMARY.csv",
        "NCA_SS_INPUT": output / "NCA_SS_INPUT.csv",
        "NCA_SS_SUMMARY": output / "NCA_SS_SUMMARY.csv",
        "MANIFEST": output / "REPEATED_NCA_MANIFEST.yml",
    }
    partial_fields = [_auc_paramcd(start, end) for start, end in partials]
    nca_fields = [
        "STUDYID",
        "USUBJID",
        *partial_fields,
        "AUCTAU_SS",
        "CMAX_SS",
        "TMAX_SS_H",
        "CPREDOSE_SS",
        "CTROUGH_SS",
        "CMIN_SS",
        "CAVG_SS",
        "FLUCT_PCT_SS",
        "N_POINTS",
        "AUC_UNIT",
    ]
    trough_summary_fields = ["STUDYID", "USUBJID", *trough_label_fields, "PRED_TROUGH_REL_CHANGE_120_144", "PRED_TROUGH_STABLE_QC"]
    for output_rows in (trough_input, trough_summary, ss_input, nca_summary):
        attach_context(output_rows, context)
    trough_fields += CONTEXT_FIELDS
    trough_summary_fields += CONTEXT_FIELDS
    ss_fields += CONTEXT_FIELDS
    nca_fields += CONTEXT_FIELDS
    _write_csv(files["TROUGH_INPUT"], trough_input, trough_fields)
    _write_csv(files["TROUGH_SUMMARY"], trough_summary, trough_summary_fields)
    _write_csv(files["NCA_SS_INPUT"], ss_input, ss_fields)
    _write_csv(files["NCA_SS_SUMMARY"], nca_summary, nca_fields)
    status = "WARN" if warnings else "OK"
    counts = {
        "subjects": len(grouped),
        "trough_rows": len(trough_input),
        "ss_nca_rows": len(ss_input),
        "trough_summary_rows": len(trough_summary),
        "ss_nca_summary_rows": len(nca_summary),
    }
    _write_yaml(
        files["MANIFEST"],
        {
            "purpose": "repeated_oral_trough_steady_state_nca_fixture",
            "fixture_context": context,
            "status": status,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "inputs": {"clinical_samples_csv": str(clinical_samples_csv)},
            "outputs": {key: str(value) for key, value in files.items()},
            "settings": {
                "analysis_dose_time_h": analysis_dose_time_h,
                "interval_h": interval_h,
                "trough_times_h": trough_times,
                "ss_times_after_dose_h": ss_times,
                "partial_intervals_h": partials,
                "concentration_col": concentration_col,
                "stable_rel_threshold": stable_rel_threshold,
                "integration": "linear-up-log-down",
            },
            "counts": counts,
            "warnings": warnings,
            "notes": [
                "Outputs are workflow fixtures, not submission-ready NCA or ADaM datasets.",
                "DV is used for observed NCA; IPRED is used only for predicted trough stability QC.",
                "Observed metrics use quantified DV in one concentration unit. AUC requires quantified interval boundaries.",
                "AUCinf and terminal half-life are intentionally not calculated from the final dosing interval.",
            ],
        },
    )
    return RepeatedNcaResult(out_dir=output, status=status, files=files, counts=counts, warnings=warnings)


def _parse_float_list(value: str) -> list[float]:
    return [float(part.strip()) for part in value.split(",") if part.strip()]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clinical-samples", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--analysis-dose-time-h", required=True, type=float)
    parser.add_argument("--interval-h", default=12.0, type=float)
    parser.add_argument("--trough-times", default="0,24,48,72,96,120,144,156")
    parser.add_argument("--ss-times-after-dose", default="0,0.5,1,2,3,4,6,8,12")
    parser.add_argument("--concentration-col", default="DV")
    parser.add_argument("--stable-rel-threshold", default=0.05, type=float)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    try:
        result = make_repeated_nca(
            clinical_samples_csv=args.clinical_samples,
            out_dir=args.out_dir,
            analysis_dose_time_h=args.analysis_dose_time_h,
            interval_h=args.interval_h,
            trough_times_h=_parse_float_list(args.trough_times),
            ss_times_after_dose_h=_parse_float_list(args.ss_times_after_dose),
            concentration_col=args.concentration_col,
            stable_rel_threshold=args.stable_rel_threshold,
        )
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"Repeated NCA fixtures: {result.status}")
    print(f"Output directory: {result.out_dir}")
    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for key in sorted(result.files):
        print(f"{key}: {result.files[key]}")
    return 1 if result.status == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
