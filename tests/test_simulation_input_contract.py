from __future__ import annotations

import csv
import math
from pathlib import Path

import pytest
import yaml

from tools.pk_fixture_cli import main
from tools.run_demo_set import make_demo_sim_full
from tools.sample_clinical_timepoints import sample_clinical_timepoints
from tools.validate_simulation import compute_subject_metrics, read_csv_rows


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("reversed_order", [False, True])
def test_both_readers_reject_duplicate_observations(tmp_path, reversed_order):
    # Scientific-notation and decimal spellings identify the same observation time.
    duplicate = ["SUB-1,6e1,min,0,0,999", "SUB-1,60.0,min,0,0,50"]
    if reversed_order:
        duplicate.reverse()
    sim = tmp_path / "sim_full.csv"
    sim.write_text(
        "USUBJID,TIME,TIME_UNIT,EVID,MDV,CP\n"
        + "\n".join(["SUB-1,0,min,0,0,0", "SUB-1,0,min,1,1,", *duplicate, "SUB-1,120,min,0,0,25"]) + "\n",
        encoding="utf-8",
    )
    match = "Duplicate observation for subject 'SUB-1' at 1 h"
    with pytest.raises(ValueError, match=match):
        compute_subject_metrics(read_csv_rows(sim))
    sparse = tmp_path / "sparse.csv"
    with pytest.raises(ValueError, match=match):
        sample_clinical_timepoints(sim, sparse, times_h=[1], method="exact")
    out = tmp_path / "workflow"
    assert main(["workflow", "--drug", "alprazolam", "--drugs-dir", str(ROOT / "drugs"),
                 "--sim-full", str(sim), "--times", "1", "--out-dir", str(out),
                 "--allow-validation-failed"]) == 1
    assert not sparse.exists()
    assert not out.exists()


def test_exact_sampling_prefers_an_exact_time_over_a_nearby_row(tmp_path):
    sim = tmp_path / "sim.csv"
    sim.write_text("ID,time,EVID,CP\n1,0.9999999999,0,999\n1,1,0,50\n", encoding="utf-8")
    out = tmp_path / "samples.csv"
    sample_clinical_timepoints(sim, out, times_h=[1], method="exact")
    with out.open(newline="", encoding="utf-8") as csv_file:
        assert next(csv.DictReader(csv_file))["CP"] == "50"


@pytest.mark.parametrize(("method", "time_h", "expected"), [
    ("exact", 1, "1.0000000000005e-15"),
    ("nearest", 1.25, "1.0000000000005e-15"),
    ("linear", 1.5, "2.00000000000025e-15"),
])
def test_sampling_preserves_small_quantifiable_values(tmp_path, method, time_h, expected):
    sim = tmp_path / "sim.csv"
    sim.write_text("ID,time,EVID,CP\n1,1,0,1.0000000000005e-15\n1,2,0,3e-15\n", encoding="utf-8")
    out = tmp_path / "samples.csv"
    sample_clinical_timepoints(sim, out, times_h=[time_h], method=method)
    value = read_csv_rows(out)[0]["CP"]
    if method == "linear":
        midpoint = float(expected)
        assert float(value) == pytest.approx(midpoint, rel=0, abs=math.ulp(midpoint))
    else:
        assert value == expected


@pytest.mark.parametrize("times", ["1,1,2", "1,1.00", "1,nan", "1,inf", "-1,1"])
def test_invalid_schedule_is_rejected_before_simulating(tmp_path, times, capsys):
    out = tmp_path / "demo"
    # Use the equals syntax when the first item is negative.
    assert main(["simulate", "--drugs", "alprazolam", "--drugs-dir", str(ROOT / "drugs"),
                 "--n-subjects", "2", f"--times={times}", "--out-dir", str(out)]) == 1
    assert "sampling time" in capsys.readouterr().out.lower()
    assert not out.exists()


def test_simulate_cli_preserves_explicit_zero_seed(tmp_path):
    args = ["simulate", "--drugs", "alprazolam", "--drugs-dir", str(ROOT / "drugs"),
            "--n-subjects", "2", "--iiv-cv", "0.1", "--residual-cv", "0.05"]
    results = []
    for label, seed in (("first", 0), ("again", 0), ("default", None)):
        out = tmp_path / label
        seed_args = [] if seed is None else ["--variability-seed", str(seed)]
        assert main([*args, "--out-dir", str(out), *seed_args]) == 0
        manifest = yaml.safe_load((out / "DEMO_MANIFEST.yml").read_text(encoding="utf-8"))
        assert manifest["settings"]["variability"]["seed"] == (20260217 if seed is None else seed)
        results.append((out / "alprazolam/raw/sim_full.csv").read_bytes())
    assert results[0] == results[1]
    assert results[0] != results[2]


