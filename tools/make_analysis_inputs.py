#!/usr/bin/env python3
"""Create lightweight ADPC/NCA/PopPK input fixtures from SDTM-like domains.

These outputs are smoke-test fixtures for downstream workflow development.
They are not submission-ready ADaM datasets and not model-specific NONMEM
datasets.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict
from pathlib import Path
from math import isfinite
from typing import Any

import yaml

try:
    from pc_timing import collection_time, exposure_hour, exposure_origin, finite_hours, timestamp, timestamp_resolution_s
    from assay import converted_concentration, is_censored_result, measured_limit, measurement_text
    from dose_regimen import MG_PER_UNIT, positive_number
    from nca_units import concentration_multiplier, normalize_unit
    from export_fixture_context import CONTEXT_FIELDS, attach_context, inherit_fixture_context
except ModuleNotFoundError:
    from tools.pc_timing import collection_time, exposure_hour, exposure_origin, finite_hours, timestamp, timestamp_resolution_s
    from tools.assay import converted_concentration, is_censored_result, measured_limit, measurement_text
    from tools.dose_regimen import MG_PER_UNIT, positive_number
    from tools.nca_units import concentration_multiplier, normalize_unit
    from tools.export_fixture_context import CONTEXT_FIELDS, attach_context, inherit_fixture_context


@dataclass(frozen=True)
class AnalysisInputResult:
    out_dir: Path
    status: str
    files: dict[str, Path]
    counts: dict[str, int]
    warnings: list[str]


ADPC_FIELDS = [
    "STUDYID",
    "USUBJID",
    "SUBJID",
    "ARM",
    "ACTARM",
    "AGE",
    "SEX",
    "PARAMCD",
    "PARAM",
    "AVAL",
    "AVALU",
    "TIME_H",
    "NOMTIME_H",
    "TPT",
    "TPTNUM",
    "ADTM",
    "MDV",
    "BLQ",
    "LLOQ",
    "PCSTAT",
    "WT",
    "HEIGHT_CM",
    "BMI",
    "BSA",
    "CREAT_MG_DL",
    "EXTRT",
    "DOSE_MG",
    "DOSE_UNIT",
    "ROUTE",
    "PCSEQ",
]

NCA_FIELDS = [
    "STUDYID",
    "USUBJID",
    "TIME_H",
    "CONC",
    "CONC_UNIT",
    "DOSE_MG",
    "DOSE_UNIT",
    "ROUTE",
    "TPT",
    "TPTNUM",
    "MDV",
    "BLQ",
    "LLOQ",
    "PCSTAT",
    "SUBJID",
    "ARM",
    "AGE",
    "SEX",
    "WT",
    "BSA",
    "CREAT_MG_DL",
]

POPPK_FIELDS = [
    "ID",
    "USUBJID",
    "TIME",
    "EVID",
    "MDV",
    "AMT",
    "DV",
    "CMT",
    "RATE",
    "BLQ",
    "CENS",
    "LLOQ",
    "LIMIT",
    "DOSE_MG",
    "ROUTE",
    "TPT",
    "TPTNUM",
    "AGE",
    "SEX",
    "WT",
    "BSA",
    "CREAT_MG_DL",
    "STUDYID",
    "ARM",
]


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"CSV is empty: {path}")
        return list(reader.fieldnames), list(reader)


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _format_value(row.get(field, "")) for field in fieldnames})


def _write_yaml(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(obj, f, sort_keys=False, allow_unicode=True)


def _to_float(value: object) -> float | None:
    try:
        if value is None or str(value).strip() == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _format_number(value: float, digits: int = 12) -> str:
    return f"{value:.{digits}g}"


def _format_value(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return _format_number(value)
    return str(value)


def _norm(value: object) -> str:
    return str(value or "").strip()


def _upper(value: object) -> str:
    return _norm(value).upper()


def _first_by_subject(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        usubjid = _norm(row.get("USUBJID"))
        if usubjid and usubjid not in out:
            out[usubjid] = row
    return out


def _pivot_vs(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    name_map = {
        "HEIGHT": "HEIGHT_CM",
        "WEIGHT": "WT",
        "BMI": "BMI",
        "BSA": "BSA",
    }
    for row in rows:
        usubjid = _norm(row.get("USUBJID"))
        testcd = _upper(row.get("VSTESTCD"))
        target = name_map.get(testcd)
        if not usubjid or not target:
            continue
        out.setdefault(usubjid, {})[target] = _norm(row.get("VSSTRESN"))
    return out


def _pivot_lb(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        if _upper(row.get("LBTESTCD")) != "CREAT":
            continue
        usubjid = _norm(row.get("USUBJID"))
        if usubjid:
            out.setdefault(usubjid, {})["CREAT_MG_DL"] = _norm(row.get("LBSTRESN"))
    return out


def _numeric_pc_concentration(row: dict[str, str]) -> float | None:
    for key in ("PCSTRESN", "PCSTRESC", "PCORRES", "DV", "CP", "IPRED"):
        parsed = _to_float(row.get(key))
        if parsed is not None:
            if key == "PCORRES":
                original = _norm(row.get("PCORRESU"))
                standard = _norm(row.get("PCSTRESU"))
                if original and standard and original.casefold() != standard.casefold():
                    if is_censored_result(row) or _upper(row.get("PCSTAT")) == "NOT DONE":
                        return None
                    raise ValueError(
                        f"Cannot use PCORRES in {original!r} as a standardized result in {standard!r}; "
                        "provide a numeric PCSTRESN in PCSTRESU."
                    )
            return parsed
    return None


def _conc(row: dict[str, str]) -> str:
    value = _numeric_pc_concentration(row)
    return "" if value is None else measurement_text(value)


def _dose_mg(ex: dict[str, str]) -> str:
    unit = normalize_unit(_norm(ex.get("EXDOSU")))
    if unit not in {"g", "mg", "ug", "ng"}:
        raise ValueError(f"EXDOSU must specify a supported absolute mass unit for EXDOSE, got {unit!r}")
    dose = finite_hours(ex.get("EXDOSE"))
    if dose is None or dose < 0:
        raise ValueError(f"EXDOSE must be a nonnegative finite amount, got {ex.get('EXDOSE')!r}")
    factor = 1e-6 if unit == "ng" else MG_PER_UNIT[unit]
    amount = dose * factor
    if dose > 0 and amount == 0:
        raise ValueError("EXDOSE is too small to represent in mg")
    return measurement_text(amount)


def _poppk_rate(ex: dict[str, str], dose_mg: str) -> str:
    route = "".join(_upper(ex.get("EXROUTE")).replace("-", "").replace("_", "").split())
    infusion_route = route in {"IVINFUSION", "INTRAVENOUSINFUSION"}
    bolus_route = route in {"IVBOLUS", "INTRAVENOUSBOLUS"}
    duration = None
    if _norm(ex.get("EXINFH")):
        duration = finite_hours(ex["EXINFH"])
        if duration is None or duration < 0:
            raise ValueError(f"EXINFH must be nonnegative finite hours, got {ex['EXINFH']!r}")
    if route not in {"IV", "INTRAVENOUS"} and not (infusion_route or bolus_route):
        if duration:
            raise ValueError(f"Positive EXINFH is incompatible with EXROUTE {ex.get('EXROUTE')!r}")
        return "0"
    if _norm(ex.get("EXENDTC")):
        start, end = timestamp(ex.get("EXSTDTC")), timestamp(ex.get("EXENDTC"))
        if start is not None and end is not None:
            if (start.tzinfo is None) != (end.tzinfo is None):
                raise ValueError("EXSTDTC and EXENDTC must use compatible timezone information")
            hours = (end - start).total_seconds() / 3600
            if hours < 0:
                raise ValueError("EXENDTC precedes EXSTDTC")
            tolerance_h = max(timestamp_resolution_s(ex[k]) for k in ("EXSTDTC", "EXENDTC")) / 3600
            if duration is not None and (abs(hours - duration) > tolerance_h + 1e-10 or (duration == 0 < hours)):
                raise ValueError("EXINFH conflicts with EXSTDTC and EXENDTC")
            if duration is None:
                duration = hours
        elif duration is None:
            raise ValueError("IV EXENDTC requires a complete EXSTDTC/EXENDTC pair or explicit EXINFH")
    if infusion_route and not duration:
        raise ValueError("An IV infusion requires a positive EXINFH or EXSTDTC/EXENDTC duration")
    if bolus_route and duration:
        raise ValueError("IV bolus route conflicts with a positive infusion duration")
    rate = float(dose_mg) / duration if duration else 0
    if not isfinite(rate):
        raise ValueError("IV infusion rate cannot be represented in mg/h")
    return _format_number(rate)


def _pc_unit(row: dict[str, str]) -> str:
    return _norm(row.get("PCSTRESU") or row.get("PCORRESU"))


def _pc_blq(row: dict[str, str]) -> str:
    if _upper(row.get("PCSTAT")) == "NOT DONE":
        return "0"
    if is_censored_result(row):
        return "1"
    conc = _numeric_pc_concentration(row)
    lloq = _to_float(row.get("PCLLOQ"))
    if conc is not None and lloq is not None and conc < lloq:
        return "1"
    return "0"


def _pc_mdv(row: dict[str, str]) -> str:
    if _upper(row.get("PCSTAT")) == "NOT DONE":
        return "1"
    parsed = _to_float(row.get("PCMDV") or row.get("MDV"))
    if parsed is not None and int(parsed) == 1:
        return "1"
    return "0"


def _base_subject(
    usubjid: str,
    *,
    dm_by_subject: dict[str, dict[str, str]],
    vs_by_subject: dict[str, dict[str, str]],
    lb_by_subject: dict[str, dict[str, str]],
    ex: dict[str, str],
) -> dict[str, str]:
    dm = dm_by_subject.get(usubjid, {})
    vs = vs_by_subject.get(usubjid, {})
    lb = lb_by_subject.get(usubjid, {})
    return {
        "STUDYID": _norm(dm.get("STUDYID") or ex.get("STUDYID")),
        "USUBJID": usubjid,
        "SUBJID": _norm(dm.get("SUBJID")),
        "ARM": _norm(dm.get("ARM") or ex.get("EXARM")),
        "ACTARM": _norm(dm.get("ACTARM") or ex.get("EXACTARM")),
        "AGE": _norm(dm.get("AGE")),
        "SEX": _norm(dm.get("SEX")),
        "WT": _norm(vs.get("WT")),
        "HEIGHT_CM": _norm(vs.get("HEIGHT_CM")),
        "BMI": _norm(vs.get("BMI")),
        "BSA": _norm(vs.get("BSA")),
        "CREAT_MG_DL": _norm(lb.get("CREAT_MG_DL")),
        "EXTRT": _norm(ex.get("EXTRT")),
        "DOSE_MG": ex.get("DOSE_MG", ""),
        "DOSE_UNIT": "mg" if ex else "",
        "ROUTE": _norm(ex.get("EXROUTE")),
    }


def _observation_priority(phase: str, label: str) -> int:
    """Rank a collection against a simultaneous dose (rank 1) on the event clock."""
    indication = _upper(phase or label).replace("-", "").replace(" ", "")
    return 2 if "POSTDOSE" in indication else 0


def _make_adpc(
    pc_rows: list[dict[str, str]],
    *,
    dm_by_subject: dict[str, dict[str, str]],
    vs_by_subject: dict[str, dict[str, str]],
    lb_by_subject: dict[str, dict[str, str]],
    origins: dict[str, datetime | None],
    ex_rows_by_subject: dict[str, list[dict[str, str]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for pc in pc_rows:
        usubjid = _norm(pc.get("USUBJID"))
        doses = ex_rows_by_subject.get(usubjid, [])
        _, elapsed = collection_time(pc, origin=origins.get(usubjid), doses=doses)
        exposure = doses[0] if doses else {}
        if len(doses) > 1 and elapsed is not None:
            observation_order = (elapsed, _observation_priority(pc.get("DOSE_PHASE", ""), pc.get("PCTPT", "")))
            for dose in doses:
                hour = float(dose["STUDY_HOUR"])
                if (hour, 1) > observation_order:
                    break
                exposure = dose
        base = _base_subject(
            usubjid,
            dm_by_subject=dm_by_subject,
            vs_by_subject=vs_by_subject,
            lb_by_subject=lb_by_subject,
            ex=exposure,
        )
        time_h = measurement_text(elapsed) if elapsed is not None else ""
        blq = _pc_blq(pc)
        unit = _pc_unit(pc)
        declared = positive_number(pc["PCLLOQ"], "PCLLOQ") if _norm(pc.get("PCLLOQ")) else None
        limit = measured_limit(pc, unit, declared)
        rows.append(
            {
                **base,
                "STUDYID": _norm(pc.get("STUDYID") or base["STUDYID"]),
                "PARAMCD": "CONC",
                "PARAM": "Drug Concentration",
                "AVAL": "" if blq == "1" or _upper(pc.get("PCSTAT")) == "NOT DONE" else _conc(pc),
                "AVALU": unit,
                "TIME_H": time_h,
                "NOMTIME_H": _norm(pc.get("NOMTIME_H")) or time_h,
                "TPT": _norm(pc.get("PCTPT")),
                "TPTNUM": _norm(pc.get("PCTPTNUM")),
                "DOSE_PHASE": _norm(pc.get("DOSE_PHASE")),
                "IPRED_0PLUS": _norm(pc.get("IPRED_0PLUS")),
                "ADTM": _norm(pc.get("PCDTC")),
                "MDV": "1" if blq == "1" else _pc_mdv(pc),
                "BLQ": blq,
                "LLOQ": "" if limit is None else measurement_text(limit),
                "PCSTAT": _norm(pc.get("PCSTAT")),
                "PCSEQ": _norm(pc.get("PCSEQ")),
            }
        )
    return rows


def _harmonize_concentrations(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    """Use one unit in the analysis tables while retaining the reported values in ADPC."""
    units = {row["AVALU"] for row in rows if row["AVALU"]}
    for unit in units:
        concentration_multiplier(unit)
    unit = next(iter(units), "") if len(units) <= 1 else "ng/mL"
    converted = []
    for row in rows:
        output = {**row, "AVALU": unit}
        source = row["AVALU"]
        for key in ("AVAL", "LLOQ", "IPRED_0PLUS"):
            if row[key] and not source:
                raise ValueError(f"{key} requires PCSTRESU or PCORRESU")
            if row[key] and source != unit:
                output[key] = measurement_text(converted_concentration(float(row[key]), source, unit))
        converted.append(output)
    return converted, unit


def _prepare_exposures(ex_rows: list[dict], pc_rows: list[dict], dm: dict, configured: datetime | None):
    exposures = defaultdict(list)
    collections = defaultdict(list)
    for row in ex_rows:
        exposures[row["USUBJID"]].append(dict(row))
    for row in pc_rows:
        collections[row["USUBJID"]].append(row)
    origins = {}
    for subject, samples in collections.items():
        doses = exposures[subject]
        reference = timestamp(dm.get(subject, {}).get("RFSTDTC"))
        origin = exposure_origin(doses, samples, configured, reference)
        origins[subject] = origin
        for dose in doses:
            hour = exposure_hour(dose)
            if hour is None:
                instant = timestamp(dose.get("EXSTDTC"))
                if instant is not None and origin is not None and (instant.tzinfo is None) == (origin.tzinfo is None):
                    hour = (instant - origin).total_seconds() / 3600
                elif len(doses) == 1 and not any(dose.get(k) for k in ("EXTIME_H", "TIME_H", "EXELTM", "EXSTDTC")):
                    hour = 0  # Legacy untimed single-dose fixture.
                else:
                    raise ValueError(f"Cannot establish the EX study hour for {subject} EXSEQ={dose.get('EXSEQ')}")
            dose["STUDY_HOUR"] = measurement_text(hour)
            dose["DOSE_MG"] = _dose_mg(dose)
            dose["RATE"] = _poppk_rate(dose, dose["DOSE_MG"])
        doses.sort(key=lambda dose: float(dose["STUDY_HOUR"]))
    return exposures, origins


def _make_nca(adpc_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "STUDYID": row["STUDYID"],
            "USUBJID": row["USUBJID"],
            "TIME_H": row["TIME_H"],
            "CONC": row["AVAL"],
            "DOSE_PHASE": row["DOSE_PHASE"],
            "IPRED_0PLUS": row["IPRED_0PLUS"],
            "CONC_UNIT": row["AVALU"],
            "DOSE_MG": row["DOSE_MG"],
            "DOSE_UNIT": row["DOSE_UNIT"],
            "ROUTE": row["ROUTE"],
            "TPT": row["TPT"],
            "TPTNUM": row["TPTNUM"],
            "MDV": row["MDV"],
            "BLQ": row["BLQ"],
            "LLOQ": row["LLOQ"],
            "PCSTAT": row["PCSTAT"],
            "SUBJID": row["SUBJID"],
            "ARM": row["ARM"],
            "AGE": row["AGE"],
            "SEX": row["SEX"],
            "WT": row["WT"],
            "BSA": row["BSA"],
            "CREAT_MG_DL": row["CREAT_MG_DL"],
        }
        for row in adpc_rows
    ]


def _make_poppk(
    adpc_rows: list[dict[str, Any]],
    *,
    ex_rows_by_subject: dict[str, list[dict[str, str]]],
    dose_cmt: str = "1",
    observation_cmt: str = "2",
    repeated_dosing: bool = False,
) -> list[dict[str, Any]]:
    def time_order(time: str) -> float:
        return float(time) if time else float("inf")

    def dose_row(
        *,
        subject_id: int,
        usubjid: str,
        first: dict[str, Any],
        ex: dict[str, str],
        time: str,
        row_order: int,
    ) -> dict[str, Any]:
        dose = ex["DOSE_MG"]
        route = _norm(ex.get("EXROUTE") or first["ROUTE"])
        # Preserve the historical single-dose fixture convention (TPTNUM=0)
        # while numbering repeated-dose events by their EXSEQ.
        exseq = _norm(ex.get("EXSEQ")) if repeated_dosing else "0"
        exseq = exseq or "0"
        return {
            "ID": subject_id,
            "USUBJID": usubjid,
            "TIME": time,
            "EVID": "1",
            "MDV": "1",
            "AMT": dose,
            "DV": "",
            "CONC_UNIT": first["AVALU"],
            "CMT": dose_cmt,
            "RATE": ex["RATE"],
            "BLQ": "0",
            "CENS": "0",
            "LLOQ": "",
            "LIMIT": "",
            "DOSE_MG": dose,
            "ROUTE": route,
            "DOSE_PHASE": "DOSE",
            "IPRED_0PLUS": "",
            "TPT": "Dose",
            "TPTNUM": exseq,
            "AGE": first["AGE"],
            "SEX": first["SEX"],
            "WT": first["WT"],
            "BSA": first["BSA"],
            "CREAT_MG_DL": first["CREAT_MG_DL"],
            "STUDYID": first["STUDYID"],
            "ARM": first["ARM"],
            "ROW_ORDER": row_order,
        }

    def observation_row(*, subject_id: int, usubjid: str, obs: dict[str, Any], row_order: int) -> dict[str, Any]:
        has_dv = _norm(obs["AVAL"]) != ""
        is_blq = _norm(obs["BLQ"]) == "1"
        is_mdv = _norm(obs["MDV"]) == "1"
        return {
            "ID": subject_id,
            "USUBJID": usubjid,
            "TIME": obs["TIME_H"],
            "EVID": "0",
            "MDV": "0" if has_dv and not is_blq and not is_mdv else "1",
            "AMT": "0",
            "DV": obs["AVAL"],
            "CONC_UNIT": obs["AVALU"],
            "CMT": observation_cmt,
            "RATE": "0",
            "BLQ": obs["BLQ"],
            "CENS": "1" if is_blq else "0",
            "LLOQ": obs["LLOQ"],
            "LIMIT": obs["LLOQ"],
            "DOSE_MG": obs["DOSE_MG"],
            "ROUTE": obs["ROUTE"],
            "DOSE_PHASE": obs["DOSE_PHASE"],
            "IPRED_0PLUS": obs["IPRED_0PLUS"],
            "TPT": obs["TPT"],
            "TPTNUM": obs["TPTNUM"],
            "AGE": obs["AGE"],
            "SEX": obs["SEX"],
            "WT": obs["WT"],
            "BSA": obs["BSA"],
            "CREAT_MG_DL": obs["CREAT_MG_DL"],
            "STUDYID": obs["STUDYID"],
            "ARM": obs["ARM"],
            "ROW_ORDER": row_order,
        }

    subject_order = {
        usubjid: idx
        for idx, usubjid in enumerate(sorted({str(row["USUBJID"]) for row in adpc_rows if row["USUBJID"]}), start=1)
    }
    rows: list[dict[str, Any]] = []
    for usubjid in sorted(subject_order, key=lambda key: subject_order[key]):
        subject_rows = [row for row in adpc_rows if row["USUBJID"] == usubjid]
        first = subject_rows[0]
        ex_rows = ex_rows_by_subject.get(usubjid, [])
        dose_events = [
            dose_row(
                subject_id=subject_order[usubjid],
                usubjid=usubjid,
                first=first,
                ex=ex,
                time=ex["STUDY_HOUR"],
                row_order=0,
            )
            for ex in ex_rows
        ]
        observations = [
            observation_row(
                subject_id=subject_order[usubjid],
                usubjid=usubjid,
                obs=obs,
                row_order=0,
            )
            for obs in sorted(subject_rows, key=lambda row: time_order(row["TIME_H"]))
        ]
        if repeated_dosing or any(row["DOSE_PHASE"] for row in observations):
            event_rows = [
                (time_order(row["TIME"]), _observation_priority(row["DOSE_PHASE"], row["TPT"]), row)
                for row in observations
            ] + [
                (time_order(row["TIME"]), 1, row) for row in dose_events
            ]
            event_rows.sort(key=lambda item: (item[0], item[1]))
            for row_order, (_, _, row) in enumerate(event_rows, start=1):
                row["ROW_ORDER"] = row_order
                rows.append(row)
        else:
            rows.extend(sorted(dose_events + observations, key=lambda row: time_order(row["TIME"])))
    return rows


def _warnings(
    *,
    pc_rows: list[dict[str, str]],
    dm_by_subject: dict[str, dict[str, str]],
    ex_by_subject: dict[str, dict[str, str]],
    vs_by_subject: dict[str, dict[str, str]],
    lb_by_subject: dict[str, dict[str, str]],
) -> list[str]:
    warnings: list[str] = []
    pc_subjects = {_norm(row.get("USUBJID")) for row in pc_rows if _norm(row.get("USUBJID"))}
    missing_dm = sorted(pc_subjects - set(dm_by_subject))
    missing_ex = sorted(pc_subjects - set(ex_by_subject))
    missing_vs = sorted(subject for subject in pc_subjects if subject not in vs_by_subject)
    missing_lb = sorted(subject for subject in pc_subjects if subject not in lb_by_subject)
    missing_conc = sum(1 for row in pc_rows if _conc(row) == "" and _pc_blq(row) != "1")

    if missing_dm:
        warnings.append(f"PC subjects missing from DM: {missing_dm}")
    if missing_ex:
        warnings.append(f"PC subjects missing from EX: {missing_ex}")
    if missing_vs:
        warnings.append(f"VS covariates missing for PC subjects: {missing_vs}")
    if missing_lb:
        warnings.append(f"LB creatinine missing for PC subjects: {missing_lb}")
    if missing_conc:
        warnings.append(f"PC concentration missing for {missing_conc}/{len(pc_rows)} rows; PopPK MDV=1 for those rows.")
    return warnings


def make_analysis_inputs(
    *,
    sdtm_like_dir: Path | str,
    out_dir: Path | str,
    dose_cmt: str = "1",
    observation_cmt: str = "2",
) -> AnalysisInputResult:
    sdtm_path = Path(sdtm_like_dir)
    out_path = Path(out_dir)
    required = {
        "DM": sdtm_path / "DM.csv",
        "VS": sdtm_path / "VS.csv",
        "LB": sdtm_path / "LB.csv",
        "EX": sdtm_path / "EX.csv",
        "PC": sdtm_path / "PC.csv",
    }
    missing = [name for name, path in required.items() if not path.exists()]
    if missing:
        raise ValueError(f"Missing SDTM-like domain CSVs: {missing}")

    _, dm_rows = _read_csv(required["DM"])
    _, vs_rows = _read_csv(required["VS"])
    _, lb_rows = _read_csv(required["LB"])
    _, ex_rows = _read_csv(required["EX"])
    _, pc_rows = _read_csv(required["PC"])
    fixture_context = inherit_fixture_context(sdtm_path, ex_rows)
    attach_context(pc_rows, fixture_context)
    if not pc_rows:
        raise ValueError("PC.csv has no concentration rows.")
    if all(_conc(row) == "" and not is_censored_result(row) for row in pc_rows):
        raise ValueError("PC.csv has no usable concentration values.")

    dm_by_subject = _first_by_subject(dm_rows)
    ex_by_subject = _first_by_subject(ex_rows)
    manifest_path = sdtm_path / "MANIFEST.yml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    configured = timestamp(((manifest or {}).get("settings") or {}).get("study_start"))
    ex_rows_by_subject, origins = _prepare_exposures(ex_rows, pc_rows, dm_by_subject, configured)
    repeated_dosing = any(len(rows) > 1 for rows in ex_rows_by_subject.values())
    vs_by_subject = _pivot_vs(vs_rows)
    lb_by_subject = _pivot_lb(lb_rows)

    warnings = _warnings(
        pc_rows=pc_rows,
        dm_by_subject=dm_by_subject,
        ex_by_subject=ex_by_subject,
        vs_by_subject=vs_by_subject,
        lb_by_subject=lb_by_subject,
    )
    adpc_rows = _make_adpc(
        pc_rows,
        dm_by_subject=dm_by_subject,
        vs_by_subject=vs_by_subject,
        lb_by_subject=lb_by_subject,
        origins=origins,
        ex_rows_by_subject=ex_rows_by_subject,
    )
    analysis_rows, concentration_unit = _harmonize_concentrations(adpc_rows)
    nca_rows = _make_nca(analysis_rows)
    poppk_rows = _make_poppk(
        analysis_rows,
        ex_rows_by_subject=ex_rows_by_subject,
        dose_cmt=str(dose_cmt),
        observation_cmt=str(observation_cmt),
        repeated_dosing=repeated_dosing,
    )

    files = {
        "ADPC": out_path / "ADPC.csv",
        "NCA_INPUT": out_path / "NCA_INPUT.csv",
        "POPPK_INPUT": out_path / "POPPK_INPUT.csv",
        "MANIFEST": out_path / "MANIFEST.yml",
    }
    counts = {
        "dm_subjects": len(dm_by_subject),
        "ex_subjects": len(ex_by_subject),
        "pc_rows": len(pc_rows),
        "adpc_rows": len(adpc_rows),
        "nca_rows": len(nca_rows),
        "poppk_rows": len(poppk_rows),
    }
    if repeated_dosing:
        counts["ex_rows"] = len(ex_rows)
    phase_fields = [f for f in ("DOSE_PHASE", "IPRED_0PLUS") if any(f in row for row in pc_rows)]
    poppk_fields = POPPK_FIELDS + (["ROW_ORDER"] if repeated_dosing or "DOSE_PHASE" in phase_fields else []) + phase_fields + CONTEXT_FIELDS + ["CONC_UNIT"]
    for output_rows in (adpc_rows, nca_rows, poppk_rows):
        attach_context(output_rows, fixture_context)
    status = "WARN" if warnings else "OK"

    _write_csv(files["ADPC"], adpc_rows, ADPC_FIELDS + phase_fields + CONTEXT_FIELDS)
    _write_csv(files["NCA_INPUT"], nca_rows, NCA_FIELDS + phase_fields + CONTEXT_FIELDS)
    _write_csv(files["POPPK_INPUT"], poppk_rows, poppk_fields)
    _write_yaml(
        files["MANIFEST"],
        {
            "purpose": "analysis_input_smoke_test_fixture",
            "fixture_context": fixture_context,
            "status": status,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "inputs": {name: str(path) for name, path in required.items()},
            "outputs": {name: str(path) for name, path in files.items()},
            "counts": counts,
            "settings": {
                "dose_cmt": str(dose_cmt),
                "observation_cmt": str(observation_cmt),
                "repeated_dosing": repeated_dosing,
                "analysis_concentration_unit": concentration_unit,
            },
            "warnings": warnings,
            "notes": [
                "ADPC.csv is ADPC-like and intended for workflow smoke tests, not submission-ready ADaM.",
                "NCA_INPUT.csv is a simple concentration-time table for NCA pipeline testing.",
                "POPPK_INPUT.csv is NONMEM-like input for parser/control-stream smoke tests, not a model-specific dataset.",
            ],
        },
    )
    return AnalysisInputResult(
        out_dir=out_path,
        status=status,
        files=files,
        counts=counts,
        warnings=warnings,
    )


def add_poppk_cmt_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--dose-cmt", default="1", help=(
        "Dose compartment in POPPK_INPUT.csv (default: 1). For IV bolus or infusion use the target "
        "model's central compartment: 1 for CENT alone, or 2 for DEPOT=1/CENT=2. Oral dosing uses the depot."
    ))
    parser.add_argument("--observation-cmt", default="2", help=(
        "Concentration compartment in POPPK_INPUT.csv (default: 2). Set to the target model's central "
        "compartment, e.g. 1 for CENT alone or 2 for DEPOT=1/CENT=2."
    ))


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdtm-like-dir", required=True, type=Path, help="Directory containing DM/VS/LB/EX/PC CSVs")
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory for ADPC/NCA/PopPK fixture CSVs")
    add_poppk_cmt_arguments(parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        result = make_analysis_inputs(
            sdtm_like_dir=args.sdtm_like_dir,
            out_dir=args.out_dir,
            dose_cmt=args.dose_cmt,
            observation_cmt=args.observation_cmt,
        )
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1

    print(f"Analysis input smoke fixtures written: {result.status}")
    print(f"Output directory: {result.out_dir}")
    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for key in sorted(result.files):
        print(f"{key}: {result.files[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
