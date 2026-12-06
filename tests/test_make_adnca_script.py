from __future__ import annotations

import csv
import math
import shutil
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def has_ggplot2() -> bool:
    if shutil.which("Rscript") is None:
        return False
    completed = subprocess.run(
        ["Rscript", "-e", "quit(status = ifelse(requireNamespace('ggplot2', quietly=TRUE), 0, 1))"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return completed.returncode == 0


def run_adnca(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["Rscript", "tools/make_adnca.R", *args],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_make_adnca_single_mode_creates_long_wide_and_plots(tmp_path: Path) -> None:
    analysis = tmp_path / "analysis_inputs"
    fields = ["STUDYID", "USUBJID", "SUBJID", "PARAMCD", "AVAL", "AVALU", "TIME_H", "MDV", "BLQ", "DOSE_MG", "DOSE_UNIT", "ROUTE"]
    rows: list[dict[str, object]] = []
    for subject, values in [("S-001", [0, 10, 20, 10, 5]), ("S-002", [0, 8, 16, 8, 4])]:
        for time, conc in zip([0, 1, 2, 4, 6], values):
            rows.append(
                {
                    "STUDYID": "OSP_test",
                    "USUBJID": subject,
                    "SUBJID": subject[-3:],
                    "PARAMCD": "CONC",
                    "AVAL": conc,
                    "AVALU": "ng/mL",
                    "TIME_H": time,
                    "MDV": "0",
                    "BLQ": "0",
                    "DOSE_MG": 10,
                    "DOSE_UNIT": "mg",
                    "ROUTE": "ORAL",
                }
            )
    write_csv(analysis / "ADPC.csv", rows, fields)
    out_dir = tmp_path / "adnca"

    completed = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(out_dir), "--title", "Single ADNCA"])

    assert completed.returncode == 0, completed.stdout
    assert "ADNCA fixture written: OK" in completed.stdout
    adnca = read_csv(out_dir / "ADNCA.csv")
    assert {row["PARAMCD"] for row in adnca} >= {"AUC0TL", "CMAX", "TMAX", "AUC0INF", "HL_LAMZ"}
    assert {row["AVALU"] for row in adnca if row["PARAMCD"] in {"AUC0TL", "AUC0INF"}} == {"ng*h/mL"}
    assert {row["AVALU"] for row in adnca if row["PARAMCD"] == "CMAX"} == {"ng/mL"}
    assert {row["AVALU"] for row in adnca if row["PARAMCD"] == "AUCEXTRAP"} == {"%"}
    assert len({row["USUBJID"] for row in adnca}) == 2
    wide = read_csv(out_dir / "ADNCA_WIDE.csv")
    assert len(wide) == 2
    assert "CMAX" in wide[0]
    assert (out_dir / "concentration_profile_linear.png").exists()
    assert (out_dir / "concentration_profile_log.png").exists()
    assert (out_dir / "ADNCA_MANIFEST.yml").exists()

    gap_analysis = tmp_path / "gap_analysis"
    gap_rows = []
    for time, conc in zip([0, 1, 2, 3, 4, 5], [10, 0, 9, 8, 0, 7]):
        gap_rows.append(
            {
                "STUDYID": "OSP_gap",
                "USUBJID": "OSP_gap-001",
                "SUBJID": "001",
                "PARAMCD": "CONC",
                "AVAL": conc,
                "AVALU": "ng/mL",
                "TIME_H": time,
                "MDV": "0",
                "BLQ": "0",
                "DOSE_MG": 10,
                "DOSE_UNIT": "mg",
                "ROUTE": "ORAL",
            }
        )
    write_csv(gap_analysis / "ADPC.csv", gap_rows, fields)
    gap_out = tmp_path / "gap_out"
    gap_completed = run_adnca(["--analysis-dir", str(gap_analysis), "--out-dir", str(gap_out)])
    assert gap_completed.returncode == 0, gap_completed.stdout
    gap_adnca = read_csv(gap_out / "ADNCA.csv")
    assert next(row["AVAL"] for row in gap_adnca if row["PARAMCD"] == "HL_LAMZ") == ""

    rows[1]["AVAL"] = -1
    write_csv(analysis / "ADPC.csv", rows, fields)
    negative = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "negative_adpc")])
    assert negative.returncode != 0
    assert "negative concentrations" in negative.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_mixed_adpc_and_flagged_rows_match_quantified_reference(tmp_path: Path) -> None:
    fields = ["USUBJID", "TIME_H", "AVAL", "AVALU", "MDV", "BLQ", "PCSTAT", "PCMDV", "CENS", "PCORRES", "pcstresc"]
    reference = [
        dict(USUBJID="S1", TIME_H=t, AVAL=c, AVALU="ng/mL")
        for t, c in [(0, 2), (1, 4), (2, 2)]
    ]
    # Two labs measure the same nominal time. Convert before averaging and NCA.
    mixed = [reference[0], dict(reference[1], AVAL=0.003, AVALU="µg/mL"),
             dict(reference[1], AVAL=5), dict(reference[2], AVAL=0.002, AVALU="mg/L")]
    for time, flag in enumerate([{"MDV": "1"}, {"BLQ": "Y"}, {"PCSTAT": "NOT DONE"}], start=3):
        mixed.append(dict(USUBJID="S1", TIME_H=time, AVAL="", AVALU="unavailable", **flag))

    # Older exports can retain a number alongside the exclusion flag.
    for flag in [{"PCMDV": "1"}, {"CENS": "Y"}, {"PCSTAT": "BLQ"}, {"PCORRES": "BQL"}, {"pcstresc": "<0.5"}]:
        mixed.append(dict(USUBJID="S1", TIME_H=0.5, AVAL=999, AVALU="ng/mL", MDV=0, BLQ=0, **flag))

    for name, records in (("reference", reference), ("mixed", mixed), ("legacy", [dict(r, AVALU="") for r in reference])):
        adpc = tmp_path / name / "ADPC.csv"
        write_csv(adpc, records, fields)
        result = run_adnca(["--adpc", str(adpc), "--out-dir", str(tmp_path / name)])
        assert result.returncode == 0, result.stdout
    for name in ("ADNCA.csv", "ADNCA_WIDE.csv", "concentration_profile_linear.png", "concentration_profile_log.png"):
        expected = (tmp_path / "reference" / name).read_bytes()
        assert (tmp_path / "mixed" / name).read_bytes() == (tmp_path / "legacy" / name).read_bytes() == expected
    metrics = {row["PARAMCD"]: row for row in read_csv(tmp_path / "mixed" / "ADNCA.csv")}
    assert metrics["CMAX"]["AVAL"] == "4" and metrics["CMAX"]["AVALU"] == "ng/mL"
    assert metrics["TMAX"]["AVAL"] == "1" and metrics["N_OBS"]["AVAL"] == "3"

    mixed[1]["AVALU"] = ""
    adpc = tmp_path / "ambiguous.csv"
    write_csv(adpc, mixed, fields)
    result = run_adnca(["--adpc", str(adpc), "--out-dir", str(tmp_path / "invalid")])
    assert result.returncode != 0 and "require AVALU" in result.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_peak_time_respects_converted_units_and_close_measurements(tmp_path: Path) -> None:
    adjacent = (float("9.0080000000000027"), float("9.0080000000000044"))
    assert math.nextafter(adjacent[0], math.inf) == adjacent[1]
    subjects = {
        "equivalent": [("9.008", "ng/mL"), ("9.008e3", "ng/L")],
        "distinct": [(str(conc), "ng/mL") for conc in adjacent],
    }
    rows = []
    for subject, peaks in subjects.items():
        for time, (conc, unit) in zip([0, 0.65, 2], [("0", "ng/mL"), *peaks]):
            rows.append(dict(USUBJID=subject, TIME_H=time, AVAL=conc, AVALU=unit))
    adpc = tmp_path / "ADPC.csv"
    output = tmp_path / "out"
    write_csv(adpc, rows, list(rows[0]))

    result = run_adnca(["--adpc", str(adpc), "--out-dir", str(output)])
    assert result.returncode == 0, result.stdout
    for filename, long in (("ADNCA.csv", True), ("ADNCA_WIDE.csv", False)):
        metrics = read_csv(output / filename)
        if long:
            peaks = {r["USUBJID"]: float(r["AVAL"]) for r in metrics if r["PARAMCD"] == "CMAX"}
            times = {r["USUBJID"]: float(r["AVAL"]) for r in metrics if r["PARAMCD"] == "TMAX"}
        else:
            peaks = {r["USUBJID"]: float(r["CMAX"]) for r in metrics}
            times = {r["USUBJID"]: float(r["TMAX"]) for r in metrics}
        assert peaks == {"equivalent": 9.008, "distinct": adjacent[1]}
        assert times == {"equivalent": 0.65, "distinct": 2.0}


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_generated_predose_mdv_input_produces_adnca(tmp_path: Path) -> None:
    demo = tmp_path / "demo"
    subprocess.run([sys.executable, "-m", "tools.pk_fixture_cli", "simulate", "--drugs", "alprazolam",
                    "--n-subjects", "1", "--times", "0,1,2,4,8,24", "--predose-mdv1",
                    "--out-dir", str(demo)], cwd=ROOT, check=True, capture_output=True)
    analysis = demo / "alprazolam/workflow/analysis_inputs"
    predose, *observed = read_csv(analysis / "NCA_INPUT.csv")
    assert predose["TIME_H"] == "0" and predose["CONC"] == "" and predose["MDV"] == "1"
    result = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "adnca")])
    assert result.returncode == 0, result.stdout
    metrics = {row["PARAMCD"]: row for row in read_csv(tmp_path / "adnca/ADNCA.csv")}
    assert int(metrics["N_OBS"]["AVAL"]) == len(observed) == 5
    assert float(metrics["CMAX"]["AVAL"]) == pytest.approx(max(float(row["CONC"]) for row in observed))
    assert all(metrics[key]["AVAL"] == "" for key in ("AUC0TL", "AUC0INF", "AUCEXTRAP"))
    assert float(metrics["HL_LAMZ"]["AVAL"]) > 0
    assert (tmp_path / "adnca/concentration_profile_linear.png").is_file()
    assert (tmp_path / "adnca/concentration_profile_log.png").is_file()


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_auc_starts_at_dose_and_ends_at_last_positive_concentration(tmp_path: Path) -> None:
    profiles = {
        "nearly_constant": [(0, "100.000000000001"), (12, "100")],
        "large_ratio": [(0, "1e200"), (12, "1e-200")],
        "later_peak": [(0, 0), (0.75, 6), (2, "6.0000000000000036"), (4, 3)],
        "standard": [(0, 0), (1, 4), (2, 2), (3, 1)],
        "extended": [(-1, 900), (0, 0), (1, 4), (2, 2), (3, 1), (4, 0)],
        "unanchored": [(-1, 900), (1, 4), (2, 2), (3, 1)],
        "only_predose": [(-1, 900)],
    }
    rows = [{"USUBJID": subject, "TIME_H": t, "AVAL": value, "AVALU": "ng/mL"}
            for subject, profile in profiles.items() for t, value in profile]
    adpc = tmp_path / "ADPC.csv"
    write_csv(adpc, rows, list(rows[0]))
    result = run_adnca(["--adpc", str(adpc), "--out-dir", str(tmp_path / "adnca")])
    assert result.returncode == 0, result.stdout
    table = {(r["USUBJID"], r["PARAMCD"]): r["AVAL"] for r in read_csv(tmp_path / "adnca/ADNCA.csv")}
    assert float(table["later_peak", "CMAX"]) == 6.0000000000000036
    assert table["later_peak", "TMAX"] == "2"
    assert float(table["nearly_constant", "AUC0TL"]) == pytest.approx(1200, rel=1e-12)
    assert float(table["large_ratio", "AUC0TL"]) == pytest.approx(12e200 / (400 * math.log(10)), rel=1e-12)
    for key in ("AUC0TL", "AUC0INF", "AUCEXTRAP", "CLAST", "TLAST", "CMAX", "TMAX", "HL_LAMZ"):
        assert table["standard", key] == table["extended", key]
    assert float(table["extended", "AUC0TL"]) == pytest.approx(2 + 3 / math.log(2))
    assert table["extended", "TLAST"] == "3" and table["extended", "CLAST"] == "1"
    assert table["unanchored", "AUC0TL"] == table["unanchored", "AUC0INF"] == ""
    for key in ("CMAX", "TMAX", "CLAST", "TLAST", "HL_LAMZ"):
        assert table["unanchored", key] == table["standard", key]
    assert table["only_predose", "N_OBS"] == "0"
    assert all(table["only_predose", key] == "" for key in ("AUC0TL", "CMAX", "TMAX", "TLAST", "CLAST"))
    for row in read_csv(tmp_path / "adnca/ADNCA.csv"):
        assert row["ANL01FL"] == ("Y" if row["AVAL"] else "N")



