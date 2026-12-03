from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import yaml

from tools import __version__
from tools.run_harness import run_harness


ROOT = Path(__file__).resolve().parents[1]


def write_yaml(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(obj, sort_keys=False), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_demo_drug(drugs_dir: Path, slug: str) -> None:
    drug_dir = drugs_dir / slug
    dose_mg = 100.0
    cl = 10.0
    v = 20.0
    half_life_h = math.log(2.0) / (cl / v)
    write_yaml(
        drug_dir / "pk.yml",
        {
            "id": slug,
            "name": slug,
            "route_inferred": "iv",
            "sources": ["fixture"],
            "pk_parsed": {"half_life_h": half_life_h, "clearance_basis": "systemic"},
            "derived": {
                "CL_abs_L_per_h_at_70kg": cl,
                "V_abs_L_at_70kg": v,
                "ke_1_per_h": cl / v,
            },
        },
    )
    write_yaml(
        drug_dir / "targets.yml",
        {
            "scenario": {"dose": {"value": dose_mg, "unit": "mg"}},
            "targets": {
                "auc": {"value": dose_mg * 1000.0 / cl, "unit": "ng*h/mL"},
                "t_half": {"value": half_life_h, "unit": "h"},
            },
        },
    )
    write_yaml(
        drug_dir / "spec_pk1_iv.yml",
        {
            "study": {"id": f"OSP_{slug}", "title": f"{slug} demo"},
            "population": {"n": 2},
            "regimen": {"route": "iv_bolus", "arms": {"A": {"n": 2, "dose_mg": dose_mg}}},
            "sampling": {"t_end_h": 24.0, "dt_h": 1.0, "include_t0": True},
            "model": {
                "template": "pk1_iv_ode",
                "units": {"conc": "ng/mL", "mult": 1000},
                "theta": {"CL": cl, "V": v},
            },
        },
    )


def write_workflow_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    spec_yml = tmp_path / "spec_pk1_iv.yml"
    rows = [
        {"ID": "1", "time": "0", "evid": "0", "CP": "100", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "1", "evid": "0", "CP": "50", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "2", "evid": "0", "CP": "25", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "3", "evid": "0", "CP": "12.5", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
    ]
    write_csv(sim_csv, rows, list(rows[0].keys()))
    expected_auc = 131.25 + 12.5 / math.log(2)
    write_yaml(
        targets_yml,
        {
            "scenario": {"dose": {"value": 100.0, "unit": "mg"}},
            "targets": {
                "auc": {"value": expected_auc, "unit": "ng*h/mL"},
                "t_half": {"value": 1.0, "unit": "h"},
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
    write_yaml(
        spec_yml,
        {
            "study": {"id": "OSP_test", "title": "Test Drug"},
            "regimen": {"route": "iv_bolus", "arms": {"A": {"n": 1, "dose_mg": 100.0}}},
        },
    )
    return sim_csv, pk_yml, targets_yml, spec_yml


def test_published_alprazolam_50_config_completes_with_versioned_outputs(tmp_path: Path) -> None:
    config = yaml.safe_load((ROOT / "harness_examples/demo_alprazolam_50.yml").read_text(encoding="utf-8"))
    out = tmp_path / "output"
    config["out_dir"] = str(out)
    config["drugs_dir"] = str(ROOT / "drugs")
    path = tmp_path / "run.yml"
    write_yaml(path, config)

    result = run_harness(path)
    assert result.status == "OK"
    [summary] = read_csv(out / "summary.csv")
    assert (summary["drug"], summary["validation_status"]) == ("alprazolam", "OK")
    workflow = out / "alprazolam/workflow"
    expected = {"sdtm_like/DM": 50, "sdtm_like/EX": 50, "sdtm_like/PC": 400,
                "analysis_inputs/ADPC": 400, "analysis_inputs/NCA_INPUT": 400,
                "analysis_inputs/POPPK_INPUT": 450}
    for table, count in expected.items():
        assert len(read_csv(workflow / f"{table}.csv")) == count
    for manifest in (out / "HARNESS_MANIFEST.yml", out / "DEMO_MANIFEST.yml", workflow / "MANIFEST.yml"):
        assert yaml.safe_load(manifest.read_text(encoding="utf-8"))["harness_version"] == __version__


def test_run_harness_executes_demo_set_from_config(tmp_path: Path) -> None:
    drugs_dir = tmp_path / "drugs"
    write_demo_drug(drugs_dir, "iv_demo")
    config = tmp_path / "harness.yml"
    out_dir = tmp_path / "harness_out"
    write_yaml(
        config,
        {
            "version": "0.1",
            "mode": "demo_set",
            "drugs_dir": str(drugs_dir),
            "out_dir": str(out_dir),
            "drugs": ["iv_demo"],
            "simulation": {"engine": "analytical_demo"},
            "sampling": {"times_h": [0, 1, 2, 4, 8, 12, 24]},
            "validation": {"allow_failed": True},
        },
    )

    result = run_harness(config)

    assert result.status == "OK"
    assert result.mode == "demo_set"
    assert result.files["manifest"].exists()
    assert result.files["status_json"].exists()
    assert (out_dir / "summary.csv").exists()
    rows = read_csv(out_dir / "summary.csv")
    assert rows[0]["drug"] == "iv_demo"
    manifest = yaml.safe_load(result.files["manifest"].read_text(encoding="utf-8"))
    assert manifest["mode"] == "demo_set"
    assert manifest["simulation_engine"] == "analytical_demo"
    status = json.loads(result.files["status_json"].read_text(encoding="utf-8"))
    assert status["status"] == "OK"
    assert status["mode"] == "demo_set"
    assert status["outputs"]["summary_csv"].endswith("summary.csv")
    assert status["counts"]["drugs"] == 1


def test_run_harness_passes_subject_count_and_sampling_settings(tmp_path: Path) -> None:
    drugs_dir = tmp_path / "drugs"
    write_demo_drug(drugs_dir, "iv_demo")
    config = tmp_path / "harness.yml"
    out_dir = tmp_path / "harness_out"
    write_yaml(
        config,
        {
            "version": "0.1",
            "mode": "demo_set",
            "drugs_dir": str(drugs_dir),
            "out_dir": str(out_dir),
            "drugs": ["iv_demo"],
            "simulation": {"engine": "analytical_demo", "n_subjects": 5},
            "sampling": {"times_h": [0, 1, 2], "method": "exact", "predose_mdv1": True},
            "validation": {"allow_failed": False},
        },
    )

    result = run_harness(config)

    assert result.status == "OK"
    assert json.loads(result.files["status_json"].read_text(encoding="utf-8"))["counts"]["generated_subjects"] == 5
    manifest = yaml.safe_load(result.files["manifest"].read_text(encoding="utf-8"))
    assert manifest["n_subjects"] == 5
    assert manifest["sampling"]["method"] == "exact"
    pc = read_csv(out_dir / "iv_demo" / "workflow" / "sdtm_like" / "PC.csv")
    assert len(pc) == 15
    assert sum(row["PCMDV"] == "1" for row in pc) == 5


def test_run_harness_executes_post_simulation_workflow_from_config(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_workflow_inputs(tmp_path)
    config = tmp_path / "harness.yml"
    out_dir = tmp_path / "workflow"
    write_yaml(
        config,
        {
            "version": "0.1",
            "mode": "post_simulation",
            "out_dir": str(out_dir),
            "inputs": {
                "sim_full_csv": str(sim_csv),
                "pk_yml": str(pk_yml),
                "targets_yml": str(targets_yml),
                "spec_yml": str(spec_yml),
            },
            "sampling": {"times_h": [0, 1, 2, 3]},
            "validation": {"allow_failed": False},
        },
    )

    result = run_harness(config)

    assert result.status == "OK"
    assert result.mode == "post_simulation"
    assert (out_dir / "analysis_inputs" / "ADPC.csv").exists()
    manifest = yaml.safe_load(result.files["manifest"].read_text(encoding="utf-8"))
    assert manifest["mode"] == "post_simulation"
    assert manifest["outputs"]["workflow_manifest"].endswith("MANIFEST.yml")
    assert result.files["status_json"].exists()
    status = json.loads(result.files["status_json"].read_text(encoding="utf-8"))
    assert status["mode"] == "post_simulation"
    assert status["status"] == "OK"
    assert status["outputs"]["adpc_csv"].endswith("ADPC.csv")
    assert status["counts"]["analysis_adpc_rows"] == 4


def test_run_harness_executes_repeated_oral_demo_from_config(tmp_path: Path) -> None:
    config = yaml.safe_load(
        (ROOT / "harness_examples" / "demo_repeated_oral_trough_ss_50.yml").read_text(encoding="utf-8")
    )
    config["out_dir"] = str(tmp_path / "repeated")
    config["simulation"]["n_subjects"] = 2
    config_path = tmp_path / "repeated.yml"
    write_yaml(config_path, config)

    result = run_harness(config_path)

    assert result.status == "OK"
    assert result.mode == "repeated_oral_demo"
    status = json.loads(result.files["status_json"].read_text(encoding="utf-8"))
    assert status["mode"] == "repeated_oral_demo"
    assert status["validation_status"] == "OK"
    assert status["counts"]["trough_rows"] == 16
    assert result.files["nca_ss_summary_csv"].exists()
    assert result.files["manifest"].name == "HARNESS_MANIFEST.yml"
    assert result.files["demo_manifest"].name == "DEMO_MANIFEST.yml"
    harness_manifest = yaml.safe_load(result.files["manifest"].read_text(encoding="utf-8"))
    assert harness_manifest["validation_status"] == "OK"


def test_run_harness_cli(tmp_path: Path) -> None:
    drugs_dir = tmp_path / "drugs"
    write_demo_drug(drugs_dir, "iv_demo")
    out_dir = tmp_path / "harness_out"
    config = tmp_path / "harness.yml"
    write_yaml(
        config,
        {
            "version": "0.1",
            "mode": "demo_set",
            "drugs_dir": str(drugs_dir),
            "out_dir": str(out_dir),
            "drugs": ["iv_demo"],
            "simulation": {"engine": "analytical_demo"},
            "sampling": {"times_h": [0, 1, 2, 4, 8, 12, 24]},
        },
    )

    completed = subprocess.run(
        [sys.executable, "tools/run_harness.py", str(config)],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "Harness: OK" in completed.stdout
    assert (out_dir / "HARNESS_MANIFEST.yml").exists()
    assert (out_dir / "HARNESS_STATUS.json").exists()
    assert "status_json:" in completed.stdout


def test_demo_set_uses_schedule_and_thresholds(tmp_path: Path) -> None:
    drugs_dir = tmp_path / "drugs"
    write_demo_drug(drugs_dir, "iv_demo")
    pk_path = drugs_dir / "iv_demo" / "pk.yml"
    pk = yaml.safe_load(pk_path.read_text(encoding="utf-8"))
    # The synthetic AUC differs from the dose/CL check by 20%.
    pk["derived"]["CL_abs_L_per_h_at_70kg"] *= 1.20
    write_yaml(pk_path, pk)
    schedule = tmp_path / "times.csv"
    schedule.write_text("NOMTIME_H,TPT,TPTNUM\n2,Visit A,10\n6,Visit B,20\n", encoding="utf-8")
    output = tmp_path / "scheduled"
    config = {
        "version": "0.1", "mode": "demo_set", "drugs": ["iv_demo"],
        "drugs_dir": str(drugs_dir), "out_dir": str(output),
        "simulation": {"n_subjects": 1}, "sampling": {"schedule_csv": str(schedule)},
        "validation": {"warn_rel": 0.05, "fail_rel": 0.10, "allow_failed": True},
    }
    path = tmp_path / "config.yml"
    write_yaml(path, config)
    run_harness(path)
    workflow = output / "iv_demo" / "workflow"
    samples = read_csv(workflow / "raw" / "clinical_samples.csv")
    assert [(r["NOMTIME_H"], r["TPT"], r["TPTNUM"]) for r in samples] == [
        ("2", "Visit A", "10"), ("6", "Visit B", "20")
    ]
    manifest = yaml.safe_load((workflow / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["validation"]["status"] == "FAILED"
    assert manifest["settings"]["warn_rel"] == 0.05
    assert manifest["settings"]["fail_rel"] == 0.10

    config["out_dir"] = str(tmp_path / "stopped")
    config["validation"]["allow_failed"] = False
    write_yaml(path, config)
    assert run_harness(path).status == "FAILED"
    stopped = tmp_path / "stopped" / "iv_demo" / "workflow"
    assert not (stopped / "analysis_inputs").exists()
    assert yaml.safe_load((stopped / "MANIFEST.yml").read_text(encoding="utf-8"))["settings"]["schedule_csv"] == str(schedule)


def test_cli_rejects_duplicate_csv_then_preserves_fractional_visits(tmp_path: Path) -> None:
    schedule = tmp_path / "visits.csv"
    output = tmp_path / "fixture"
    config = tmp_path / "config.yml"
    write_demo_drug(tmp_path / "drugs", "iv_demo")
    write_yaml(config, {
        "version": "0.1", "mode": "demo_set", "drugs": ["iv_demo"],
        "drugs_dir": str(tmp_path / "drugs"), "out_dir": str(output),
        "simulation": {"n_subjects": 2}, "sampling": {"schedule_csv": str(schedule)},
    })
    visits = "NOMTIME_H,TPT,TPTNUM\n2,Visit A,2.5\n6,Visit B,2.9\n"

    def cli(command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "tools.pk_fixture_cli", command, str(config)],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    schedule.write_text(visits + "2,Visit A,2.5\n", encoding="utf-8")
    for command in ("validate-config", "run"):
        result = cli(command)
        assert result.returncode != 0, result.stdout
        assert "duplicate NOMTIME_H" in result.stdout
        assert not output.exists()

    schedule.write_text(visits, encoding="utf-8")
    for command in ("validate-config", "run"):
        result = cli(command)
        assert result.returncode == 0, result.stdout
    workflow = output / "iv_demo" / "workflow"
    samples = read_csv(workflow / "raw" / "clinical_samples.csv")
    pc = read_csv(workflow / "sdtm_like" / "PC.csv")
    poppk = read_csv(workflow / "analysis_inputs" / "POPPK_INPUT.csv")
    assert len(poppk) == 6
    observations = [row for row in poppk if row["EVID"] == "0"]
    expected = sorted((subject, timepoint) for subject in ("1", "2") for timepoint in ("2.5", "2.9"))
    assert sorted((row["ID"], row["TPTNUM"]) for row in samples) == expected
    assert sorted((row["ID"], row["TPTNUM"]) for row in observations) == expected
    assert sorted((row["USUBJID"], row["PCTPTNUM"]) for row in pc) == sorted(
        (row["USUBJID"], row["TPTNUM"]) for row in samples
    )
