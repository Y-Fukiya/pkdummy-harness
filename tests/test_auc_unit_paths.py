"""Coverage for the ug/mL (biologic) AUC unit path and long terminal sampling.

Correction to an earlier review note: no committed drug spec uses ug/mL -- every
spec (including the monoclonal antibodies) templates to ng/mL with mult=1000. So
the ug/mL branch of `_auc_multiplier_from_mg_per_l` was dead/untested code. These
tests exercise it directly and end-to-end, and add a long-half-life (days) IV
fixture so the terminal-sampling path is covered beyond the hours-scale examples.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import pytest
import yaml

from tools.run_demo_set import make_demo_sim_full
from tools.run_workflow import run_workflow
from tools.validate_simulation import (
    _auc_multiplier_from_mg_per_l,
    _auc_unit,
    compute_subject_metrics,
    read_csv_rows,
    validate_simulation,
)


def test_ug_per_ml_multiplier_and_unit() -> None:
    assert _auc_multiplier_from_mg_per_l("ug/mL") == 1.0
    assert _auc_multiplier_from_mg_per_l("mcg/mL") == 1.0
    assert _auc_multiplier_from_mg_per_l("µg/mL") == 1.0  # micro sign normalised
    assert _auc_unit("ug/mL") == "ug*h/mL"


_BIOLOGIC_SPEC = {
    "version": 0.1,
    "study": {"id": "TEST_mab", "title": "long-t1/2 mAb in ug/mL"},
    "population": {"n": 5},
    "regimen": {"route": "iv", "units": {"dose": "mg"},
                "arms": {"A": {"n": 5, "dose_mg": 100.0, "infusion_h": 1.0}}},
    # long terminal: CL/V give t1/2 ~ 9.6 days, sampled out to 28 days
    "sampling": {"t_end_h": 672.0, "dt_h": 6.0, "include_t0": True},
    "model": {"template": "pk1_iv_ode", "units": {"conc": "ug/mL", "mult": 1.0},
              "theta": {"CL": 0.012, "V": 4.0}},
    "iiv": {"eta": {"CL": 0.0, "V": 0.0}, "corr": False},
    "residual": {"type": "prop+add", "prop": 0.0, "add": 0.0},
}


def _write(tmp_path: Path, name: str, obj: dict) -> Path:
    p = tmp_path / name
    p.write_text(yaml.safe_dump(obj, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return p


def test_long_terminal_biologic_recovers_half_life(tmp_path: Path) -> None:
    spec = _write(tmp_path, "spec.yml", _BIOLOGIC_SPEC)
    sim = tmp_path / "sim.csv"
    make_demo_sim_full(spec_yml=spec, out_csv=sim,
                       variability={"iiv_cv": 0.0, "residual_cv": 0.0, "seed": 1})
    m = compute_subject_metrics(read_csv_rows(sim))[sorted(compute_subject_metrics(read_csv_rows(sim)))[0]]
    ke = 0.012 / 4.0
    assert math.isclose(m.half_life_h, math.log(2.0) / ke, rel_tol=1e-3)


def test_validate_simulation_uses_ug_per_ml_path(tmp_path: Path) -> None:
    spec = _write(tmp_path, "spec.yml", _BIOLOGIC_SPEC)
    sim = tmp_path / "sim.csv"
    make_demo_sim_full(spec_yml=spec, out_csv=sim,
                       variability={"iiv_cv": 0.0, "residual_cv": 0.0, "seed": 1})
    assert {row["CONC_UNIT"] for row in read_csv_rows(sim)} == {"ug/mL"}
    pk = _write(tmp_path, "pk.yml", {
        "route_inferred": "iv",
        "pk_parsed": {"half_life_h": math.log(2.0) / (0.012 / 4.0), "clearance_basis": "systemic"},
        "derived": {"ke_1_per_h": 0.012 / 4.0, "CL_abs_L_per_h_at_70kg": 0.012,
                    "V_abs_L_at_70kg": 4.0, "CL_systemic_L_per_h_at_70kg": 0.012},
    })
    targets = _write(tmp_path, "targets.yml", {
        "scenario": {"dose": {"value": 100.0, "unit": "mg"}},
        "targets": {"auc": {"value": 100.0 * 1.0 / 0.012, "unit": "ug*h/mL", "summary": "geometric_mean"}},
    })
    result = validate_simulation(sim, pk, targets)
    # the ug/mL path must be used: no "unsupported concentration unit" warning
    assert not any("unsupported concentration unit" in w for w in result.warnings)
    assert result.summary["auc_unit"] == "ug*h/mL"
    assert result.summary["concentration_unit"] == "ug/mL"
    assert result.status == "OK"
    # Older analytical CSVs omitted the unit even when the spec specified it.
    rows = read_csv_rows(sim)
    for row in rows:
        del row["CONC_UNIT"]
    with sim.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    legacy = validate_simulation(sim, pk, targets, spec_yml=spec)
    assert legacy == result

    # An external file may already be expressed in a different concentration unit.
    for row in rows:
        row["CONC_UNIT"] = "ng/mL"
        for name in ("CP", "DV", "IPRED", "IPRED_0PLUS"):
            if row[name] != "":
                row[name] = float(row[name]) * 1000
    with sim.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    external = validate_simulation(sim, pk, targets, spec_yml=spec)
    assert external.status == result.status
    assert external.summary["concentration_unit"] == "ng/mL"
    assert external.summary["auc0_inf_geomean"] == pytest.approx(result.summary["auc0_inf_geomean"] * 1000)

def test_analytical_generator_rejects_unit_inconsistent_with_numeric_multiplier(tmp_path: Path):
    spec = {**_BIOLOGIC_SPEC, "model": {**_BIOLOGIC_SPEC["model"], "units": {"conc": "ug/mL", "mult": 1000}}}
    path = _write(tmp_path, "spec.yml", spec)
    with pytest.raises(ValueError, match="model.units.mult=.*inconsistent"):
        make_demo_sim_full(spec_yml=path, out_csv=tmp_path / "sim.csv")
    assert not (tmp_path / "sim.csv").exists()

@pytest.mark.parametrize("legacy", [False, True])
def test_analytical_units_survive_assay_and_poppk_exports(tmp_path: Path, legacy: bool):
    spec = _write(tmp_path, "spec_pk1_iv.yml",
                  {**_BIOLOGIC_SPEC, "assay": {"lloq": {"value": 4000, "unit": "ng/mL"}}})
    sim = make_demo_sim_full(spec_yml=spec, out_csv=tmp_path / "sim.csv", n_subjects_override=1)
    if legacy:
        rows = read_csv_rows(sim)
        with sim.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[k for k in rows[0] if k != "CONC_UNIT"],
                                    extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    pk = _write(tmp_path, "pk.yml", {})
    targets = _write(tmp_path, "targets.yml", {"targets": {"t_half": {"value": math.log(2) / 0.003, "unit": "h"}}})
    dest = tmp_path / "workflow"
    result = run_workflow(sim_full_csv=sim, out_dir=dest, spec_yml=spec, pk_yml=pk, targets_yml=targets,
                          times_h=[0, 6, 672], method="exact")
    assert result.status in {"OK", "WARN"}
    pc = read_csv_rows(dest / "sdtm_like/PC.csv")
    assert all(r["PCSTRESU"] == "ug/mL" and float(r["PCLLOQ"]) == 4 for r in pc)
    assert pc[-1]["PCSTRESC"] == "<4"
    result_rows = {float(r["TIME"]): r for r in read_csv_rows(dest / "analysis_inputs/POPPK_INPUT.csv")
                   if r["EVID"] == "0"}
    assert result_rows[6]["CONC_UNIT"] == "ug/mL"
    assert float(result_rows[6]["DV"]) == pytest.approx(float(pc[1]["PCSTRESN"]))
    assert float(result_rows[672]["LIMIT"]) == 4 and result_rows[672]["CENS"] == "1"


@pytest.mark.parametrize("explicit_unit", [True, False])
def test_original_censoring_qualifier_has_its_own_unit_in_both_reports(tmp_path: Path, explicit_unit: bool):
    spec = _write(tmp_path, "spec_pk1_iv.yml", _BIOLOGIC_SPEC)
    pk = _write(tmp_path, "pk.yml", {})
    targets = _write(tmp_path, "targets.yml", {"targets": {"t_half": {"value": 1, "unit": "h"}}})
    sim = tmp_path / "sim.csv"
    rows = [{"ID": "1", "TIME_H": t, "CP": c, "DV": c, "CONC_UNIT": "ug/mL" if explicit_unit else "",
             "PCORRES": "", "PCORRESU": "", "ARM": "A"}
            for t, c in enumerate([.072, .036, .018, .009])]
    rows[-1].update(PCORRES="<9", PCORRESU="ng/mL")
    with sim.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    output = tmp_path / "workflow"
    standalone = validate_simulation(sim, pk, targets, spec_yml=spec)
    workflow = run_workflow(sim_full_csv=sim, out_dir=output, spec_yml=spec, pk_yml=pk, targets_yml=targets,
                            times_h=[0, 1, 2, 3], method="exact")
    assert standalone.status == workflow.status == "WARN"
    assert standalone.subject_metrics["1"].half_life_h is None
    pc = read_csv_rows(output / "sdtm_like/PC.csv")[-1]
    assert (pc["PCORRES"], pc["PCORRESU"], pc["PCSTRESC"], pc["PCSTRESU"]) == (
        "<9", "ng/mL", "<0.009", "ug/mL")
    nca = read_csv_rows(output / "analysis_inputs/NCA_INPUT.csv")[-1]
    assert (nca["BLQ"], nca["CONC"], nca["LLOQ"]) == ("1", "", "0.009")
