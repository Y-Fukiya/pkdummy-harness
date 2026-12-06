from __future__ import annotations

import csv
import math
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tools.validate_simulation import (
    SimulationTolerances,
    _target_observed,
    compute_subject_metrics,
    render_markdown,
    simulation_dose_mg,
    validate_simulation,
    validate_simulation_run,
    validate_simulation_rows,
)


ROOT = Path(__file__).resolve().parents[1]


def write_yaml(path: Path, obj: dict) -> None:
    path.write_text(yaml.safe_dump(obj, sort_keys=False), encoding="utf-8")


def write_sim_csv(path: Path) -> None:
    rows = [
        {"ID": "1", "time": "0", "evid": "0", "CP": "100"},
        {"ID": "1", "time": "1", "evid": "0", "CP": "50"},
        {"ID": "1", "time": "2", "evid": "0", "CP": "25"},
        {"ID": "1", "time": "3", "evid": "0", "CP": "12.5"},
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["ID", "time", "evid", "CP"])
        writer.writeheader()
        writer.writerows(rows)


def write_sim_csv_with_unit(path: Path, *, unit: str, scale: float) -> None:
    rows = [
        {"ID": "1", "time": "0", "evid": "0", "CP": str(100 * scale), "CP_UNIT": unit},
        {"ID": "1", "time": "1", "evid": "0", "CP": str(50 * scale), "CP_UNIT": unit},
        {"ID": "1", "time": "2", "evid": "0", "CP": str(25 * scale), "CP_UNIT": unit},
        {"ID": "1", "time": "3", "evid": "0", "CP": str(12.5 * scale), "CP_UNIT": unit},
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["ID", "time", "evid", "CP", "CP_UNIT"])
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize("limits", [
    {"warn_rel": math.nan}, {"fail_rel": math.nan}, {"warn_rel": math.inf}, {"fail_rel": math.inf},
    {"warn_rel": -0.1}, {"fail_rel": -0.1}, {"warn_rel": 0.6, "fail_rel": 0.5},
    {"warn_rel": True}, {"terminal_points": 3.5},
])
def test_invalid_tolerances_raise_before_validation(limits):
    with pytest.raises(ValueError, match="warn_rel|fail_rel|terminal_points"):
        SimulationTolerances(**limits)


def test_cli_rejects_nan_thresholds_before_writing_a_report(tmp_path):
    sim, pk, targets, report = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml", "report.md")]
    write_sim_csv(sim)
    write_yaml(pk, {})
    write_yaml(targets, {"targets": {"t_half": {"value": 4}}})
    assert validate_simulation(sim, pk, targets).status == "FAILED"

    command = [sys.executable, "-m", "tools.pk_fixture_cli", "validate-simulation", str(sim),
               "--pk", str(pk), "--targets", str(targets), "--warn-rel", "nan", "--fail-rel", "nan",
               "--out-md", str(report)]
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    assert completed.returncode != 0
    assert "warn_rel must be a finite non-negative number" in completed.stderr
    assert not report.exists()


def test_compute_subject_metrics_recalculates_auc_cmax_tmax_and_half_life() -> None:
    rows = [
        {"ID": "1", "time": "0", "evid": "0", "CP": "100"},
        {"ID": "1", "time": "1", "evid": "0", "CP": "50"},
        {"ID": "1", "time": "2", "evid": "0", "CP": "25"},
        {"ID": "1", "time": "3", "evid": "0", "CP": "12.5"},
    ]

    metrics = compute_subject_metrics(rows)

    assert metrics["1"].cmax == 100.0
    assert metrics["1"].tmax_h == 0.0
    assert math.isclose(metrics["1"].half_life_h, 1.0)
    expected_auc = 131.25 + 12.5 / math.log(2)
    assert math.isclose(metrics["1"].auc0_inf, expected_auc)


def test_compute_subject_metrics_excludes_mdv1_rows_even_when_evid0() -> None:
    rows = [
        {"ID": "1", "time": "0", "EVID": "0", "MDV": "0", "DV": "100"},
        {"ID": "1", "time": "1", "EVID": "0", "MDV": "1", "DV": "999"},
        {"ID": "1", "time": "2", "EVID": "0", "MDV": "0", "DV": "25"},
        {"ID": "1", "time": "3", "EVID": "0", "MDV": "0", "DV": "12.5"},
    ]

    metrics = compute_subject_metrics(rows)

    assert metrics["1"].n_points == 3
    assert metrics["1"].cmax == 100.0
    assert math.isclose(metrics["1"].tmax_h, 0.0)