@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_single_adnca_retains_full_concentration_subject_population(tmp_path: Path) -> None:
    fields = ["USUBJID", "ARM", "PARAMCD", "TIME_H", "AVAL", "AVALU", "PCSTAT", "CENS"]
    quantified = [
        dict(USUBJID="A01", ARM="A", PARAMCD="CONC", TIME_H=t, AVAL=v, AVALU="mg/L")
        for t, v in [(0, 4), (1, 2), (2, 1)]
    ]
    excluded = [
        dict(USUBJID="B02", PARAMCD="CONC", TIME_H=0, PCSTAT="NOT DONE"),
        dict(USUBJID="B02", ARM="B", PARAMCD="CONC", TIME_H=2, AVAL=999, AVALU="unreported", CENS="1"),
    ]
    unrelated = dict(USUBJID="OTHER", PARAMCD="HEIGHT", TIME_H=0, AVAL=180, AVALU="cm")
    earlier_missing = dict(quantified[0], ARM="screening", TIME_H=-1, AVAL="", PCSTAT="NOT DONE")
    for label, records in (("reference", quantified), ("cohort", [earlier_missing] + quantified + excluded + [unrelated])):
        path = tmp_path / label / "ADPC.csv"
        write_csv(path, records, fields)
        result = run_adnca(["--adpc", str(path), "--out-dir", str(path.parent)])
        assert result.returncode == 0, result.stdout
    out = tmp_path / "cohort"
    long = read_csv(out / "ADNCA.csv")
    assert {row["USUBJID"] for row in long} == {"A01", "B02"}
    assert [row for row in long if row["USUBJID"] == "A01"] == read_csv(tmp_path / "reference/ADNCA.csv")
    missing = {row["PARAMCD"]: row for row in long if row["USUBJID"] == "B02"}
    assert len(missing) == 10 and all(row["ARM"] == "B" for row in missing.values())
    assert missing["N_OBS"]["AVAL"] == "0" and all(row["AVAL"] == "" for k, row in missing.items() if k != "N_OBS")
    assert missing["CMAX"]["AVALU"] == "mg/L" and missing["AUC0TL"]["AVALU"] == "mg*h/L"
    wide = read_csv(out / "ADNCA_WIDE.csv")
    assert len(wide) == 2 and {r["USUBJID"]: r["N_OBS"] for r in wide} == {"A01": "3", "B02": "0"}
    assert yaml.safe_load((out / "ADNCA_MANIFEST.yml").read_text())["counts"] == {
        "subjects": 2, "adnca_rows": 20, "adnca_wide_rows": 2, "concentration_rows": 3,
    }
    for name in ("concentration_profile_linear.png", "concentration_profile_log.png"):
        assert (out / name).read_bytes() == (tmp_path / "reference" / name).read_bytes()

    path = tmp_path / "unusable/ADPC.csv"
    write_csv(path, excluded, fields)
    result = run_adnca(["--adpc", str(path), "--out-dir", str(path.parent)])
    assert result.returncode != 0 and "No usable concentration rows" in result.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_single_adnca_preserves_text_identifiers(tmp_path: Path) -> None:
    subjects = {"001": 3, "1": 30, "NA": 7}
    rows = [
        dict(STUDYID="0042", USUBJID=subject, SUBJID=subject, TIME_H=time, AVAL=value, AVALU="ng/mL")
        for subject, peak in subjects.items() for time, value in [(0, 0), (1, peak)]
    ]
    path = tmp_path / "ADPC.csv"
    write_csv(path, rows, list(rows[0]))
    result = run_adnca(["--adpc", str(path), "--out-dir", str(tmp_path / "out")])
    assert result.returncode == 0, result.stdout
    long = read_csv(tmp_path / "out/ADNCA.csv")
    wide = read_csv(tmp_path / "out/ADNCA_WIDE.csv")
    assert {r["USUBJID"]: float(r["AVAL"]) for r in long if r["PARAMCD"] == "CMAX"} == subjects
    assert {r["USUBJID"]: float(r["CMAX"]) for r in wide} == subjects
    assert all(r["SUBJID"] == r["USUBJID"] and r["STUDYID"] == "0042" for r in long + wide)

    for invalid in ("", "   "):
        write_csv(path, [dict(rows[0], USUBJID=invalid)], list(rows[0]))
        result = run_adnca(["--adpc", str(path), "--out-dir", str(tmp_path / "invalid")])
        assert result.returncode != 0 and "non-empty USUBJID" in result.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_make_adnca_repeated_mode_uses_ss_and_trough_summaries(tmp_path: Path) -> None:
    analysis = tmp_path / "analysis_inputs"
    adpc_fields = ["STUDYID", "USUBJID", "SUBJID", "PARAMCD", "AVAL", "AVALU", "TIME_H", "MDV", "BLQ", "DOSE_MG", "DOSE_UNIT", "ROUTE"]
    adpc_rows = []
    for subject in ["S-001", "S-002"]:
        for time, conc in [(0, 0), (1, 10), (2, 20), (4, 8)]:
            adpc_rows.append({"STUDYID": "OSP_repeat", "USUBJID": subject, "SUBJID": subject[-3:], "PARAMCD": "CONC", "AVAL": conc, "AVALU": "ng/mL", "TIME_H": time, "MDV": "0", "BLQ": "0", "DOSE_MG": 10, "DOSE_UNIT": "mg", "ROUTE": "ORAL"})
    write_csv(analysis / "ADPC.csv", adpc_rows, adpc_fields)

    ss_fields = ["STUDYID", "USUBJID", "AUC0_4_SS", "AUC4_12_SS", "AUCTAU_SS", "CMAX_SS", "TMAX_SS_H", "CPREDOSE_SS", "CTROUGH_SS", "CMIN_SS", "CAVG_SS", "FLUCT_PCT_SS", "N_POINTS", "AUC_UNIT"]
    # The legacy input has no 4 h sample. The 2–12 h log-down segment
    # from 10 to 5 ng/mL is split at 4 h only to prepare the reference summary.
    log_ratio = math.log(2)
    concentration_at_split = 10 * math.exp(-log_ratio * 2 / 10)
    auc_first = 15 + 10 / log_ratio + 10 * (10 - concentration_at_split) / log_ratio
    auc_rest = 10 * (concentration_at_split - 5) / log_ratio
    auc_total = auc_first + auc_rest
    cavg = auc_total / 12
    ss_rows = [
        {
            "STUDYID": "OSP_repeat", "USUBJID": subject,
            "AUC0_4_SS": auc_first, "AUC4_12_SS": auc_rest, "AUCTAU_SS": auc_total,
            "CMAX_SS": 20, "TMAX_SS_H": 1, "CPREDOSE_SS": 10, "CTROUGH_SS": 5,
            "CMIN_SS": 5, "CAVG_SS": cavg, "FLUCT_PCT_SS": (20 - 5) / cavg * 100,
            "N_POINTS": 4, "AUC_UNIT": "ng*h/mL",
        }
        for subject in ["S-001", "S-002"]
    ]
    write_csv(analysis / "NCA_SS_SUMMARY.csv", ss_rows, ss_fields)
    write_csv(analysis / "TROUGH_SUMMARY.csv", [{"STUDYID": "OSP_repeat", "USUBJID": subject, "DV_TROUGH_0H": 0, "DV_TROUGH_24H": 5} for subject in ["S-001", "S-002"]], ["STUDYID", "USUBJID", "DV_TROUGH_0H", "DV_TROUGH_24H"])
    ss_input_fields = ["STUDYID", "USUBJID", "ABS_TIME_H", "TAD_H", "DV", "IPRED", "CONC_UNIT", "MDV", "SSNCAFL", "DOSESEQ_REF"]
    ss_input_rows = []
    for subject in ["S-001", "S-002"]:
        # Legacy schedules may omit an interior boundary at 4 h.
        for tad, conc in [(0, 10), (1, 20), (2, 10), (12, 5)]:
            ss_input_rows.append({"STUDYID": "OSP_repeat", "USUBJID": subject, "ABS_TIME_H": 100 + tad, "TAD_H": tad, "DV": conc, "IPRED": conc, "CONC_UNIT": "ng/mL", "MDV": 0, "SSNCAFL": "Y", "DOSESEQ_REF": 3})
    write_csv(analysis / "NCA_SS_INPUT.csv", ss_input_rows, ss_input_fields)
    out_dir = tmp_path / "adnca"

    completed = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(out_dir)])

    assert completed.returncode == 0, completed.stdout
    inputs = yaml.safe_load((out_dir / "ADNCA_MANIFEST.yml").read_text(encoding="utf-8"))["inputs"]
    assert Path(inputs["nca_ss_input_csv"]) == (analysis / "NCA_SS_INPUT.csv").resolve()
    assert inputs["repeated_nca_manifest_yml"] is None
    adnca = read_csv(out_dir / "ADNCA.csv")
    assert len(adnca) == 24
    assert {row["PARAMCD"] for row in adnca} >= {"AUC0_4SS", "AUCTAUSS", "CMAXSS", "TRG0H", "TRG24H"}
    assert {row["SOURCE_MODE"] for row in adnca} == {"repeated"}
    assert {row["ANL01FL"] for row in adnca if row["PARAMCD"] == "TRG0H"} == {"N"}
    assert (out_dir / "steady_state_profile_linear.png").exists()
    assert (out_dir / "steady_state_profile_log.png").exists()

    for filename, expected in (
        ("outside", "sampling schedule"),
        ("unobserved", "TMAX_SS_H"),
        ("not_at_peak", "observed maximum"),
        ("wrong_cmax", "observed maximum"),
        ("doubled_auc", "AUCTAU_SS does not match the quantified steady-state profile"),
        ("same_total_wrong_partials", "AUC0_4_SS does not match the quantified steady-state profile"),
        ("CMIN_SS", "CMIN_SS does not match the quantified steady-state profile"),
        ("CPREDOSE_SS", "CPREDOSE_SS does not match the quantified steady-state profile"),
        ("CTROUGH_SS", "CTROUGH_SS does not match the quantified steady-state profile"),
        ("FLUCT_PCT_SS", "FLUCT_PCT_SS does not match the quantified steady-state profile"),
    ):
        invalid = tmp_path / filename
        shutil.copytree(analysis, invalid)
        records = read_csv(invalid / "NCA_SS_SUMMARY.csv")
        for row in records:
            if filename == "outside":
                row["AUC4_48_SS"] = row.pop("AUC4_12_SS")
            elif filename == "unobserved":
                row["TMAX_SS_H"] = "4"
            elif filename == "not_at_peak":
                row["TMAX_SS_H"] = "2"  # Quantified, but only half the observed maximum.
            elif filename == "wrong_cmax":
                row["CMAX_SS"] = "40"
            elif filename == "doubled_auc":
                for field in ("AUC0_4_SS", "AUC4_12_SS", "AUCTAU_SS", "CAVG_SS"):
                    row[field] = str(2 * float(row[field]))
            elif filename == "same_total_wrong_partials":
                row.update(AUC0_4_SS=str(auc_first + 5), AUC4_12_SS=str(auc_rest - 5))
            else:
                row[filename] = str(2 * float(row[filename]))
        write_csv(invalid / "NCA_SS_SUMMARY.csv", records, list(records[0]))
        result = run_adnca(["--analysis-dir", str(invalid), "--out-dir", str(invalid / "out")])
        assert result.returncode != 0 and expected in result.stdout

    numeric_ids = {"S-001": "001", "S-002": "1"}
    numeric_inputs = tmp_path / "numeric_inputs"
    for path in analysis.glob("*.csv"):
        records = read_csv(path)
        for row in records:
            row["USUBJID"] = numeric_ids[row["USUBJID"]]
        write_csv(numeric_inputs / path.name, records, list(records[0]))
    numeric_out = tmp_path / "numeric_adnca"
    result = run_adnca(["--analysis-dir", str(numeric_inputs), "--out-dir", str(numeric_out)])
    assert result.returncode == 0, result.stdout
    assert {r["USUBJID"] for r in read_csv(numeric_out / "ADNCA_WIDE.csv")} == {"001", "1"}
    expected = {(numeric_ids[r["USUBJID"]], r["PARAMCD"]): r["AVAL"] for r in adnca}
    assert {(r["USUBJID"], r["PARAMCD"]): r["AVAL"] for r in read_csv(numeric_out / "ADNCA.csv")} == expected

    unit_analysis = tmp_path / "unit_analysis"
    shutil.copytree(analysis, unit_analysis)
    unit_adpc = read_csv(unit_analysis / "ADPC.csv")
    for row in unit_adpc:
        row["AVALU"] = "mg/L"
    write_csv(unit_analysis / "ADPC.csv", unit_adpc, adpc_fields)
    unit_ss = read_csv(unit_analysis / "NCA_SS_SUMMARY.csv")
    for row in unit_ss:
        row["AUC_UNIT"] = "mg*h/L"
    write_csv(unit_analysis / "NCA_SS_SUMMARY.csv", unit_ss, ss_fields)
    unit_ss_input = read_csv(unit_analysis / "NCA_SS_INPUT.csv")
    for row in unit_ss_input:
        row["CONC_UNIT"] = "mg/L"
    write_csv(unit_analysis / "NCA_SS_INPUT.csv", unit_ss_input, ss_input_fields)
    unit_out = tmp_path / "unit_adnca"
    unit_completed = run_adnca(["--analysis-dir", str(unit_analysis), "--out-dir", str(unit_out)])
    assert unit_completed.returncode == 0, unit_completed.stdout
    unit_adnca = read_csv(unit_out / "ADNCA.csv")
    assert {row["AVALU"] for row in unit_adnca if row["PARAMCD"] in {"CMAXSS", "TRG24H"}} == {"mg/L"}

    small_analysis = tmp_path / "small_auc"
    shutil.copytree(analysis, small_analysis)
    small_ss = read_csv(small_analysis / "NCA_SS_SUMMARY.csv")
    for row in small_ss:
        row["AUC_UNIT"] = "g*h/mL"
        for field in ("AUC0_4_SS", "AUC4_12_SS", "AUCTAU_SS", "CMAX_SS", "CMIN_SS", "CPREDOSE_SS", "CTROUGH_SS", "CAVG_SS"):
            row[field] = str(float(row[field]) * 1e-9)
    write_csv(small_analysis / "NCA_SS_SUMMARY.csv", small_ss, ss_fields)
    small_completed = run_adnca(["--analysis-dir", str(small_analysis), "--out-dir", str(tmp_path / "small_adnca")])
    assert small_completed.returncode == 0, small_completed.stdout
    small_ss[0]["AUCTAU_SS"] = str(2 * float(small_ss[0]["AUCTAU_SS"]))
    write_csv(small_analysis / "NCA_SS_SUMMARY.csv", small_ss, ss_fields)
    wrong_total = run_adnca(["--analysis-dir", str(small_analysis), "--out-dir", str(tmp_path / "wrong_auc")])
    assert wrong_total.returncode != 0 and "does not equal the sum of its partial-AUC columns" in wrong_total.stdout

    # Re-express one steady-state value in µg/mL without changing the physical profile.
    mixed_input = [row.copy() for row in ss_input_rows]
    mixed_input[1].update(DV=0.02, IPRED=0.02, CONC_UNIT="µg/mL")
    write_csv(analysis / "NCA_SS_INPUT.csv", mixed_input, ss_input_fields)
    mixed_out = tmp_path / "mixed_adnca"
    mixed = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(mixed_out)])
    assert mixed.returncode == 0, mixed.stdout
    for name in ("ADNCA.csv", "ADNCA_WIDE.csv", "steady_state_profile_linear.png", "steady_state_profile_log.png"):
        assert (mixed_out / name).read_bytes() == (out_dir / name).read_bytes()

    for label, error in (("", "require CONC_UNIT"), ("pmol/L", "Unsupported concentration unit")):
        mixed_input[1]["CONC_UNIT"] = label
        write_csv(analysis / "NCA_SS_INPUT.csv", mixed_input, ss_input_fields)
        invalid = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "invalid_units")])
        assert invalid.returncode != 0 and error in invalid.stdout

    ss_input_rows[0]["DV"] = -1
    write_csv(analysis / "NCA_SS_INPUT.csv", ss_input_rows, ss_input_fields)
    negative_plot = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "negative_plot")])
    assert negative_plot.returncode != 0
    assert "negative plot values" in negative_plot.stdout
    ss_input_rows[0]["DV"] = 10
    write_csv(analysis / "NCA_SS_INPUT.csv", ss_input_rows, ss_input_fields)

    ss_rows[0]["CMAX_SS"] = ""
    write_csv(analysis / "NCA_SS_SUMMARY.csv", ss_rows, ss_fields)
    invalid = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "invalid")])
    assert invalid.returncode != 0
    assert "missing/non-finite values in CMAX_SS" in invalid.stdout

    (analysis / "TROUGH_SUMMARY.csv").unlink()
    incomplete = run_adnca(["--analysis-dir", str(analysis), "--out-dir", str(tmp_path / "incomplete")])
    assert incomplete.returncode != 0
    assert "artifacts are incomplete" in incomplete.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_repeated_adnca_reports_quantifiable_points_and_preserves_previous_outputs(tmp_path: Path) -> None:
    from tools.make_repeated_nca import make_repeated_nca

    analysis = tmp_path / "analysis"
    clinical = tmp_path / "clinical.csv"
    out = tmp_path / "reports"
    samples, adpc = [], []
    for sid, observed in [("A", {0, 1, 2}), ("B", {1}), ("C", set()), ("D", {0, 1, 2, 4})]:
        for time in (0, 120, 144, 145, 146, 148):
            tad = time - 144
            unavailable = time == 120 or (time >= 144 and tad not in observed)
            samples.append(dict(STUDYID="demo", USUBJID=sid, TIME_H=time, TAD_H=tad if time >= 144 else "",
                                DV="" if unavailable else 2, DV_UNIT="ng/mL", IPRED=2, MDV=int(unavailable),
                                TROUGHFL="Y" if time in (120, 144) else "N", SSNCAFL="Y" if time >= 144 else "N"))
            adpc.append(dict(USUBJID=sid, TIME_H=time, AVAL="" if unavailable else 2,
                             MDV=int(unavailable), AVALU="ng/mL"))
    write_csv(analysis / "ADPC.csv", adpc, list(adpc[0]))

    def generate(inputs):
        write_csv(clinical, inputs, list(inputs[0]))
        make_repeated_nca(clinical_samples_csv=clinical, out_dir=analysis, analysis_dose_time_h=144,
                          interval_h=4, trough_times_h=[120, 144], ss_times_after_dose_h=[0, 1, 2, 4],
                          partial_intervals_h=[(0, 2), (2, 4)])

    generate(samples)
    args = ["--analysis-dir", str(analysis), "--out-dir", str(out)]
    first = run_adnca(args)
    assert first.returncode == 0, first.stdout
    manifest_inputs = yaml.safe_load((out / "ADNCA_MANIFEST.yml").read_text(encoding="utf-8"))["inputs"]
    has_yaml = subprocess.run(["Rscript", "-e", "quit(status = !requireNamespace('yaml', quietly = TRUE))"]).returncode == 0
    expected_manifest = str((analysis / "REPEATED_NCA_MANIFEST.yml").resolve()) if has_yaml else None
    assert manifest_inputs["repeated_nca_manifest_yml"] == expected_manifest
    metrics = {(r["USUBJID"], r["PARAMCD"]): (r["AVAL"], r["ANL01FL"]) for r in read_csv(out / "ADNCA.csv")}
    assert not any(param == "TRG0H" for _, param in metrics)
    assert metrics["A", "TMAXSS"] == ("0", "Y") and metrics["B", "TMAXSS"] == ("1", "Y")
    assert metrics["A", "AUC0_2SS"] == ("4", "Y")
    assert metrics["A", "AUC2_4SS"] == metrics["A", "AUCTAUSS"] == metrics["A", "TRG120H"] == ("", "N")
    assert metrics["B", "CMAXSS"] == ("2", "Y") and metrics["C", "CMAXSS"] == ("", "N")
    assert (out / "steady_state_profile_linear.png").is_file()
    (out / "my-notes.txt").write_text("preserve me")
    baseline = {f.name: f.read_bytes() for f in out.iterdir()}

    summary_path = analysis / "NCA_SS_SUMMARY.csv"
    summary_backup = summary_path.read_bytes()
    summary = read_csv(summary_path)
    complete_profile = next(r for r in summary if r["USUBJID"] == "D")
    assert metrics["D", "AUCTAUSS"] == ("8", "Y")
    for field in ("AUC0_2_SS", "AUC2_4_SS", "AUCTAU_SS", "CAVG_SS"):
        complete_profile[field] = str(2 * float(complete_profile[field]))
    write_csv(summary_path, summary, list(complete_profile))
    failed = run_adnca(args)
    assert failed.returncode != 0 and "does not match the quantified steady-state profile" in failed.stdout
    assert {f.name: f.read_bytes() for f in out.iterdir()} == baseline
    summary_path.write_bytes(summary_backup)

    if has_yaml:
        settings_path = analysis / "REPEATED_NCA_MANIFEST.yml"
        original = settings_path.read_bytes()
        settings = yaml.safe_load(original)
        settings["settings"]["interval_h"] = 11
        settings_path.write_text(yaml.safe_dump(settings), encoding="utf-8")
        mismatch = run_adnca(args)
        assert mismatch.returncode != 0 and "REPEATED_NCA_MANIFEST.yml" in mismatch.stdout
        assert {f.name: f.read_bytes() for f in out.iterdir()} == baseline
        settings_path.write_bytes(original)

    path = analysis / "NCA_SS_INPUT.csv"
    scheduled = read_csv(path)
    row = next(r for r in scheduled if r["MDV"] == "1")
    for flag, text in (("0", ""), ("1", "NaN"), ("1", "Inf"), ("1", "invalid")):
        row.update(MDV=flag, DV=text, BLQ="0")
        write_csv(path, scheduled, list(row))
        failed = run_adnca(args)
        assert failed.returncode != 0
        assert {f.name: f.read_bytes() for f in out.iterdir()} == baseline

    generate([dict(r, MDV=1, DV="") if r["SSNCAFL"] == "Y" else r for r in samples])
    rerun = run_adnca(args)
    assert rerun.returncode == 0, rerun.stdout
    assert not (out / "steady_state_profile_linear.png").exists()
    assert not (out / "steady_state_profile_log.png").exists()
    assert (out / "my-notes.txt").read_text() == "preserve me"
    manifest = yaml.safe_load((out / "ADNCA_MANIFEST.yml").read_text())
    assert manifest["outputs"]["steady_state_profile_linear_png"] is None
    assert manifest["counts"]["subjects"] == 4

    manual_plot = out / "steady_state_profile_linear.png"
    manual_plot.write_bytes(b"a manually placed figure")
    rerun = run_adnca(args)
    assert rerun.returncode == 0, rerun.stdout
    assert manual_plot.read_bytes() == b"a manually placed figure"


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_replicate_peaks_keep_decimal_order(tmp_path: Path) -> None:
    profiles = {
        "identical": [("247.56719658084535", "ng/mL"), ("247.56719658084535", "ng/mL")],
        "mean_below": [("247.56719658084535", "ng/mL"), ("247.56719658084539", "ng/mL")],
        "mean_tied": [("247.56719658084537", "ng/mL"), ("247.56719658084539", "ng/mL")],
    }
    rows = [
        dict(USUBJID=sid, TIME_H=t, AVAL=value, AVALU=unit)
        for sid, replicates in profiles.items()
        for t, (value, unit) in [(0, ("0", "ng/mL")), *((1, r) for r in replicates),
                                 (2, ("247567.19658084538", "ng/L"))]
    ]
    adpc = tmp_path / "ADPC.csv"
    write_csv(adpc, rows, list(rows[0]))
    result = run_adnca(["--adpc", str(adpc), "--out-dir", str(tmp_path)])
    assert result.returncode == 0, result.stdout
    expected = {sid: (1 if sid == "mean_tied" else 2, 247.56719658084538) for sid in profiles}
    wide = read_csv(tmp_path / "ADNCA_WIDE.csv")
    assert {r["USUBJID"]: (float(r["TMAX"]), float(r["CMAX"])) for r in wide} == expected
    assert all(float(r["CLAST"]) == 247.56719658084538 for r in wide)
    long = {(r["USUBJID"], r["PARAMCD"]): r["AVAL"] for r in read_csv(tmp_path / "ADNCA.csv")}
    assert {sid: (float(long[sid, "TMAX"]), float(long[sid, "CMAX"])) for sid in profiles} == expected


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_signed_zero_replicate_has_the_same_peak_as_zero(tmp_path: Path) -> None:
    rows = [
        dict(USUBJID=subject, TIME_H=time, AVAL=value, AVALU=unit)
        for subject, zero in [("positive", "0.0"), ("negative", "-0.0")]
        for time, value, unit in [(0, "0", "ng/mL"), (1, zero, "ng/mL"),
                                  (1, "0.20000000000000001", "ng/mL"), (2, "100.00000000000001", "ng/L")]
    ]
    adpc = tmp_path / "ADPC.csv"
    write_csv(adpc, rows, list(rows[0]))
    result = run_adnca(["--adpc", str(adpc), "--out-dir", str(tmp_path)])
    assert result.returncode == 0, result.stdout
    wide = read_csv(tmp_path / "ADNCA_WIDE.csv")
    peak = Decimal("0.10000000000000001")
    assert {r["USUBJID"]: (float(r["TMAX"]), Decimal(r["CMAX"])) for r in wide} == {
        "positive": (2, peak), "negative": (2, peak),
    }


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_legacy_auc_split_on_linear_decline_to_zero(tmp_path: Path) -> None:
    adpc = [dict(USUBJID="A", TIME_H=t, AVAL=v, AVALU="ng/mL") for t, v in [(0, 10), (4, 0)]]
    ss = [dict(USUBJID="A", TAD_H=t, DV=v, CONC_UNIT="ng/mL") for t, v in [(0, 10), (4, 0)]]
    summary = dict(USUBJID="A", AUC0_2_SS=15, AUC2_4_SS=5, AUCTAU_SS=20, CMAX_SS=10,
                   TMAX_SS_H=0, CPREDOSE_SS=10, CTROUGH_SS=0, CMIN_SS=0, CAVG_SS=5,
                   FLUCT_PCT_SS=200, N_POINTS=2, AUC_UNIT="ng*h/mL")
    for filename, data in [("ADPC.csv", adpc), ("NCA_SS_INPUT.csv", ss), ("NCA_SS_SUMMARY.csv", [summary]),
                           ("TROUGH_SUMMARY.csv", [dict(USUBJID="A", DV_TROUGH_0H=0)])]:
        write_csv(tmp_path / filename, data, list(data[0]))
    out = tmp_path / "out"
    args = ["--analysis-dir", str(tmp_path), "--out-dir", str(out)]
    result = run_adnca(args)
    assert result.returncode == 0, result.stdout
    metrics = read_csv(out / "ADNCA_WIDE.csv")[0]
    assert [float(metrics[k]) for k in ["AUC0_2SS", "AUC2_4SS", "AUCTAUSS"]] == [15, 5, 20]
    summary.update(AUC0_2_SS=14, AUC2_4_SS=6)
    write_csv(tmp_path / "NCA_SS_SUMMARY.csv", [summary], list(summary))
    result = run_adnca(args)
    assert result.returncode != 0 and "AUC0_2_SS does not match" in result.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_fluctuation_after_legacy_measurement_rounding(tmp_path: Path) -> None:
    # Recorded fields from the 4b22014 Python writer, which rounded DV to 12
    # significant digits after calculating fluctuation from the source readings.
    times = [0, 1, 2, 4]
    source = ["1.000100000006", "1.000120000002", "1.000140000004", "1.000130000003"]
    rounded = ["1.00010000001", "1.00012", "1.00014", "1.00013"]
    adpc = [dict(USUBJID="A", TIME_H=t, AVAL=v, AVALU="ng/mL") for t, v in zip(times, source)]
    ss = [dict(USUBJID="A", TAD_H=t, DV=v, CONC_UNIT="ng/mL") for t, v in zip(times, rounded)]
    summary = dict(USUBJID="A", AUC0_2_SS="2.00024000001", AUC2_4_SS="2.00026999998",
                   AUCTAU_SS="4.00050999999", CMAX_SS=rounded[2], TMAX_SS_H=2, CPREDOSE_SS=rounded[0],
                   CTROUGH_SS=rounded[3], CMIN_SS=rounded[0], CAVG_SS="1.0001275",
                   FLUCT_PCT_SS="0.00399948986504", N_POINTS=4, AUC_UNIT="ng*h/mL")
    out = tmp_path / "out"
    for filename, data in [("ADPC.csv", adpc), ("NCA_SS_INPUT.csv", ss), ("NCA_SS_SUMMARY.csv", [summary]),
                           ("TROUGH_SUMMARY.csv", [dict(USUBJID="A", DV_TROUGH_0H=0)])]:
        write_csv(tmp_path / filename, data, list(data[0]))
    args = ["--analysis-dir", str(tmp_path), "--out-dir", str(out)]
    result = run_adnca(args)
    assert result.returncode == 0, result.stdout
    assert float(read_csv(out / "ADNCA_WIDE.csv")[0]["FLUCTSS"]) == float(summary["FLUCT_PCT_SS"])

    # At this scale the two extrema can each hide at most 5e-12 ng/mL.
    # An implied range 1.1e-11 above the recorded range exceeds that allowance.
    summary["FLUCT_PCT_SS"] = "0.00399949016501"
    write_csv(tmp_path / "NCA_SS_SUMMARY.csv", [summary], list(summary))
    result = run_adnca(args)
    assert result.returncode != 0 and "FLUCT_PCT_SS does not match" in result.stdout

    # At full precision even an error within the old writer's rounding envelope fails.
    for row, value in zip(ss, source):
        row["DV"] = value
    write_csv(tmp_path / "NCA_SS_INPUT.csv", ss, list(ss[0]))
    summary["FLUCT_PCT_SS"] = "0.00399948926504"
    write_csv(tmp_path / "NCA_SS_SUMMARY.csv", [summary], list(summary))
    result = run_adnca(args)
    assert result.returncode != 0 and "FLUCT_PCT_SS does not match" in result.stdout


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
@pytest.mark.parametrize(("fluctuation", "admissible"), [("4e-10", True), ("8e-10", False)])
def test_legacy_fluctuation_rounding_bounds_at_a_power_of_ten(tmp_path: Path, fluctuation, admissible) -> None:
    adpc = [dict(USUBJID="A", TIME_H=t, AVAL=1, AVALU="ng/mL") for t in (0, 4)]
    ss = [dict(USUBJID="A", TAD_H=t, DV=1, CONC_UNIT="ng/mL") for t in (0, 4)]
    summary = dict(USUBJID="A", AUC0_2_SS=2, AUC2_4_SS=2, AUCTAU_SS=4, CMAX_SS=1, TMAX_SS_H=0,
                   CPREDOSE_SS=1, CTROUGH_SS=1, CMIN_SS=1, CAVG_SS=1, FLUCT_PCT_SS=fluctuation,
                   N_POINTS=2, AUC_UNIT="ng*h/mL")
    for filename, data in [("ADPC.csv", adpc), ("NCA_SS_INPUT.csv", ss), ("NCA_SS_SUMMARY.csv", [summary]),
                           ("TROUGH_SUMMARY.csv", [dict(USUBJID="A", DV_TROUGH_0H=0)])]:
        write_csv(tmp_path / filename, data, list(data[0]))
    out = tmp_path / "out"
    result = run_adnca(["--analysis-dir", str(tmp_path), "--out-dir", str(out)])
    if admissible:
        assert result.returncode == 0, result.stdout
        assert float(read_csv(out / "ADNCA_WIDE.csv")[0]["FLUCTSS"]) == float(fluctuation)
    else:
        assert result.returncode != 0 and "FLUCT_PCT_SS does not match" in result.stdout
