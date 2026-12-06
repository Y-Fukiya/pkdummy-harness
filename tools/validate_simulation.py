#!/usr/bin/env python3
"""Validate generated PK simulation data against pk.yml and targets.yml.

This is a simulation-output sanity check. It recalculates subject-level
AUC0-inf, Cmax, Tmax, and terminal half-life from concentration-time rows,
then compares central summaries with targets and source-derived expectations.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

try:
    from .assay import IPRED_UNIT_FIELDS, bolus_right_limit_unit, converted_concentration, original_qualifier, is_censored_result, is_missing_observation, lloq_for_unit, pc_limit, spec_lloq
    from .cli_output import print_cli_message
    from .dose_regimen import positive_number
    from .nca_units import auc_multiplier, concentration_multiplier, hours_per_unit, simulation_time_hours, simulation_time_scale
    from .pharmacology_review import normalize_route
    from .pc_timing import dose_phase
    from .simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id
    from .simulation_assessment import uses_held_clearance_assumption
except ImportError:  # direct script invocation
    from assay import IPRED_UNIT_FIELDS, bolus_right_limit_unit, converted_concentration, original_qualifier, is_censored_result, is_missing_observation, lloq_for_unit, pc_limit, spec_lloq
    from cli_output import print_cli_message
    from dose_regimen import positive_number
    from nca_units import auc_multiplier, concentration_multiplier, hours_per_unit, simulation_time_hours, simulation_time_scale
    from pharmacology_review import normalize_route
    from pc_timing import dose_phase
    from simulation_rows import simulation_event_id, simulation_observations, simulation_subject_id
    from simulation_assessment import uses_held_clearance_assumption

try:
    from tools import __version__ as HARNESS_VERSION
except Exception:  # pragma: no cover - allows running as a loose script
    HARNESS_VERSION = "unknown"

# Identifier for the NCA recalculation method that produced the summary values.
# Stamped into every validation summary so a fixture is self-describing: the
# numbers below are fixture-level sanity recalculations, not a formal NCA. See
# docs and tests/test_nca_recalc_ground_truth.py for the characterised behaviour.
NCA_RECALC_METHOD = (
    "fixture_nca_v3; interval=from_dose_time_zero; auc=linear_trapezoid_to_last_quantifiable; "
    "lambda_z=post_peak_contiguous_terminal_window_max_adjusted_r2; "
    "auc0inf=auc0last+Clast/lambda_z; target_half_life_statistic=explicit_or_declared_or_median"
)
# A scale-invariant numerical guard on simulated concentrations. This is a
# fixture heuristic, separate from any assay LLOQ or the ODE solver's tolerance.
NUMERICAL_FLOOR_RELATIVE = math.sqrt(sys.float_info.epsilon)
AUC_EXTRAPOLATION_REVIEW_PCT = 20.0
ADJUSTED_R2_REVIEW_THRESHOLD = 0.90

HALF_LIFE_SUMMARIES = {
    "arithmetic_mean": "half_life_h_mean",
    "geometric_mean": "half_life_h_geomean",
    "harmonic_mean": "half_life_h_harmonic",
    "median": "half_life_h_median",
}
# These are descriptions of the source value, not population estimators.
HALF_LIFE_SOURCE_DESCRIPTIONS = {
    "range_midpoint_fixture": "the midpoint of a reported range",
    "reported_approximate": "an approximate reported value",
}


CONC_COLUMNS = ["CP", "IPRED", "DV", "CONC"]
UNIT_COLUMNS = [
    "CONC_UNIT",
    "CONCU",
    "CP_UNIT",
    "CPU",
    "IPRED_UNIT",
    "IPREDU",
    "DV_UNIT",
    "DVU",
    "PCSTRESU",
    "PCORRESU",
    "UNIT",
]


@dataclass(frozen=True)
class SubjectMetrics:
    subject_id: str
    n_points: int
    auc0_last: float | None
    auc0_inf: float | None
    cmax: float | None
    tmax_h: float | None
    terminal_ke_1_per_h: float | None
    half_life_h: float | None
    auc_extrapolated_pct: float | None = None
    auc_extrapolated_gt20: bool | None = None
    lambda_z_n_points: int = 0
    lambda_z_start_h: float | None = None
    lambda_z_end_h: float | None = None
    lambda_z_adj_r2: float | None = None
    lambda_z_reason: str | None = None
    numerical_floor: float | None = None
    clast: float | None = None
    tlast_h: float | None = None
    auc_reason: str | None = None
    lambda_z_low_fit: bool | None = None


@dataclass(frozen=True)
class SimulationTolerances:
    warn_rel: float = 0.25
    fail_rel: float = 0.50
    terminal_points: int = 3

    def __post_init__(self) -> None:
        for field, value in (("warn_rel", self.warn_rel), ("fail_rel", self.fail_rel)):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{field} must be a finite non-negative number")
        if self.warn_rel > self.fail_rel:
            raise ValueError("warn_rel must be less than or equal to fail_rel")
        if not isinstance(self.terminal_points, int) or self.terminal_points < 3:
            raise ValueError("terminal_points must be an integer of at least 3")


@dataclass(frozen=True)
class Comparison:
    label: str
    observed: float | None
    expected: float
    rel_error: float | None
    unit: str
    status: str


@dataclass(frozen=True)
class ValidationResult:
    status: str
    summary: dict[str, Any]
    comparisons: list[Comparison]
    warnings: list[str]
    failures: list[str]
    subject_metrics: dict[str, SubjectMetrics]


@dataclass(frozen=True)
class ValidationRunResult:
    attempts: list[ValidationResult]

    @property
    def final_result(self) -> ValidationResult:
        return self.attempts[-1]


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper() in {"NA", "NAN", "NULL"}:
        return None
    try:
        x = float(text)
    except ValueError:
        return None
    if not math.isfinite(x):
        return None
    return x


def _concentration(row: dict[str, Any]) -> float | None:
    for col in CONC_COLUMNS:
        if col in row:
            value = _to_float(row.get(col))
            if value is not None:
                return value
    return None


def _row_value_case_insensitive(row: dict[str, Any], keys: list[str]) -> str:
    lower_map = {str(key).lower(): value for key, value in row.items()}
    for key in keys:
        value = row.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
        value = lower_map.get(key.lower())
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def infer_concentration_unit(rows: list[dict[str, Any]], default: str = "ng/mL") -> str:
    unit_fields = {key.lower() for key in UNIT_COLUMNS}
    observations = [row for row in rows if simulation_event_id(row) == 0]
    if (not any(_to_float(row.get("IPRED")) is not None for row in observations)
            and any(_to_float(row.get("IPRED_0PLUS")) is not None for row in observations)):
        unit_fields.difference_update(field.lower() for field in IPRED_UNIT_FIELDS)
    declared = {}
    for row in observations:
        right_limit_only = _to_float(row.get("IPRED")) is None and _to_float(row.get("IPRED_0PLUS")) is not None
        row_units = [str(value).strip() for field, value in row.items()
                     if field.lower() in unit_fields and value is not None and str(value).strip()
                     and not (right_limit_only and field.upper() in IPRED_UNIT_FIELDS)
                     and not (field.upper() == "PCORRESU" and original_qualifier(row))]
        if row_units:
            declared.update(dict.fromkeys(row_units))
        elif not is_missing_observation(row) and not is_censored_result(row) and _concentration(row) is not None:
            # The bolus right limit has its own units and is converted to the profile unit.
            declared[default] = None
    if not declared:
        declared[default] = None
    if len({concentration_multiplier(unit) for unit in declared}) > 1:
        raise ValueError(f"Mixed concentration units in simulation CSV: {list(declared)}")
    return next(iter(declared))


def _auc_unit(conc_unit: str) -> str:
    if "/" in conc_unit:
        amount, volume = conc_unit.split("/", 1)
        return f"{amount}*h/{volume}"
    return f"{conc_unit}*h"


def _auc_multiplier_from_mg_per_l(conc_unit: str) -> float | None:
    try:
        return concentration_multiplier(conc_unit)
    except ValueError:
        return None


@dataclass(frozen=True)
class TerminalFit:
    ke: float
    start: float
    end: float
    n: int
    adjusted_r2: float


def _terminal_fit(tail: list[tuple[float, float]], min_points: int) -> TerminalFit | None:
    # Reverse, centered online regression evaluates every suffix in linear time.
    # The final time never moves. Numerical ties use the larger window.
    best = None
    best_score = -math.inf
    mean_t = mean_y = s_tt = s_yy = s_ty = 0.0
    for n, (t, c) in enumerate(reversed(tail), 1):
        y = math.log(c)
        dt, dy = t - mean_t, y - mean_y
        mean_t += dt / n
        mean_y += dy / n
        s_tt += dt * (t - mean_t)
        s_yy += dy * (y - mean_y)
        s_ty += dt * (y - mean_y)
        if n < min_points or s_tt <= 0 or s_yy <= 0 or s_ty >= 0:
            continue
        r2 = min(1.0, (s_ty / s_tt) * (s_ty / s_yy))
        adj = 1 - (1 - r2) * (n - 1) / (n - 2)
        if adj >= best_score - 1e-12:
            best_score = max(best_score, adj)
            best = TerminalFit(-s_ty / s_tt, t, tail[-1][0], n, adj)
    return best


def _auc_linear(points: list[tuple[float, float]]) -> float:
    auc = 0.0
    for (t0, c0), (t1, c1) in zip(points, points[1:]):
        dt = t1 - t0
        if dt > 0:
            auc += 0.5 * (c0 + c1) * dt
    return auc


def compute_subject_metrics(
    rows: list[dict[str, Any]],
    *,
    tolerances: SimulationTolerances | None = None,
    assay_lloq: float | None = None,
    concentration_unit: str | None = None,
    solver_amount_floor_scaled: float | None = None,
) -> dict[str, SubjectMetrics]:
    tolerances = tolerances or SimulationTolerances()
    if assay_lloq is not None and (not math.isfinite(assay_lloq) or assay_lloq < 0):
        raise ValueError("assay LLOQ must be finite and non-negative")
    concentration_unit = concentration_unit or infer_concentration_unit(rows)
    time_scale = simulation_time_scale(rows)
    solver_floors: dict[str, float] = {}
    grouped: dict[str, dict[float, tuple[float | None, float]]] = {}
    for row in rows:
        sid = simulation_subject_id(row)
        if sid and simulation_event_id(row) in {1, 4}:
            dose_time = simulation_time_hours(row, time_scale)
            if dose_time != 0:
                recorded = "missing" if dose_time is None else f"{dose_time:g} h"
                raise ValueError(f"Single-dose NCA requires the dosing event for {sid!r} at time 0 h, got {recorded}")
        if sid and sid not in grouped:
            grouped[sid] = {}
    for sid, time_h, row in simulation_observations(rows, time_scale):
        limit = pc_limit(row, concentration_unit, assay_limit=assay_lloq)
        if time_h < 0:
            continue  # These single-dose metrics start at the dose time (0 h).
        observations = grouped[sid]
        if is_missing_observation(row):
            observations[time_h] = (None, 0.0)
            continue
        if solver_amount_floor_scaled is not None:
            volume = _to_float(row.get("V_I"))
            if volume is None or volume <= 0:
                raise ValueError(f"Positive V_I is required to apply the recorded solver tolerance for {sid}")
            solver_floors[sid] = max(solver_floors.get(sid, 0.0), solver_amount_floor_scaled / volume)
        conc = _concentration(row)
        # Synthetic single-bolus model profile has a right limit at t=0.
        # Keep the raw predose observation unchanged.
        if time_h == 0 and dose_phase(row.get("DOSE_PHASE")) == "PREDOSE":
            right_limit = _to_float(row.get("IPRED_0PLUS"))
            if right_limit is not None and right_limit > 0:
                source_unit = bolus_right_limit_unit(row) or concentration_unit
                conc = converted_concentration(right_limit, source_unit, concentration_unit)
        if is_censored_result(row):
            conc = None
        observations[time_h] = (conc, limit or 0.0)

    metrics = {}
    for sid, observations in grouped.items():
        ordered = sorted(observations.items())
        usable = [(t, c) for t, (c, limit) in ordered if c is not None and c >= 0 and (c == 0 or c >= limit)]
        # A leading zero can anchor the AUC even when it is below the assay limit.
        # Only quantified results can determine Cmax and Tmax.
        peak_candidates = ((t, c) for t, c in usable if c >= observations[t][1])
        peak_time, peak = max(peak_candidates, key=lambda p: p[1], default=(None, None))
        floor = max(peak * NUMERICAL_FLOOR_RELATIVE, solver_floors.get(sid, 0.0)) if peak is not None else None
        eligible = [(t, c is not None and c > (floor or 0) and c >= limit) for t, (c, limit) in ordered]
        quant_times = [t for t, valid in eligible if valid]
        tlast = quant_times[-1] if quant_times else None
        clast = observations[tlast][0] if tlast is not None else None
        # Linear AUClast includes observed leading zeroes and integrates over
        # quantifiable points. Interior censored values are never set to zero.
        auc_points = []
        if quant_times:
            first = quant_times[0]
            quant = set(quant_times)
            auc_points = [(t, c) for t, c in usable if (t < first and c == 0) or t in quant]
        auc_reason = None
        if len(auc_points) < 2:
            auc_reason = "insufficient_quantifiable_auc_points"
        elif auc_points[0][0] != 0:
            auc_reason = "missing_time_zero"
        auc_last = None if auc_reason else _auc_linear(auc_points)
        tail = []
        for t, valid in eligible:
            if tlast is None or t > tlast:
                break
            if t <= peak_time or not valid:
                tail.clear()
            else:
                tail.append((t, observations[t][0]))
        fit = _terminal_fit(tail, tolerances.terminal_points)
        reason = None
        if not quant_times:
            reason = "no_quantifiable_concentrations"
        elif len(tail) < tolerances.terminal_points:
            reason = "insufficient_contiguous_post_peak_points"
        elif fit is None:
            reason = "no_negative_terminal_slope"
        extrap = clast / fit.ke if fit else None
        auc_inf = auc_last + extrap if auc_last is not None and extrap is not None else None
        pct = 100.0 * (extrap / auc_inf) if auc_inf and auc_inf > 0 else None
        metrics[sid] = SubjectMetrics(
            subject_id=sid, n_points=len(usable), auc0_last=auc_last, auc0_inf=auc_inf,
            cmax=peak, tmax_h=peak_time, terminal_ke_1_per_h=fit.ke if fit else None,
            half_life_h=math.log(2) / fit.ke if fit else None,
            auc_extrapolated_pct=pct, auc_extrapolated_gt20=pct > AUC_EXTRAPOLATION_REVIEW_PCT if pct is not None else None,
            lambda_z_n_points=fit.n if fit else 0, lambda_z_start_h=fit.start if fit else None,
            lambda_z_end_h=fit.end if fit else None, lambda_z_adj_r2=fit.adjusted_r2 if fit else None,
            lambda_z_reason=reason, numerical_floor=floor, clast=clast, tlast_h=tlast, auc_reason=auc_reason or reason,
            lambda_z_low_fit=fit.adjusted_r2 < ADJUSTED_R2_REVIEW_THRESHOLD if fit else None,
        )
    return metrics


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _geomean(values: list[float]) -> float | None:
    positive = [v for v in values if v > 0]
    if not positive:
        return None
    return math.exp(sum(math.log(v) for v in positive) / len(positive))


def _harmonic_mean(values: list[float]) -> float | None:
    # Convention for summarising terminal half-life: t1/2 = ln2/ke, and ke (a rate)
    # averages arithmetically, so the central t1/2 is the harmonic mean of t1/2,
    # equivalently ln2 / mean(ke). Arithmetic mean of t1/2 is upward biased.
    positive = [v for v in values if v > 0]
    if not positive:
        return None
    return len(positive) / sum(1.0 / v for v in positive)


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def summarize_metrics(metrics: dict[str, SubjectMetrics], *, concentration_unit: str = "ng/mL") -> dict[str, Any]:
    aucs = [m.auc0_inf for m in metrics.values() if m.auc0_inf is not None]
    extrap = [m.auc_extrapolated_pct for m in metrics.values() if m.auc_extrapolated_pct is not None]
    cmax = [m.cmax for m in metrics.values() if m.cmax is not None]
    tmax = [m.tmax_h for m in metrics.values() if m.tmax_h is not None]
    half_lives = [m.half_life_h for m in metrics.values() if m.half_life_h is not None]
    return {
        "n_subjects": len(metrics),
        "n_lambda_z_estimable": len(half_lives),
        "n_lambda_z_low_fit": sum(m.lambda_z_low_fit is True for m in metrics.values()),
        "lambda_z_adj_r2_review_threshold": ADJUSTED_R2_REVIEW_THRESHOLD,
        "n_auc_inf_estimable": len(aucs),
        "n_auc_extrapolated_gt20": sum(p > AUC_EXTRAPOLATION_REVIEW_PCT for p in extrap),
        "auc_extrapolated_pct_median": _median(extrap),
        "auc_extrapolated_pct_max": max(extrap, default=None),
        "numerical_floor_relative_to_cmax": NUMERICAL_FLOOR_RELATIVE,
        "auc0_inf_mean": _mean(aucs),
        "auc0_inf_geomean": _geomean(aucs),
        "auc0_inf_median": _median(aucs),
        "cmax_mean": _mean(cmax),
        "cmax_geomean": _geomean(cmax),
        "cmax_median": _median(cmax),
        "tmax_h_mean": _mean(tmax),
        "tmax_h_median": _median(tmax),
        "half_life_h_mean": _mean(half_lives),
        "half_life_h_median": _median(half_lives),
        "half_life_h_geomean": _geomean(half_lives),
        "half_life_h_harmonic": _harmonic_mean(half_lives),
        "concentration_unit": concentration_unit,
        "auc_unit": _auc_unit(concentration_unit),
    }


def _status_for_error(rel_error: float, tolerances: SimulationTolerances) -> str:
    if rel_error > tolerances.fail_rel:
        return "FAIL"
    if rel_error > tolerances.warn_rel:
        return "WARN"
    return "OK"


def _add_comparison(
    comparisons: list[Comparison],
    warnings: list[str],
    failures: list[str],
    *,
    label: str,
    observed: float | None,
    expected: Any,
    unit: str,
    tolerances: SimulationTolerances,
) -> None:
    if expected is None:
        return
    exp = _to_float(expected)
    if exp is None or isinstance(expected, bool):
        raise ValueError(f"{label}: expected a finite numeric reference value. Got {expected!r}.")
    if observed is None or not math.isfinite(observed):
        comparisons.append(Comparison(label, None, exp, None, unit, "NOT_ESTIMABLE"))
        warnings.append(f"{label}: not estimable (expected={exp:g} {unit})")
        return
    if exp == 0:
        rel_error = None
        status = "OK" if observed == 0 else "FAIL"
        detail = "zero target requires an exact match"
    else:
        rel_error = abs(observed - exp) / abs(exp)
        status = _status_for_error(rel_error, tolerances)
        detail = f"rel_error={rel_error:.3g}"
    comparison = Comparison(label, float(observed), float(exp), rel_error, unit, status)
    comparisons.append(comparison)
    msg = (
        f"{label}: observed={comparison.observed:g} {unit}, "
        f"expected={comparison.expected:g} {unit}, {detail}"
    )
    if status == "FAIL":
        failures.append(msg)
    elif status == "WARN":
        warnings.append(msg)


def _half_life_statistic_name(value: Any, field: str, *, allow_description: bool = False) -> str | None:
    if value is None:
        return None
    name = str(value).strip().lower()
    if name == "mean":
        return "arithmetic_mean"
    if name in HALF_LIFE_SUMMARIES or (allow_description and name in HALF_LIFE_SOURCE_DESCRIPTIONS):
        return name
    raise ValueError(f"Unknown half-life statistic {value!r} in {field}")


def _half_life_comparison(target: dict[str, Any], override: str | None = None) -> tuple[str | None, str, str]:
    """Return the declared summary, the comparison statistic and its origin."""
    declared = None
    declaration_key = None
    for key in ("summary", "summary_stat"):
        name = _half_life_statistic_name(target.get(key), f"targets.t_half.{key}", allow_description=True)
        if name is None:
            continue
        if declared is not None and declared != name:
            raise ValueError("Conflicting targets.t_half.summary and targets.t_half.summary_stat")
        if declaration_key is None:
            declared, declaration_key = name, key
    configured = _half_life_statistic_name(target.get("comparison_statistic"), "targets.t_half.comparison_statistic")
    requested = _half_life_statistic_name(override, "half_life_comparison_statistic")
    if requested is not None:
        return declared, requested, "runtime_override"
    if configured is not None:
        return declared, configured, "targets.t_half.comparison_statistic"
    if declared in HALF_LIFE_SUMMARIES:
        return declared, declared, f"targets.t_half.{declaration_key}"
    return declared, "median", "fixture_default"


def _target_observed(summary: dict[str, Any], metric: str, target: dict[str, Any]) -> float | None:
    if metric == "t_half":
        _, method, _ = _half_life_comparison(target)
        return summary.get(HALF_LIFE_SUMMARIES[method])

    prefixes = {"auc": "auc0_inf", "cmax": "cmax", "tmax": "tmax_h"}
    suffixes = {"mean": "mean", "arithmetic_mean": "mean", "median": "median"}
    default = "mean"
    if metric in {"auc", "cmax"}:
        suffixes["geometric_mean"] = "geomean"
        default = "geomean"
    if metric == "auc":
        suffixes["fixture_consistency_check"] = default
    declared = set()
    for field in ("summary", "summary_stat"):
        name = target.get(field)
        if name is None:
            continue
        normalized = str(name).strip().lower()
        if normalized not in suffixes:
            raise ValueError(f"Unsupported statistic {name!r} in targets.{metric}.{field}.")
        declared.add(suffixes[normalized])
    if len(declared) > 1:
        raise ValueError(f"Conflicting targets.{metric}.summary and targets.{metric}.summary_stat")
    suffix = next(iter(declared), default)
    return summary.get(f"{prefixes[metric]}_{suffix}")


class NoCommonDose(ValueError):
    """The observed population cannot be compared with one exposure target."""


def simulation_dose_mg(targets: dict[str, Any], rows: list[dict[str, Any]]) -> float | None:
    """Resolve the common single dose, checking declarations against recorded amounts."""
    scenario = targets.get("scenario") or {}
    regimen = scenario.get("regimen")
    if regimen is not None and str(regimen).strip().lower().replace("_", "-").replace(" ", "-") not in {"single", "single-dose"}:
        raise ValueError(f"Single-dose NCA requires a single-dose scenario, got regimen {regimen!r}")
    scenario_dose = scenario.get("dose")
    declared = None
    if scenario_dose is not None:
        if not isinstance(scenario_dose, dict) or scenario_dose.get("unit") != "mg":
            raise ValueError("scenario.dose must specify a finite positive amount in mg")
        declared = positive_number(scenario_dose.get("value"), "scenario.dose.value")

    by_subject: dict[str, set[float]] = {}
    dosed_subjects = set()
    for row in rows:
        subject = simulation_subject_id(row)
        if not subject:
            continue
        subject_doses = by_subject.setdefault(subject, set())
        fields = [("DOSE_MG", row.get("DOSE_MG", row.get("dose_mg")))]
        if simulation_event_id(row) in {1, 4}:
            if subject in dosed_subjects:
                raise ValueError(f"Single-dose NCA cannot compare multiple dosing events for subject {subject!r}")
            dosed_subjects.add(subject)
            if any((_to_float(row.get(key, row.get(key.lower()))) or 0) > 0 for key in ("ADDL", "SS")):
                raise ValueError(f"Single-dose NCA cannot compare a repeated or steady-state dose for subject {subject!r}")
            fields.append(("AMT", row.get("AMT", row.get("amt"))))
        for field, raw in fields:
            if raw is None or str(raw).strip().upper() in {"", "NA", "NULL", "."}:
                continue
            units = [row.get("DOSE_UNIT", row.get("dose_unit"))]
            if field == "AMT":
                units.append(row.get("AMT_UNIT", row.get("amt_unit")))
            for unit in units:
                if unit and str(unit).strip().lower() != "mg":
                    raise ValueError(f"Simulation {field} for {subject!r} requires mg, got {unit!r}")
            value = positive_number(raw, f"Simulation {field} for {subject!r}")
            if declared is not None and not math.isclose(declared, value, rel_tol=1e-9):
                raise ValueError(f"Simulation {field} for {subject!r} is {value:g} mg "
                                 f"but scenario.dose is {declared:g} mg")
            subject_doses.add(value)

    for subject, values in by_subject.items():
        if len(values) > 1 and not math.isclose(min(values), max(values), rel_tol=1e-9):
            raise ValueError(f"Conflicting simulation doses for {subject!r}: {min(values):g} and {max(values):g} mg")
    if declared is not None:
        return declared
    doses = sorted({value for values in by_subject.values() for value in values})
    if len(doses) > 1 and not math.isclose(doses[0], doses[-1], rel_tol=1e-9):
        amounts = ", ".join(f"{dose:g}" for dose in doses)
        raise NoCommonDose(f"Multiple single-dose groups ({amounts} mg). Compare exposure by dose group.")
    if doses and not all(by_subject.values()):
        raise NoCommonDose("A recorded dose is missing for part of the population.")
    return doses[0] if doses else None


def _cl_auc_factor(pk: dict[str, Any], targets: dict[str, Any], spec: dict[str, Any] | None = None) -> tuple[float, str]:
    """Resolve the systemic input fraction for AUC from explicitly classified CL."""
    parsed = pk.get("pk_parsed") or {}
    scenario = targets.get("scenario") or {}
    route = normalize_route(scenario.get("route") or pk.get("route_inferred"))
    basis = parsed.get("clearance_basis")
    target = (targets.get("targets") or {}).get("auc") or {}
    target_basis = target.get("basis")
    if route in {"po", "sl"} and spec and uses_held_clearance_assumption(pk, spec):
        f1 = _to_float((spec["model"].get("theta") or {}).get("F1"))
        if target_basis != "dose_over_cl" or f1 != 1.0:
            raise ValueError("the held fixture requires F1=1 and a dose_over_cl AUC target")
        return 1.0, "Dose / fixture CL (source basis unconfirmed)"
    if basis not in {"apparent", "systemic"}:
        raise ValueError("clearance_basis must identify systemic CL or apparent CL/F")
    if route not in {"iv", "po", "sl", "sc", "subcutaneous", "im", "intramuscular"}:
        raise ValueError("administration route is missing or unsupported")
    if route == "iv" and basis != "systemic":
        raise ValueError("IV exposure requires systemic clearance")
    needs_f = basis == "systemic" and route != "iv"
    expected_basis = "f_dose_over_cl" if needs_f else "dose_over_cl"
    if target_basis in {"f_dose_over_cl", "dose_over_cl"} and target_basis != expected_basis:
        raise ValueError("the AUC target formula conflicts with the route and stated clearance basis")
    if not needs_f:
        return (1.0, "Dose / (CL/F)" if basis == "apparent" else "Dose / CL")
    # The literature AUC is a separate measured target. It never supplies the
    # bioavailability for this model-based consistency comparison.
    fractions = [parsed.get("bioavailability_frac")]
    if target_basis == "f_dose_over_cl":
        fractions.append(target.get("bioavailability_frac"))
    values = [_to_float(value) for value in fractions if value is not None]
    if not values or any(value is None or not 0 < value <= 1 for value in values):
        raise ValueError("extravascular systemic CL requires a documented F in (0, 1]")
    if len(values) == 2 and not math.isclose(values[0], values[1], rel_tol=1e-12):
        raise ValueError("pk.yml and targets.yml disagree on bioavailability")
    return values[0], f"F × Dose / CL (F={values[0]:g})"


def _assay_limit(spec: dict[str, Any], concentration_unit: str) -> float | None:
    return lloq_for_unit(spec_lloq(spec), concentration_unit)


def validate_simulation(
    sim_csv: Path,
    pk_yml: Path,
    targets_yml: Path,
    *,
    tolerances: SimulationTolerances | None = None,
    spec_yml: Path | None = None,
    solver_manifest_path: Path | None = None,
    half_life_comparison_statistic: str | None = None,
) -> ValidationResult:
    rows = read_csv_rows(sim_csv)
    pk = load_yaml(pk_yml)
    targets = load_yaml(targets_yml)
    if spec_yml is None and pk_yml.parent == targets_yml.parent:
        specs = list(pk_yml.parent.glob("spec_pk1_*.yml"))
        if len(specs) > 1:
            raise ValueError("Multiple specs found; specify the simulation spec for LLOQ")
        spec_yml = next(iter(specs), None)
    spec = load_yaml(spec_yml) if spec_yml else {}
    manifest_path = solver_manifest_path or Path(f"{sim_csv}.manifest.yml")
    manifest = load_yaml(manifest_path) if solver_manifest_path is not None or manifest_path.is_file() else {}
    return validate_simulation_rows(rows, pk, targets, spec=spec, manifest=manifest, tolerances=tolerances,
                                    half_life_comparison_statistic=half_life_comparison_statistic)


def validate_simulation_rows(
    rows: list[dict[str, Any]], pk: dict[str, Any], targets: dict[str, Any], *,
    spec: dict[str, Any], manifest: dict[str, Any], tolerances: SimulationTolerances | None = None,
    half_life_comparison_statistic: str | None = None,
) -> ValidationResult:
    """Apply the same dose, unit, assay and solver checks to in-memory simulation rows."""
    tolerances = tolerances or SimulationTolerances()
    model_units = (spec.get("model") or {}).get("units") or {}
    concentration_unit = infer_concentration_unit(rows, default=str(model_units.get("conc") or "ng/mL").strip())
    assay_lloq = _assay_limit(spec, concentration_unit)
    dose_warning = None
    try:
        dose_mg = simulation_dose_mg(targets, rows)
    except NoCommonDose as exc:
        dose_mg = None
        dose_warning = str(exc)
    solver_atol = (manifest.get("settings") or {}).get("solver_atol_mg") if manifest.get("engine") == "mrgsolve" else None
    scaled_floor = None
    if solver_atol is not None:
        solver_atol = _to_float(solver_atol)
        units = manifest.get("units") or {}
        multiplier = _to_float(units.get("concentration_multiplier"))
        manifest_unit = str(units.get("concentration"))
        expected_multiplier = concentration_multiplier(manifest_unit)
        if not solver_atol or solver_atol <= 0 or expected_multiplier != concentration_multiplier(concentration_unit):
            raise ValueError("Invalid mrgsolve solver tolerance or concentration units in the simulation manifest")
        if multiplier is None or not math.isclose(multiplier, expected_multiplier, rel_tol=1e-9, abs_tol=1e-12):
            raise ValueError(f"mrgsolve manifest concentration_multiplier={units.get('concentration_multiplier')!r} "
                             f"is inconsistent with {manifest_unit} (expected {expected_multiplier:g})")
        # The current R runner treats 10*atol as its absolute amount noise band.
        scaled_floor = 10.0 * solver_atol * multiplier
    subject_metrics = compute_subject_metrics(rows, tolerances=tolerances, assay_lloq=assay_lloq,
                                              concentration_unit=concentration_unit,
                                              solver_amount_floor_scaled=scaled_floor)
    return compare_subject_metrics(
        subject_metrics, pk, targets, spec=spec, concentration_unit=concentration_unit,
        dose_mg=dose_mg, dose_warning=dose_warning, solver_atol_mg=solver_atol, tolerances=tolerances,
        half_life_comparison_statistic=half_life_comparison_statistic,
    )


def compare_subject_metrics(
    subject_metrics: dict[str, SubjectMetrics],
    pk: dict[str, Any],
    targets: dict[str, Any],
    *,
    spec: dict[str, Any],
    concentration_unit: str,
    dose_mg: float | None,
    solver_atol_mg: float | None,
    dose_warning: str | None = None,
    tolerances: SimulationTolerances | None = None,
    half_life_comparison_statistic: str | None = None,
) -> ValidationResult:
    """Recalculate report summaries and comparisons from per-subject estimates."""
    tolerances = tolerances or SimulationTolerances()
    auc_unit = _auc_unit(concentration_unit)
    summary = summarize_metrics(subject_metrics, concentration_unit=concentration_unit)
    # Self-describe the provenance of these recalculated numbers.
    summary["solver_atol_mg"] = solver_atol_mg
    summary["warn_rel"] = tolerances.warn_rel
    summary["fail_rel"] = tolerances.fail_rel
    summary["assay_lloq"] = _assay_limit(spec, concentration_unit)
    summary["harness_version"] = HARNESS_VERSION
    summary["nca_recalc_method"] = NCA_RECALC_METHOD
    comparisons: list[Comparison] = []
    warnings: list[str] = []
    failures: list[str] = []

    if dose_warning:
        warnings.append(f"{dose_warning} Skipped pooled AUC, Cmax and clearance-derived AUC comparisons.")
    if not any(m.n_points >= 2 for m in subject_metrics.values()):
        failures.append("no usable observation concentration profile with at least two points found")
    if summary["n_lambda_z_estimable"] < summary["n_subjects"]:
        warnings.append(f"Terminal slope not estimable for {summary['n_subjects'] - summary['n_lambda_z_estimable']} of {summary['n_subjects']} subjects.")
    if summary["n_auc_inf_estimable"] < summary["n_subjects"]:
        warnings.append(f"AUC0-inf not estimable for {summary['n_subjects'] - summary['n_auc_inf_estimable']} of {summary['n_subjects']} subjects.")
    if summary["n_lambda_z_low_fit"]:
        warnings.append(f"Terminal-fit adjusted R² is below the fixture review threshold of {ADJUSTED_R2_REVIEW_THRESHOLD:.2f} "
                        f"in {summary['n_lambda_z_low_fit']} of {summary['n_lambda_z_estimable']} estimable subjects.")
    if summary["n_auc_extrapolated_gt20"]:
        warnings.append(f"AUC extrapolation exceeds 20% in {summary['n_auc_extrapolated_gt20']} of {summary['n_auc_inf_estimable']} estimable subjects.")

    target_map = targets.get("targets") or {}
    half_target = target_map.get("t_half") or {}
    declared, method, source = _half_life_comparison(half_target, half_life_comparison_statistic)
    summary["half_life_comparison_statistic"] = method
    summary["half_life_comparison_statistic_source"] = source
    summary["half_life_comparison_observed_h"] = summary[HALF_LIFE_SUMMARIES[method]]
    summary["half_life_target_declared_summary"] = half_target.get("summary") or half_target.get("summary_stat")
    summary["half_life_at_declared_target_summary_h"] = (
        summary[HALF_LIFE_SUMMARIES[declared]] if declared in HALF_LIFE_SUMMARIES else None
    )
    summary["half_life_source_comparison_statistic"] = "median"
    target_specs = [
        ("targets.auc", "auc", auc_unit),
        ("targets.cmax", "cmax", concentration_unit),
        ("targets.tmax", "tmax", "h"),
        ("targets.t_half", "t_half", "h"),
    ]
    for label, metric, unit in target_specs:
        target = target_map.get(metric if metric != "t_half" else "t_half") or {}
        if target:
            if metric == "auc" and str(target.get("type", "AUC0-inf")).strip().lower() not in {"auc0-inf", "auc0-∞"}:
                raise ValueError(f"Unsupported targets.auc.type {target['type']!r}. Expected AUC0-inf.")
            if dose_warning and metric in {"auc", "cmax"}:
                continue
            observed = summary["half_life_comparison_observed_h"] if metric == "t_half" else _target_observed(summary, metric, target)
            target_unit = str(target.get("unit") or unit)
            if metric == "auc":
                scale = auc_multiplier(target_unit) / auc_multiplier(auc_unit)
            elif metric == "cmax":
                scale = concentration_multiplier(target_unit) / concentration_multiplier(concentration_unit)
            else:
                scale = 1 / hours_per_unit(target_unit)
            _add_comparison(
                comparisons,
                warnings,
                failures,
                label=label,
                observed=observed * scale if observed is not None else None,
                expected=target.get("value"),
                unit=target_unit,
                tolerances=tolerances,
            )

    parsed = pk.get("pk_parsed") or {}
    derived = pk.get("derived") or {}
    _add_comparison(
        comparisons,
        warnings,
        failures,
        label="pk_parsed.half_life_h",
        observed=summary.get("half_life_h_median"),
        expected=parsed.get("half_life_h"),
        unit="h",
        tolerances=tolerances,
    )
    ke = _to_float(derived.get("ke_1_per_h"))
    if ke and ke > 0:
        _add_comparison(
            comparisons,
            warnings,
            failures,
            label="derived.ke_1_per_h implied half-life",
            observed=summary.get("half_life_h_median"),
            expected=math.log(2.0) / ke,
            unit="h",
            tolerances=tolerances,
        )
    cl_abs = _to_float(derived.get("CL_abs_L_per_h_at_70kg"))
    if cl_abs and cl_abs > 0 and dose_mg is None and not dose_warning:
        warnings.append("derived.CL_abs implied AUC skipped: no dose declared in the scenario or recorded for the subjects.")
    if dose_mg and cl_abs and cl_abs > 0:
        multiplier = _auc_multiplier_from_mg_per_l(concentration_unit)
        if multiplier is None:
            warnings.append(f"derived.CL_abs implied AUC skipped: unsupported concentration unit {concentration_unit!r}")
        else:
            try:
                factor, formula = _cl_auc_factor(pk, targets, spec)
            except ValueError as exc:
                warnings.append(f"derived.CL_abs implied AUC skipped: {exc}")
            else:
                summary["cl_implied_auc_formula"] = formula
                _add_comparison(
                    comparisons,
                    warnings,
                    failures,
                    label="derived.CL_abs implied AUC",
                    observed=summary.get("auc0_inf_geomean"),
                    expected=factor * dose_mg * multiplier / cl_abs,
                    unit=auc_unit,
                    tolerances=tolerances,
                )

    status = "FAILED" if failures else "WARN" if warnings else "OK"
    return ValidationResult(status, summary, comparisons, warnings, failures, subject_metrics)


def validate_simulation_run(
    sim_csv: Path,
    pk_yml: Path,
    targets_yml: Path,
    *,
    tolerances: SimulationTolerances | None = None,
    spec_yml: Path | None = None,
    solver_manifest_path: Path | None = None,
    half_life_comparison_statistic: str | None = None,
) -> ValidationRunResult:
    result = validate_simulation(sim_csv, pk_yml, targets_yml, tolerances=tolerances, spec_yml=spec_yml,
                                 solver_manifest_path=solver_manifest_path,
                                 half_life_comparison_statistic=half_life_comparison_statistic)
    return ValidationRunResult(attempts=[result])


def _fmt(value: Any) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)


def _half_life_report_note(result: ValidationResult) -> str:
    summary = result.summary
    labels = {comparison.label for comparison in result.comparisons}
    notes: list[str] = []
    if "targets.t_half" in labels:
        method = summary["half_life_comparison_statistic"]
        observed = summary["half_life_comparison_observed_h"]
        estimate = f"{_fmt(observed)} h" if observed is not None else "not estimable"
        notes.append(
            f"Half-life target comparison uses `{method}` ({estimate}), "
            f"selected by `{summary['half_life_comparison_statistic_source']}`."
        )
        declaration = summary["half_life_target_declared_summary"]
        declared = _half_life_statistic_name(declaration, "targets.t_half.summary", allow_description=True)
        declared_value = summary["half_life_at_declared_target_summary_h"]
        if declared is None:
            notes.append("The reference value has no declared population statistic.")
        elif declared in HALF_LIFE_SOURCE_DESCRIPTIONS:
            notes.append(f"The target is {HALF_LIFE_SOURCE_DESCRIPTIONS[declared]} (`{declaration}`). "
                         "The reference value has no declared population statistic.")
        else:
            notes.append(f"The target declares `{declaration}`.")
            if declared_value is not None and declared != method:
                notes.append(f"The corresponding observed summary is {_fmt(declared_value)} h.")
    else:
        notes.append("No numerical half-life target comparison is available for `targets.t_half`.")

    source_rows = [f"`{label}`" for label in ("pk_parsed.half_life_h", "derived.ke_1_per_h implied half-life") if label in labels]
    if source_rows:
        notes.append(
            f"The population statistic for {' and '.join(source_rows)} is the median, "
            "which describes a typical simulated subject with less influence from extreme individual estimates."
        )
    if summary["n_lambda_z_estimable"] == 0:
        notes.append("No subject has an estimable terminal half-life.")
    return " ".join(notes)


def render_markdown(
    result: ValidationResult,
    sim_csv: Path,
    pk_yml: Path,
    targets_yml: Path,
    *,
    run: ValidationRunResult | None = None,
) -> str:
    auc_unit = str(result.summary.get("auc_unit") or "ng*h/mL")
    concentration_unit = str(result.summary.get("concentration_unit") or "ng/mL")
    lines = [
        "# Simulation validation",
        "",
        f"- Status: `{result.status}`",
        f"- Simulation CSV: `{sim_csv}`",
        f"- pk.yml: `{pk_yml}`",
        f"- targets.yml: `{targets_yml}`",
        f"- Validation attempts: `{len(run.attempts) if run else 1}` / `1`",
        "- Validation is a single deterministic calculation. No optimization or calibration is performed.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Subjects | {_fmt(result.summary.get('n_subjects'))} |",
        f"| AUC0-inf geometric mean | {_fmt(result.summary.get('auc0_inf_geomean'))} {auc_unit} |",
        f"| AUC0-inf arithmetic mean | {_fmt(result.summary.get('auc0_inf_mean'))} {auc_unit} |",
        f"| Cmax geometric mean | {_fmt(result.summary.get('cmax_geomean'))} {concentration_unit} |",
        f"| Tmax mean | {_fmt(result.summary.get('tmax_h_mean'))} h |",
        f"| Terminal half-life arithmetic mean | {_fmt(result.summary.get('half_life_h_mean'))} h |",
        f"| Terminal half-life median | {_fmt(result.summary.get('half_life_h_median'))} h |",
        f"| Subjects with estimable terminal slope | {result.summary['n_lambda_z_estimable']} / {result.summary['n_subjects']} |",
        f"| Subjects with adjusted R² < {ADJUSTED_R2_REVIEW_THRESHOLD:.2f} | {result.summary['n_lambda_z_low_fit']} / {result.summary['n_lambda_z_estimable']} estimable |",
        f"| Subjects with estimable AUC0-inf | {result.summary['n_auc_inf_estimable']} / {result.summary['n_subjects']} |",
        f"| AUC extrapolated, median / maximum | {_fmt(result.summary['auc_extrapolated_pct_median'])} / {_fmt(result.summary['auc_extrapolated_pct_max'])} % |",
        f"| Subjects with >20% extrapolation | {result.summary['n_auc_extrapolated_gt20']} / {result.summary['n_auc_inf_estimable']} estimable |",
        "",
        f"Method: `{NCA_RECALC_METHOD}`. Assay LLOQ: {_fmt(result.summary['assay_lloq'])} {concentration_unit}. "
        f"The numerical tail filter is Cmax × {NUMERICAL_FLOOR_RELATIVE:.6g}, or the larger of that and "
        "10 × recorded solver atol (mg) × concentration multiplier / individual V (L) when available. "
        "The 20% extrapolation and adjusted R² thresholds flag fixture estimates for review. Flagged estimates are retained.",
        "",
        _half_life_report_note(result),
        "",
        "## Comparisons",
        "",
        f"Relative error thresholds: WARN above {result.summary['warn_rel']}, FAIL above {result.summary['fail_rel']}. "
        "A zero target requires an exact match because its relative error is undefined.",
        "",
        "| Check | Observed | Expected | Relative error | Status |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    if result.comparisons:
        for comp in result.comparisons:
            label = comp.label
            if label == "derived.CL_abs implied AUC" and result.summary.get("cl_implied_auc_formula"):
                label += f" ({result.summary['cl_implied_auc_formula']})"
            lines.append(
                f"| {label} | {_fmt(comp.observed)} {comp.unit} | "
                f"{_fmt(comp.expected)} {comp.unit} | {_fmt(comp.rel_error)} | {comp.status} |"
            )
    else:
        lines.append("| No comparable targets found | NA | NA | NA | NA |")

    lines.extend(["", "## Individual terminal estimates", "",
                  "| ID | Fit points | Window (h) | Adjusted R² | Half-life (h) | AUC extrapolated (%) | >20% | Estimation issue |",
                  "| --- | ---: | --- | ---: | ---: | ---: | --- | --- |"])
    for sid, m in result.subject_metrics.items():
        lines.append(f"| {sid} | {m.lambda_z_n_points} | {_fmt(m.lambda_z_start_h)} – {_fmt(m.lambda_z_end_h)} "
                     f"| {_fmt(m.lambda_z_adj_r2)} | {_fmt(m.half_life_h)} | {_fmt(m.auc_extrapolated_pct)} "
                     f"| {_fmt(m.auc_extrapolated_gt20)} | {m.lambda_z_reason or m.auc_reason or ''} |")

    if result.failures:
        lines.extend(["", "## Failures", ""])
        lines.extend(f"- {failure}" for failure in result.failures)
    if result.warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in result.warnings)
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("sim_csv", type=Path, help="raw/sim_full.csv from a simulation run")
    parser.add_argument("--pk", required=True, type=Path, help="drug pk.yml")
    parser.add_argument("--targets", required=True, type=Path, help="drug targets.yml")
    parser.add_argument("--spec", type=Path, help="simulation spec with optional assay LLOQ")
    parser.add_argument("--half-life-comparison-statistic", choices=tuple(HALF_LIFE_SUMMARIES),
                        help="override the observed population statistic for targets.t_half")
    parser.add_argument("--out-md", type=Path, default=None, help="optional markdown report path")
    parser.add_argument("--warn-rel", type=float, default=0.25, help="relative error threshold for warnings")
    parser.add_argument("--fail-rel", type=float, default=0.50, help="relative error threshold for failures")
    args = parser.parse_args(argv)
    try:
        tolerances = SimulationTolerances(warn_rel=args.warn_rel, fail_rel=args.fail_rel)
    except ValueError as exc:
        parser.error(str(exc))

    try:
        run = validate_simulation_run(
            args.sim_csv,
            args.pk,
            args.targets,
            spec_yml=args.spec,
            half_life_comparison_statistic=args.half_life_comparison_statistic,
            tolerances=tolerances,
        )
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print_cli_message(f"ERROR: {exc}", file=sys.stderr)
        return 1
    result = run.final_result
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(render_markdown(result, args.sim_csv, args.pk, args.targets, run=run), encoding="utf-8")

    print(f"Simulation validation: {result.status}")
    print(f"Validation attempts: {len(run.attempts)}/1")
    for failure in result.failures:
        print_cli_message(f"- FAIL: {failure}")
    for warning in result.warnings:
        print_cli_message(f"- WARN: {warning}")
    return 1 if result.status == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