@pytest.mark.parametrize(("engine", "seed", "error"), [
    ("analytical_demo", 42.9, "must be an integer"),
    ("analytical_demo", False, "must be an integer"),
    ("mrgsolve", -0.0, "must be an integer"),
    ("mrgsolve", 2147483647.0, "must be an integer"),
    ("mrgsolve", 2147483648, "must be between 0 and 2147483647"),
    ("mrgsolve", -1, "must be between 0 and 2147483647"),
])
def test_run_rejects_invalid_simulation_seed_before_writing(tmp_path, engine, seed, error, capsys):
    example = ROOT / "harness_examples/demo_repeated_oral_trough_ss_50.yml"
    config = yaml.safe_load(example.read_text(encoding="utf-8"))
    config["simulation"]["engine"] = engine
    config["simulation"]["variability"]["seed"] = seed
    out = tmp_path / "run"
    config["out_dir"] = str(out)
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    assert main(["run", str(path)]) != 0
    terminal = capsys.readouterr()
    assert f"simulation.variability.seed {error}" in terminal.out + terminal.err
    assert not out.exists()


def test_jitter_does_not_emit_two_observations_at_time_zero(tmp_path):
    sim = tmp_path / "sim.csv"
    sim.write_text("ID,time,CP\n1,0,0\n1,1,50\n", encoding="utf-8")
    out = tmp_path / "samples.csv"
    with pytest.raises(ValueError, match="Duplicate actual sampling time 0 h"):
        sample_clinical_timepoints(sim, out, times_h=[0, 0.01], jitter_min=10, seed=1)
    assert not out.exists()


def _alprazolam_workflow_input(tmp_path, n_subjects=1):
    folder = ROOT / "drugs" / "alprazolam"
    sim = tmp_path / "sim.csv"
    make_demo_sim_full(spec_yml=folder / "spec_pk1_oral.yml", out_csv=sim, n_subjects_override=n_subjects)
    return sim


def _rewrite_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _workflow_args(sim, out):
    return ["workflow", "--drug", "alprazolam", "--drugs-dir", str(ROOT / "drugs"),
            "--sim-full", str(sim), "--out-dir", str(out)]


@pytest.mark.parametrize("all_string_ids", [False, True])
def test_workflow_preserves_subject_identifiers(tmp_path, all_string_ids):
    sim = _alprazolam_workflow_input(tmp_path, n_subjects=2)
    rows = read_csv_rows(sim)
    for row in rows:
        identifier = {"1": "01", "2": "1"}[row["ID"]]
        if all_string_ids:
            row["ID"] = row["USUBJID"] = identifier
        else:
            row["id"] = row.pop("ID")
            del row["USUBJID"]
    _rewrite_csv(sim, rows)
    out = tmp_path / "workflow"
    assert main([*_workflow_args(sim, out), "--times", "1,1.05"]) == 0
    dm = read_csv_rows(out / "sdtm_like/DM.csv")
    expected = {"01", "1"} if all_string_ids else {"OSP_alprazolam-001", "OSP_alprazolam-002"}
    assert {row["USUBJID"] for row in dm} == expected
    pc = read_csv_rows(out / "sdtm_like/PC.csv")
    assert {row["USUBJID"] for row in pc} == expected
    assert len(pc) == 4


@pytest.mark.parametrize("flag", ["MDV", "CENS"])
def test_cannot_interpolate_invalid_measurements(tmp_path, flag):
    sim = tmp_path / "sim.csv"
    sim.write_text(f"ID,time,CP,{flag}\n1,0,0,0\n1,1,999,1\n1,2,50,0\n", encoding="utf-8")
    out = tmp_path / "samples.csv"
    sample_clinical_timepoints(sim, out, times_h=[1], method="exact")
    assert read_csv_rows(out)[0][flag] == "1"
    with pytest.raises(ValueError, match="Cannot interpolate.*missing or censored"):
        sample_clinical_timepoints(sim, out, times_h=[1.5], method="linear")


@pytest.mark.parametrize(("options", "message"), [
    (["--times", "1", "--jitter-min", "nan"], "jitter_min must be a finite non-negative number"),
    (["--times", "500", "--method", "nearest", "--nearest-window-h", "nan"], "nearest_window_h must be a finite non-negative number"),
    (["--times", "0,0.01", "--jitter-min", "10", "--seed", "1"], "Duplicate actual sampling time 0 h"),
])
def test_failed_sampling_keeps_output_available_for_retry(tmp_path, options, message, capsys):
    sim = _alprazolam_workflow_input(tmp_path)
    out = tmp_path / "workflow"
    assert main([*_workflow_args(sim, out), *options]) == 1
    assert message in capsys.readouterr().out
    assert not out.exists()
    assert main([*_workflow_args(sim, out), "--times", "1,2"]) == 0


