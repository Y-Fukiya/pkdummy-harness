"""Time on the study clock for SDTM-like pharmacokinetic collections."""

from datetime import datetime, timedelta
from math import isfinite
import re
from typing import Any

_NUMBER = r"(\d+(?:\.\d+)?)"
_DURATION = re.compile(rf"([+-]?)PT(?:{_NUMBER}H)?(?:{_NUMBER}M)?(?:{_NUMBER}S)?")


def finite_hours(value: object) -> float | None:
    try:
        hours = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return hours if isfinite(hours) else None


def _shift(instant: datetime, hours: float) -> datetime | None:
    try:
        return instant + timedelta(hours=hours)
    except OverflowError:
        return None


def duration_hours(value: object) -> float | None:
    text = str(value or "").strip().upper()
    # Older harness exports wrote the sign after PT, for hours only.
    if re.fullmatch(r"PT-\d+(?:\.\d+)?H", text):
        text = "-PT" + text[3:]
    match = _DURATION.fullmatch(text)
    if not match:
        return None
    sign, hours, minutes, seconds = match.groups()
    if not any((hours, minutes, seconds)):
        return None
    value = float(hours or 0) + float(minutes or 0) / 60 + float(seconds or 0) / 3600
    return (-value if sign == "-" else value) if isfinite(value) else None


def format_duration(hours: float) -> str:
    number = f"{abs(hours):.6f}".rstrip("0").rstrip(".")
    return ("-" if hours < 0 and number != "0" else "") + f"PT{number}H"


def timestamp(value: object) -> datetime | None:
    text = str(value or "").strip()
    if "T" in text:
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            pass
    return None


def exposure_origin(doses: list[dict]) -> datetime | None:
    """Infer study hour zero from an exposure timestamp and its study hour."""
    instants = []
    for dose in doses:
        instant = timestamp(dose.get("EXSTDTC"))
        if instant is None:
            continue
        hours = finite_hours(dose.get("EXTIME_H"))
        if hours is not None:
            origin = _shift(instant, -hours)
            if origin is not None:
                return origin
        instants.append(instant)
    if len(instants) == len(doses) and instants and len({t.tzinfo is None for t in instants}) == 1:
        return min(instants)
    return None


def collection_time(
    row: dict[str, Any], *, origin: datetime | None, doses: list[dict]
) -> tuple[datetime | None, float | None]:
    """Return collection datetime and study hour, using a known reference for PCELTM."""
    instant = timestamp(row.get("PCDTC"))
    duration = duration_hours(row.get("PCELTM"))
    reference = timestamp(row.get("PCRFTDTC"))
    reference_hour = None
    if duration is not None and reference is None and not row.get("PCRFTDTC") and len(doses) == 1:
        # An unnamed interval in a single-dose fixture refers to its sole dose.
        label = str(row.get("PCTPTREF") or "").strip().upper()
        if label in {"", "DOSE", "FIRST DOSE", "DOSE 1"} and row.get("DOSESEQ_REF") in (None, "", "1", 1):
            reference = timestamp(doses[0].get("EXSTDTC"))
            ex_hour = doses[0].get("EXTIME_H")
            reference_hour = 0 if ex_hour in (None, "") else finite_hours(ex_hour)
    if instant is None and reference is not None and duration is not None:
        instant = _shift(reference, duration)
    for key in ("TIME_H", "NOMTIME_H", "TIME", "time"):
        value = finite_hours(row.get(key))
        if value is not None:
            return instant, value
    if instant is not None and origin is not None and (instant.tzinfo is None) == (origin.tzinfo is None):
        return instant, (instant - origin).total_seconds() / 3600
    if reference_hour is not None and duration is not None:
        return instant, reference_hour + duration
    return instant, None
