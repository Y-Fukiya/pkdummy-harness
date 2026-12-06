from __future__ import annotations

import csv
import hashlib
import math
import subprocess
import sys
from pathlib import Path

import yaml

from tools.run_workflow import run_workflow


ROOT = Path(__file__).resolve().parents[1]


def write_yaml(path: Path, obj: dict) -> None:
    path.write_text(yaml.safe_dump(obj, sort_keys=False), encoding="utf-8")


def write_sim_csv(path: Path) -> None:
    rows = [
        {"ID": "1", "time": "0", "evid": "0", "CP": "100", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "1", "evid": "0", "CP": "50", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "2", "evid": "0", "CP": "25", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
        {"ID": "1", "time": "3", "evid": "0", "CP": "12.5", "ARM": "A", "WT": "70", "AGE": "40", "SEX_CHAR": "M", "DOSE_MG": "100", "STUDYID": "OSP_test", "USUBJID": "OSP_test-001"},
    ]
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    sim_csv = tmp_path / "sim_full.csv"
    pk_yml = tmp_path / "pk.yml"
    targets_yml = tmp_path / "targets.yml"
    spec_yml = tmp_path / "spec_pk1_oral.yml"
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
            "sources": [{"id": "fixture_source", "url": "fixture://synthetic"}],
            "value_provenance": {
                "CL_abs_L_per_h_at_70kg": {
                    "source_id": "fixture_source",
                    "source_field": "pk_parsed.clearance",
                    "value_basis": "derived_from_reported",
                    "raw_value": 100.0 * 1000.0 / expected_auc,
                    "raw_unit": "L/h",
                    "normalized_value": 100.0 * 1000.0 / expected_auc,
                    "normalized_unit": "L/h",
                    "conversion": {"method": "direct", "formula": "pk_parsed.clearance.value", "assumptions": {}},
                    "role": "simulation_parameter",
                    "reviewer_status": "checked",
                    "reviewer_note": "Synthetic test fixture provenance.",
                },
                "V_abs_L_at_70kg": {
                    "source_id": "fixture_source",
                    "source_field": "pk_parsed.volume",
                    "value_basis": "derived_from_reported",
                    "raw_value": 1.0,
                    "raw_unit": "L",
                    "normalized_value": 1.0,
                    "normalized_unit": "L",
                    "conversion": {"method": "direct", "formula": "pk_parsed.volume.value", "assumptions": {}},
                    "role": "simulation_parameter",
                    "reviewer_status": "checked",
                    "reviewer_note": "Synthetic test fixture provenance.",
                },
                "t_half_h": {
                    "source_id": "fixture_source",
                    "source_field": "pk_parsed.half_life_h",
                    "value_basis": "derived_from_reported",
                    "raw_value": 1.0,
                    "raw_unit": "h",
                    "normalized_value": 1.0,
                    "normalized_unit": "h",
                    "conversion": {"method": "direct", "formula": "pk_parsed.half_life_h", "assumptions": {}},
                    "role": "check_only",
                    "reviewer_status": "checked",
                    "reviewer_note": "Synthetic test fixture provenance.",
                },
            },
            "route_inferred": "po",
            "pk_parsed": {"half_life_h": 1.0, "clearance_basis": "apparent"},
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
            "regimen": {"route": "oral", "arms": {"A": {"n": 1, "dose_mg": 100.0}}},
        },
    )
    return sim_csv, pk_yml, targets_yml, spec_yml