def test_validate_simulation_compares_targets_and_pk_yaml(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv(sim_csv)

    expected_auc = 131.25 + 12.5 / math.log(2)
    write_yaml(
        targets_yml,
        {
            "scenario": {"dose": {"value": 100.0, "unit": "mg"}},
            "targets": {
                "auc": {"value": expected_auc, "unit": "ng*h/mL", "summary": "geometric_mean"},
                "t_half": {"value": 1.0, "unit": "h", "summary": "arithmetic_mean"},
            },
        },
    )
    write_yaml(
        pk_yml,
        {
            "route_inferred": "iv",
            "pk_parsed": {"half_life_h": 1.0, "clearance_basis": "systemic"},
            "derived": {
                "CL_abs_L_per_h_at_70kg": 100.0 * 1000.0 / expected_auc,
                "V_abs_L_at_70kg": 1.0,
            },
        },
    )

    result = validate_simulation(
        sim_csv,
        pk_yml,
        targets_yml,
        tolerances=SimulationTolerances(warn_rel=0.10, fail_rel=0.20),
    )

    assert result.status == "OK"
    assert result.failures == []
    assert result.summary["n_subjects"] == 1
    assert math.isclose(result.summary["auc0_inf_geomean"], expected_auc)
    assert math.isclose(result.summary["half_life_h_mean"], 1.0)


def test_validate_simulation_uses_input_concentration_unit_for_cl_implied_auc(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv_with_unit(sim_csv, unit="ug/mL", scale=0.001)

    expected_auc = (131.25 + 12.5 / math.log(2)) * 0.001
    write_yaml(
        targets_yml,
        {
            "scenario": {"dose": {"value": 100.0, "unit": "mg"}},
            "targets": {
                "auc": {"value": expected_auc, "unit": "ug*h/mL", "summary": "geometric_mean"},
                "t_half": {"value": 1.0, "unit": "h", "summary": "arithmetic_mean"},
            },
        },
    )
    write_yaml(
        pk_yml,
        {
            "route_inferred": "iv",
            "pk_parsed": {"half_life_h": 1.0, "clearance_basis": "systemic"},
            "derived": {
                "CL_abs_L_per_h_at_70kg": 100.0 / expected_auc,
                "V_abs_L_at_70kg": 1.0,
            },
        },
    )

    result = validate_simulation(
        sim_csv,
        pk_yml,
        targets_yml,
        tolerances=SimulationTolerances(warn_rel=0.10, fail_rel=0.20),
    )
    report = render_markdown(result, sim_csv, pk_yml, targets_yml)

    assert result.status == "OK"
    assert result.summary["concentration_unit"] == "ug/mL"
    assert result.summary["auc_unit"] == "ug*h/mL"
    assert "ug*h/mL" in report
    assert "ug/mL" in report


def test_validate_simulation_reports_failed_target_mismatch(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv(sim_csv)
    write_yaml(targets_yml, {"targets": {"auc": {"value": 10.0, "unit": "ng*h/mL"}}})
    write_yaml(pk_yml, {"pk_parsed": {}, "derived": {}})

    result = validate_simulation(
        sim_csv,
        pk_yml,
        targets_yml,
        tolerances=SimulationTolerances(warn_rel=0.10, fail_rel=0.20),
    )

    assert result.status == "FAILED"
    assert any("targets.auc" in failure for failure in result.failures)


def test_validate_simulation_run_evaluates_failed_results_once(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv(sim_csv)
    write_yaml(targets_yml, {"targets": {"auc": {"value": 10.0, "unit": "ng*h/mL"}}})
    write_yaml(pk_yml, {"pk_parsed": {}, "derived": {}})

    run = validate_simulation_run(
        sim_csv,
        pk_yml,
        targets_yml,
        tolerances=SimulationTolerances(warn_rel=0.10, fail_rel=0.20),
    )

    assert run.final_result.status == "FAILED"
    assert [attempt.status for attempt in run.attempts] == ["FAILED"]


def test_validate_simulation_report_describes_single_deterministic_check(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv(sim_csv)
    write_yaml(targets_yml, {"targets": {"auc": {"value": 10.0, "unit": "ng*h/mL"}}})
    write_yaml(pk_yml, {"pk_parsed": {}, "derived": {}})

    run = validate_simulation_run(
        sim_csv,
        pk_yml,
        targets_yml,
        tolerances=SimulationTolerances(warn_rel=0.10, fail_rel=0.20),
    )

    report = render_markdown(run.final_result, sim_csv, pk_yml, targets_yml, run=run)

    assert "Validation is a single deterministic calculation" in report
    assert "No optimization or calibration is performed" in report
    assert "Loop History" not in report


def test_validate_simulation_run_evaluates_ok_result_once(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    write_sim_csv(sim_csv)
    expected_auc = 131.25 + 12.5 / math.log(2)
    write_yaml(targets_yml, {"targets": {"auc": {"value": expected_auc, "unit": "ng*h/mL"}}})
    write_yaml(pk_yml, {"pk_parsed": {"half_life_h": 1.0}, "derived": {}})

    run = validate_simulation_run(sim_csv, pk_yml, targets_yml)

    assert run.final_result.status == "OK"
    assert len(run.attempts) == 1


def test_validate_simulation_cli_writes_markdown_report(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    report_md = tmp_path / "simulation_validation.md"
    write_sim_csv(sim_csv)
    expected_auc = 131.25 + 12.5 / math.log(2)
    write_yaml(targets_yml, {"targets": {"auc": {"value": expected_auc, "unit": "ng*h/mL"}}})
    write_yaml(pk_yml, {"pk_parsed": {"half_life_h": 1.0}, "derived": {}})

    completed = subprocess.run(
        [
            sys.executable,
            "tools/validate_simulation.py",
            str(sim_csv),
            "--pk",
            str(pk_yml),
            "--targets",
            str(targets_yml),
            "--out-md",
            str(report_md),
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "Simulation validation: OK" in completed.stdout
    assert "AUC0-inf" in report_md.read_text(encoding="utf-8")


@pytest.mark.parametrize("route,basis,auc_basis,stored_f,target_f,expected_factor", [
    ("oral", "systemic", "f_dose_over_cl", 0.5, 0.5, 0.5),
    ("oral", "systemic", "f_dose_over_cl", None, 0.5, 0.5),
    ("iv", "systemic", "dose_over_cl", 0.5, None, 1.0),
    ("sl", "apparent", "literature_reported", 0.5, None, 1.0),
    ("po", "systemic", "literature_reported", 0.4, None, 0.4),
    ("po", "apparent", "dose_over_cl", 0.5, None, 1.0),
    ("po", None, "dose_over_cl", 0.5, None, None),
    ("oral", "systemic", "f_dose_over_cl", None, None, None),
    ("oral", "systemic", "f_dose_over_cl", 0.4, 0.5, None),
    ("iv", "systemic", "f_dose_over_cl", 0.5, 0.5, None),
])
def test_cl_implied_auc_respects_clearance_basis_and_fraction(
    tmp_path, route, basis, auc_basis, stored_f, target_f, expected_factor,
):
    sim = tmp_path / "sim.csv"
    pk = tmp_path / "pk.yml"
    targets = tmp_path / "targets.yml"
    write_sim_csv(sim)
    write_yaml(pk, {"pk_parsed": {"clearance_basis": basis, "bioavailability_frac": stored_f},
                    "derived": {"CL_abs_L_per_h_at_70kg": 20}})
    write_yaml(targets, {"scenario": {"route": route, "dose": {"value": 2, "unit": "mg"}},
                         "targets": {"auc": {"basis": auc_basis, "value": 123,
                                             "bioavailability_frac": target_f}}})
    result = validate_simulation(sim, pk, targets)
    # The reported target and the independent recalculation remain separate checks.
    assert next(c.expected for c in result.comparisons if c.label == "targets.auc") == 123
    calculated = [c.expected for c in result.comparisons if c.label.startswith("derived.CL_abs")]
    if expected_factor is None:
        assert calculated == []
        assert any("implied AUC skipped" in w for w in result.warnings)
    else:
        assert calculated == [expected_factor * 2 / 20 * 1000]


def test_reported_mean_auc_uses_arithmetic_mean():
    summary = {"auc0_inf_mean": 5, "auc0_inf_geomean": 4}
    assert _target_observed(summary, "auc", {"summary": "mean"}) == 5


def test_held_oral_model_labels_cl_auc_as_a_fixture_assumption(tmp_path: Path):
    folder = ROOT / "drugs/clarithromycin"
    sim = tmp_path / "sim.csv"
    write_sim_csv(sim)
    result = validate_simulation(sim, folder / "pk.yml", folder / "targets.yml")
    auc = next(comp for comp in result.comparisons if comp.label == "derived.CL_abs implied AUC")
    assert auc.expected == pytest.approx(250 * 1000 / 58.1)
    assert result.summary["cl_implied_auc_formula"] == "Dose / fixture CL (source basis unconfirmed)"
    spec = yaml.safe_load((folder / "spec_pk1_oral.yml").read_text(encoding="utf-8"))
    del spec["model"]["fixture_clearance_basis"]
    spec_path = tmp_path / "without_assumption.yml"
    write_yaml(spec_path, spec)
    result = validate_simulation(sim, folder / "pk.yml", folder / "targets.yml", spec_yml=spec_path)
    assert all(comp.label != "derived.CL_abs implied AUC" for comp in result.comparisons)


def test_terminal_fit_selects_longest_best_post_peak_window_and_ignores_numerical_tail():
    conc = [100, 70, 40, 20, 10, 5, 2.5, 1.25, 1e-12, 2e-12, 1.8e-12]
    rows = [{"ID": "1", "time": t, "CP": c} for t, c in enumerate(conc)]
    subject = compute_subject_metrics(rows)["1"]
    assert (subject.lambda_z_start_h, subject.lambda_z_end_h, subject.lambda_z_n_points) == (2, 7, 6)
    assert subject.lambda_z_adj_r2 == pytest.approx(1)
    assert subject.half_life_h == pytest.approx(1)
    assert subject.clast == 1.25
    assert subject.numerical_floor > max(conc[8:])


@pytest.mark.parametrize("gap", [{"LLOQ": 40}, {"CENS": 1}, {"MDV": 1}, {"CP": -5}])
def test_terminal_window_cannot_bridge_censored_or_invalid_point(gap):
    rows = [{"ID": "1", "time": t, "CP": c} for t, c in enumerate([100, 80, 60, 30, 15, 10])]
    rows[3].update(gap)
    subject = compute_subject_metrics(rows)["1"]
    assert subject.lambda_z_reason == "insufficient_contiguous_post_peak_points"
    assert subject.auc0_last is not None
    assert subject.auc0_inf is subject.auc_extrapolated_pct is None


def test_extrapolation_uses_last_quantifiable_concentration_in_its_units(tmp_path):
    sim, pk, targets, spec = (tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml", "assay.yml"))
    write_sim_csv(sim)
    with sim.open("a", encoding="utf-8") as f:
        f.write("1,4,0,6.25\n1,5,0,3.125\n1,6,0,0\n")
    write_yaml(pk, {})
    write_yaml(targets, {})
    write_yaml(spec, {"assay": {"lloq": {"value": 12.5, "unit": "ng/mL"}}})
    result = validate_simulation(sim, pk, targets, spec_yml=spec)
    m = result.subject_metrics["1"]
    assert result.summary["assay_lloq"] == 12.5
    assert (m.tlast_h, m.clast, m.lambda_z_n_points) == (3, 12.5, 3)
    assert m.auc0_last == 131.25
    extrap = 12.5 / math.log(2)
    assert m.auc_extrapolated_pct == pytest.approx(100 * extrap / (extrap + 131.25))
    assert m.auc_extrapolated_gt20 is False
    assert result.summary["auc_extrapolated_pct_max"] == m.auc_extrapolated_pct


def test_excessive_extrapolation_and_unevaluable_subjects_never_pass(tmp_path):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    sim.write_text("ID,time,evid,CP\n1,0,0,100\n1,0.5,0,80\n1,1,0,64\n1,1.5,0,51.2\n2,0,1,\n", encoding="utf-8")
    write_yaml(pk, {})
    write_yaml(targets, {})
    result = validate_simulation(sim, pk, targets)
    summary = result.summary
    assert result.status == "WARN"
    assert (summary["n_subjects"], summary["n_lambda_z_estimable"], summary["n_auc_inf_estimable"]) == (2, 1, 1)
    assert summary["n_auc_extrapolated_gt20"] == 1
    assert result.subject_metrics["1"].auc_extrapolated_gt20 is True
    assert result.subject_metrics["2"].auc_extrapolated_gt20 is None
    assert result.subject_metrics["2"].lambda_z_reason == "no_quantifiable_concentrations"
    assert "Individual terminal estimates" in render_markdown(result, sim, pk, targets)


def test_insufficient_post_peak_or_flat_tail_reports_missing_comparisons(tmp_path):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    sim.write_text("ID,time,evid,CP\n1,0,0,0\n1,1,0,4\n1,2,0,10\n1,3,0,5\n1,4,0,2\n"
                   "2,0,0,10\n2,1,0,7\n2,2,0,7\n2,3,0,7\n", encoding="utf-8")
    write_yaml(pk, {})
    write_yaml(targets, {"targets": {"auc": {"value": 10}, "t_half": {"value": 2}}})
    result = validate_simulation(sim, pk, targets)
    assert result.status == "WARN"
    assert result.summary["n_auc_inf_estimable"] == 0
    assert result.subject_metrics["1"].lambda_z_reason == "insufficient_contiguous_post_peak_points"
    assert result.subject_metrics["2"].lambda_z_reason == "no_negative_terminal_slope"
    assert all(c.status == "NOT_ESTIMABLE" and c.observed is None for c in result.comparisons)
    report = render_markdown(result, sim, pk, targets)
    assert "uses `median` (not estimable)" in report
    assert "No subject has an estimable terminal half-life" in report
    with pytest.raises(ValueError, match="at least 3"):
        compute_subject_metrics([], tolerances=SimulationTolerances(terminal_points=2))


@pytest.mark.parametrize(("declaration", "description"), [
    ("reported_approximate", "an approximate reported value"),
    ("range_midpoint_fixture", "the midpoint of a reported range"),
    (None, "no declared population statistic"),
])
def test_report_distinguishes_source_description_from_population_statistic(tmp_path, declaration, description):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    write_sim_csv(sim)
    write_yaml(pk, {})
    write_yaml(targets, {"targets": {"t_half": {"value": 1, "summary": declaration}}})
    result = validate_simulation(sim, pk, targets)
    report = render_markdown(result, sim, pk, targets)
    assert "uses `median` (1 h)" in report
    assert description in report
    assert "observed summary is NA" not in report
    assert "| targets.t_half | 1 h | 1 h |" in report


def test_half_life_report_with_source_check_and_no_numerical_target(tmp_path):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    write_sim_csv(sim)
    write_yaml(pk, {"pk_parsed": {"half_life_h": 1}})
    write_yaml(targets, {})
    result = validate_simulation(sim, pk, targets)
    report = render_markdown(result, sim, pk, targets)
    assert "No numerical half-life target comparison" in report
    assert "The population statistic for `pk_parsed.half_life_h` is the median" in report
    assert "| targets.t_half |" not in report
    assert "derived.ke_1_per_h" not in report


def test_recorded_solver_absolute_amount_floor_is_converted_per_subject(tmp_path):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    sim.write_text("ID,time,CP,V_I,CONC_UNIT\n" + "".join(
        f"{sid},{t},{c},{volume},ng/mL\n"
        for sid, volume in ((1, 2), (2, 10))
        for t, c in enumerate([1, 0.5, 0.25, 0.125, 0.004])
    ), encoding="utf-8")
    write_yaml(pk, {})
    write_yaml(targets, {})
    write_yaml(Path(f"{sim}.manifest.yml"), {
        "engine": "mrgsolve", "settings": {"solver_atol_mg": 1e-6},
        "units": {"concentration": "ng/mL", "concentration_multiplier": 1000},
    })
    result = validate_simulation(sim, pk, targets)
    assert result.summary["assay_lloq"] is None
    assert result.summary["solver_atol_mg"] == 1e-6
    assert result.subject_metrics["1"].numerical_floor == pytest.approx(0.005)
    assert result.subject_metrics["1"].tlast_h == 3
    assert result.subject_metrics["2"].numerical_floor == pytest.approx(0.001)
    assert result.subject_metrics["2"].tlast_h == 4


@pytest.mark.parametrize("phase", ["PREDOSE", "Pre-dose"])
def test_iv_bolus_right_limit_is_used_for_model_auc_and_peak_only(phase):
    rows = [{"ID": "1", "time": t, "CP": c} for t, c in enumerate([0, 50, 25, 12.5])]
    rows[0].update(DOSE_PHASE=phase, IPRED_0PLUS=100)
    m = compute_subject_metrics(rows)["1"]
    assert m.cmax == 100 and m.tmax_h == 0
    assert m.auc0_last == pytest.approx(131.25)
    assert m.half_life_h == pytest.approx(1)
    assert rows[0]["CP"] == 0


def test_fixture_half_life_comparison_and_declared_summary_are_separate(tmp_path):
    sim, pk, targets = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml")]
    sim.write_text("ID,time,CP\n" + "".join(
        f"{sid},{t},{100 * 2 ** (-t / half_life)}\n"
        for sid, half_life in ((1, 1.0), (2, 1.0), (3, 4.0)) for t in range(30)
    ), encoding="utf-8")
    write_yaml(pk, {"pk_parsed": {"half_life_h": 1}})
    write_yaml(targets, {"targets": {"t_half": {"value": 1, "summary": "arithmetic_mean"}}})
    declared = validate_simulation(sim, pk, targets)
    assert declared.status == "FAILED"
    assert declared.summary["half_life_comparison_statistic"] == "arithmetic_mean"
    assert declared.summary["half_life_comparison_statistic_source"] == "targets.t_half.summary"
    values = {c.label: c.observed for c in declared.comparisons}
    assert values["targets.t_half"] == pytest.approx(2)
    assert values["pk_parsed.half_life_h"] == pytest.approx(1)
    report_text = render_markdown(declared, sim, pk, targets)
    summary_table = report_text.split("## Comparisons")[0]
    assert "| Terminal half-life arithmetic mean | 2 h |" in summary_table
    assert "| Terminal half-life median | 1 h |" in summary_table
    assert "a typical simulated subject" in report_text

    write_yaml(targets, {"targets": {"t_half": {"value": 1, "summary": "arithmetic_mean", "comparison_statistic": "harmonic_mean"}}})
    configured = validate_simulation(sim, pk, targets)
    assert configured.summary["half_life_comparison_statistic"] == "harmonic_mean"
    assert configured.summary["half_life_comparison_statistic_source"] == "targets.t_half.comparison_statistic"
    assert configured.summary["half_life_comparison_observed_h"] == pytest.approx(4 / 3)

    result = validate_simulation_run(sim, pk, targets, half_life_comparison_statistic="median").final_result
    assert result.status == "OK"
    assert result.summary["half_life_comparison_statistic"] == "median"
    assert result.summary["half_life_comparison_statistic_source"] == "runtime_override"
    assert result.summary["half_life_target_declared_summary"] == "arithmetic_mean"
    assert result.summary["half_life_at_declared_target_summary_h"] == pytest.approx(2)
    assert result.summary["half_life_comparison_observed_h"] == pytest.approx(1)
    assert all(c.observed == pytest.approx(1) for c in result.comparisons)

    report = tmp_path / "report.md"
    subprocess.run(
        [sys.executable, "-m", "tools.pk_fixture_cli", "validate-simulation", str(sim), "--pk", str(pk),
         "--targets", str(targets), "--half-life-comparison-statistic", "median", "--out-md", str(report)],
        cwd=ROOT, check=True, capture_output=True,
    )
    text = report.read_text(encoding="utf-8")
    assert "uses `median` (1 h)" in text
    assert "`runtime_override`" in text
    assert "declares `arithmetic_mean`" in text
    assert "observed summary is 2 h" in text


def test_auc_from_zero_is_unavailable_if_profile_starts_after_zero():
    rows = [{"ID": "1", "time": t + 1, "CP": c} for t, c in enumerate([16, 8, 4, 2])]
    subject = compute_subject_metrics(rows)["1"]
    assert subject.half_life_h == pytest.approx(1)
    assert subject.auc0_last is subject.auc0_inf is subject.auc_extrapolated_pct is None
    assert subject.auc_reason == "missing_time_zero"


def test_target_comparisons_convert_concentration_auc_and_time_units(tmp_path):
    sim, pk, targets = [tmp_path / n for n in ("sim.csv", "pk.yml", "targets.yml")]
    sim.write_text("ID,time,TIME_UNIT,TIME_H,CP,CONC_UNIT\n" + "".join(
        f"1,{60*t},min,{t},{0.016 * 2**(-t)},{('µg/mL', 'mg/L')[t % 2]}\n" for t in range(7)
    ), encoding="utf-8")
    expected_auc_ng_h_ml = 23.625 + 0.25 / math.log(2)
    write_yaml(pk, {})
    write_yaml(targets, {"targets": {"cmax": {"value": 16, "unit": "ng/mL"},
                                     "auc": {"value": expected_auc_ng_h_ml * 60, "unit": "ng·min/mL"},
                                     "t_half": {"value": 60, "unit": "min"}}})
    result = validate_simulation(sim, pk, targets)
    assert result.status == "OK"
    assert result.summary["half_life_h_median"] == pytest.approx(1)
    assert {c.label for c in result.comparisons} == {"targets.cmax", "targets.auc", "targets.t_half"}
    for comp in result.comparisons:
        assert comp.observed == pytest.approx(comp.expected)


@pytest.mark.parametrize(("column", "value", "message"), [
    ("CONC_UNIT", "mg/L", "Mixed concentration units"),
    ("TIME_UNIT", "min", "Mixed time units"),
    ("CONC_UNIT", "mM", "Unsupported concentration unit"),
    ("TIME_UNIT", "fortnight", "Unsupported time unit"),
])
def test_mixed_or_unsupported_units_are_not_silently_labeled(tmp_path, column, value, message):
    sim, pk, targets = [tmp_path / n for n in ("sim.csv", "pk.yml", "targets.yml")]
    rows = [dict(ID=1, time=i, CP=8 / 2**i, TIME_UNIT="h", CONC_UNIT="ng/mL") for i in range(4)]
    rows[2][column] = value
    with sim.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    write_yaml(pk, {})
    write_yaml(targets, {})
    with pytest.raises(ValueError, match=message):
        validate_simulation(sim, pk, targets)


def test_conflicting_explicit_time_in_hours_is_rejected():
    with pytest.raises(ValueError, match="TIME_H conflicts"):
        compute_subject_metrics([{"ID": "1", "TIME": 60, "TIME_UNIT": "min", "TIME_H": 60, "CP": 2}])


@pytest.mark.parametrize(("adjusted_r2", "review"), [(0.899999, True), (0.9, False), (0.900001, False)])
def test_adjusted_r2_review_threshold_and_retained_estimates(tmp_path, adjusted_r2, review):
    sim, pk, targets = [tmp_path / n for n in ("sim.csv", "pk.yml", "targets.yml")]
    # For three centered time points, (1, -2, 1) is orthogonal to the trend.
    r2 = (1 + adjusted_r2) / 2
    amplitude = math.sqrt((1 / r2 - 1) / 3)
    tail = [math.exp(-i + amplitude*d) for i, d in enumerate((1, -2, 1), 1)]
    sim.write_text("ID,time,CP\n" + "".join(f"1,{i},{c}\n" for i,c in enumerate([10, *tail])), encoding="utf-8")
    write_yaml(pk, {})
    write_yaml(targets, {})
    result = validate_simulation(sim, pk, targets)
    subject = result.subject_metrics["1"]
    assert subject.lambda_z_adj_r2 == pytest.approx(adjusted_r2)
    assert subject.lambda_z_low_fit is review
    assert subject.half_life_h == pytest.approx(math.log(2))
    assert result.summary["n_lambda_z_low_fit"] == int(review)
    assert result.status == ("WARN" if review else "OK")

@pytest.mark.parametrize("predose", [0, 1000])
def test_predose_measurement_leaves_single_dose_metrics_unchanged(predose):
    profile = [{"ID": "1", "time": t, "CP": 16 * 2**(-t)} for t in range(7)]
    with_predose = [{"ID": "1", "time": -0.5, "CP": predose}, *profile]
    assert compute_subject_metrics(with_predose) == compute_subject_metrics(profile)


def test_terminal_sample_at_converted_lloq_remains_quantifiable():
    rows = [{"ID": 1, "TIME": t, "CP": c, "CONC_UNIT": "ug/mL"}
            for t, c in enumerate([0, 0.036, 0.018, 0.009, 0.0045])]
    rows[0].update(DOSE_PHASE="Pre-dose", IPRED_0PLUS=0.072)
    targets = {"targets": {"t_half": {"value": 1, "unit": "h"}}}
    results = []
    for value, unit in [(0.009, "µg/mL"), (9, "ng/mL")]:
        spec = {"assay": {"lloq": {"value": value, "unit": unit}}}
        results.append(validate_simulation_rows(rows, {}, targets, spec=spec, manifest={}))
    assert results[0] == results[1]
    subject = results[1].subject_metrics["1"]
    assert subject.half_life_h == pytest.approx(1) and subject.tlast_h == 3
    assert subject.auc0_inf == pytest.approx(0.0945 + 0.009 / math.log(2))


def test_all_below_limit_subject_does_not_contribute_a_peak_to_the_population():
    rows = [{"ID": sid, "TIME": t, "CP": c * factor, "LLOQ": 9}
            for sid, factor in [(1, 1), (2, 0.01)]
            for t, c in enumerate([0, 36, 72, 36, 18, 9])]
    targets = {"targets": {"tmax": {"value": 2, "unit": "h", "summary": "median"}}}
    result = validate_simulation_rows(rows, {}, targets, spec={}, manifest={})
    assert result.subject_metrics["2"].cmax is None and result.subject_metrics["2"].tmax_h is None
    assert result.subject_metrics["1"].auc0_last is not None  # The predose zero still anchors the AUC.
    assert result.summary["cmax_mean"] == 72 and result.summary["tmax_h_median"] == 2
    assert result.comparisons[0].status == "OK"


@pytest.mark.parametrize("unit", ["h", "min"])
@pytest.mark.parametrize("peak_at_zero", [True, False])
def test_zero_target_requires_exact_match_in_any_unit(unit, peak_at_zero):
    rows = [{"ID": 1, "TIME": t / 10, "CP": c} for t, c in enumerate([8 if peak_at_zero else 0, 4, 2, 1, 0.5])]
    targets = {"targets": {"tmax": {"value": 0, "unit": unit}}}
    result = validate_simulation_rows(rows, {}, targets, spec={}, manifest={},
                                      tolerances=SimulationTolerances(warn_rel=0.03, fail_rel=0.14))
    check, = result.comparisons
    assert check.status == ("OK" if peak_at_zero else "FAIL")
    assert check.rel_error is None
    assert result.summary["warn_rel"] == 0.03 and result.summary["fail_rel"] == 0.14
    report = render_markdown(result, Path("sim.csv"), Path("pk.yml"), Path("targets.yml"))
    assert "WARN above 0.03, FAIL above 0.14" in report
    assert "A zero target requires an exact match" in report


def test_mixed_doses_skip_pooled_exposure_independently_of_row_order():
    rows = [{"ID": dose, "time": t, "CP": 16 * 2**(-t) * dose, "DOSE_MG": dose}
            for dose in (1, 4) for t in range(7)]
    targets = {"scenario": {"route": "iv"}, "targets": {
        "auc": {"value": 1}, "cmax": {"value": 1}, "t_half": {"value": 1},
    }}
    pk = {"pk_parsed": {"clearance_basis": "systemic"}, "derived": {"CL_abs_L_per_h_at_70kg": 1}}
    for ordered in [rows, list(reversed(rows))]:
        result = validate_simulation_rows(ordered, pk, targets, spec={}, manifest={})
        assert result.status == "WARN"
        assert [comp.label for comp in result.comparisons] == ["targets.t_half"]
        assert any("Multiple single-dose groups (1, 4 mg)" in msg for msg in result.warnings)
    for row in rows:
        if row["ID"] == 4:
            del row["DOSE_MG"]
    result = validate_simulation_rows(rows, pk, targets, spec={}, manifest={})
    assert any("recorded dose is missing for part" in msg for msg in result.warnings)
    assert [comp.label for comp in result.comparisons] == ["targets.t_half"]


@pytest.mark.parametrize(("dose", "row", "error"), [
    ({"value": 1000, "unit": "ug"}, {}, "positive amount in mg"),
    ({"value": 0, "unit": "mg"}, {}, "finite positive"),
    ({"value": 1, "unit": "mg"}, {"DOSE_MG": 2}, "scenario.dose is 1 mg"),
    ({"value": 1, "unit": "mg"}, {"EVID": 1, "AMT": 2}, "scenario.dose is 1 mg"),
    (None, {"DOSE_MG": 1, "EVID": 1, "AMT": 2}, "Conflicting simulation doses"),
    (None, {"DOSE_MG": "nan"}, "finite positive"),
    (None, {"EVID": 1, "AMT": 10, "AMT_UNIT": "ug"}, "requires mg"),
])
def test_dose_conflicts_are_diagnosed(dose, row, error):
    targets = {} if dose is None else {"scenario": {"dose": dose}}
    with pytest.raises(ValueError, match=error):
        simulation_dose_mg(targets, [{"ID": "A", **row}])


def test_dose_event_amount_used_without_subject_metadata():
    rows = [{"ID": "A", "EVID": 1, "AMT": 2}, {"ID": "A", "EVID": 0, "AMT": 0}]
    assert simulation_dose_mg({}, rows) == 2


def test_unsupported_auc_interval_rejected_before_target_comparison():
    with pytest.raises(ValueError, match=r"Unsupported targets.auc.type 'AUC0-last'"):
        validate_simulation_rows([], {}, {"targets": {"auc": {"type": "AUC0-last", "value": 1}}},
                                 spec={}, manifest={})


@pytest.mark.parametrize(("regimen", "dose_rows"), [
    ("repeated", []),
    ("single", [{"EVID": 1, "TIME": 0}, {"EVID": 1, "TIME": 8}]),
    ("single", [{"EVID": 1, "TIME": 0, "ADDL": 1, "II": 8}]),
    ("single", [{"EVID": 1, "TIME": 0, "SS": 1}]),
])
def test_single_dose_validation_rejects_repeat_or_steady_state(regimen, dose_rows):
    targets = {"scenario": {"regimen": regimen, "dose": {"value": 12, "unit": "mg"}}}
    rows = [{"ID": "1", "DOSE_MG": 12, **row} for row in dose_rows]
    with pytest.raises(ValueError, match="Single-dose NCA"):
        validate_simulation_rows(rows, {}, targets, spec={}, manifest={})


def test_missing_all_doses_warns_when_clearance_implies_an_auc_check():
    rows = [{"ID": 1, "TIME": t, "CP": 16 * 2**(-t)} for t in range(7)]
    pk = {"pk_parsed": {"clearance_basis": "systemic"}, "derived": {"CL_abs_L_per_h_at_70kg": 10}}
    targets = {"targets": {"cmax": {"value": 16, "unit": "ng/mL"}}}
    result = validate_simulation_rows(rows, pk, targets, spec={}, manifest={})
    assert result.status == "WARN"
    assert [c.status for c in result.comparisons] == ["OK"]
    assert any("implied AUC skipped: no dose declared" in msg for msg in result.warnings)


@pytest.mark.parametrize("dose_time", [-30, 60, None])
def test_single_dose_nca_requires_a_recorded_dosing_event_at_zero(dose_time):
    rows = [{"ID": "1", "EVID": 0, "TIME": 60*t, "TIME_UNIT": "min", "CP": 16 * 2**(-t)} for t in range(7)]
    targets = {"targets": {"tmax": {"value": 0}}}
    def check(profile):
        return validate_simulation_rows(profile, {}, targets, spec={}, manifest={})

    observations_only = check(rows)
    at_zero = {"ID": "1", "EVID": 1, "TIME": 0, "TIME_UNIT": "min", "AMT": 1}
    assert check([at_zero, *rows]) == observations_only
    assert observations_only.status == "OK"
    assert "fixture_nca_v3; interval=from_dose_time_zero" in observations_only.summary["nca_recalc_method"]
    with pytest.raises(ValueError, match="dosing event for '1' at time 0 h"):
        check([{**at_zero, "TIME": dose_time}, *rows])


def test_unit_defaults_apply_to_individual_measurements_and_exclude_dosing_rows():
    targets = {"scenario": {"dose": {"value": 1, "unit": "mg"}},
               "targets": {"cmax": {"value": 16, "unit": "ng/mL"}}}
    spec = {"model": {"units": {"conc": "ng/mL", "mult": 1000}}}
    measured = [{"ID": 1, "TIME": t, "CP": 16 / 2**t} for t in range(7)]
    micro = [{**r, "ID": 2, "CP": r["CP"] / 1000, "CONC_UNIT": "µg/mL"} for r in measured]
    # Blank legacy units use the spec's ng/mL rather than the other subject's µg/mL.
    for source in (measured + micro, micro + measured):
        with pytest.raises(ValueError, match="Mixed concentration units"):
            validate_simulation_rows(source, {}, targets, spec=spec, manifest={})

    event = {"ID": 2, "TIME": 0, "EVID": 1, "AMT": 1, "UNIT": "mg"}
    result = validate_simulation_rows([event, *micro], {}, targets, spec=spec, manifest={})
    assert result.summary["concentration_unit"] == "µg/mL"
    assert result.comparisons[0].observed == pytest.approx(16)
    spec["model"]["units"] = {"conc": "mg/L", "mult": 1}
    compatible = [{**r, "CP": r["CP"] / 1000} for r in measured]
    result = validate_simulation_rows([event, *compatible, *micro], {}, targets, spec=spec, manifest={})
    assert result.status == "OK"
    assert result.comparisons[0].observed == pytest.approx(16)


@pytest.mark.parametrize("flag", [{"PCSTAT": "NOT DONE"}, {"PCMDV": 1}, {"MDV": 1}])
def test_missing_measurement_placeholders_do_not_set_nca_peak_or_auc(flag):
    rows = [{"ID": 1, "TIME": t, "CP": 16 / 2**t} for t in range(9)]
    rows[1] = {**rows[1], **flag, "CP": 999}
    expected = compute_subject_metrics([{**r, "CP": ""} if r["TIME"] == 1 else r for r in rows])
    result = validate_simulation_rows(rows, {}, {"targets": {"cmax": {"value": 16}}}, spec={}, manifest={})
    assert result.status == "OK"
    assert result.subject_metrics == expected
    assert result.summary["cmax_geomean"] == pytest.approx(16)


def test_solver_floor_requires_a_multiplier_matching_the_manifest_unit():
    rows = [{"ID": 1, "TIME": t, "CP": 0.016 / 2**t, "CONC_UNIT": "µg/L", "V_I": 1} for t in range(9)]
    targets = {"targets": {"t_half": {"value": 1, "unit": "h"}}}
    manifest = {"engine": "mrgsolve", "settings": {"solver_atol_mg": 1e-6},
                "units": {"concentration": "ng/mL", "concentration_multiplier": 1000}}
    valid = validate_simulation_rows(rows, {}, targets, spec={}, manifest=manifest)
    assert valid.subject_metrics["1"].numerical_floor == pytest.approx(0.01)
    assert valid.comparisons[0].status == "NOT_ESTIMABLE"
    manifest["units"]["concentration_multiplier"] = 1
    with pytest.raises(ValueError, match="concentration_multiplier=1 is inconsistent with ng/mL"):
        validate_simulation_rows(rows, {}, targets, spec={}, manifest=manifest)


@pytest.mark.parametrize(("limit_unit_field", "filled_unit_column"), [
    ("IPRED_0PLUS_UNIT", False), ("IPRED_0PLUSU", False), ("IPRED_UNIT", False), ("IPRED_UNIT", True),
])
def test_iv_bolus_right_limit_uses_its_own_concentration_unit(limit_unit_field, filled_unit_column):
    rows = [
        {"ID": "1", "TIME": t, "DV": c, "DV_UNIT": "ng/mL"}
        for t, c in enumerate([0, 23, 12, 6])
    ]
    rows[0].update(DOSE_PHASE="PREDOSE", IPRED_0PLUS="47", IPRED_0PLUS_UNIT="ng/mL")
    expected = compute_subject_metrics(rows)["1"]
    rows[0].pop("IPRED_0PLUS_UNIT")
    rows[0].update({"IPRED_0PLUS": "0.047", limit_unit_field: "mg/L"})
    if filled_unit_column:
        for row in rows[1:]:
            row[limit_unit_field] = "mg/L"
    assert compute_subject_metrics(rows)["1"] == expected
    assert (expected.cmax, expected.tmax_h) == (47, 0)


def test_right_limit_without_predose_dv_uses_the_measured_profile_unit():
    rows = [
        {"ID": "1", "time": "0", "DOSE_PHASE": "PREDOSE", "DV": "", "DV_UNIT": "",
         "IPRED_0PLUS": "0.047", "IPRED_0PLUS_UNIT": "mg/L"},
        {"ID": "1", "time": "1", "DV": "0.023", "DV_UNIT": "mg/L"},
        {"ID": "1", "time": "2", "DV": "0.012", "DV_UNIT": "mg/L"},
        {"ID": "1", "time": "3", "DV": "0.006", "DV_UNIT": "mg/L"},
    ]
    report = validate_simulation_rows(rows, {}, {}, spec={}, manifest={})
    assert report.status == "OK"
    assert report.summary["concentration_unit"] == "mg/L"
    metrics = report.subject_metrics["1"]
    assert (metrics.cmax, metrics.tmax_h) == (0.047, 0)


def test_cli_preserves_terminal_fit_warning_on_cp932(tmp_path):
    sim, pk, targets, report = [tmp_path / name for name in ("sim.csv", "pk.yml", "targets.yml", "report.md")]
    sim.write_text("ID,time,DV\n1,0,0\n1,1,12\n1,2,9\n1,3,8.8\n1,4,0.5\n", encoding="utf-8")
    write_yaml(pk, {})
    write_yaml(targets, {})
    command = [sys.executable, "-m", "tools.pk_fixture_cli", "validate-simulation", str(sim),
               "--pk", str(pk), "--targets", str(targets), "--out-md", str(report)]
    environment = {**os.environ, "PYTHONIOENCODING": "cp932"}
    result = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="cp932", env=environment)
    assert result.returncode == 0, result.stderr
    assert "Terminal-fit" in result.stdout
    assert "Terminal-fit adjusted R²" in report.read_text(encoding="utf-8")
