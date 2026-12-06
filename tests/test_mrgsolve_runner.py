from __future__ import annotations

import csv
import hashlib
import math
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from tools.export_fixture_context import resolve_fixture_context
from tools.run_demo_set import make_demo_sim_full
from tools.run_workflow import run_workflow


ROOT = Path(__file__).resolve().parents[1]


def has_mrgsolve() -> bool:
    if shutil.which("Rscript") is None:
        return False
    check = subprocess.run(
        ["Rscript", "-e", "quit(status = ifelse(requireNamespace('mrgsolve', quietly=TRUE) && requireNamespace('yaml', quietly=TRUE), 0, 1))"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return check.returncode == 0


def run_runner(spec: str, output: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["Rscript", "tools/mrgsolve_runner.R", "--spec", f"drugs/{spec}", "--out", str(output), *extra],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def run_runner_path(spec_path: Path, output: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["Rscript", "tools/mrgsolve_runner.R", "--spec", str(spec_path), "--out", str(output), *extra],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
def test_mrgsolve_runner_oral_is_reproducible_and_pop_pk_shaped(tmp_path: Path) -> None:
    first = tmp_path / "apixaban_1.csv"
    second = tmp_path / "apixaban_2.csv"
    first_run = run_runner("apixaban/spec_pk1_oral.yml", first, "--n-subjects", "2", "--t-end-h", "24", "--dt-h", "1", "--seed", "0")
    second_run = run_runner("apixaban/spec_pk1_oral.yml", second, "--n-subjects", "2", "--t-end-h", "24", "--dt-h", "1", "--seed", "0")

    assert first_run.returncode == 0, first_run.stdout
    assert second_run.returncode == 0, second_run.stdout
    assert hashlib.sha256(first.read_bytes()).hexdigest() == hashlib.sha256(second.read_bytes()).hexdigest()
    rows = read_csv(first)
    assert len(rows) == 2 * (25 + 1)
    assert rows[0]["EVID"] == "0"
    assert rows[1]["EVID"] == "1"
    assert rows[1]["AMT"] == "10"
    assert rows[0]["CMT"] == "2"
    assert rows[1]["CMT"] == "1"
    assert rows[0]["DV_UNIT"] == "ng/mL"
    assert float(rows[0]["CL_I"]) > 0
    assert float(rows[0]["V_I"]) > 0
    assert float(rows[0]["KA_I"]) > 0
    assert rows[1]["DOSE_UNIT"] == "mg"
    observations = [row for row in rows if row["EVID"] == "0"]
    assert len(observations) == 50
    assert all(float(row["CP"]) >= 0 for row in observations)
    assert all(float(row["DV"]) >= 0 for row in observations)
    manifest = yaml.safe_load(Path(f"{first}.manifest.yml").read_text(encoding="utf-8"))
    assert manifest["engine"] == "mrgsolve"
    assert manifest["settings"]["seed"] == 0
    checksum = manifest["output_checksum"]
    assert checksum["algorithm"] in {"sha256", "md5"}
    assert checksum["digest"] == hashlib.new(checksum["algorithm"], first.read_bytes(), usedforsecurity=False).hexdigest()
    assert manifest["route"] == "oral"
    assert manifest["counts"]["subjects"] == 2
    assert manifest["counts"]["output_rows"] == 52
    assert manifest["units"]["concentration"] == "ng/mL"


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
@pytest.mark.parametrize("seed", ["-1e-400", "2147483647.00000001", "2147483648"])
def test_mrgsolve_runner_checks_the_seed_before_float_rounding(tmp_path, seed):
    output = tmp_path / "invalid_seed.csv"
    completed = run_runner("apixaban/spec_pk1_oral.yml", output, "--seed", seed)
    assert completed.returncode != 0
    assert "--seed must be an integer between 0 and 2147483647" in completed.stdout
    assert not output.exists()


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
def test_mrgsolve_runner_detects_iv_infusion_and_supports_repeated_doses(tmp_path: Path) -> None:
    output = tmp_path / "albuterol.csv"
    completed = run_runner("albuterol/spec_pk1_iv.yml", output, "--n-subjects", "2", "--t-end-h", "24", "--dt-h", "1", "--dose-count", "3", "--interval-h", "8", "--seed", "42")

    assert completed.returncode == 0, completed.stdout
    rows = read_csv(output)
    events = [row for row in rows if row["EVID"] == "1"]
    observations = [row for row in rows if row["EVID"] == "0"]
    assert len(events) == 6
    assert {float(row["RATE"]) for row in events} == {4.8}
    assert {row["CMT"] for row in observations} == {"1"}
    manifest = yaml.safe_load(Path(f"{output}.manifest.yml").read_text(encoding="utf-8"))
    assert manifest["route"] == "iv_infusion"
    spec = yaml.safe_load((ROOT / "drugs/albuterol/spec_pk1_iv.yml").read_text(encoding="utf-8"))
    assert manifest["fixture_context"]["dose_reference"] == spec["regimen"]["dose_reference"]
    assert manifest["settings"]["dose_count"] == 3


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
def test_mrgsolve_runner_oral_matches_closed_form_without_iiv_or_residual(tmp_path: Path) -> None:
    spec = yaml.safe_load((ROOT / "drugs/apixaban/spec_pk1_oral.yml").read_text(encoding="utf-8"))
    spec["iiv"]["eta"] = {"CL": 0, "V": 0, "KA": 0}
    spec["residual"] = {"type": "prop+add", "prop": 0, "add": 0}
    spec_path = tmp_path / "deterministic_oral.yml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    output = tmp_path / "deterministic_oral.csv"
    completed = run_runner_path(spec_path, output, "--n-subjects", "1", "--t-end-h", "1", "--dt-h", "0.5", "--no-residual")
    assert completed.returncode == 0, completed.stdout
    rows = read_csv(output)
    row = next(row for row in rows if row["EVID"] == "0" and row["time"] == "1")
    cl = float(spec["model"]["theta"]["CL"])
    v = float(spec["model"]["theta"]["V"])
    ka = float(spec["model"]["theta"]["KA"])
    dose = float(spec["regimen"]["arms"]["A"]["dose_mg"])
    ke = cl / v
    tau = 1.0 - float(spec["model"]["theta"]["ALAG1"])
    f1 = float(spec["model"]["theta"]["F1"])
    expected = f1 * dose * ka / (v * (ka - ke)) * (math.exp(-ke * tau) - math.exp(-ka * tau)) * 1000.0
    assert float(row["CP"]) == pytest.approx(expected, rel=1e-6)
    assert float(row["DV"]) == pytest.approx(expected, rel=1e-6)


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is required")
def test_mrgsolve_runner_help_does_not_require_r_packages() -> None:
    completed = subprocess.run(
        ["Rscript", "tools/mrgsolve_runner.R", "--help"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    assert completed.returncode == 0
    assert "--spec" in completed.stdout
    assert "mrgsolve" in completed.stdout


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda spec: spec["regimen"].update(route="iv"), "intravenous"),
        (lambda spec: spec["model"]["theta"].update(F1=1.1), "between 0 and 1"),
        (lambda spec: spec["residual"].update(type="add"), "residual.type"),
        (lambda spec: spec["iiv"].update(corr=True), "diagonal IIV"),
        (lambda spec: spec["model"]["units"].update(mult=1), "inconsistent"),
        (lambda spec: spec["model"]["units"].update(conc="pmol/L"), "Unsupported model.units.conc"),
        (lambda spec: spec["regimen"]["units"].update(dose="mg/kg"), "absolute mg"),
    ],
)
def test_mrgsolve_runner_rejects_unsupported_or_inconsistent_spec_options(tmp_path: Path, mutation, message: str) -> None:
    spec = yaml.safe_load((ROOT / "drugs/apixaban/spec_pk1_oral.yml").read_text(encoding="utf-8"))
    mutation(spec)
    spec_path = tmp_path / "invalid.yml"
    spec_path.write_text(yaml.safe_dump(spec, sort_keys=False), encoding="utf-8")
    completed = run_runner_path(spec_path, tmp_path / "invalid.csv", "--n-subjects", "1")
    assert completed.returncode != 0
    assert message in completed.stdout


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
@pytest.mark.parametrize(("drug", "slug_spec", "expected_route"), [
    ("alfentanil", "spec_pk1_iv.yml", "iv_bolus"),
    ("sufentanil", "spec_pk1_oral.yml", "sublingual"),
])
def test_named_drug_typical_run_uses_registered_dose_theta_and_route(tmp_path, drug, slug_spec, expected_route):
    spec = yaml.safe_load((ROOT / "drugs" / drug / slug_spec).read_text(encoding="utf-8"))
    output = tmp_path / "sim.csv"
    run = subprocess.run(
        ["Rscript", "tools/mrgsolve_runner.R", "--drug", drug, "--out", str(output),
         "--n-subjects", "2", "--t-end-h", "2", "--dt-h", "1", "--no-iiv", "--no-residual"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert run.returncode == 0, run.stderr
    rows = read_csv(output)
    assert {float(row["AMT"]) for row in rows if row["EVID"] == "1"} == {spec["regimen"]["arms"]["A"]["dose_mg"]}
    for row in (row for row in rows if row["EVID"] == "0"):
        for parameter in ("CL", "V", "KA"):
            if parameter in spec["model"]["theta"]:
                assert float(row[f"{parameter}_I"]) == pytest.approx(spec["model"]["theta"][parameter])
        assert row["DV"] == row["IPRED"]
    manifest = yaml.safe_load(Path(f"{output}.manifest.yml").read_text(encoding="utf-8"))
    assert manifest["route"] == expected_route
    assert manifest["settings"]["iiv_enabled"] is False
    assert manifest["settings"]["residual_enabled"] is False
    assert manifest["parameters"]["iiv"] == spec["iiv"]
    assert manifest["fixture_context"]["dose_reference"] == spec["regimen"]["dose_reference"]


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is required")
@pytest.mark.parametrize("args", [["--drug", "missing_drug"], ["--drug", "triazolam", "--spec", "file.yml"]])
def test_drug_selection_errors_before_writing(tmp_path, args):
    output = tmp_path / "bad.csv"
    run = subprocess.run(["Rscript", "tools/mrgsolve_runner.R", *args, "--out", str(output)],
                         cwd=ROOT, capture_output=True, text=True)
    assert run.returncode != 0
    assert not output.exists()


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
def test_r_refuses_partial_citation_before_writing_csv(tmp_path):
    spec = yaml.safe_load((ROOT / "drugs/triazolam/spec_pk1_oral.yml").read_text(encoding="utf-8"))
    del spec["regimen"]["dose_reference"]["source_quote"]
    path = tmp_path / "missing-quote.yml"
    path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    output = tmp_path / "invalid.csv"
    run = run_runner_path(path, output)
    assert run.returncode != 0
    assert "source_quote" in run.stdout
    assert not output.exists()


@pytest.mark.skipif(not has_mrgsolve(), reason="Rscript with mrgsolve and yaml is required")
def test_r_accepts_microgram_per_kg_and_preserves_source_spelling(tmp_path):
    spec = yaml.safe_load((ROOT / "drugs/alfentanil/spec_pk1_iv.yml").read_text(encoding="utf-8"))
    reference = spec["regimen"]["dose_reference"]
    original = reference["source_unit"]
    assert original in {"ug/kg", "µg/kg", "μg/kg", "mcg/kg"}
    reference["source_unit"] = "µg/kg"
    path = tmp_path / "source-spelling.yml"
    path.write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
    output = tmp_path / "simulation.csv"
    run = run_runner_path(path, output, "--n-subjects", "1", "--t-end-h", "1")
    assert run.returncode == 0, run.stdout
    manifest = yaml.safe_load(Path(f"{output}.manifest.yml").read_text(encoding="utf-8"))
    assert manifest["fixture_context"]["dose_reference"] == reference
    amounts = [float(row["AMT"]) for row in read_csv(output) if row["EVID"] == "1"]
    assert amounts == pytest.approx([reference["source_dose"] * reference["reference_weight_kg"] / 1000])


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is required")
def test_r_and_python_context_preserve_every_registered_citation(tmp_path):
    # Exercise the production manifest writer without compiling the ODE model 37 times.
    script = """
if (!requireNamespace('yaml', quietly=TRUE)) quit(status=77L)
expressions <- parse(file='tools/mrgsolve_runner.R')
for (expression in head(expressions, -1L)) eval(expression)
out <- commandArgs(trailingOnly=TRUE)[1L]
paths <- Sys.glob("drugs/*/spec_pk1_*.yml")
for (path in paths) {
    spec <- yaml::read_yaml(path)
    validate_dose_reference(spec)
    manifest <- file.path(out, paste0(basename(dirname(path)), ".yml"))
    write_manifest(manifest, path, "simulation.csv", NULL, spec, route_kind(spec),
                   data.frame(ID=1), c(0, 1), 1L, 12, 1L, TRUE)
}
"""
    run = subprocess.run(["Rscript", "--vanilla", "-e", script, str(tmp_path)], cwd=ROOT,
                         capture_output=True, text=True)
    if run.returncode == 77:
        pytest.skip("R yaml package is required")
    assert run.returncode == 0, run.stderr
    paths = sorted((ROOT / "drugs").glob("*/spec_pk1_*.yml"))
    assert len(paths) == 37
    for path in paths:
        expected = yaml.safe_load(path.read_text(encoding="utf-8"))["regimen"]["dose_reference"]
        assert resolve_fixture_context(path)["dose_reference"] == expected, path
        manifest = yaml.safe_load((tmp_path / f"{path.parent.name}.yml").read_text(encoding="utf-8"))
        assert manifest["fixture_context"]["dose_reference"] == expected, path

@pytest.mark.parametrize("engine", ["analytical", "mrgsolve"])
def test_iv_bolus_keeps_predose_and_modelled_right_limit_separate(tmp_path: Path, engine: str) -> None:
    slug = "alfentanil"
    spec = ROOT / "drugs" / slug / "spec_pk1_iv.yml"
    raw = tmp_path / "sim.csv"
    if engine == "analytical":
        make_demo_sim_full(spec_yml=spec, out_csv=raw, n_subjects_override=1)
    else:
        if not has_mrgsolve():
            pytest.skip("Rscript with mrgsolve and yaml is required")
        result = run_runner_path(spec, raw, "--n-subjects", "1", "--no-iiv", "--no-residual")
        assert result.returncode == 0, result.stdout
        rows = read_csv(raw)
        assert [(r["DOSE_PHASE"], r["DV"]) for r in rows[:2]] == [("PREDOSE", "0"), ("DOSE", "")]
    zero = read_csv(raw)[0]
    assert float(zero["time"]) == float(zero["IPRED"]) == float(zero["DV"]) == 0
    assert zero["DOSE_PHASE"] == "PREDOSE"
    # 0.35 mg into 70 L at 1000 ng/mL per mg/L
    assert float(zero["IPRED_0PLUS"]) == pytest.approx(5)
    out = tmp_path / "workflow"
    run_workflow(sim_full_csv=raw, out_dir=out, drug=slug, drugs_dir=ROOT / "drugs",
                 times_h=[0, 0.5, 1], method="exact", allow_validation_failed=True)
    files = [
        ("raw/clinical_samples.csv", "time", "DV"),
        ("sdtm_like/PC.csv", "PCELTM", "PCSTRESN"),
        ("analysis_inputs/ADPC.csv", "TIME_H", "AVAL"),
        ("analysis_inputs/NCA_INPUT.csv", "TIME_H", "CONC"),
        ("analysis_inputs/POPPK_INPUT.csv", "TIME", "DV"),
    ]
    for name, time, value in files:
        records = read_csv(out / name)
        assert records[0][time] in {"0", "PT0H"}
        assert float(records[0][value]) == 0
        assert records[0]["DOSE_PHASE"] == "PREDOSE"
        assert float(records[0]["IPRED_0PLUS"]) == pytest.approx(5)
        assert all(not r["IPRED_0PLUS"] for r in records[1:])
    poppk = read_csv(out / "analysis_inputs/POPPK_INPUT.csv")
    assert [(r["TIME"], r["EVID"], r["DOSE_PHASE"], r["ROW_ORDER"]) for r in poppk[:2]] == [
        ("0", "0", "PREDOSE", "1"), ("0", "1", "DOSE", "2"),
    ]