def test_run_workflow_creates_trace_manifest_samples_and_sdtm_like_domains(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"

    result = run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
    )

    assert result.status == "OK"
    assert result.validation_status == "OK"
    assert result.counts["clinical_sample_rows"] == 4
    assert result.counts["sdtm_like_dm_rows"] == 1
    assert result.counts["sdtm_like_vs_rows"] == 4
    assert result.counts["sdtm_like_lb_rows"] == 1
    assert result.counts["sdtm_like_ex_rows"] == 1
    assert result.counts["sdtm_like_pc_rows"] == 4
    assert result.counts["analysis_adpc_rows"] == 4
    assert result.counts["analysis_nca_rows"] == 4
    assert result.counts["analysis_poppk_rows"] == 5
    assert (out_dir / "reports" / "simulation_validation.md").exists()
    assert (out_dir / "raw" / "clinical_samples.csv").exists()
    assert (out_dir / "sdtm_like" / "PC.csv").exists()
    assert (out_dir / "analysis_inputs" / "ADPC.csv").exists()
    assert (out_dir / "analysis_inputs" / "NCA_INPUT.csv").exists()
    assert (out_dir / "analysis_inputs" / "POPPK_INPUT.csv").exists()
    assert "VALIDATE status=OK" in (out_dir / "trace.log").read_text(encoding="utf-8")
    assert "ANALYSIS_INPUTS status=OK" in (out_dir / "trace.log").read_text(encoding="utf-8")
    manifest_text = (out_dir / "MANIFEST.yml").read_text(encoding="utf-8")
    assert "&id" not in manifest_text
    assert "*id" not in manifest_text
    manifest = yaml.safe_load(manifest_text)
    assert manifest["purpose"] == "pk_fixture_post_simulation_workflow"
    assert manifest["status"] == "OK"
    assert manifest["validation"]["status"] == "OK"
    assert manifest["value_provenance_summary"]["required_fields"] == [
        "CL_abs_L_per_h_at_70kg",
        "V_abs_L_at_70kg",
        "t_half_h",
    ]
    assert manifest["value_provenance_summary"]["metadata_present_fields"] == [
        "CL_abs_L_per_h_at_70kg",
        "V_abs_L_at_70kg",
        "t_half_h",
    ]
    assert manifest["value_provenance_summary"]["source_checked_fields"] == [
        "CL_abs_L_per_h_at_70kg",
        "V_abs_L_at_70kg",
        "t_half_h",
    ]
    assert set(manifest["value_provenance_summary"]["checked_fields"]) >= set(
        manifest["value_provenance_summary"]["required_fields"]
    )


def test_run_workflow_manifest_records_output_checksums(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
    )

    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    checksums = manifest["output_checksums"]
    assert checksums["clinical_samples_csv"] == sha256_file(out_dir / "raw" / "clinical_samples.csv")
    assert checksums["adpc_csv"] == sha256_file(out_dir / "analysis_inputs" / "ADPC.csv")
    assert checksums["nca_input_csv"] == sha256_file(out_dir / "analysis_inputs" / "NCA_INPUT.csv")
    assert checksums["poppk_input_csv"] == sha256_file(out_dir / "analysis_inputs" / "POPPK_INPUT.csv")
    assert "manifest" not in checksums
    assert "trace_log" not in checksums


def test_run_workflow_reproducible_mode_stabilizes_manifest_and_trace(
    tmp_path: Path,
    monkeypatch,
) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "946684800")

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        reproducible=True,
    )
    manifest_first = (out_dir / "MANIFEST.yml").read_text(encoding="utf-8")
    trace_first = (out_dir / "trace.log").read_text(encoding="utf-8")
    out_dir.rename(tmp_path / "first-run")

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        reproducible=True,
    )

    assert (out_dir / "MANIFEST.yml").read_text(encoding="utf-8") == manifest_first
    assert (out_dir / "trace.log").read_text(encoding="utf-8") == trace_first
    manifest = yaml.safe_load(manifest_first)
    assert manifest["created_at"] == "2000-01-01T00:00:00Z"
    assert trace_first.startswith("2000-01-01T00:00:00Z START workflow")


def test_run_workflow_manifest_exposes_target_basis_and_structural_mismatch(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    expected_auc = 131.25 + 12.5 / math.log(2)
    write_yaml(
        targets_yml,
        {
            "scenario": {"dose": {"value": 100.0, "unit": "mg"}},
            "targets": {
                "auc": {
                    "value": expected_auc,
                    "unit": "ng*h/mL",
                    "summary": "geometric_mean",
                    "basis": "dose_over_cl",
                    "target_basis": "dose_over_cl_not_literature_auc",
                    "independent_literature_target": False,
                    "source_value": "CL_abs_L_per_h_at_70kg",
                    "role": "consistency_check",
                },
                "t_half": {
                    "value": 1.0,
                    "unit": "h",
                    "summary": "arithmetic_mean",
                    "role": "check_only",
                    "used_to_calibrate_cl_v": False,
                    "structural_mismatch": {
                        "acknowledged": True,
                        "reason": "one_compartment_fixture_approximation",
                    },
                },
            },
            "notes": [
                "Structured fields above are authoritative for fixture target interpretation.",
            ],
        },
    )
    write_yaml(
        pk_yml,
        {
            "route_inferred": "po",
            "pk_parsed": {"half_life_h": 1.0, "clearance_basis": "apparent"},
            "derived": {
                "CL_abs_L_per_h_at_70kg": 1.0,
                "V_abs_L_at_70kg": 100.0,
            },
        },
    )
    out_dir = tmp_path / "workflow"

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        allow_validation_failed=True,
    )

    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    metadata = manifest["target_metadata"]
    assert metadata["auc"]["basis"] == "dose_over_cl"
    assert metadata["auc"]["independent_literature_target"] is False
    assert metadata["auc"]["source_value"] == "CL_abs_L_per_h_at_70kg"
    assert metadata["auc"]["role"] == "consistency_check"
    assert metadata["t_half"]["detected_structural_mismatch"] is True
    assert metadata["t_half"]["acknowledged_structural_mismatch"] is True
    assert metadata["t_half"]["attainability_status"] == "WARN"
    assert metadata["t_half"]["relative_error"] > 0.25
    assert metadata["t_half"]["structural_mismatch_reason"] == "one_compartment_fixture_approximation"


