from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest

from tools.make_analysis_inputs import make_analysis_inputs
from tools.make_sdtm_like_domains import make_sdtm_like_domains
from tools.sample_clinical_timepoints import load_schedule_csv, sample_clinical_timepoints


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_sample_clinical_timepoints_linearly_interpolates_each_subject(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    out_csv = tmp_path / "clinical.csv"
    write_csv(
        sim_csv,
        [
            {"ID": "1", "time": "0", "evid": "0", "CP": "0", "DV": "0", "ARM": "A"},
            {"ID": "1", "time": "1", "evid": "0", "CP": "10", "DV": "20", "ARM": "A"},
            {"ID": "1", "time": "2", "evid": "0", "CP": "20", "DV": "40", "ARM": "A"},
            {"ID": "2", "time": "0", "evid": "0", "CP": "100", "DV": "200", "ARM": "B"},
            {"ID": "2", "time": "1", "evid": "0", "CP": "110", "DV": "220", "ARM": "B"},
            {"ID": "2", "time": "2", "evid": "0", "CP": "120", "DV": "240", "ARM": "B"},
        ],
        ["ID", "time", "evid", "CP", "DV", "ARM"],
    )

    result = sample_clinical_timepoints(
        sim_csv,
        out_csv,
        times_h=[0.5, 1.5],
        method="linear",
    )

    rows = read_csv(out_csv)
    assert result.n_rows == 4
    assert result.n_subjects == 2
    assert rows[0]["ID"] == "1"
    assert rows[0]["time"] == "0.5"
    assert rows[0]["NOMTIME_H"] == "0.5"
    assert rows[0]["TIME_H"] == "0.5"
    assert rows[0]["TPT"] == "0.5 h"
    assert rows[0]["TPTNUM"] == "1"
    assert rows[0]["CP"] == "5"
    assert rows[0]["DV"] == "10"
    assert rows[1]["CP"] == "15"
    assert rows[2]["ID"] == "2"
    assert rows[2]["CP"] == "105"


def test_sample_clinical_timepoints_log_linearly_interpolates_concentrations_only(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    out_csv = tmp_path / "clinical.csv"
    write_csv(
        sim_csv,
        [
            {"ID": "1", "time": "0", "evid": "0", "CP": "100", "DV": "100", "WT": "70"},
            {"ID": "1", "time": "1", "evid": "0", "CP": "25", "DV": "25", "WT": "80"},
        ],
        ["ID", "time", "evid", "CP", "DV", "WT"],
    )

    sample_clinical_timepoints(
        sim_csv,
        out_csv,
        times_h=[0.5],
        method="log-linear",
    )

    rows = read_csv(out_csv)
    assert rows[0]["CP"] == "50"
    assert rows[0]["DV"] == "50"
    assert rows[0]["WT"] == "75"
    assert rows[0]["SAMPLE_METHOD"] == "log-linear"


def test_sample_clinical_timepoints_uses_observation_row_when_dose_and_obs_share_time(
    tmp_path: Path,
) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    out_csv = tmp_path / "clinical.csv"
    write_csv(
        sim_csv,
        [
            {"ID": "1", "time": "0", "evid": "1", "CP": "999", "MDV": "1"},
            {"ID": "1", "time": "0", "evid": "0", "CP": "0", "MDV": "0"},
            {"ID": "1", "time": "1", "evid": "0", "CP": "10", "MDV": "0"},
        ],
        ["ID", "time", "evid", "CP", "MDV"],
    )

    sample_clinical_timepoints(sim_csv, out_csv, times_h=[0.0], method="exact")

    rows = read_csv(out_csv)
    assert len(rows) == 1
    assert rows[0]["CP"] == "0"
    assert rows[0]["evid"] == "0"
    assert rows[0]["MDV"] == "0"
    assert rows[0]["TPT"] == "0 h"  # Unmarked external data do not establish pre/post order.


def test_sample_clinical_timepoints_can_mark_predose_mdv1(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    out_csv = tmp_path / "clinical.csv"
    write_csv(
        sim_csv,
        [
            {"ID": "1", "time": "0", "evid": "0", "CP": "0", "MDV": "0"},
            {"ID": "1", "time": "1", "evid": "0", "CP": "10", "MDV": "0"},
        ],
        ["ID", "time", "evid", "CP", "MDV"],
    )

    sample_clinical_timepoints(sim_csv, out_csv, times_h=[0.0, 1.0], method="exact", predose_mdv1=True)

    rows = read_csv(out_csv)
    assert rows[0]["TPT"] == "Pre-dose"
    assert rows[0]["MDV"] == "1"
    assert rows[1]["MDV"] == "0"


def test_sample_clinical_timepoints_cli_reads_schedule_csv(tmp_path: Path) -> None:
    sim_csv = tmp_path / "sim_full.csv"
    schedule_csv = tmp_path / "schedule.csv"
    out_csv = tmp_path / "clinical.csv"
    write_csv(
        sim_csv,
        [
            {"ID": "1", "time": "0", "evid": "0", "CP": "0"},
            {"ID": "1", "time": "1", "evid": "0", "CP": "10"},
        ],
        ["ID", "time", "evid", "CP"],
    )
    write_csv(
        schedule_csv,
        [
            {"NOMTIME_H": "0.25", "TPT": "15 min", "TPTNUM": "1"},
            {"NOMTIME_H": "0.75", "TPT": "45 min", "TPTNUM": "2"},
        ],
        ["NOMTIME_H", "TPT", "TPTNUM"],
    )

    completed = subprocess.run(
        [
            sys.executable,
            "tools/sample_clinical_timepoints.py",
            str(sim_csv),
            "--schedule-csv",
            str(schedule_csv),
            "--out",
            str(out_csv),
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "Clinical sample CSV written" in completed.stdout
    rows = read_csv(out_csv)
    assert [row["TPT"] for row in rows] == ["15 min", "45 min"]
    assert [row["CP"] for row in rows] == ["2.5", "7.5"]


@pytest.mark.parametrize(("time", "number", "error"), [
    ("1.00", "3", "duplicate NOMTIME_H"),
    ("2", "2.50", "duplicate TPTNUM"),
    ("-1", "3", "invalid NOMTIME_H"),
    ("NaN", "3", "invalid NOMTIME_H"),
    ("+Infinity", "3", "invalid NOMTIME_H"),
    ("2", "NaN", "invalid TPTNUM"),
    ("2", "-Infinity", "invalid TPTNUM"),
])
def test_csv_rejects_invalid_or_equivalent_numeric_keys(tmp_path, time, number, error):
    schedule = tmp_path / "visits.csv"
    schedule.write_text(
        f"NOMTIME_H,TPT,TPTNUM\n1,First visit,2.5\n{time},Different label,{number}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=error):
        load_schedule_csv(schedule)

def test_bolus_off_grid_samples_remain_on_postdose_curve(tmp_path):
    raw = tmp_path / "raw.csv"
    raw.write_text(
        "ID,time,CP,IPRED,DV,DOSE_PHASE,IPRED_0PLUS\n1,0,0,0,0,PREDOSE,10\n1,1,8,8,8,POSTDOSE,\n"
    )
    out = tmp_path / "sparse.csv"
    for method, expected in [("linear", 9.5), ("nearest", 8)]:
        sample_clinical_timepoints(raw, out, times_h=[0, 0.25], method=method)
        zero, after = read_csv(out)
        assert (zero["DOSE_PHASE"], zero["TPT"], zero["DV"]) == ("PREDOSE", "Pre-dose", "0")
        assert (after["DOSE_PHASE"], after["IPRED_0PLUS"]) == ("POSTDOSE", "")
        assert float(after["DV"]) == pytest.approx(expected)


@pytest.mark.parametrize(("method", "midpoint"), [("linear", 36), ("log-linear", 512 ** 0.5)])
@pytest.mark.parametrize("baseline", ["", "NA", "0", None])
def test_bolus_right_limit_preserves_absent_measurements(tmp_path, method, midpoint, baseline):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    rows = [
        {"ID": "1", "time": "0", "IPRED": "0", "IPRED_0PLUS": "64", "DOSE_PHASE": "PREDOSE"},
        {"ID": "1", "time": "1", "IPRED": "8", "IPRED_0PLUS": "", "DOSE_PHASE": "POSTDOSE"},
    ]
    if baseline is not None:
        rows[0]["DV"], rows[1]["DV"] = baseline, "8"
    write_csv(raw, rows, list(rows[0]))
    sample_clinical_timepoints(raw, out, times_h=[0, 0.5, 1], method=method)
    zero, middle, end = read_csv(out)
    assert (zero["IPRED"], end["IPRED"]) == ("0", "8")
    assert float(middle["IPRED"]) == pytest.approx(midpoint)
    if baseline is None:
        assert "DV" not in middle
    else:
        assert (zero["DV"], end["DV"]) == (baseline, "8")
        assert middle["DV"] == (middle["IPRED"] if baseline == "0" else "")


def test_older_analytical_bolus_is_not_relabelled_predose(tmp_path):
    raw = tmp_path / "old.csv"
    raw.write_text(
        "ID,time,evid,amt,MDV,CP,IPRED,DV,ARM,SEX_CHAR,DOSE_MG\n1,0,0,0,0,5,5,5,A,M,0.35\n"
    )
    out = tmp_path / "sparse.csv"
    sample_clinical_timepoints(raw, out, times_h=[0], legacy_bolus_arms={"A"}, predose_mdv1=True)
    row = read_csv(out)[0]
    assert (row["DOSE_PHASE"], row["TPT"], row["MDV"], row["DV"]) == ("POSTDOSE", "Post-dose", "0", "5")

def test_legacy_r_predose_uses_event_order_and_keeps_observed_residual(tmp_path):
    raw = tmp_path / "old_r.csv"
    raw.write_text(
        "ID,time,EVID,MDV,V_I,CL_I,DV,ROW_ORDER\n1,0,1,1,,,,1\n1,0,0,0,70,21,0.2,0\n"
    )
    out = tmp_path / "sparse.csv"
    sample_clinical_timepoints(raw, out, times_h=[0])
    row = read_csv(out)[0]
    assert (row["DOSE_PHASE"], row["TPT"], row["DV"]) == ("PREDOSE", "Pre-dose", "0.2")


@pytest.mark.parametrize(("header", "values", "error"), [
    ("TIME,TIME_UNIT", "0,min\n60,h", "Mixed time units"),
    ("TIME,TIME_UNIT,TIME_H", "60,min,60", "TIME_H conflicts"),
])
def test_sampler_rejects_inconsistent_source_time_units(tmp_path, header, values, error):
    raw = tmp_path / "raw.csv"
    raw.write_text(f"ID,CP,{header}\n" + "".join(f"1,5,{record}\n" for record in values.splitlines()))
    with pytest.raises(ValueError, match=error):
        sample_clinical_timepoints(raw, tmp_path / "out.csv", times_h=[1])


@pytest.mark.parametrize(("source_phase", "label"), [("POSTDOSE", "Pre-dose"), ("PREDOSE", "Post-dose")])
def test_explicit_schedule_cannot_reverse_known_dose_phase(tmp_path, source_phase, label):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    raw.write_text(f"ID,TIME_H,CP,DOSE_PHASE\n1,0,5,{source_phase}\n")
    schedule.write_text(f"NOMTIME_H,TPT,TPTNUM\n0,{label},1\n")
    result = subprocess.run([sys.executable, str(ROOT / "tools/sample_clinical_timepoints.py"), str(raw),
                             "--schedule-csv", str(schedule), "--out", str(out)], capture_output=True, text=True)
    assert result.returncode != 0
    assert f"conflicts with DOSE_PHASE={source_phase}" in result.stderr
    assert not out.exists()


@pytest.mark.parametrize("phase", ["Post-dose", "post dose", ""])
def test_explicit_postdose_kept_when_excluding_predose(tmp_path, phase):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    raw.write_text(f"ID,TIME_H,DV,MDV,DOSE_PHASE\n1,0,5,0,{phase}\n")
    schedule.write_text("NOMTIME_H,TPT\n0,Post-dose\n")
    sample_clinical_timepoints(raw, out, schedule=load_schedule_csv(schedule), predose_mdv1=True)
    row = read_csv(out)[0]
    assert (row["DV"], row["MDV"], row["DOSE_PHASE"]) == ("5", "0", "POSTDOSE")


@pytest.mark.parametrize("flags", [
    {"PCMDV": "1", "MDV": "0"},
    {"PCMDV": " ", "mdv": "1.0"},
    {"pcstat": " not done ", "PCREASND": "collection missed"},
])
def test_sampling_respects_missing_flags_on_either_endpoint(tmp_path, flags):
    path, out = tmp_path / "source.csv", tmp_path / "samples.csv"
    rows = [{"ID": "1", "time": "0", "DV": "4"}, {"ID": "1", "time": "1", "DV": "999", **flags},
            {"ID": "1", "time": "2", "DV": "8"}]
    write_csv(path, rows, list(rows[1]))
    for method, target in (("exact", 1), ("nearest", 1.1)):
        sample_clinical_timepoints(path, out, times_h=[target, 2], method=method)
        missing, valid = read_csv(out)
        assert missing["DV"] == "" and (missing.get("MDV") or missing.get("mdv")) == "1"
        assert valid["DV"] == "8"
    for method in ("linear", "log-linear"):
        for target in (0.25, 1.75):
            with pytest.raises(ValueError, match="missing or censored"):
                sample_clinical_timepoints(path, out, times_h=[target], method=method)


@pytest.mark.parametrize("label_field", ["TPT", "PCTPT"])
def test_original_postdose_label_is_evidence_before_sampling_relabels_the_row(tmp_path, label_field):
    raw, out = tmp_path / "source.csv", tmp_path / "samples.csv"
    raw.write_text(f"ID,time,DV,MDV,{label_field}\n1,0,5,0,Post-dose\n")
    sample_clinical_timepoints(raw, out, times_h=[0], predose_mdv1=True)
    row = read_csv(out)[0]
    assert (row["TPT"], row["DOSE_PHASE"], row["DV"], row["MDV"]) == ("Post-dose", "POSTDOSE", "5", "0")


@pytest.mark.parametrize("event", [1, 4])
def test_tied_dose_event_order_agrees_with_explicit_source_labels(tmp_path, event):
    raw, out = tmp_path / "source.csv", tmp_path / "samples.csv"
    data = f"ID,time,evid,ROW_ORDER,DV,MDV,TPT\n1,0,{event},9,,1,Dose\n1,0,0,10,5,0,"
    raw.write_text(data + "\n")
    sample_clinical_timepoints(raw, out, times_h=[0], predose_mdv1=True)
    row = read_csv(out)[0]
    assert (row["DOSE_PHASE"], row["DV"], row["MDV"]) == ("POSTDOSE", "5", "0")
    raw.write_text(data + "Pre-dose\n")
    with pytest.raises(ValueError, match="Conflicting pre/post-dose"):
        sample_clinical_timepoints(raw, out, times_h=[0])


def test_nearest_uses_compatible_observation_at_a_repeated_dose(tmp_path):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    raw.write_text("ID,time,EVID,DV,MDV,TPT\n1,0,1,,1,Dose\n1,12,4,,1,Dose\n"
                   "1,11.96,0,999,1,Pre-dose\n1,12.01,0,5,0,Post-dose\n")
    schedule.write_text("NOMTIME_H,TPT\n12,Pre-dose\n")
    args = dict(schedule=load_schedule_csv(schedule), method="nearest")
    sample_clinical_timepoints(raw, out, nearest_window_h=0.05, **args)
    row = read_csv(out)[0]
    assert (row["DV"], row["MDV"], row["DOSE_PHASE"]) == ("", "1", "PREDOSE")
    with pytest.raises(ValueError, match="No compatible source"):
        sample_clinical_timepoints(raw, out, nearest_window_h=0.02, **args)


def test_nearest_respects_recorded_dose_even_when_sources_are_unlabelled(tmp_path):
    raw, out = tmp_path / "source.csv", tmp_path / "samples.csv"
    raw.write_text("ID,time,EVID,DV,MDV\n1,0,1,,1\n1,12,4,,1\n"
                   "1,11.99,0,99,0\n1,12.1,0,5,0\n")
    sample_clinical_timepoints(raw, out, times_h=[12.01], method="nearest", nearest_window_h=0.2)
    assert read_csv(out)[0]["DV"] == "5"
    with pytest.raises(ValueError, match="No compatible source"):
        sample_clinical_timepoints(raw, out, times_h=[12.01], method="nearest", nearest_window_h=0.03)


def test_nearest_preserves_unlabelled_exact_missing_collection(tmp_path):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    raw.write_text("ID,time,EVID,DV,MDV,TPT\n1,0,1,,1,Dose\n"
                   "1,0,0,,1,\n1,0.02,0,5,0,Post-dose\n")
    schedule.write_text("NOMTIME_H,TPT\n0,Post-dose\n")
    sample_clinical_timepoints(raw, out, schedule=load_schedule_csv(schedule), method="nearest")
    row = read_csv(out)[0]
    assert (row["DV"], row["MDV"]) == ("", "1")


@pytest.mark.parametrize(("label", "seed", "expected"), [
    ("Pre-dose", 1, "3.8"), ("Post-dose", 2, "8.2"),
])
def test_nearest_jitter_uses_the_scheduled_dose_as_phase_reference(tmp_path, label, seed, expected):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    # The 11.5h observation follows dose 1 and also precedes dose 2.
    # The 12.5h observation precedes dose 3 and also follows dose 2.
    raw.write_text("ID,time,EVID,DV,DOSE_PHASE,PCTPT\n1,0,1,,DOSE,\n"
                   "1,11.5,0,3.8,POSTDOSE,Post-dose\n1,12,0,4,PREDOSE,Pre-dose\n1,12,1,,DOSE,\n"
                   "1,12.5,0,8.2,PREDOSE,Interval visit\n1,24,1,,DOSE,\n")
    schedule.write_text(f"NOMTIME_H,TPT\n12,{label}\n")
    kwargs = dict(schedule=load_schedule_csv(schedule), method="nearest",
                  jitter_min=36, nearest_window_h=0.1)
    sample_clinical_timepoints(raw, out, seed=seed, **kwargs)
    row = read_csv(out)[0]
    assert (row["DV"], row["DOSE_PHASE"], row["TPT"]) == (expected, label.replace("-", "").upper(), label)
    assert row["PCTPT"] == ("Pre-dose" if label == "Pre-dose" else "Interval visit")
    with pytest.raises(ValueError, match="crosses the requested"):
        sample_clinical_timepoints(raw, out, seed=3 - seed, **kwargs)


@pytest.mark.parametrize("method", ["linear", "log-linear"])
def test_interpolation_cannot_invent_a_measured_bolus_baseline(tmp_path, method):
    raw, schedule, out = [tmp_path / name for name in ("raw.csv", "schedule.csv", "out.csv")]
    raw.write_text("ID,time,EVID,DV,DOSE_PHASE\n1,-0.25,0,0,PREDOSE\n"
                   "1,0,1,,DOSE\n1,0.25,0,100,POSTDOSE\n1,0.75,0,64,POSTDOSE\n")
    schedule.write_text("NOMTIME_H,TPT\n0,Pre-dose\n")
    with pytest.raises(ValueError, match="same side of the dose"):
        sample_clinical_timepoints(raw, out, schedule=load_schedule_csv(schedule), method=method)
    with pytest.raises(ValueError, match="across a dosing event"):
        sample_clinical_timepoints(raw, out, times_h=[0], method=method)
    sample_clinical_timepoints(raw, out, times_h=[0.5], method=method)
    assert float(read_csv(out)[0]["DV"]) == pytest.approx(82 if method == "linear" else 80)


@pytest.mark.parametrize("method", ["linear", "log-linear"])
@pytest.mark.parametrize(("route", "rate", "infusion_arms", "allowed"), [
    ("ORAL", "0", set(), True), ("SUBLINGUAL", "0", set(), True),
    ("SC", "0", set(), True), ("INTRAMUSCULAR", "0", set(), True),
    ("IV", "10", set(), True), ("INTRAVENOUS", "", {"A"}, True),
    ("IV", "", {"B"}, False), ("IV_BOLUS", "0", set(), False),
])
def test_interpolation_respects_the_route_and_infusion_of_this_arm(tmp_path, method, route, rate, infusion_arms, allowed):
    raw, out = tmp_path / "sim.csv", tmp_path / "out.csv"
    raw.write_text(f"ID,time,EVID,ROUTE,RATE,ARM,DV,DOSE_PHASE\n1,0,1,{route},{rate},A,,DOSE\n"
                   f"1,0,0,{route},0,A,0,PREDOSE\n1,1,0,{route},0,A,8,POSTDOSE\n")
    kwargs = dict(times_h=[0.25], method=method, infusion_arms=infusion_arms)
    if allowed:
        sample_clinical_timepoints(raw, out, **kwargs)
        row = read_csv(out)[0]
        assert (row["DV"], row["DOSE_PHASE"]) == ("2", "POSTDOSE")
    else:
        with pytest.raises(ValueError, match="same side of the dose"):
            sample_clinical_timepoints(raw, out, **kwargs)


@pytest.mark.parametrize(("time", "raw_phase", "expected"), [("11.5", "Post-dose", "PREDOSE"), ("12.5", "", "POSTDOSE")])
def test_unlabelled_nearest_at_dose_uses_the_selected_observations_side(tmp_path, time, raw_phase, expected):
    raw, out = tmp_path / "sim.csv", tmp_path / "out.csv"
    phase_column = ",PCTPT" if raw_phase else ""
    sep = "," if raw_phase else ""
    raw.write_text(f"ID,time,EVID,DV{phase_column}\n1,0,1,{sep}\n1,12,4,{sep}\n1,{time},0,7{sep}{raw_phase}\n")
    sample_clinical_timepoints(raw, out, times_h=[12], method="nearest", nearest_window_h=0.6)
    row = read_csv(out)[0]
    assert (row["TPT"], row["DOSE_PHASE"], row["DV"]) == ("12 h", expected, "7")
    if raw_phase:
        assert row["PCTPT"] == "Pre-dose"


@pytest.mark.parametrize(("observed", "event_route", "spec_route", "arms", "allowed"), [
    ("", "", "oral", set(), True), (" ", "", "sc", set(), True),
    ("IV_BOLUS", "", "oral", set(), False), ("", "IV_BOLUS", "oral", set(), False),
    ("", "", "iv", {"A"}, True), ("", "", "iv_infusion", {"B"}, False),
])
def test_spec_route_only_fills_an_unreported_administration_route(tmp_path, observed, event_route, spec_route, arms, allowed):
    raw, out = tmp_path / "raw.csv", tmp_path / "out.csv"
    raw.write_text(f"ID,time,EVID,ROUTE,ARM,DV,DOSE_PHASE\n1,0,1,{event_route},A,,DOSE\n"
                   f"1,0,0,{observed},A,0,PREDOSE\n1,1,0,{observed},A,8,POSTDOSE\n")
    kwargs = dict(times_h=[0.25], method="linear", infusion_arms=arms, regimen_route=spec_route)
    if allowed:
        sample_clinical_timepoints(raw, out, **kwargs)
        assert read_csv(out)[0]["DV"] == "2"
    else:
        with pytest.raises(ValueError, match="same side of the dose"):
            sample_clinical_timepoints(raw, out, **kwargs)


@pytest.mark.parametrize("method", ["linear", "log-linear"])
def test_oral_reset_and_dose_disallows_crossing_from_a_predose_observation(tmp_path, method):
    raw, out = tmp_path / "raw.csv", tmp_path / "out.csv"
    raw.write_text("ID,time,EVID,RATE,ROW_ORDER,DV,DOSE_PHASE\n1,0,0,0,1,100,PREDOSE\n"
                   "1,0,4,0,2,,DOSE\n1,0.5,0,0,3,2,POSTDOSE\n")
    sample_clinical_timepoints(raw, out, times_h=[0], method="exact", regimen_route="oral")
    assert read_csv(out)[0]["DV"] == "100"
    with pytest.raises(ValueError, match="same side of the dose"):
        sample_clinical_timepoints(raw, out, times_h=[0.25], method=method, regimen_route="oral")


def test_fractional_hours_round_trip_in_each_exported_time_column(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,TIME,TIME_UNIT,DV\n1,20,20,min,11\n1,40,40,min,22\n")
    hours = [20 / 60, 40 / 60]
    sample_clinical_timepoints(raw, out, times_h=hours, method="exact")
    rows = read_csv(out)
    for row, hour in zip(rows, hours):
        assert all(float(row[key]) == hour for key in ("time", "TIME", "TIME_H", "NOMTIME_H"))
    sample_clinical_timepoints(raw, out, times_h=[0.34], method="nearest")
    assert all(read_csv(out)[0][key] == "0.34" for key in ("time", "TIME", "TIME_H", "NOMTIME_H"))


def test_distinct_nearby_collection_times_keep_their_values_and_order(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    time1, time2 = 1 - 1e-13, 1 + 1e-13
    raw.write_text(f"ID,time,EVID,DV\n1,{time1},0,3\n1,1,1,\n1,{time2},0,9\n")
    sample_clinical_timepoints(raw, out, times_h=[time1, time2], method="exact")
    assert [(float(row["TIME_H"]), row["DV"]) for row in read_csv(out)] == [(time1, "3"), (time2, "9")]
    raw.write_text(f"ID,time,EVID,DV\n1,{time1},0,3\n1,1,1,\n")
    with pytest.raises(ValueError, match="No exact source"):
        sample_clinical_timepoints(raw, out, times_h=[time2], method="exact")


def test_reset_with_unknown_order_keeps_its_measurement_only_at_the_recorded_time(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,EVID,DV,ROUTE\n1,0,0,100,ORAL\n1,0,4,,ORAL\n1,0.5,0,2,ORAL\n")
    for method in ("linear", "log-linear", "nearest", "exact"):
        sample_clinical_timepoints(raw, out, times_h=[0], method=method)
        assert read_csv(out)[0]["DV"] == "100"
    for method in ("linear", "log-linear"):
        with pytest.raises(ValueError, match="unknown event order"):
            sample_clinical_timepoints(raw, out, times_h=[0.25], method=method)
    sample_clinical_timepoints(raw, out, times_h=[0.25], method="nearest")
    assert read_csv(out)[0]["DV"] == "2"


def test_explicit_right_limit_can_anchor_after_a_reset_with_unordered_observation(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,EVID,DV,IPRED_0PLUS\n1,0,0,100,6\n1,0,4,,\n1,0.5,0,2,\n")
    sample_clinical_timepoints(raw, out, times_h=[0, 0.25], method="linear")
    assert [row["DV"] for row in read_csv(out)] == ["100", "4"]


@pytest.mark.parametrize("method", ["linear", "log-linear", "nearest"])
def test_state_reset_starts_a_new_sampling_interval_without_a_dose(tmp_path, method):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,EVID,DV\n1,0.75,0,15\n1,0.95,0,16\n1,1,3,\n1,1.25,0,0\n1,1.75,0,0\n")
    if method == "nearest":
        sample_clinical_timepoints(raw, out, times_h=[1.05], method=method)
        assert read_csv(out)[0]["DV"] == "0"
    else:
        with pytest.raises(ValueError, match="same reset interval"):
            sample_clinical_timepoints(raw, out, times_h=[1.05], method=method)
    sample_clinical_timepoints(raw, out, times_h=[0.85, 1.5], method=method)
    assert [row.get("DOSE_PHASE", "") for row in read_csv(out)] == ["", ""]
    assert 15 <= float(read_csv(out)[0]["DV"]) <= 16 and read_csv(out)[1]["DV"] == "0"


@pytest.mark.parametrize(("reset_order", "obs_order", "after"),
                         [("", "", "3"), ("5", "4", "3"), ("5", "6", "21")])
def test_at_reset_only_event_an_observation_needs_order_for_off_grid_use(tmp_path, reset_order, obs_order, after):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text(f"ID,time,EVID,ROW_ORDER,DV,DOSE_PHASE\n1,0.5,0,,22,POSTDOSE\n1,1,3,{reset_order},,\n"
                   f"1,1,0,{obs_order},21,POSTDOSE\n1,1.5,0,,3,POSTDOSE\n")
    sample_clinical_timepoints(raw, out, times_h=[1, 1.1], method="nearest")
    assert [row["DV"] for row in read_csv(out)] == ["21", after]
    with pytest.raises(ValueError, match="No exact"):
        sample_clinical_timepoints(raw, out, times_h=[1.1], method="exact")


@pytest.mark.parametrize("method", ["linear", "log-linear"])
def test_blank_measurement_cannot_be_replaced_by_an_interpolation_endpoint(tmp_path, method):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,DV,PCSTRESC,IPRED\n001,1,12,12,12\n001,2,,,3\n")
    sample_clinical_timepoints(raw, out, times_h=[1, 1.25, 1.75, 2], method=method)
    rows = read_csv(out)
    assert [row["DV"] for row in rows] == [row["PCSTRESC"] for row in rows] == ["12", "", "", ""]
    assert all(float(row["IPRED"]) > 0 for row in rows)


@pytest.mark.parametrize("method", ["exact", "nearest", "linear", "log-linear"])
@pytest.mark.parametrize(("unit", "time"), [("min", "111"), ("sec", "6660")])
def test_converted_event_time_agrees_with_the_fractional_hour_schedule(tmp_path, method, unit, time):
    raw, out, plan = tmp_path / "raw.csv", tmp_path / "sample.csv", tmp_path / "plan.csv"
    raw.write_text(f"ID,TIME,TIME_UNIT,EVID,DV,ROW_ORDER\n001,{time},{unit},0,14,1\n001,{time},{unit},1,,2\n")
    plan.write_text("NOMTIME_H,TPT,TPTNUM\n1.85,Pre-dose,2.125\n")
    sample_clinical_timepoints(raw, out, schedule=load_schedule_csv(plan), method=method)
    row, = read_csv(out)
    assert [row[key] for key in ("TIME_H", "NOMTIME_H", "TIME", "DV", "DOSE_PHASE", "ID", "TPTNUM")] == [
        "1.85", "1.85", "1.85", "14", "PREDOSE", "001", "2.125"]


def test_minute_conversion_preserves_distinct_observations_on_either_side_of_an_event(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,TIME,TIME_UNIT,EVID,DV\n001,110.999999999994,min,0,7\n001,111,min,1,\n"
                   "001,111.000000000006,min,0,21\n")
    times = [1.8499999999999, 1.8500000000001]
    sample_clinical_timepoints(raw, out, times_h=times, method="exact")
    assert [(float(r["TIME_H"]), r["DV"]) for r in read_csv(out)] == list(zip(times, ["7", "21"]))
    raw.write_text("ID,TIME,TIME_UNIT,EVID,DV\n001,110.999999999994,min,0,7\n001,111,min,1,\n")
    with pytest.raises(ValueError, match="No exact"):
        sample_clinical_timepoints(raw, out, times_h=times[1:], method="exact")


@pytest.mark.parametrize(("method", "midpoint"), [("linear", 4), ("log-linear", 12 ** 0.5)])
def test_bolus_right_limit_uses_each_recorded_concentration_unit(tmp_path, method, midpoint):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    # Same physical observations in model, standardized and originally reported units.
    raw.write_text("ID,time,DV,DV_UNIT,PCSTRESN,PCSTRESC,PCSTRESU,PCORRES,PCORRESU,IPRED,IPRED_UNIT,"
                   "IPRED_0PLUS,DOSE_PHASE\n"
                   "1,0,,ng/mL,.1,.1,mg/L,100000,ng/L,100,ng/mL,6,PREDOSE\n"
                   "1,0.5,2,ng/mL,.002,.002,mg/L,2000,ng/L,2,ng/mL,,POSTDOSE\n")
    sample_clinical_timepoints(raw, out, times_h=[0, 0.25, 0.5], method=method)
    zero, middle, end = read_csv(out)
    assert (zero["PCSTRESC"], end["PCSTRESN"]) == (".1", ".002")
    assert middle["DV"] == ""
    assert float(middle["IPRED"]) == pytest.approx(midpoint)
    assert float(middle["PCSTRESN"]) == float(middle["PCSTRESC"]) == pytest.approx(midpoint / 1000)
    assert float(middle["PCORRES"]) == pytest.approx(1000 * midpoint)


@pytest.mark.parametrize(("second_event", "route", "unknown_nearest"), [
    (4, "ORAL", "4"), (4, "IV_BOLUS", "4"), (1, "IV_BOLUS", "4"), (1, "ORAL", "90"),
])
def test_partially_ordered_simultaneous_administrations(tmp_path, second_event, route, unknown_nearest):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"

    def profile(first_order, second_order, phase=""):
        raw.write_text("ID,time,EVID,ROW_ORDER,ROUTE,DOSE_PHASE,DV\n"
                       f"1,0.5,0,,{route},,180\n1,1,1,{first_order},{route},DOSE,\n"
                       f"1,1,{second_event},{second_order},{route},DOSE,\n"
                       f"1,1,0,12,{route},{phase},90\n1,1.5,0,,{route},,4\n")

    for missing in (("", 10), (10, "")):
        profile(*missing)
        sample_clinical_timepoints(raw, out, times_h=[1, 1.1], method="nearest")
        exact, later = read_csv(out)
        assert (exact["DV"], exact["DOSE_PHASE"]) == ("90", "")
        assert later["DV"] == unknown_nearest
        if unknown_nearest == "4":
            for method in ("linear", "log-linear"):
                with pytest.raises(ValueError, match="same side|unknown event order"):
                    sample_clinical_timepoints(raw, out, times_h=[1.1], method=method)
    profile(9, 10)
    sample_clinical_timepoints(raw, out, times_h=[1, 1.1], method="nearest")
    assert [(r["DV"], r["DOSE_PHASE"]) for r in read_csv(out)] == [("90", "POSTDOSE")] * 2
    profile(13, 14)
    sample_clinical_timepoints(raw, out, times_h=[1, 1.1], method="nearest")
    assert [(r["DV"], r["DOSE_PHASE"]) for r in read_csv(out)] == [("90", "PREDOSE"), ("4", "")]
    profile("", 10, "PREDOSE")
    with pytest.raises(ValueError, match="Conflicting pre/post"):
        sample_clinical_timepoints(raw, out, times_h=[1], method="exact")


def test_imported_bolus_right_limit_and_endpoints_use_declared_units(tmp_path):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,PCSTRESN,PCSTRESU,IPRED,IPRED_UNIT,IPRED_0PLUS,IPRED_0PLUS_UNIT,DOSE_PHASE\n"
                   "1,0,.1,mg/L,100,ng/mL,.006,mg/L,PREDOSE\n"
                   "1,0.5,2,ng/mL,2,ng/mL,,,POSTDOSE\n")
    sample_clinical_timepoints(raw, out, times_h=[0.125, 0.375], method="linear")
    rows = read_csv(out)
    assert [(row["PCSTRESN"], row["PCSTRESU"], row["IPRED"]) for row in rows] == [
        ("0.005", "mg/L", "5"), ("3", "ng/mL", "3")]


@pytest.mark.parametrize("method", ["linear", "log-linear"])
def test_ordinary_interpolation_uses_units_from_the_output_observation(tmp_path, method):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text("ID,time,DV,DV_UNIT,PCSTRESN,PCSTRESU,PCORRES,PCORRESU,IPRED,IPRED_UNIT,"
                   "PCLLOQ,LLOQ\n1,1,.002,mg/L,2,ng/mL,2000,ng/L,2,ng/mL,0.5,.0005\n"
                   "1,2,1,ng/mL,.001,mg/L,1,ng/mL,.001,mg/L,.0005,.5\n")
    sample_clinical_timepoints(raw, out, times_h=[1.25, 1.75], method=method)
    for i, row in enumerate(read_csv(out)):
        fraction = (0.25, 0.75)[i]
        ng_ml = 2 - fraction if method == "linear" else 2 ** (1 - fraction)
        for field, unit in [("DV", "DV_UNIT"), ("IPRED", "IPRED_UNIT"), ("PCSTRESN", "PCSTRESU"),
                            ("PCORRES", "PCORRESU")]:
            to_ng_ml = {"mg/L": 1000, "ng/mL": 1, "ng/L": 0.001}[row[unit]]
            assert float(row[field]) * to_ng_ml == pytest.approx(ng_ml)
        assert (row["PCLLOQ"], row["LLOQ"]) == [("0.5", ".0005"), (".0005", ".5")][i]


@pytest.mark.parametrize(("unit1", "unit2"), [("ng/mL", ""), ("", "mg/L")])
def test_interpolation_requires_two_known_units_or_two_unlabelled_values(tmp_path, unit1, unit2):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    raw.write_text(f"ID,time,DV,DV_UNIT\n001,1,2,{unit1}\n001,2,4,{unit2}\n")
    for method in ("linear", "log-linear"):
        with pytest.raises(ValueError, match="DV with a missing concentration unit"):
            sample_clinical_timepoints(raw, out, times_h=[1.5], method=method)
    for method, times in [("exact", [1, 2]), ("nearest", [1.25, 1.75])]:
        sample_clinical_timepoints(raw, out, times_h=times, method=method)
        assert [(r["DV"], r["DV_UNIT"]) for r in read_csv(out)] == [("2", unit1), ("4", unit2)]


@pytest.mark.parametrize("method", ["linear", "log-linear"])
def test_interpolation_preserves_concentration_just_below_lloq(tmp_path, method):
    raw, out = tmp_path / "raw.csv", tmp_path / "sample.csv"
    concentration = "5.999999999999999"
    raw.write_text(
        f"ID,time,DV,DV_UNIT,PCLLOQ\n1,1,{concentration},ng/mL,6\n1,3,{concentration},ng/mL,6\n",
        encoding="utf-8",
    )
    sample_clinical_timepoints(raw, out, times_h=[2], method=method)
    sample = read_csv(out)[0]
    assert float(sample["DV"]) == float(concentration)
    assert float(sample["DV"]) < float(sample["PCLLOQ"])


@pytest.mark.parametrize(("lower", "upper", "limit", "time"), [
    ("5.999999999999997", "6.000000000000002", "6.000000000000001", 1.6875),
    ("9.999999999999996", "10.000000000000002", "10", 1.5),
])
def test_log_linear_interpolation_below_lloq_remains_censored_in_poppk(tmp_path, lower, upper, limit, time):
    raw, samples = tmp_path / "raw.csv", tmp_path / "samples.csv"
    raw.write_text(
        "ID,ARM,time,DV,DV_UNIT,PCLLOQ\n"
        f"1,A,1,{lower},ng/mL,{limit}\n"
        f"1,A,2,{upper},ng/mL,{limit}\n",
        encoding="utf-8",
    )
    sample_clinical_timepoints(raw, samples, times_h=[time], method="log-linear")
    domains = make_sdtm_like_domains(
        clinical_samples_csv=samples, spec_yml=ROOT / "drugs/alfentanil/spec_pk1_iv.yml",
        out_dir=tmp_path / "domains",
    )
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    observation = next(row for row in read_csv(analysis.files["POPPK_INPUT"]) if row["EVID"] == "0")
    assert (observation["DV"], observation["BLQ"], observation["CENS"], observation["LIMIT"]) == (
        "", "1", "1", limit,
    )
