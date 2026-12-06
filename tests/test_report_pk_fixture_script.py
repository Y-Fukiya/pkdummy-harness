from __future__ import annotations

import csv
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def has_ggplot2() -> bool:
    if shutil.which("Rscript") is None:
        return False
    completed = subprocess.run(
        ["Rscript", "-e", "quit(status = ifelse(requireNamespace('ggplot2', quietly = TRUE), 0, 1))"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return completed.returncode == 0


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_report_pk_fixture_creates_summaries_markdown_and_plots(tmp_path: Path) -> None:
    adpc = tmp_path / "analysis_inputs" / "ADPC.csv"
    fields = [
        "STUDYID",
        "USUBJID",
        "SUBJID",
        "ARM",
        "ACTARM",
        "AGE",
        "SEX",
        "PARAMCD",
        "PARAM",
        "AVAL",
        "AVALU",
        "TIME_H",
        "NOMTIME_H",
        "TPT",
        "TPTNUM",
        "ADTM",
        "WT",
        "HEIGHT_CM",
        "BMI",
        "BSA",
        "CREAT_MG_DL",
        "EXTRT",
        "DOSE_MG",
        "DOSE_UNIT",
        "ROUTE",
        "PCSEQ",
    ]
    write_csv(
        adpc,
        [
            {
                "STUDYID": "OSP_demo",
                "USUBJID": "OSP_demo-001",
                "SUBJID": "001",
                "ARM": "A",
                "ACTARM": "A",
                "AGE": "40",
                "SEX": "M",
                "PARAMCD": "CONC",
                "PARAM": "Drug concentration",
                "AVAL": "0",
                "AVALU": "ng/mL",
                "TIME_H": "0",
                "NOMTIME_H": "0",
                "TPT": "Pre-dose",
                "TPTNUM": "1",
                "ADTM": "2026-01-01T08:00:00",
                "WT": "70",
                "HEIGHT_CM": "175",
                "BMI": "22.9",
                "BSA": "1.85",
                "CREAT_MG_DL": "0.9",
                "EXTRT": "TEST",
                "DOSE_MG": "100",
                "DOSE_UNIT": "mg",
                "ROUTE": "ORAL",
                "PCSEQ": "1",
            },
            {
                "STUDYID": "OSP_demo",
                "USUBJID": "OSP_demo-001",
                "SUBJID": "001",
                "ARM": "A",
                "ACTARM": "A",
                "AGE": "40",
                "SEX": "M",
                "PARAMCD": "CONC",
                "PARAM": "Drug concentration",
                "AVAL": "50",
                "AVALU": "ng/mL",
                "TIME_H": "1",
                "NOMTIME_H": "1",
                "TPT": "1 h",
                "TPTNUM": "2",
                "ADTM": "2026-01-01T09:00:00",
                "WT": "70",
                "HEIGHT_CM": "175",
                "BMI": "22.9",
                "BSA": "1.85",
                "CREAT_MG_DL": "0.9",
                "EXTRT": "TEST",
                "DOSE_MG": "100",
                "DOSE_UNIT": "mg",
                "ROUTE": "ORAL",
                "PCSEQ": "2",
            },
            {
                "STUDYID": "OSP_demo",
                "USUBJID": "OSP_demo-002",
                "SUBJID": "002",
                "ARM": "A",
                "ACTARM": "A",
                "AGE": "50",
                "SEX": "F",
                "PARAMCD": "CONC",
                "PARAM": "Drug concentration",
                "AVAL": "0",
                "AVALU": "ng/mL",
                "TIME_H": "0",
                "NOMTIME_H": "0",
                "TPT": "Pre-dose",
                "TPTNUM": "1",
                "ADTM": "2026-01-01T08:00:00",
                "WT": "60",
                "HEIGHT_CM": "165",
                "BMI": "22.0",
                "BSA": "1.66",
                "CREAT_MG_DL": "0.8",
                "EXTRT": "TEST",
                "DOSE_MG": "100",
                "DOSE_UNIT": "mg",
                "ROUTE": "ORAL",
                "PCSEQ": "1",
            },
            {
                "STUDYID": "OSP_demo",
                "USUBJID": "OSP_demo-002",
                "SUBJID": "002",
                "ARM": "A",
                "ACTARM": "A",
                "AGE": "50",
                "SEX": "F",
                "PARAMCD": "CONC",
                "PARAM": "Drug concentration",
                "AVAL": "70",
                "AVALU": "ng/mL",
                "TIME_H": "1",
                "NOMTIME_H": "1",
                "TPT": "1 h",
                "TPTNUM": "2",
                "ADTM": "2026-01-01T09:00:00",
                "WT": "60",
                "HEIGHT_CM": "165",
                "BMI": "22.0",
                "BSA": "1.66",
                "CREAT_MG_DL": "0.8",
                "EXTRT": "TEST",
                "DOSE_MG": "100",
                "DOSE_UNIT": "mg",
                "ROUTE": "ORAL",
                "PCSEQ": "2",
            },
        ],
        fields,
    )
    out_dir = tmp_path / "report"

    completed = subprocess.run(
        [
            "Rscript",
            "tools/report_pk_fixture.R",
            "--adpc",
            str(adpc),
            "--out-dir",
            str(out_dir),
            "--title",
            "Demo PK Fixture Report",
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "PK fixture report written: OK" in completed.stdout
    assert (out_dir / "REPORT.md").exists()
    assert (out_dir / "subject_numeric_summary.csv").exists()
    assert (out_dir / "subject_categorical_summary.csv").exists()
    assert (out_dir / "concentration_summary.csv").exists()
    assert (out_dir / "concentration_profile_linear.png").exists()
    assert (out_dir / "concentration_profile_log.png").exists()
    assert (out_dir / "REPORT_MANIFEST.yml").exists()

    manifest = yaml.safe_load((out_dir / "REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "pk_fixture_descriptive_report"
    assert manifest["status"] == "OK"
    assert manifest["counts"]["subjects"] == 2

    numeric_summary = read_csv(out_dir / "subject_numeric_summary.csv")
    assert {row["variable"] for row in numeric_summary} >= {"AGE", "WT", "BSA", "CREAT_MG_DL"}
    age_summary = next(row for row in numeric_summary if row["variable"] == "AGE")
    assert age_summary["n"] == "2"
    assert age_summary["mean"] == "45"

    concentration_summary = read_csv(out_dir / "concentration_summary.csv")
    one_hour = next(row for row in concentration_summary if row["TIME_H"] == "1")
    assert one_hour["n"] == "2"
    assert one_hour["mean"] == "60"

    report = (out_dir / "REPORT.md").read_text(encoding="utf-8")
    assert "Demo PK Fixture Report" in report
    assert "concentration_profile_linear.png" in report
    assert "concentration_profile_log.png" in report


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_report_counts_text_ids_without_numeric_or_missing_value_conversion(tmp_path: Path) -> None:
    adpc = tmp_path / "ADPC.csv"
    fields = ["USUBJID", "TIME_H", "AVAL", "AVALU", "AGE"]
    rows = [{"USUBJID": subject, "TIME_H": time, "AVAL": value, "AVALU": "ng/mL", "AGE": age}
            for subject, age in [("001", 20), ("1", 40), ("NA", 60)] for time, value in [(0, 0), (1, 2)]]
    write_csv(adpc, rows, fields)
    out = tmp_path / "report"
    cmd = ["Rscript", "tools/report_pk_fixture.R", "--adpc", str(adpc), "--out-dir", str(out)]
    subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
    assert yaml.safe_load((out / "REPORT_MANIFEST.yml").read_text())["counts"]["subjects"] == 3
    assert "- Subjects: 3" in (out / "REPORT.md").read_text()
    age_row = next(r for r in read_csv(out / "subject_numeric_summary.csv") if r["variable"] == "AGE")
    assert age_row["n"] == "3" and age_row["mean"] == "40"

    write_csv(adpc, [dict(rows[0], USUBJID="   ")], fields)
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    assert result.returncode != 0 and "non-empty USUBJID" in result.stderr


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_report_uses_a_common_unit_for_observations_and_mean_curves(tmp_path: Path) -> None:
    # Inspect actual ggplot layers, including the transformed log-axis coordinates.
    inspect = tmp_path / "inspect.R"
    inspect.write_text("""
library(ggplot2)
trace("ggsave", where=asNamespace("ggplot2"), print=FALSE, tracer=quote({
  layers <- ggplot2::ggplot_build(plot)$data
  points <- do.call(rbind, lapply(c(1, 3), function(i) {
    data.frame(layer=i, group=layers[[i]]$group, x=layers[[i]]$x, y=layers[[i]]$y)
  }))
  cli <- commandArgs(trailingOnly=TRUE)
  capture <- file.path(cli[[match("--out-dir", cli) + 1L]], basename(filename))
  write.csv(points, paste0(capture, ".csv"), row.names=FALSE)
  writeLines(plot$labels$y, paste0(capture, ".axis"))
}))
source("tools/report_pk_fixture.R")
""", encoding="utf-8")
    fields = ["USUBJID", "TIME_H", "AVAL", "AVALU", "PARAMCD"]
    base = [{"USUBJID": sid, "TIME_H": t, "AVAL": c, "AVALU": "ng/mL", "PARAMCD": "CONC"}
            for sid, values in [("A", (1, 4)), ("B", (2, 8))] for t, c in enumerate(values)]
    mixed = [dict(r, AVAL=r["AVAL"] / 1000, AVALU="µg/mL") if r["USUBJID"] == "B" else r for r in base]
    for name, rows in (("normal", base), ("mixed", mixed)):
        folder = tmp_path / name
        write_csv(folder / "ADPC.csv", rows, fields)
        cmd = ["Rscript", str(inspect), "--adpc", str(folder / "ADPC.csv"), "--out-dir", str(folder)]
        subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True)
    for scale in ("linear", "log"):
        name = f"concentration_profile_{scale}.png"
        for suffix in (".csv", ".axis", ""):
            assert (tmp_path / "mixed" / (name + suffix)).read_bytes() == (tmp_path / "normal" / (name + suffix)).read_bytes()
        assert "(ng/mL)" in (tmp_path / "mixed" / (name + ".axis")).read_text()
    one_hour = [r for r in read_csv(tmp_path / "mixed/concentration_profile_linear.png.csv") if r["x"] == "1"]
    assert sorted(float(r["y"]) for r in one_hour if r["layer"] == "1") == [4, 8]
    assert [float(r["y"]) for r in one_hour if r["layer"] == "3"] == [6]
    summary = [r for r in read_csv(tmp_path / "mixed/concentration_summary.csv") if r["TIME_H"] == "1"]
    assert {(r["AVALU"], float(r["mean"])) for r in summary} == {("ng/mL", 4), ("µg/mL", 0.008)}

    for unit, message in (("", "partially labelled"), ("pmol/L", "Cannot combine")):
        path = tmp_path / "invalid/ADPC.csv"
        write_csv(path, [*base[:-1], dict(base[-1], AVALU=unit)], fields)
        result = subprocess.run(["Rscript", "tools/report_pk_fixture.R", "--adpc", str(path),
                                 "--out-dir", str(path.parent)], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode != 0 and message in result.stderr


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_report_counts_flagged_numeric_results_as_scheduled_missing(tmp_path: Path) -> None:
    flags = [
        ("mdv", "1"), ("PCMDV", "01.0"), ("BLQ", "Y"), ("CENS", "true"),
        ("PCSTAT", "NOT DONE"), ("PCSTAT", "BLQ"), ("PCORRES", "BQL"), ("pcstresc", "<0.05"),
    ]
    fields = ["USUBJID", "TIME_H", "AVAL", "AVALU", *dict(flags)]
    quantified = [
        {"USUBJID": subject, "TIME_H": time, "AVAL": value, "AVALU": "ng/mL"}
        for subject, peak in [("001", 4), ("1", 8)] for time, value in [(0, 0), (1, peak)]
    ]
    excluded = [
        {"USUBJID": f"M{i}", "TIME_H": 1, "AVALU": "ng/mL", flag: value}
        for i, (flag, value) in enumerate(flags)
    ]
    excluded.append({"USUBJID": "M0", "TIME_H": 2, "AVALU": "unavailable", "PCSTAT": "NOT DONE"})
    for name, value in (("blank", ""), ("retained", 990)):
        folder = tmp_path / name
        path = folder / "ADPC.csv"
        write_csv(path, quantified + [dict(row, AVAL=value) for row in excluded], fields)
        subprocess.run(["Rscript", str(ROOT / "tools/report_pk_fixture.R"), "--adpc", str(path),
                        "--out-dir", str(folder)], cwd=tmp_path, check=True, capture_output=True)
    outputs = ["concentration_summary.csv", "concentration_profile_linear.png", "concentration_profile_log.png"]
    for output in outputs:
        assert (tmp_path / "retained" / output).read_bytes() == (tmp_path / "blank" / output).read_bytes()
    counts = yaml.safe_load((tmp_path / "retained/REPORT_MANIFEST.yml").read_text())["counts"]
    assert counts["subjects"] == len(flags) + 2
    summary = read_csv(tmp_path / "retained/concentration_summary.csv")
    assert [(r["TIME_H"], r["n"], r["missing"], r["mean"]) for r in summary] == [
        ("0", "2", "0", "0"), ("1", "2", str(len(flags)), "6"), ("2", "0", "1", ""),
    ]


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_direct_report_failed_rerun_keeps_previous_generation(tmp_path: Path) -> None:
    adpc = tmp_path / "ADPC.csv"
    out = tmp_path / "report [A]"
    rows = [dict(USUBJID=sid, TIME_H=t, AVAL=c, AVALU="ng/mL", AGE=age)
            for sid, age, value in (("A", 24, 2), ("B", 37, 8)) for t, c in ((0, 0), (1, value))]
    write_csv(adpc, rows, list(rows[0]))
    cmd = ["Rscript", str(ROOT / "tools/report_pk_fixture.R"), "--adpc", str(adpc), "--out-dir", str(out)]
    subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    write_csv(adpc, rows[:2], list(rows[0]))
    report = out / "REPORT.md"
    report.chmod(0o444)
    try:
        result = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True)
        assert result.returncode != 0 and "read-only" in result.stderr
        assert {p.name: p.read_bytes() for p in out.iterdir()} == before
    finally:
        report.chmod(0o644)
    subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    manifest = yaml.safe_load((out / "REPORT_MANIFEST.yml").read_text())
    assert manifest["counts"]["subjects"] == 1
    assert all(Path(v).is_file() and Path(v).parent == out for v in manifest["outputs"].values())


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is required")
def test_publication_rollback_uses_literal_paths(tmp_path: Path) -> None:
    out, other, stage = (tmp_path / name for name in ("report [A]", "report A", "staged"))
    for folder in (out, other, stage):
        folder.mkdir()
    (out / "first.csv").write_text("previous")
    (other / "first.csv").write_text("neighbor")
    (stage / "first.csv").write_text("new")
    (stage / "second.csv").write_text("new")
    # Inject failure after the first staged file was actually moved into place.
    script = """
args <- commandArgs(TRUE)
scope <- new.env()
sys.source(args[1], scope)
scope$file.rename <- function(from, to) {
  if (identical(from, file.path(args[2], "second.csv"))) FALSE else base::file.rename(from, to)
}
scope$publish_report(args[2], args[3], c("first.csv", "second.csv"))
"""
    result = subprocess.run(["Rscript", "--vanilla", "-e", script, str(ROOT / "tools/report_artifacts.R"),
                             str(stage), str(out)], capture_output=True, text=True)
    assert result.returncode != 0 and "Cannot install a report output" in result.stderr
    assert (out / "first.csv").read_text() == "previous"
    assert (other / "first.csv").read_text() == "neighbor"
    assert not (out / ".pk-report-publish").exists() and not (out / "second.csv").exists()


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_relative_report_receipts_are_local_to_the_old_output_directory(tmp_path: Path) -> None:
    import hashlib

    create = tmp_path / "original job"
    rerun = tmp_path / "other job"
    rerun.mkdir()
    out = create / "plots [A]"
    out.mkdir(parents=True)
    adpc = tmp_path / "ADPC.csv"
    rows = [{"USUBJID": "S1", "TIME_H": time, "AVAL": value, "AVALU": "ng/mL"}
            for time, value in [(0, 0), (1, 4)]]
    write_csv(adpc, rows, list(rows[0]))
    cmd = ["Rscript", str(ROOT / "tools/make_adnca.R"), "--adpc", str(adpc), "--out-dir"]
    subprocess.run(cmd + [out.name], cwd=create, capture_output=True, check=True)
    manifest = out / "ADNCA_MANIFEST.yml"
    current = yaml.safe_load(manifest.read_text())
    assert all(Path(path).is_absolute() and Path(path).parent == out.resolve()
               for path in current["outputs"].values() if path)

    linear = out / "steady_state_profile_linear.png"
    log = out / "steady_state_profile_log.png"
    old = ('purpose: adam_nca_fixture_with_concentration_plots\nstatus: OK\noutputs:\n'
           f'  steady_state_profile_linear_png: "{out.name}/{linear.name}"\n'
           f'  steady_state_profile_log_png: "{out.name}/{log.name}"\n')
    linear.write_bytes(b"earlier linear")
    log.write_bytes(b"earlier log")
    manifest.write_text(old)
    subprocess.run(cmd + [str(out)], cwd=rerun, capture_output=True, check=True)
    assert linear.read_bytes() == b"earlier linear" and log.read_bytes() == b"earlier log"

    # A checksum-bearing relative receipt still identifies the local figure even
    # if the same relative output name exists under the new working directory.
    other = rerun / out.name
    other.mkdir()
    (other / linear.name).write_bytes(b"other job's figure")
    linear.write_bytes(b"earlier linear")
    log.write_bytes(b"manually replaced log plot")
    manifest.write_text(old + "output_md5:\n" +
                        f'  steady_state_profile_linear_png: "{hashlib.md5(linear.read_bytes()).hexdigest()}"\n' +
                        f'  steady_state_profile_log_png: "{hashlib.md5(b"earlier log").hexdigest()}"\n')
    subprocess.run(cmd + [str(out)], cwd=rerun, capture_output=True, check=True)
    assert not linear.exists() and log.read_bytes() == b"manually replaced log plot"
    assert (other / linear.name).read_bytes() == b"other job's figure"


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
def test_external_manifest_symlink_cannot_retire_a_local_figure(tmp_path: Path) -> None:
    import hashlib

    out = tmp_path / "results"
    previous = tmp_path / "archive" / out.name
    out.mkdir()
    previous.mkdir(parents=True)
    figure = out / "steady_state_profile_linear.png"
    figure.write_bytes(b"user's own figure")
    manifest = previous / "ADNCA_MANIFEST.yml"
    digest = hashlib.md5(figure.read_bytes()).hexdigest()
    original = ('purpose: adam_nca_fixture_with_concentration_plots\nstatus: OK\n'
                f'outputs:\n  steady_state_profile_linear_png: "{out.name}/{figure.name}"\n'
                f'output_md5:\n  steady_state_profile_linear_png: "{digest}"\n')
    manifest.write_text(original)
    try:
        (out / manifest.name).symlink_to(manifest)
    except OSError as exc:
        pytest.skip(f"Symlinks are unavailable: {exc}")
    adpc = tmp_path / "ADPC.csv"
    rows = [{"USUBJID": "S1", "TIME_H": time, "AVAL": value, "AVALU": "ng/mL"}
            for time, value in [(0, 0), (1, 4)]]
    write_csv(adpc, rows, list(rows[0]))
    subprocess.run(["Rscript", str(ROOT / "tools/make_adnca.R"), "--adpc", str(adpc), "--out-dir", out.name],
                   cwd=tmp_path, capture_output=True, check=True)
    assert figure.read_bytes() == b"user's own figure"
    assert manifest.read_text() == original
    assert not (out / manifest.name).is_symlink()
    assert yaml.safe_load((out / manifest.name).read_text())["outputs"]["steady_state_profile_linear_png"] is None


@pytest.mark.skipif(not has_ggplot2(), reason="Rscript with ggplot2 is required")
@pytest.mark.parametrize(("script", "name"), [
    ("report_pk_fixture.R", "concentration_summary.csv"), ("make_adnca.R", "ADNCA.csv"),
])
def test_report_rejects_publishing_over_its_own_input(tmp_path, script, name):
    adpc = tmp_path / name
    rows = [{"USUBJID": "001", "TIME_H": t, "AVAL": v, "AVALU": "ng/mL"} for t, v in [(0, 0), (1, 2)]]
    write_csv(adpc, rows, list(rows[0]))
    original = adpc.read_bytes()
    result = subprocess.run(["Rscript", str(ROOT / "tools" / script), "--adpc", str(adpc),
                             "--out-dir", str(tmp_path)], text=True, capture_output=True)
    assert result.returncode != 0 and "overwrite an input" in result.stderr
    assert list(tmp_path.iterdir()) == [adpc] and adpc.read_bytes() == original