@pytest.mark.parametrize(("target", "message"), [
    ("t_half: {value: .nan}", "expected a finite numeric reference"),
    ("cmax: {value: 4, summary: harmonic_mean}", "Unsupported statistic"),
])
def test_invalid_targets_do_not_produce_a_success_report(tmp_path, target, message, capsys):
    sim = _alprazolam_workflow_input(tmp_path)
    pk = tmp_path / "pk.yml"
    pk.write_text("{}\n", encoding="utf-8")
    targets = tmp_path / "targets.yml"
    targets.write_text(f"targets:\n  {target}\n", encoding="utf-8")
    report = tmp_path / "report.md"
    invocation = ["validate-simulation", str(sim), "--pk", str(pk), "--targets", str(targets), "--out-md", str(report)]
    assert main(invocation) != 0
    terminal = capsys.readouterr()
    assert message in terminal.err + terminal.out
    assert not report.exists()


def test_row_bound_identifier_and_time_columns_keep_both_subjects(tmp_path):
    sim = tmp_path / "combined.csv"
    with sim.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "id", "USUBJID", "TIME", "TIME_H", "TIME_UNIT", "EVID", "CP"])
        for sid, peak in [("01", 10), ("1", 90)]:
            identifiers = [sid, "", "STUDY-" + sid] if sid == "01" else [" ", sid, "STUDY-" + sid]
            writer.writerow([*identifiers, "", 0, "", 1, ""])
            for t in range(7):
                writer.writerow([*identifiers, 60*t if t != 3 else "", t, "min", 0, peak * 2**(-t)])
    metrics = compute_subject_metrics(read_csv_rows(sim))
    assert {sid: m.cmax for sid, m in metrics.items()} == {"01": 10, "1": 90}
    out = tmp_path / "samples.csv"
    sampling = sample_clinical_timepoints(sim, out, times_h=[0, 3], method="exact")
    assert sampling.n_subjects == 2
    assert {(r["ID"].strip() or r["id"], float(r["TIME_H"]), float(r["CP"])) for r in read_csv_rows(out)} == {
        ("01", 0, 10), ("01", 3, 1.25), ("1", 0, 90), ("1", 3, 11.25),
    }


def test_row_bound_event_and_time_aliases_without_unit_or_time_h(tmp_path):
    raw = tmp_path / "sim.csv"
    raw.write_text("ID,time,TIME,evid,EVID,CP\n"
                   "A,0,,1,,\nA,0,,0,,8\nA,1,,0,,4\n"
                   "B,,0,,1,\nB,,0,,0,16\nB,,1,,0,8\n", encoding="utf-8")
    assert {sid: m.cmax for sid, m in compute_subject_metrics(read_csv_rows(raw)).items()} == {"A": 8, "B": 16}
    out = tmp_path / "sparse.csv"
    result = sample_clinical_timepoints(raw, out, times_h=[0, 1], method="exact")
    assert result.n_subjects == 2
    assert [(r["ID"], float(r["TIME_H"]), float(r["CP"])) for r in read_csv_rows(out)] == [
        ("A", 0, 8), ("A", 1, 4), ("B", 0, 16), ("B", 1, 8),
    ]


@pytest.mark.parametrize(("primary", "alias", "first", "second", "message"), [
    ("evid", "EVID", 0, 1, "Conflicting simulation evid/EVID"),
    ("evid", "EVID", 0, "bad", "Invalid simulation EVID"),
    ("evid", "EVID", 0, "inf", "Invalid simulation EVID"),
    ("time", "TIME", 1, 2, "Conflicting simulation time/TIME"),
    ("time", "TIME", "bad", 1, "Conflicting simulation time/TIME"),
])
def test_disagreeing_event_or_time_aliases_fail_in_both_readers(tmp_path, primary, alias, first, second, message):
    raw = tmp_path / "conflict.csv"
    raw.write_text(f"ID,{primary},{alias},TIME_H,CP\nA,{first},{second},1,10\n", encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        compute_subject_metrics(read_csv_rows(raw))
    with pytest.raises(ValueError, match=message):
        sample_clinical_timepoints(raw, tmp_path / "out.csv", times_h=[1])