def test_run_workflow_marks_provenance_review_gap_as_warn(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    pk = yaml.safe_load(pk_yml.read_text(encoding="utf-8"))
    pk["value_provenance"]["CL_abs_L_per_h_at_70kg"]["source_id"] = None
    pk["value_provenance"]["CL_abs_L_per_h_at_70kg"]["reviewer_status"] = "needs_source_review"
    write_yaml(pk_yml, pk)
    out_dir = tmp_path / "workflow"

    result = run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
    )

    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert result.status == "WARN"
    assert manifest["status"] == "WARN"
    assert manifest["value_provenance_summary"]["fields_needing_review"] == ["CL_abs_L_per_h_at_70kg"]


def test_run_workflow_propagates_concentration_unit_and_poppk_cmt_convention(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        pc_conc_unit="ug/mL",
        dose_cmt="10",
        observation_cmt="20",
    )

    pc = list(csv.DictReader((out_dir / "sdtm_like" / "PC.csv").open(encoding="utf-8", newline="")))
    poppk = list(csv.DictReader((out_dir / "analysis_inputs" / "POPPK_INPUT.csv").open(encoding="utf-8", newline="")))
    assert {row["PCSTRESU"] for row in pc} == {"ug/mL"}
    assert poppk[0]["CMT"] == "10"
    assert {row["CMT"] for row in poppk[1:]} == {"20"}


def test_run_workflow_can_mark_predose_observation_mdv1(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"

    run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1],
        predose_mdv1=True,
    )

    poppk = list(csv.DictReader((out_dir / "analysis_inputs" / "POPPK_INPUT.csv").open(encoding="utf-8", newline="")))
    predose = poppk[0]
    assert predose["TIME"] == "0"
    assert predose["EVID"] == "0"
    assert predose["MDV"] == "1"


