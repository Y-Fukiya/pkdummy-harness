#!/usr/bin/env python3
"""Create limited SDTM-like dummy domains for PK workflow testing.

The generated CSVs are workflow fixtures, not submission-ready SDTM datasets.
Scope is intentionally limited:
- DM: one row per subject
- VS: HEIGHT, WEIGHT, BMI, BSA
- LB: creatinine only
- EX: one dosing record per subject from the simulation spec/subjects
- PC: concentration records from clinical_samples.csv
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

try:
    from cli_output import print_cli_message
    from assay import BOLUS_RIGHT_LIMIT_UNIT_FIELDS, IPRED_UNIT_FIELDS, bolus_right_limit_text, converted_concentration, original_qualifier, pc_result_unit, same_concentration_scale, is_censored_result, is_missing_observation, is_not_done, spec_lloq, lloq_for_unit, measurement_text, pc_concentration, pc_limit
    from pc_timing import collection_time, dose_phase, finite_hours, format_duration, timestamp, timestamp_resolution_s
    from dose_regimen import positive_number, validate_dose_reference
    from export_fixture_context import CONTEXT_FIELDS, attach_context, resolve_fixture_context, validate_context
except ModuleNotFoundError:
    from tools.cli_output import print_cli_message
    from tools.assay import BOLUS_RIGHT_LIMIT_UNIT_FIELDS, IPRED_UNIT_FIELDS, bolus_right_limit_text, converted_concentration, original_qualifier, pc_result_unit, same_concentration_scale, is_censored_result, is_missing_observation, is_not_done, spec_lloq, lloq_for_unit, measurement_text, pc_concentration, pc_limit
    from tools.pc_timing import collection_time, dose_phase, finite_hours, format_duration, timestamp, timestamp_resolution_s
    from tools.dose_regimen import positive_number, validate_dose_reference
    from tools.export_fixture_context import CONTEXT_FIELDS, attach_context, resolve_fixture_context, validate_context


@dataclass(frozen=True)
class SdtmLikeResult:
    out_dir: Path
    files: dict[str, Path]
    counts: dict[str, int]
    warnings: list[str]


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"CSV is empty: {path}")
        return list(reader.fieldnames), list(reader)


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _format_value(row.get(field, "")) for field in fieldnames})


def _ensure_fields(fieldnames: list[str], extra_fields: list[str]) -> list[str]:
    return list(fieldnames) + [field for field in extra_fields if field not in fieldnames]


def _require_columns(*, domain: str, fieldnames: list[str], required: list[str]) -> None:
    present = set(fieldnames)
    missing = [field for field in required if field not in present]
    if missing:
        raise ValueError(f"Existing {domain} CSV is missing required columns: {', '.join(missing)}")


def _validate_existing_domain_csv(*, domain: str, fieldnames: list[str]) -> None:
    required_by_domain = {
        "DM": ["USUBJID"],
        "VS": ["USUBJID", "VSTESTCD", "VSSTRESN"],
        "LB": ["USUBJID", "LBTESTCD", "LBSTRESN"],
        "EX": ["USUBJID", "EXTRT", "EXDOSE", "EXROUTE"],
        "PC": ["USUBJID"],
    }
    _require_columns(domain=domain, fieldnames=fieldnames, required=required_by_domain[domain])
    if domain == "PC":
        match_columns = {"PCTPTNUM", "TPTNUM", "PCTPT", "TPT", "PCELTM", "PCDTC", "TIME_H", "NOMTIME_H", "TIME", "time"}
        if not match_columns.intersection(fieldnames):
            raise ValueError(
                "Existing PC CSV needs at least one matching column: "
                "PCTPTNUM, PCTPT, PCELTM, PCDTC, TIME_H, NOMTIME_H, TIME, or time"
            )


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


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


def _to_int_string(value: object) -> str:
    parsed = _to_float(value)
    if parsed is None:
        return ""
    return str(int(round(parsed)))


def _subject_key(study_id: str, subject_id: object, fallback: int = 1) -> str:
    raw = str(subject_id or "").strip()
    parsed = _to_float(raw)
    if parsed is not None:
        return f"{study_id}-{int(round(parsed)):03d}"
    cleaned = "".join(ch for ch in raw.upper() if ch.isalnum())
    suffix = cleaned or f"{fallback:03d}"
    return f"{study_id}-{suffix}"


def _subject_match_key(row: dict[str, Any]) -> str:
    return str(row.get("ID") or row.get("id") or row.get("SUBJID") or row.get("USUBJID") or "").strip()


def _format_number(value: float, digits: int = 6) -> str:
    if abs(value) < 1e-12:
        value = 0.0
    return f"{value:.{digits}f}".rstrip("0").rstrip(".")


def _format_value(value: object) -> str:
    if isinstance(value, float):
        return _format_number(value)
    if value is None:
        return ""
    return str(value)


def _is_blank(value: object) -> bool:
    return value is None or str(value).strip() == ""


def _norm_text(value: object) -> str:
    return str(value or "").strip().upper()


def _norm_num(value: object) -> str:
    parsed = _to_float(value)
    if parsed is None:
        return ""
    return _format_number(parsed)


def _clean_title(title: str) -> str:
    cleaned = title.split("(")[0].strip()
    return cleaned.upper() if cleaned else "STUDY DRUG"


def _study_id(spec: dict[str, Any], rows: list[dict[str, str]]) -> str:
    from_rows = next((row.get("STUDYID") for row in rows if row.get("STUDYID")), None)
    if from_rows:
        return str(from_rows)
    return str(((spec.get("study") or {}).get("id")) or "SYNTH_PK_STUDY")


def _spec_drug_name(spec: dict[str, Any]) -> str:
    title = str(((spec.get("study") or {}).get("title")) or ((spec.get("study") or {}).get("id")) or "Study Drug")
    return _clean_title(title)


def _spec_route(spec: dict[str, Any]) -> str:
    route = str(((spec.get("regimen") or {}).get("route")) or "").strip().lower()
    if route in {"oral", "po"}:
        return "ORAL"
    if route in {"iv", "iv_bolus", "iv_infusion", "intravenous"}:
        return "INTRAVENOUS"
    if route in {"sc", "subcutaneous"}:
        return "SUBCUTANEOUS"
    if route in {"im", "intramuscular"}:
        return "INTRAMUSCULAR"
    return route.upper() or "UNKNOWN"


def _arm_dose(spec: dict[str, Any], arm: str) -> float | None:
    arms = ((spec.get("regimen") or {}).get("arms")) or {}
    arm_block = arms.get(arm) or (next(iter(arms.values())) if arms else {})
    return _to_float((arm_block or {}).get("dose_mg"))


def _arm_infusion_h(spec: dict[str, Any], arm: str) -> float:
    regimen = spec.get("regimen") or {}
    if str(regimen.get("route") or "").lower() not in {"iv", "intravenous", "iv_infusion"}:
        return 0.0
    arms = regimen.get("arms") or {}
    arm_block = arms.get(arm) or (next(iter(arms.values())) if arms else {})
    infusion_h = _to_float((arm_block or {}).get("infusion_h")) or 0.0
    if infusion_h < 0:
        return 0.0
    return infusion_h


def _is_predose(row: dict[str, Any]) -> bool:
    phase = dose_phase(row.get("DOSE_PHASE")) or dose_phase(row.get("PCTPT") or row.get("TPT"))
    return phase == "PREDOSE"


def _specimen_limit(
    sample: dict[str, str], unit: str, selected: str, skeleton: dict[str, str] | None, *, empty_skeleton: bool,
) -> float | None:
    limit = pc_limit(sample, unit, result_field=selected)
    if skeleton is None:
        return limit
    # A blank skeleton may inherit the unit of the selected clinical result.
    source_column = {"PCSTRESN": "PCSTRESU", "PCSTRESC": "PCSTRESU", "PCORRES": "PCORRESU"}.get(
        selected, f"{selected}_UNIT")
    if not _row_value_case_insensitive(skeleton, [source_column, f"{selected}U", "CONC_UNIT", "CONCU", "UNIT"]):
        skeleton = {**skeleton, source_column: pc_result_unit(sample, selected) or unit}
    planned = pc_limit(skeleton, unit, result_field=selected, planned_limit=empty_skeleton)
    if planned is None:
        return limit
    if limit is not None and not math.isclose(limit, planned, rel_tol=1e-12, abs_tol=0):
        raise ValueError(f"Conflicting sample and skeleton censoring limits: {limit:g} and {planned:g} {unit}")
    return planned


def _pc_result(
    conc: float | None, unit: str, lloq: tuple[float, str] | None, *, sample: dict[str, str] | None = None,
    field: str | None = None, skeleton: dict[str, str] | None = None, empty_skeleton: bool = False,
) -> dict[str, str]:
    row = sample or {}
    clinical_result = field in {None, "PCORRES", "PCSTRESN", "PCSTRESC", "DV"}
    not_done = is_not_done(row)
    censored = not not_done and is_censored_result(row)
    # The fixture can deliberately exclude a measured predose zero with MDV=1.
    # In other MDV rows a numeric placeholder does not represent a measurement.
    excluded = is_missing_observation(row)
    if not_done or (excluded and not (_is_predose(row) and conc == 0)):
        conc = None
    elif excluded and any(field.upper() == "DV" for field in row):
        # A model prediction of zero cannot restore an absent measured DV.
        if _to_float(_row_value_case_insensitive(row, ["DV"])) != 0:
            conc = None
    standard = _row_value_case_insensitive(row, ["PCSTRESU"]) if clinical_result else ""
    if standard and not same_concentration_scale(unit, standard):
        if conc is not None:
            conc = converted_concentration(conc, unit, standard)
        unit = standard
    default_limit = lloq_for_unit(lloq, unit)
    limit = _specimen_limit(row, unit, field or "DV", skeleton, empty_skeleton=empty_skeleton)
    if limit is None:
        limit = default_limit
    threshold = measurement_text(limit) if limit is not None else ""
    blq = censored or (conc is not None and limit is not None and conc < limit)
    value = "" if conc is None else measurement_text(conc)
    result = value
    if blq:
        result = f"<{threshold}" if threshold else "BLQ"
    original_unit = _row_value_case_insensitive(row, ["PCORRESU"]) if clinical_result or censored else ""
    original_unit = original_unit or unit
    original_text = _row_value_case_insensitive(row, ["PCORRES"])
    qualifier = original_qualifier(row) if censored else None
    if qualifier and qualifier[1]:
        original_result, original_unit = qualifier
    elif blq and limit is not None:
        original_limit = converted_concentration(limit, unit, original_unit)
        original_result = f"<{measurement_text(original_limit)}"
    elif conc is not None and not blq and clinical_result and _to_float(original_text) is not None:
        original_result = original_text
    elif conc is not None and not blq and original_unit != unit:
        original_result = measurement_text(converted_concentration(conc, unit, original_unit))
    else:
        original_result = result
    return {
        "PCORRES": original_result,
        "PCORRESU": original_unit,
        "PCSTRESC": result,
        "PCSTRESU": unit,
        "PCSTRESN": "" if blq else value,
        "PCLLOQ": threshold,
        "PCSTAT": "NOT DONE" if not_done else "",
        "PCREASND": _row_value_case_insensitive(row, ["PCREASND"]) if not_done else "",
        "PCMDV": "1" if excluded or (conc is None and not blq) else _row_value_case_insensitive(row, ["PCMDV", "MDV"]),
    }


def _iso_from_hours(start: datetime, hours: float | None) -> str:
    if hours is None:
        return start.isoformat(timespec="seconds")
    return (start + timedelta(hours=hours)).isoformat()


def _sex_from_row(row: dict[str, str]) -> str:
    sex = str(row.get("SEX") or row.get("SEX_CHAR") or "").strip().upper()
    if sex.startswith("F"):
        return "F"
    if sex.startswith("M"):
        return "M"
    return "U"


def _height_from_subject(subject: dict[str, Any], rng: random.Random) -> float:
    for key in ("HEIGHT_CM", "HTCM", "HEIGHT", "VSHEIGHT"):
        parsed = _to_float(subject.get(key))
        if parsed is not None and parsed > 0:
            return parsed
    sex = _sex_from_row(subject)
    wt = _to_float(subject.get("WT")) or 70.0
    base = 176.0 if sex == "M" else 163.0 if sex == "F" else 169.0
    wt_adjust = 0.18 * (wt - (78.0 if sex == "M" else 64.0 if sex == "F" else 70.0))
    height = base + wt_adjust + rng.normalvariate(0.0, 5.5)
    return min(max(height, 140.0), 205.0)


def _bmi(weight_kg: float, height_cm: float) -> float:
    return weight_kg / ((height_cm / 100.0) ** 2)


def _bsa(weight_kg: float, height_cm: float) -> float:
    return math.sqrt((height_cm * weight_kg) / 3600.0)


def _creatinine_mg_dl(subject: dict[str, Any], rng: random.Random) -> float:
    sex = _sex_from_row(subject)
    age = _to_float(subject.get("AGE")) or 50.0
    wt = _to_float(subject.get("WT")) or 70.0
    base = 0.9 if sex == "M" else 0.72 if sex == "F" else 0.8
    age_shift = max(age - 50.0, 0.0) * 0.004
    wt_shift = (wt - (78.0 if sex == "M" else 64.0 if sex == "F" else 70.0)) * 0.002
    value = base + age_shift + wt_shift + rng.normalvariate(0.0, 0.08)
    return min(max(value, 0.45), 1.8)


def _first_by_subject(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    subjects: dict[str, dict[str, str]] = {}
    for row in rows:
        key = _subject_match_key(row)
        if key and key not in subjects:
            subjects[key] = row
    if not subjects:
        raise ValueError("No subjects found in clinical_samples.csv.")
    return subjects


def _apply_checked_regimen(rows: list[dict[str, str]], spec: dict[str, Any]) -> None:
    """Reconcile the supplied exposure fields before collapsing rows to one subject."""
    regimen = spec.get("regimen") or {}
    reference = regimen.get("dose_reference")
    if reference is None:
        return
    issues = validate_dose_reference(spec)
    if issues:
        raise ValueError("; ".join(issues))

    arms = regimen.get("arms") or {}
    declared_arms: dict[str, str] = {}
    for row in rows:
        subject = _subject_match_key(row)
        for field in ("ARM", "ACTARM"):
            arm = str(row.get(field) or "").strip()
            if not arm:
                continue
            if arm not in arms or arm != declared_arms.get(subject, arm):
                raise ValueError(
                    f"Subject {subject}: {field}={arm!r} conflicts with the source_checked regimen or another input row."
                )
            declared_arms[subject] = arm

    sole_arm = next(iter(arms)) if len(arms) == 1 else None
    fixed_weight = reference.get("reference_weight_kg")
    for row in rows:
        subject = _subject_match_key(row)
        arm = declared_arms.get(subject, sole_arm)
        if arm is None:
            raise ValueError(f"Subject {subject}: ARM is required to resolve the source_checked regimen.")
        row["ARM"] = row["ACTARM"] = arm
        expected = {"DOSE_MG": arms[arm]["dose_mg"]}
        if fixed_weight is not None:
            expected["WT"] = fixed_weight
        for field, value in expected.items():
            if not _is_blank(row.get(field)):
                supplied = positive_number(row[field], f"Subject {subject}: {field}")
                if not math.isclose(supplied, float(value), rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError(f"Subject {subject}: {field}={supplied} disagrees with source_checked value {value} for arm {arm}.")
            row[field] = str(value)


def _load_subjects(
    *,
    clinical_rows: list[dict[str, str]],
    subjects_csv: Path | None,
    study_id: str,
    generated_ex_spec: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    subject_rows = _read_csv(subjects_csv)[1] if subjects_csv is not None else []
    if generated_ex_spec is not None:
        _apply_checked_regimen([*subject_rows, *clinical_rows], generated_ex_spec)
    clinical_subjects = _first_by_subject(clinical_rows)
    if subjects_csv is None:
        return [_normalize_subject(row, study_id=study_id) for row in clinical_subjects.values()], []

    normalized: list[dict[str, Any]] = []
    warnings: list[str] = []
    clinical_by_id = {_subject_match_key(row): row for row in clinical_subjects.values()}
    clinical_ids = {key for key in clinical_by_id if key}
    subject_ids = {_subject_match_key(row) for row in subject_rows if _subject_match_key(row)}
    subjects_without_pc = sorted(subject_ids - clinical_ids)
    pc_without_subjects = sorted(clinical_ids - subject_ids)
    if subjects_without_pc or pc_without_subjects:
        warnings.append(
            "subject ID mismatch between subjects_csv and clinical_samples: "
            f"subjects_without_pc={subjects_without_pc}, pc_without_subjects={pc_without_subjects}"
        )
    for row in subject_rows:
        merged = dict(row)
        clinical = clinical_by_id.get(_subject_match_key(row))
        if clinical:
            for key in ("USUBJID", "STUDYID", "SEX_CHAR"):
                if key in clinical and key not in merged:
                    merged[key] = clinical[key]
        normalized.append(_normalize_subject(merged, study_id=study_id))
    if not normalized:
        raise ValueError(f"No subject rows found in {subjects_csv}")
    return normalized, warnings


def _normalize_subject(row: dict[str, Any], *, study_id: str) -> dict[str, Any]:
    subject_id = _subject_match_key(row)
    if not subject_id:
        raise ValueError("Subject row is missing ID/USUBJID.")
    usubjid = str(row.get("USUBJID") or _subject_key(study_id, subject_id)).strip()
    sex = _sex_from_row(row)
    return {
        "STUDYID": str(row.get("STUDYID") or study_id),
        "ID": subject_id,
        "USUBJID": usubjid,
        "SUBJID": subject_id,
        "ARM": str(row.get("ARM") or "A"),
        "ACTARM": str(row.get("ACTARM") or row.get("ARM") or "A"),
        "AGE": _to_int_string(row.get("AGE")),
        "SEX": sex,
        "WT": _to_float(row.get("WT")) or 70.0,
        "DOSE_MG": _to_float(row.get("DOSE_MG")),
        "HEIGHT_CM": _to_float(row.get("HEIGHT_CM") or row.get("HEIGHT")),
    }


def _make_dm(subjects: list[dict[str, Any]], *, study_start: datetime) -> list[dict[str, Any]]:
    return [
        {
            "STUDYID": subject["STUDYID"],
            "DOMAIN": "DM",
            "USUBJID": subject["USUBJID"],
            "SUBJID": subject["SUBJID"],
            "RFSTDTC": study_start.date().isoformat(),
            "RFENDTC": study_start.date().isoformat(),
            "ARM": subject["ARM"],
            "ACTARM": subject["ACTARM"],
            "AGE": subject["AGE"],
            "AGEU": "YEARS",
            "SEX": subject["SEX"],
        }
        for subject in subjects
    ]


def _make_vs(subjects: list[dict[str, Any]], *, study_start: datetime, seed: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    rng = random.Random(seed)
    tests = [
        ("HEIGHT", "Height", "cm"),
        ("WEIGHT", "Weight", "kg"),
        ("BMI", "Body Mass Index", "kg/m2"),
        ("BSA", "Body Surface Area", "m2"),
    ]
    for subject in subjects:
        wt = float(subject["WT"])
        height = float(subject["HEIGHT_CM"] or _height_from_subject(subject, rng))
        values = {
            "HEIGHT": height,
            "WEIGHT": wt,
            "BMI": _bmi(wt, height),
            "BSA": _bsa(wt, height),
        }
        for seq, (testcd, test, unit) in enumerate(tests, start=1):
            rows.append(
                {
                    "STUDYID": subject["STUDYID"],
                    "DOMAIN": "VS",
                    "USUBJID": subject["USUBJID"],
                    "VSSEQ": seq,
                    "VSTESTCD": testcd,
                    "VSTEST": test,
                    "VSORRES": values[testcd],
                    "VSORRESU": unit,
                    "VSSTRESN": values[testcd],
                    "VSSTRESU": unit,
                    "VSDTC": study_start.date().isoformat(),
                    "VISITNUM": 1,
                    "VISIT": "Baseline",
                    "VSTPT": "Baseline",
                    "VSTPTNUM": 0,
                }
            )
    return rows


def _make_lb(subjects: list[dict[str, Any]], *, study_start: datetime, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 1000)
    rows: list[dict[str, Any]] = []
    for subject in subjects:
        scr = _creatinine_mg_dl(subject, rng)
        rows.append(
            {
                "STUDYID": subject["STUDYID"],
                "DOMAIN": "LB",
                "USUBJID": subject["USUBJID"],
                "LBSEQ": 1,
                "LBTESTCD": "CREAT",
                "LBTEST": "Creatinine",
                "LBCAT": "CHEMISTRY",
                "LBORRES": scr,
                "LBORRESU": "mg/dL",
                "LBSTRESN": scr,
                "LBSTRESU": "mg/dL",
                "LBDTC": study_start.date().isoformat(),
                "VISITNUM": 1,
                "VISIT": "Baseline",
                "LBTPT": "Baseline",
                "LBTPTNUM": 0,
            }
        )
    return rows


def _make_ex(
    subjects: list[dict[str, Any]],
    *,
    spec: dict[str, Any],
    study_start: datetime,
) -> list[dict[str, Any]]:
    route = _spec_route(spec)
    drug_name = _spec_drug_name(spec)
    rows: list[dict[str, Any]] = []
    for seq, subject in enumerate(subjects, start=1):
        dose = subject.get("DOSE_MG") or _arm_dose(spec, str(subject.get("ARM") or "A")) or ""
        infusion_h = _arm_infusion_h(spec, str(subject.get("ARM") or "A"))
        rows.append(
            {
                "STUDYID": subject["STUDYID"],
                "DOMAIN": "EX",
                "USUBJID": subject["USUBJID"],
                "EXSEQ": seq,
                "EXTRT": drug_name,
                # Preserve the inputs to AMT / EXINFH in the downstream RATE.
                "EXDOSE": format(dose, ".16g") if dose != "" else "",
                "EXDOSU": "mg",
                "EXROUTE": route,
                "EXINFH": format(infusion_h, ".16g"),
                "EXSTDTC": study_start.isoformat(),
                "EXENDTC": (study_start + timedelta(hours=infusion_h)).isoformat(),
                "EXARM": subject["ARM"],
                "EXACTARM": subject["ACTARM"],
            }
        )
    return rows


def _row_value_case_insensitive(row: dict[str, str], keys: list[str]) -> str:
    lower_map = {key.lower(): value for key, value in row.items()}
    for key in keys:
        value = row.get(key)
        if not _is_blank(value):
            return str(value).strip()
        value = lower_map.get(key.lower())
        if not _is_blank(value):
            return str(value).strip()
    return ""


def _pc_conc_unit_from_row(row: dict[str, str], *, conc_col: str | None, conc_unit: str | None, default_unit: str) -> str:
    unit = pc_result_unit(row, conc_col)
    if not _is_blank(conc_unit):
        requested = str(conc_unit).strip()
        if unit and not same_concentration_scale(unit, requested):
            raise ValueError(f"Declared sample unit {unit!r} differs from requested PC concentration unit {requested!r}")
        return requested
    return unit or default_unit


def _collection_clocks(instant: datetime | None, elapsed: float | None, study_start: datetime) -> tuple[float | None, float | None]:
    """Return absolute UTC hours and hours on the configured study clock when known."""
    if instant is None and elapsed is not None:
        try:
            instant = study_start + timedelta(hours=elapsed)
        except OverflowError:
            return None, None
    utc = None
    if instant is not None:
        if instant.tzinfo is not None:
            utc = instant.timestamp() / 3600
        if (instant.tzinfo is None) == (study_start.tzinfo is None):
            elapsed = (instant - study_start).total_seconds() / 3600
    return utc, elapsed


def _flag_pc_baseline(pc_rows: list[dict], ex_rows: list[dict], study_start: datetime) -> None:
    """Select the last measured pre-first-dose result for each subject and analyte."""
    doses_by_subject = defaultdict(list)
    dose_clocks = {}
    for row in ex_rows:
        doses_by_subject[row["USUBJID"]].append(row)
        clocks = _collection_clocks(timestamp(row.get("EXSTDTC")), finite_hours(row.get("EXTIME_H")), study_start)
        dose_clocks.setdefault(row["USUBJID"], []).append(clocks)
    first_dose = {
        # An incomplete clock cannot establish which exposure came first.
        subject: tuple(min(times) if None not in times else None for times in zip(*clocks))
        for subject, clocks in dose_clocks.items()
    }

    latest = {}
    for row in pc_rows:
        row["PCBLFL"] = ""
        subject = row["USUBJID"]
        if subject not in first_dose or row.get("PCSTAT"):
            continue
        if is_missing_observation(row) and not is_censored_result(row):
            if not (_is_predose(row) and _to_float(row.get("PCSTRESN")) == 0):
                continue
        if all(_is_blank(row.get(k)) for k in ("PCSTRESC", "PCSTRESN", "PCORRES")):
            continue
        instant, elapsed = collection_time(row, origin=study_start, doses=doses_by_subject[subject])
        clocks = _collection_clocks(instant, elapsed, study_start)
        delta = next((pc - ex for pc, ex in zip(clocks, first_dose[subject])
                      if pc is not None and ex is not None), None)
        if delta is None or delta > 0:
            continue
        if delta == 0 and not _is_predose(row):
            continue
        key = (subject, row.get("PCTESTCD"), row.get("PCSPEC"))
        if key not in latest or delta > latest[key][0]:
            latest[key] = (delta, row)
    for _, row in latest.values():
        row["PCBLFL"] = "Y"


def _first_dose_hours(doses: list[dict], study_start: datetime) -> float | None:
    times = [_collection_clocks(timestamp(dose.get("EXSTDTC")), finite_hours(dose.get("EXTIME_H")), study_start)[1]
             for dose in doses]
    return min(times) if times and None not in times else None


def _make_pc(
    clinical_rows: list[dict[str, str]],
    *,
    study_id: str,
    study_start: datetime,
    ex_rows: list[dict],
    conc_col: str | None,
    conc_unit: str | None,
    default_unit: str = "ng/mL",
    lloq: tuple[float, str] | None = None,
) -> list[dict[str, Any]]:
    helper_fields = [
        field
        for field in ("TIME_H", "NOMTIME_H", "TROUGHFL", "SSNCAFL", "TAD_H", "DOSESEQ_REF", "DOSE_PHASE", "IPRED_0PLUS")
        if any(field in row for row in clinical_rows)
    ]
    repeated_pc = any(field in helper_fields for field in ("TROUGHFL", "SSNCAFL"))
    doses_by_subject = defaultdict(list)
    for dose in ex_rows:
        doses_by_subject[dose["USUBJID"]].append(dose)
    first_dose_hours = {subject: _first_dose_hours(doses, study_start) for subject, doses in doses_by_subject.items()}
    subject_pc_seq: dict[str, int] = {}
    rows: list[dict[str, Any]] = []
    for seq, row in enumerate(clinical_rows, start=1):
        usubjid = str(row.get("USUBJID") or _subject_key(study_id, _subject_match_key(row), fallback=seq))
        subject_pc_seq[usubjid] = subject_pc_seq.get(usubjid, 0) + 1
        time_h = _to_float(row.get("TIME_H") or row.get("time") or row.get("TIME"))
        field, conc = pc_concentration(row, preferred=conc_col, prefer_dv=True)
        field = field or conc_col
        unit = _pc_conc_unit_from_row(row, conc_col=field, conc_unit=conc_unit, default_unit=default_unit)
        dose_time = first_dose_hours.get(usubjid)
        pc_row = {
            "STUDYID": str(row.get("STUDYID") or study_id),
            "DOMAIN": "PC",
            "USUBJID": usubjid,
            "PCSEQ": subject_pc_seq[usubjid] if repeated_pc else seq,
            "PCTESTCD": "DRUGCONC",
            "PCTEST": "Drug Concentration",
            **_pc_result(conc, unit, lloq, sample=row, field=field),
            "PCDTC": _iso_from_hours(study_start, time_h) if time_h is not None else "",
            "PCTPT": row.get("TPT") or "",
            "PCTPTNUM": row.get("TPTNUM") or "",
            "PCELTM": format_duration(time_h - dose_time) if time_h is not None and dose_time is not None else "",
        }
        for field in helper_fields:
            pc_row[field] = row.get(field) or ""
        if "IPRED_0PLUS" in pc_row:
            pc_row["IPRED_0PLUS"] = bolus_right_limit_text(row, pc_row["PCSTRESU"])
        rows.append(pc_row)
    return rows


def _clinical_pc_match_map(
    clinical_rows: list[dict[str, str]],
    *,
    study_id: str,
) -> dict[tuple[str, str, str], set[int]]:
    """Match visits by their subject and timing even if the measurement is missing."""
    match_map: dict[tuple[str, str, str], set[int]] = defaultdict(set)
    for seq, row in enumerate(clinical_rows, start=1):
        usubjid = str(row.get("USUBJID") or _subject_key(study_id, _subject_match_key(row), fallback=seq))
        tptnum = _norm_num(row.get("TPTNUM"))
        if tptnum:
            match_map[("tptnum", usubjid, tptnum)].add(seq - 1)
        tpt = _norm_text(row.get("TPT"))
        if tpt:
            match_map[("tpt", usubjid, tpt)].add(seq - 1)
        time_h = _norm_num(row.get("TIME_H") or row.get("time") or row.get("TIME"))
        nominal = _norm_num(row.get("NOMTIME_H"))
        if nominal:
            match_map[("nominal", usubjid, nominal)].add(seq - 1)
        if time_h:
            match_map[("time", usubjid, time_h)].add(seq - 1)
    return match_map


def _existing_pc_keys(row: dict[str, str], *, study_start: datetime, doses: list[dict]) -> list[tuple[str, str, str]]:
    usubjid = str(row.get("USUBJID") or _subject_match_key(row)).strip()
    keys: list[tuple[str, str, str]] = []
    if not usubjid:
        return keys
    tptnum = _norm_num(row.get("PCTPTNUM") or row.get("TPTNUM"))
    if tptnum:
        keys.append(("tptnum", usubjid, tptnum))
    tpt = _norm_text(row.get("PCTPT") or row.get("TPT"))
    if tpt:
        keys.append(("tpt", usubjid, tpt))
    _, elapsed = collection_time(row, origin=study_start, doses=doses)
    time_h = _norm_num(elapsed)
    if time_h:
        keys.append(("time", usubjid, time_h))
    nominal = _norm_num(row.get("NOMTIME_H"))
    if nominal:
        keys.append(("nominal", usubjid, nominal))
    return keys


def _check_fill_times(row: dict[str, str], sample: dict[str, str], study_start: datetime, doses: list[dict]) -> None:
    """Compare a proposed fill to every comparable time already supplied by the skeleton."""
    actual = finite_hours(sample.get("TIME_H") or sample.get("time") or sample.get("TIME"))
    nominal = finite_hours(sample.get("NOMTIME_H"))

    def check(field: str, supplied: float | None, expected: float | None, tolerance_h: float = 1e-6) -> None:
        if expected is not None and supplied is not None and abs(supplied - expected) > tolerance_h:
            raise ValueError(
                f"Existing PC keys conflict for {row['USUBJID']}: {field} implies {supplied:g} h, "
                f"but the matched clinical sample has {expected:g} h."
            )

    check("NOMTIME_H", finite_hours(row.get("NOMTIME_H")), nominal)
    for field in ("TIME_H", "TIME", "time"):
        check(field, finite_hours(row.get(field)), actual)
    instant = timestamp(row.get("PCDTC"))
    if instant is not None:
        # An ISO time may be truncated to minutes, seconds, or fractional seconds.
        tick_s = timestamp_resolution_s(row["PCDTC"])
        _, elapsed = _collection_clocks(instant, None, study_start)
        check("PCDTC", elapsed, actual, max(tick_s / 3600, 1e-10))
    if row.get("PCELTM"):
        ref = {field: row.get(field) for field in ("PCELTM", "PCRFTDTC", "PCTPTREF", "DOSESEQ_REF", "SSNCAFL")}
        _, elapsed = collection_time(ref, origin=study_start, doses=doses)
        if elapsed is None and actual is not None:
            raise ValueError(f"Existing PC keys conflict for {row['USUBJID']}: cannot resolve the PCELTM reference")
        check("PCELTM", elapsed, actual)


def _fill_existing_pc_skeleton(
    *,
    pc_csv: Path,
    study_start: datetime,
    ex_rows: list[dict],
    clinical_rows: list[dict[str, str]],
    study_id: str,
    conc_col: str | None,
    conc_unit: str | None,
    default_unit: str = "ng/mL",
    overwrite_existing_pc_conc: bool,
    lloq: tuple[float, str] | None,
) -> tuple[list[str], list[dict[str, str]], list[str]]:
    fieldnames, pc_rows = _read_csv(pc_csv)
    _validate_existing_domain_csv(domain="PC", fieldnames=fieldnames)
    out_fields = _ensure_fields(fieldnames, ["PCORRES", "PCORRESU", "PCSTRESC", "PCSTRESN", "PCSTRESU", "PCLLOQ", "PCSTAT", "PCREASND", "PCBLFL", "PCMDV"])
    match_map = _clinical_pc_match_map(clinical_rows, study_id=study_id)
    phase_fields = [f for f in ("DOSE_PHASE", "IPRED_0PLUS") if any(f in r for r in clinical_rows)]
    out_fields = _ensure_fields(out_fields, phase_fields)
    tag_right_limit = "IPRED_0PLUS" in phase_fields and any(f.upper() in IPRED_UNIT_FIELDS for f in out_fields)
    if tag_right_limit:
        out_fields = _ensure_fields(out_fields, ["IPRED_0PLUS_UNIT"])
    matched = 0
    unmatched_blank = 0
    doses_by_subject = defaultdict(list)
    for dose in ex_rows:
        doses_by_subject[dose["USUBJID"]].append(dose)
    for row in pc_rows:
        doses = doses_by_subject[row.get("USUBJID")]
        censored = is_censored_result(row)
        not_done = is_not_done(row)
        has_existing = censored or is_missing_observation(row) or any(
            not _is_blank(row.get(key)) for key in ("PCSTRESN", "PCORRES", "PCSTRESC")
        )
        filling = overwrite_existing_pc_conc or not has_existing
        keys = _existing_pc_keys(row, study_start=study_start, doses=doses)
        matches = [match_map[key] for key in keys if key in match_map]
        candidates = set.intersection(*matches) if matches else set()
        if (filling and matches and not candidates
                and (instant := timestamp(row.get("PCDTC"))) is not None
                and (instant.tzinfo is None) == (study_start.tzinfo is None)
                and all(_is_blank(row.get(field)) for field in ("TIME_H", "TIME", "time"))):
            # A rounded timestamp can fall on another sample's exact hour.
            # Use the visit keys and check the timestamp at its recorded precision below.
            visit_matches = [match_map[key] for key in keys if key[0] != "time" and key in match_map]
            if visit_matches:
                candidates = set.intersection(*visit_matches)
        if filling and matches and len(candidates) != 1:
            raise ValueError(f"Existing PC keys conflict or match multiple samples: {keys}")
        sample = clinical_rows[next(iter(candidates))] if len(candidates) == 1 else None
        if filling and sample is not None:
            _check_fill_times(row, sample, study_start, doses)
            phases = {dose_phase(value) for value in (
                row.get("DOSE_PHASE"), row.get("PCTPT"), sample.get("DOSE_PHASE"), sample.get("TPT"),
            )}
            if {"PREDOSE", "POSTDOSE"}.issubset(phases):
                raise ValueError(f"Existing PC keys conflict for {row['USUBJID']}: pre-dose and post-dose collections differ")
        if sample is not None and _is_blank(row.get("NOMTIME_H")) and not _is_blank(sample.get("NOMTIME_H")):
            out_fields = _ensure_fields(out_fields, ["NOMTIME_H"])
            row["NOMTIME_H"] = sample["NOMTIME_H"]
        if not_done and not overwrite_existing_pc_conc:
            continue
        if has_existing and not overwrite_existing_pc_conc:
            # Keep original and standardized results in their own concentration units.
            original_unit = str(row.get("PCORRESU") or "").strip()
            standard_unit = str(row.get("PCSTRESU") or "").strip()
            same_unit = original_unit == standard_unit or bool(
                original_unit and standard_unit and same_concentration_scale(original_unit, standard_unit)
            )
            if censored:
                result_unit = str(row.get("PCSTRESU") or row.get("PCORRESU") or "").strip()
                measured_field, _ = pc_concentration(row)
                limit = pc_limit(row, result_unit, result_field=measured_field or "DV")
                if limit is not None:
                    row["PCLLOQ"] = measurement_text(limit)
                original = str(row.get("PCORRES") or "").strip()
                standard = str(row.get("PCSTRESC") or "").strip()
                if (not standard or _to_float(standard) is not None) and not _is_blank(row.get("PCLLOQ")):
                    standard = f"<{row['PCLLOQ']}"
                if not standard or _to_float(standard) is not None:
                    standard = original if same_unit and original and _to_float(original) is None else "BLQ"
                if same_unit and (not original or _to_float(original) is not None):
                    original = standard
                row.update(PCORRES=original, PCSTRESC=standard, PCSTRESN="", PCSTAT="", PCREASND="")
            elif _is_blank(row.get("PCSTRESC")):
                row["PCSTRESC"] = row.get("PCSTRESN") or (row.get("PCORRES", "") if same_unit else "")
        if sample is None:
            if not has_existing:
                unmatched_blank += 1
            continue
        matched += 1
        field, conc = pc_concentration(sample, preferred=conc_col, prefer_dv=True)
        field = field or conc_col
        unit = _pc_conc_unit_from_row(sample, conc_col=field, conc_unit=conc_unit, default_unit=default_unit)
        if overwrite_existing_pc_conc or not has_existing:
            result = _pc_result(conc, unit, lloq, sample=sample, field=field,
                                skeleton=row, empty_skeleton=not has_existing)
            for unit_field in ("PCORRESU", "PCSTRESU"):
                existing_unit = str(row.get(unit_field) or "").strip()
                if existing_unit:
                    if not same_concentration_scale(existing_unit, result[unit_field]):
                        raise ValueError(f"Existing PC {unit_field} {existing_unit!r} differs from sample unit {result[unit_field]!r}.")
                    result[unit_field] = existing_unit
            row.update(result)
            if overwrite_existing_pc_conc:
                for field in row:
                    if field.upper() in {"CENS", "BLQ"}:
                        row[field] = "1" if is_censored_result(result) else "0"
                    elif field.upper() == "MDV":
                        row[field] = row["PCMDV"]
            # LLOQ/LIMIT follows the selected field in the filled PC record;
            # its unit may differ from the unit on the empty skeleton.
            for key in row:
                if key.upper() not in {"LIMIT", "LLOQ"} or not (overwrite_existing_pc_conc or _to_float(row[key])):
                    continue
                limit_text = result["PCLLOQ"]
                if limit_text:
                    measured_field, _ = pc_concentration(row)
                    legacy_unit = pc_result_unit(row, measured_field or "DV") or result["PCSTRESU"]
                    limit_text = measurement_text(converted_concentration(float(limit_text), result["PCSTRESU"], legacy_unit))
                row[key] = limit_text
            for field in phase_fields:
                if field == "DOSE_PHASE" and dose_phase(row.get(field)):
                    row[field] = dose_phase(row[field])
                elif field == "IPRED_0PLUS":
                    right_limit = bolus_right_limit_text(sample, row["PCSTRESU"])
                    row[field] = right_limit
                    if tag_right_limit:
                        row["IPRED_0PLUS_UNIT"] = ""
                    for key in row:
                        if key.upper() == field:
                            row[key] = right_limit
                        elif key.upper() in BOLUS_RIGHT_LIMIT_UNIT_FIELDS:
                            row[key] = row["PCSTRESU"] if right_limit else ""
                else:
                    row[field] = sample.get(field, "")
            if _is_blank(row.get("PCTPT")) and sample.get("TPT"):
                out_fields = _ensure_fields(out_fields, ["PCTPT"])
                row["PCTPT"] = sample["TPT"]
            if all(_is_blank(row.get(field)) for field in ("TIME_H", "TIME", "time")):
                # Preserve the verified sample hour even when PCDTC has a coarser precision.
                time = finite_hours(sample.get("TIME_H") or sample.get("time") or sample.get("TIME"))
                instant = timestamp(row.get("PCDTC"))
                same_clock = instant is None or (instant.tzinfo is None) == (study_start.tzinfo is None)
                if time is not None and same_clock:
                    out_fields = _ensure_fields(out_fields, ["TIME_H"])
                    row["TIME_H"] = str(time)
                    if len(doses) == 1 and all(
                        _is_blank(row.get(field)) for field in ("PCELTM", "PCDTC", "PCTPTREF", "PCRFTDTC")
                    ):
                        dose_time = _first_dose_hours(doses, study_start)
                        if dose_time is not None:
                            out_fields = _ensure_fields(out_fields, ["PCELTM"])
                            row["PCELTM"] = format_duration(time - dose_time)
        # A retained original-only result keeps its own unit when the standard unit is absent.
        if _is_blank(row.get("PCORRESU")):
            row["PCORRESU"] = row.get("PCSTRESU") or (unit if filling else "")
        if _is_blank(row.get("PCSTRESU")):
            row["PCSTRESU"] = row["PCORRESU"]

    if matched == 0 and unmatched_blank:
        raise ValueError(
            "Existing PC skeleton could not be matched to clinical sample concentrations. "
            "Expected matching USUBJID plus PCTPTNUM, PCTPT, or PCELTM/TIME."
        )
    warnings: list[str] = []
    if unmatched_blank:
        warnings.append(
            f"Existing PC skeleton had {unmatched_blank}/{len(pc_rows)} blank concentration rows without a matching clinical sample."
        )
    return out_fields, pc_rows, warnings


def _pc_concentration_warnings(clinical_rows: list[dict[str, str]], *, conc_col: str | None) -> list[str]:
    missing = 0
    for row in clinical_rows:
        _, conc = pc_concentration(row, preferred=conc_col, prefer_dv=True)
        if conc is None and not is_censored_result(row) and not is_missing_observation(row):
            missing += 1
    if missing == 0:
        return []
    if missing == len(clinical_rows):
        raise ValueError(
            "No usable PC concentration values found in clinical_samples.csv. "
            f"Check the selected {conc_col or 'DV'} column and the recorded measurement fields."
        )
    return [
        f"PC concentration missing for {missing}/{len(clinical_rows)} rows; "
        "PCORRES/PCSTRESN are blank for those rows."
    ]


def make_sdtm_like_domains(
    *,
    clinical_samples_csv: Path | str,
    spec_yml: Path | str,
    out_dir: Path | str,
    subjects_csv: Path | str | None = None,
    dm_csv: Path | str | None = None,
    vs_csv: Path | str | None = None,
    lb_csv: Path | str | None = None,
    ex_csv: Path | str | None = None,
    pc_csv: Path | str | None = None,
    study_start: str = "2026-01-01T08:00:00",
    seed: int = 20260217,
    pc_conc_col: str | None = None,
    pc_conc_unit: str | None = None,
    strict_subject_match: bool = False,
    overwrite_existing_pc_conc: bool = False,
    fixture_context: dict[str, Any] | None = None,
) -> SdtmLikeResult:
    clinical_path = Path(clinical_samples_csv)
    spec_path = Path(spec_yml)
    out_path = Path(out_dir)
    _, clinical_rows = _read_csv(clinical_path)
    spec = _load_yaml(spec_path)
    fixture_context = validate_context(fixture_context) if fixture_context is not None else resolve_fixture_context(spec_path)
    attach_context(clinical_rows, fixture_context)
    study_id = _study_id(spec, clinical_rows)
    start = datetime.fromisoformat(study_start)
    subjects, warnings = _load_subjects(
        clinical_rows=clinical_rows,
        subjects_csv=Path(subjects_csv) if subjects_csv else None,
        study_id=study_id,
        generated_ex_spec=None if ex_csv else spec,
    )
    if len({subject["USUBJID"] for subject in subjects}) != len(subjects):
        raise ValueError("Subject identifiers map to the same USUBJID. Supply distinct USUBJID values.")
    if strict_subject_match and warnings:
        raise ValueError("; ".join(warnings))
    warnings.extend(_pc_concentration_warnings(clinical_rows, conc_col=pc_conc_col))

    files = {
        "DM": out_path / "DM.csv",
        "VS": out_path / "VS.csv",
        "LB": out_path / "LB.csv",
        "EX": out_path / "EX.csv",
        "PC": out_path / "PC.csv",
        "MANIFEST": out_path / "MANIFEST.yml",
    }

    domain_sources = {
        "DM": "existing_csv" if dm_csv else "generated",
        "VS": "existing_csv" if vs_csv else "generated",
        "LB": "existing_csv" if lb_csv else "generated",
        "EX": "existing_csv" if ex_csv else "generated",
        "PC": "existing_pc_skeleton_filled" if pc_csv else "generated",
    }
    if dm_csv:
        dm_fields, dm_rows = _read_csv(Path(dm_csv))
        _validate_existing_domain_csv(domain="DM", fieldnames=dm_fields)
    else:
        dm_rows = _make_dm(subjects, study_start=start)
        dm_fields = ["STUDYID", "DOMAIN", "USUBJID", "SUBJID", "RFSTDTC", "RFENDTC", "ARM", "ACTARM", "AGE", "AGEU", "SEX"]
    if vs_csv:
        vs_fields, vs_rows = _read_csv(Path(vs_csv))
        _validate_existing_domain_csv(domain="VS", fieldnames=vs_fields)
    else:
        vs_rows = _make_vs(subjects, study_start=start, seed=seed)
        vs_fields = [
            "STUDYID",
            "DOMAIN",
            "USUBJID",
            "VSSEQ",
            "VSTESTCD",
            "VSTEST",
            "VSORRES",
            "VSORRESU",
            "VSSTRESN",
            "VSSTRESU",
            "VSDTC",
            "VISITNUM",
            "VISIT",
            "VSTPT",
            "VSTPTNUM",
        ]
    if lb_csv:
        lb_fields, lb_rows = _read_csv(Path(lb_csv))
        _validate_existing_domain_csv(domain="LB", fieldnames=lb_fields)
    else:
        lb_rows = _make_lb(subjects, study_start=start, seed=seed)
        lb_fields = [
            "STUDYID",
            "DOMAIN",
            "USUBJID",
            "LBSEQ",
            "LBTESTCD",
            "LBTEST",
            "LBCAT",
            "LBORRES",
            "LBORRESU",
            "LBSTRESN",
            "LBSTRESU",
            "LBDTC",
            "VISITNUM",
            "VISIT",
            "LBTPT",
            "LBTPTNUM",
        ]
    if ex_csv:
        ex_fields, ex_rows = _read_csv(Path(ex_csv))
        _validate_existing_domain_csv(domain="EX", fieldnames=ex_fields)
    else:
        ex_rows = _make_ex(subjects, spec=spec, study_start=start)
        ex_fields = [
            "STUDYID",
            "DOMAIN",
            "USUBJID",
            "EXSEQ",
            "EXTRT",
            "EXDOSE",
            "EXDOSU",
            "EXROUTE",
            "EXINFH",
            "EXSTDTC",
            "EXENDTC",
            "EXARM",
            "EXACTARM",
        ]
    model_units = (spec.get("model") or {}).get("units") or {}
    default_unit = str(model_units.get("conc") or "ng/mL").strip()
    if pc_csv:
        pc_fields, pc_rows, pc_warnings = _fill_existing_pc_skeleton(
            pc_csv=Path(pc_csv),
            study_start=start,
            ex_rows=ex_rows,
            clinical_rows=clinical_rows,
            study_id=study_id,
            conc_col=pc_conc_col,
            conc_unit=pc_conc_unit,
            default_unit=default_unit,
            overwrite_existing_pc_conc=overwrite_existing_pc_conc,
            lloq=spec_lloq(spec),
        )
        warnings.extend(pc_warnings)
    else:
        pc_rows = _make_pc(
            clinical_rows,
            ex_rows=ex_rows,
            study_id=study_id,
            study_start=start,
            conc_col=pc_conc_col,
            conc_unit=pc_conc_unit,
            default_unit=default_unit,
            lloq=spec_lloq(spec),
        )
        pc_fields = [
            "STUDYID",
            "DOMAIN",
            "USUBJID",
            "PCSEQ",
            "PCTESTCD",
            "PCTEST",
            "PCORRES",
            "PCORRESU",
            "PCSTRESC",
            "PCSTRESN",
            "PCSTRESU",
            "PCLLOQ",
            "PCSTAT",
            "PCREASND",
            "PCBLFL",
            "PCMDV",
            "PCDTC",
            "PCTPT",
            "PCTPTNUM",
            "PCELTM",
        ]
        pc_fields.extend(
            field
            for field in ("TIME_H", "NOMTIME_H", "TROUGHFL", "SSNCAFL", "TAD_H", "DOSESEQ_REF", "DOSE_PHASE", "IPRED_0PLUS")
            if any(field in row for row in clinical_rows)
        )

    _flag_pc_baseline(pc_rows, ex_rows, start)
    for covariate_rows in (dm_rows, vs_rows, lb_rows):
        if any(field in row for row in covariate_rows for field in CONTEXT_FIELDS):
            attach_context(covariate_rows, fixture_context)
    attach_context(ex_rows, fixture_context)
    attach_context(pc_rows, fixture_context)
    pc_fields = list(dict.fromkeys([*pc_fields, *CONTEXT_FIELDS]))
    ex_fields = list(dict.fromkeys([*ex_fields, *CONTEXT_FIELDS]))
    counts = {
        "DM": len(dm_rows),
        "VS": len(vs_rows),
        "LB": len(lb_rows),
        "EX": len(ex_rows),
        "PC": len(pc_rows),
    }
    _write_csv(
        files["DM"],
        dm_rows,
        dm_fields,
    )
    _write_csv(
        files["VS"],
        vs_rows,
        vs_fields,
    )
    _write_csv(
        files["LB"],
        lb_rows,
        lb_fields,
    )
    _write_csv(
        files["EX"],
        ex_rows,
        ex_fields,
    )
    _write_csv(
        files["PC"],
        pc_rows,
        pc_fields,
    )
    _write_yaml(
        files["MANIFEST"],
        {
            "purpose": "workflow_fixture_not_submission_ready_sdtm",
            "limited_sdtm_like": True,
            "fixture_context": fixture_context,
            "domains": ["DM", "VS", "LB", "EX", "PC"],
            "inputs": {
                "clinical_samples_csv": str(clinical_path),
                "spec_yml": str(spec_path),
                "subjects_csv": str(subjects_csv) if subjects_csv else None,
                "dm_csv": str(dm_csv) if dm_csv else None,
                "vs_csv": str(vs_csv) if vs_csv else None,
                "lb_csv": str(lb_csv) if lb_csv else None,
                "ex_csv": str(ex_csv) if ex_csv else None,
                "pc_csv": str(pc_csv) if pc_csv else None,
            },
            "settings": {
                "study_start": study_start,
                "seed": seed,
                "pc_conc_col": pc_conc_col,
                "pc_conc_unit": pc_conc_unit,
                "strict_subject_match": strict_subject_match,
                "overwrite_existing_pc_conc": overwrite_existing_pc_conc,
            },
            "domain_sources": domain_sources,
            "counts": counts,
            "warnings": warnings,
            "notes": [
                "Generated CSVs are limited SDTM-like workflow fixtures, not submission-ready SDTM/XPT datasets.",
                "LB is limited to creatinine; VS is limited to height, weight, BMI, and BSA.",
                "EX is derived from the simulation spec/subjects; PC is derived from clinical_samples.csv.",
            ],
        },
    )
    return SdtmLikeResult(
        out_dir=out_path,
        files=files,
        counts=counts,
        warnings=warnings,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clinical-samples", required=True, type=Path, help="clinical_samples.csv from sample_clinical_timepoints.py")
    parser.add_argument("--spec", required=True, type=Path, help="spec_pk1_oral.yml or spec_pk1_iv.yml used to create the run")
    parser.add_argument("--out-dir", required=True, type=Path, help="Output directory for DM/VS/LB/EX/PC CSV files")
    parser.add_argument("--subjects-csv", type=Path, default=None, help="Optional subjects.csv with ID, ARM, DOSE_MG, WT, AGE, SEX, optional HEIGHT_CM")
    parser.add_argument("--dm-csv", type=Path, default=None, help="Optional existing DM CSV to copy into output")
    parser.add_argument("--vs-csv", type=Path, default=None, help="Optional existing VS CSV to copy into output")
    parser.add_argument("--lb-csv", type=Path, default=None, help="Optional existing LB CSV to copy into output")
    parser.add_argument("--ex-csv", type=Path, default=None, help="Optional existing EX CSV to copy into output")
    parser.add_argument("--pc-csv", type=Path, default=None, help="Optional existing PC skeleton CSV to fill with concentrations")
    parser.add_argument("--study-start", default="2026-01-01T08:00:00", help="ISO datetime for dosing and baseline records")
    parser.add_argument("--seed", type=int, default=20260217, help="Seed for synthetic HEIGHT/SCR generation")
    parser.add_argument("--pc-conc-col", help="Use only this clinical sample column. By default, use DV or a recorded PC result.")
    parser.add_argument("--pc-conc-unit", default=None, help="Concentration unit for unlabeled samples; must agree with declared sample units")
    parser.add_argument("--strict-subject-match", action="store_true", help="Fail if subjects.csv IDs and clinical_samples.csv IDs differ")
    parser.add_argument("--overwrite-existing-pc-conc", action="store_true", help="Overwrite nonblank PCORRES/PCSTRESN in --pc-csv")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    try:
        result = make_sdtm_like_domains(
            clinical_samples_csv=args.clinical_samples,
            spec_yml=args.spec,
            out_dir=args.out_dir,
            subjects_csv=args.subjects_csv,
            dm_csv=args.dm_csv,
            vs_csv=args.vs_csv,
            lb_csv=args.lb_csv,
            ex_csv=args.ex_csv,
            pc_csv=args.pc_csv,
            study_start=args.study_start,
            seed=args.seed,
            pc_conc_col=args.pc_conc_col,
            pc_conc_unit=args.pc_conc_unit,
            strict_subject_match=args.strict_subject_match,
            overwrite_existing_pc_conc=args.overwrite_existing_pc_conc,
        )
    except Exception as exc:
        print_cli_message(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print_cli_message(f"SDTM-like domains written: {result.out_dir}")
    for warning in result.warnings:
        print_cli_message(f"WARNING: {warning}")
    for domain in ["DM", "VS", "LB", "EX", "PC"]:
        print_cli_message(f"{domain}: {result.counts[domain]} rows -> {result.files[domain]}")
    print_cli_message(f"MANIFEST: {result.files['MANIFEST']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
