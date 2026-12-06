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
    value = row.get("ID", row.get("id", row.get("USUBJID")))
    return "" if value is None else str(value).strip()


def simulation_event_id(row: dict[str, Any]) -> float:
    raw = row.get("evid", row.get("EVID"))
    if raw is None or str(raw).strip().upper() in {"", "NA", "NULL"}:
        return 0.0
    try:
        event = float(raw)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid simulation EVID: {raw!r}. Expected a finite numeric event ID.") from exc
    if not math.isfinite(event):
        raise ValueError(f"Invalid simulation EVID: {raw!r}. Expected a finite numeric event ID.")
    return event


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