def test_run_workflow_accepts_existing_domain_csvs_and_fills_pc_skeleton(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    dm_csv = tmp_path / "DM_existing.csv"
    pc_csv = tmp_path / "PC_skeleton.csv"
    with dm_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["STUDYID", "DOMAIN", "USUBJID", "CUSTOMDM"])
        writer.writeheader()
        writer.writerow({"STUDYID": "OSP_test", "DOMAIN": "DM", "USUBJID": "OSP_test-001", "CUSTOMDM": "keep"})
    with pc_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["STUDYID", "DOMAIN", "USUBJID", "PCTPTNUM", "PCSTRESN", "PCORRES"])
        writer.writeheader()
        writer.writerow({"STUDYID": "OSP_test", "DOMAIN": "PC", "USUBJID": "OSP_test-001", "PCTPTNUM": "2", "PCSTRESN": "", "PCORRES": ""})
    out_dir = tmp_path / "workflow"

    result = run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        dm_csv=dm_csv,
        pc_csv=pc_csv,
    )

    assert result.status == "OK"
    dm = list(csv.DictReader((out_dir / "sdtm_like" / "DM.csv").open(encoding="utf-8", newline="")))
    pc = list(csv.DictReader((out_dir / "sdtm_like" / "PC.csv").open(encoding="utf-8", newline="")))
    assert dm[0]["CUSTOMDM"] == "keep"
    assert pc[0]["PCSTRESN"] == "50"
    sdtm_manifest = yaml.safe_load((out_dir / "sdtm_like" / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert sdtm_manifest["domain_sources"]["DM"] == "existing_csv"
    assert sdtm_manifest["domain_sources"]["PC"] == "existing_pc_skeleton_filled"


def test_run_workflow_stops_before_sampling_on_validation_failed_by_default(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    write_yaml(targets_yml, {"targets": {"auc": {"value": 1.0, "unit": "ng*h/mL"}}})
    out_dir = tmp_path / "workflow"

    result = run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        warn_rel=0.01,
        fail_rel=0.02,
    )

    assert result.status == "FAILED"
    assert result.validation_status == "FAILED"
    assert not (out_dir / "raw" / "clinical_samples.csv").exists()
    assert "STOP validation_failed" in (out_dir / "trace.log").read_text(encoding="utf-8")


def test_run_workflow_can_continue_after_validation_failed_but_marks_warn(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    write_yaml(targets_yml, {"targets": {"auc": {"value": 1.0, "unit": "ng*h/mL"}}})
    out_dir = tmp_path / "workflow"

    result = run_workflow(
        sim_full_csv=sim_csv,
        out_dir=out_dir,
        pk_yml=pk_yml,
        targets_yml=targets_yml,
        spec_yml=spec_yml,
        times_h=[0, 1, 2, 3],
        warn_rel=0.01,
        fail_rel=0.02,
        allow_validation_failed=True,
    )

    assert result.status == "WARN"
    assert result.validation_status == "FAILED"
    assert any(warning.startswith("validation failure allowed:") for warning in result.warnings)
    assert (out_dir / "raw" / "clinical_samples.csv").exists()


def test_run_workflow_cli(tmp_path: Path) -> None:
    sim_csv, pk_yml, targets_yml, spec_yml = write_inputs(tmp_path)
    out_dir = tmp_path / "workflow"

    completed = subprocess.run(
        [
            sys.executable,
            "tools/run_workflow.py",
            "--sim-full",
            str(sim_csv),
            "--pk",
            str(pk_yml),
            "--targets",
            str(targets_yml),
            "--spec",
            str(spec_yml),
            "--times",
            "0,1,2,3",
            "--out-dir",
            str(out_dir),
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "Workflow: OK" in completed.stdout
    assert (out_dir / "MANIFEST.yml").exists()


def test_minute_input_samples_sixty_minutes_at_one_hour_through_poppk(tmp_path):
    sim_csv, pk, targets, spec = write_inputs(tmp_path)
    with sim_csv.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row.update(time=str(int(row["time"]) * 60), TIME_UNIT="min")
    rows.insert(1, {**rows[0], "time": "1", "CP": "99"})
    with sim_csv.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    out = tmp_path / "workflow"
    run_workflow(sim_full_csv=sim_csv, out_dir=out, pk_yml=pk, targets_yml=targets, spec_yml=spec,
                 times_h=[1], method="exact", allow_validation_failed=True)
    for filename, time_field, concentration in [
        ("raw/clinical_samples.csv", "TIME_H", "CP"),
        ("sdtm_like/PC.csv", "PCELTM", "PCSTRESN"),
        ("analysis_inputs/ADPC.csv", "TIME_H", "AVAL"),
        ("analysis_inputs/NCA_INPUT.csv", "TIME_H", "CONC"),
        ("analysis_inputs/POPPK_INPUT.csv", "TIME", "DV"),
    ]:
        with (out / filename).open(newline="") as handle:
            observations = [r for r in csv.DictReader(handle) if r.get("EVID", "0") == "0"]
        assert len(observations) == 1
        row = observations[0]
        assert row[time_field] == ("PT1H" if time_field == "PCELTM" else "1")
        assert float(row[concentration]) == 50
        if filename.startswith("raw/"):
            assert (row["time"], row["TIME_UNIT"]) == ("1", "h")


def test_workflow_uses_the_spec_route_for_an_unlabelled_simulation(tmp_path):
    sim, pk, targets, spec = write_inputs(tmp_path)
    with sim.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["DOSE_PHASE"] = "PREDOSE" if row["time"] == "0" else "POSTDOSE"
    with sim.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    out = tmp_path / "workflow"
    run_workflow(sim_full_csv=sim, pk_yml=pk, targets_yml=targets, spec_yml=spec, out_dir=out, times_h=[0, 0.5, 1])
    with (out / "analysis_inputs/ADPC.csv").open(encoding="utf-8") as file:
        assert [row["AVAL"] for row in csv.DictReader(file)] == ["100", "75", "50"]


def test_replay_recorded_pc_selection_for_a_legacy_cp_only_input(tmp_path):
    sim, pk, targets, spec = write_inputs(tmp_path)
    input_args = dict(sim_full_csv=sim, pk_yml=pk, targets_yml=targets, spec_yml=spec, times_h=[0, 1, 2, 3])
    for selected in (None, "CP"):
        output = tmp_path / f"original-{selected}"
        run_workflow(out_dir=output, pc_conc_col=selected, **input_args)
        stored = yaml.safe_load((output / "MANIFEST.yml").read_text(encoding="utf-8"))["settings"]["pc_conc_col"]
        sdtm = yaml.safe_load((output / "sdtm_like/MANIFEST.yml").read_text(encoding="utf-8"))
        assert stored == sdtm["settings"]["pc_conc_col"] == selected
        replay = tmp_path / f"replay-{selected}"
        run_workflow(out_dir=replay, pc_conc_col=stored, **input_args)
        assert (replay / "sdtm_like/PC.csv").read_bytes() == (output / "sdtm_like/PC.csv").read_bytes()
