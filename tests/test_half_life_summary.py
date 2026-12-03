"""Half-life summarisation: harmonic mean support and no silent fall-through.

Before this change, a targets.yml asking for `summary: harmonic_mean` (or
geometric_mean) on t_half silently received the arithmetic mean. That is the kind
of silent default that hides a real statistical choice: the convention for
terminal t1/2 is the harmonic mean (t1/2 = ln2/ke; ke averages arithmetically).
"""

from __future__ import annotations

import math

import pytest

from tools.validate_simulation import (
    SubjectMetrics,
    _half_life_comparison,
    _harmonic_mean,
    _target_observed,
    summarize_metrics,
)


def _metrics(half_lives: list[float]) -> dict[str, SubjectMetrics]:
    out: dict[str, SubjectMetrics] = {}
    for i, h in enumerate(half_lives):
        out[str(i)] = SubjectMetrics(
            subject_id=str(i), n_points=5, auc0_last=1.0, auc0_inf=1.0, cmax=1.0,
            tmax_h=1.0, terminal_ke_1_per_h=math.log(2.0) / h, half_life_h=h,
        )
    return out


def test_harmonic_mean_matches_ln2_over_mean_ke() -> None:
    half_lives = [1.0, 2.0, 4.0]
    hm = _harmonic_mean(half_lives)
    mean_ke = sum(math.log(2.0) / h for h in half_lives) / len(half_lives)
    assert math.isclose(hm, math.log(2.0) / mean_ke, rel_tol=1e-12)


def test_ordering_harmonic_le_geomean_le_arithmetic() -> None:
    summary = summarize_metrics(_metrics([1.0, 2.0, 4.0]))
    assert (
        summary["half_life_h_harmonic"]
        <= summary["half_life_h_geomean"]
        <= summary["half_life_h_mean"]
    )


def test_target_observed_selects_requested_summary() -> None:
    summary = summarize_metrics(_metrics([1.0, 2.0, 4.0]))
    assert _target_observed(summary, "t_half", {"summary": "harmonic_mean"}) == summary["half_life_h_harmonic"]
    assert _target_observed(summary, "t_half", {"summary": "geometric_mean"}) == summary["half_life_h_geomean"]
    assert _target_observed(summary, "t_half", {"summary": "median"}) == summary["half_life_h_median"]
    assert _target_observed(summary, "t_half", {"summary": "arithmetic_mean"}) == summary["half_life_h_mean"]


def test_harmonic_mean_no_longer_falls_through_to_arithmetic() -> None:
    summary = summarize_metrics(_metrics([1.0, 2.0, 4.0]))
    # The whole point: requesting harmonic must NOT return the arithmetic mean.
    assert _target_observed(summary, "t_half", {"summary": "harmonic_mean"}) != summary["half_life_h_mean"]


def test_unspecified_or_approximate_half_life_uses_median_for_a_skewed_population():
    summary = summarize_metrics(_metrics([1.0, 2.0, 100.0]))
    for setting in ({}, {"summary": "reported_approximate"}, {"summary": "range_midpoint_fixture"}):
        assert _target_observed(summary, "t_half", setting) == 2.0



@pytest.mark.parametrize("stat", ["arithmetic_mean", "geometric_mean", "harmonic_mean", "median"])
def test_half_life_selection_uses_declared_target_statistic(stat):
    assert _half_life_comparison({"summary": stat}) == (stat, stat, "targets.t_half.summary")
    assert _half_life_comparison({"summary_stat": stat}) == (stat, stat, "targets.t_half.summary_stat")


def test_compatible_aliases_are_accepted():
    assert _half_life_comparison({"summary": "mean", "summary_stat": "ARITHMETIC_MEAN"}) == (
        "arithmetic_mean", "arithmetic_mean", "targets.t_half.summary"
    )


@pytest.mark.parametrize(("target", "override", "error"), [
    ({"summary": "mode"}, None, "targets.t_half.summary"),
    ({"summary": "mode"}, "median", "targets.t_half.summary"),
    ({"comparison_statistic": "reported_approximate"}, "median", "targets.t_half.comparison_statistic"),
    ({"summary": "arithmetic_mean", "summary_stat": "median"}, None, "Conflicting"),
    ({}, "max", "half_life_comparison_statistic"),
])
def test_half_life_selection_rejects_unknown_or_conflicting_input(target, override, error):
    with pytest.raises(ValueError, match=error):
        _half_life_comparison(target, override)
