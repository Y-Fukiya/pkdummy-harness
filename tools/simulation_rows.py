"""Identify observations in a single-analyte simulation CSV."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from typing import Any

if __package__:
    from .nca_units import simulation_time_hours
else:
    from nca_units import simulation_time_hours


def simulation_subject_id(row: dict[str, Any]) -> str:
    for key in ("ID", "id", "USUBJID"):
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def simulation_event_id(row: dict[str, Any]) -> float:
    event = None
    for key in ("evid", "EVID"):
        raw = row.get(key)
        if raw is None or str(raw).strip().upper() in {"", "NA", "NULL"}:
            continue
        try:
            value = float(raw)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid simulation EVID: {raw!r}. Expected a finite numeric event ID.") from exc
        if not math.isfinite(value):
            raise ValueError(f"Invalid simulation EVID: {raw!r}. Expected a finite numeric event ID.")
        if event is not None and value != event:
            raise ValueError(f"Conflicting simulation evid/EVID values: {event:g} and {value:g}")
        event = value
    return 0.0 if event is None else event


def simulation_observations(
    rows: Iterable[dict[str, Any]], time_scale: float,
) -> Iterator[tuple[str, float, dict[str, Any]]]:
    """Return unique subject-time observations, including rows marked missing."""
    seen: set[tuple[str, float]] = set()
    for row in rows:
        if simulation_event_id(row) != 0:
            continue
        subject = simulation_subject_id(row)
        time = simulation_time_hours(row, time_scale)
        if not subject or time is None:
            continue
        key = (subject, time)
        if key in seen:
            raise ValueError(
                f"Duplicate observation for subject {subject!r} at {time:.12g} h. "
                "Supply one EVID=0 row per subject and time in the simulation CSV."
            )
        seen.add(key)
        yield subject, time, row
