from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tools.run_downstream_smoke import run_downstream_smoke

from tests.test_make_downstream_adapters import write_analysis_inputs, write_csv


ROOT = Path(__file__).resolve().parents[1]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_run_downstream_smoke_executes_adapter_nca_and_poppk_contract(tmp_path: Path) -> None:
    analysis_dir = write_analysis_inputs(tmp_path)
    out_dir = tmp_path / "downstream_smoke"

    result = run_downstream_smoke(analysis_dir=analysis_dir, out_dir=out_dir)

    assert result.status == "OK"
    assert result.counts["nca_subjects"] == 1
    assert result.counts["poppk_subjects"] == 1
    assert result.files["nca_summary_csv"].exists()
    assert result.files["nonmem_control_template"].exists()
    assert result.files["nlmixr2_model_template"].exists()

    nca = read_csv(result.files["nca_summary_csv"])
    assert nca[0]["USUBJID"] == "OSP_demo-001"
    assert nca[0]["CMAX"] == "50"
    assert nca[0]["TMAX_H"] == "1"
    assert nca[0]["AUCLAST"] == "25"

    manifest = yaml.safe_load((out_dir / "DOWNSTREAM_SMOKE_MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "downstream_e2e_smoke_fixture"
    assert manifest["adapter_validation"]["status"] == "OK"
    assert "not a certified Phoenix, NONMEM, or nlmixr2 validation" in " ".join(manifest["limitations"])


def test_run_downstream_smoke_cli(tmp_path: Path) -> None:
    analysis_dir = write_analysis_inputs(tmp_path)
    out_dir = tmp_path / "downstream_smoke"

    completed = subprocess.run(
        [
            sys.executable,
            "tools/run_downstream_smoke.py",
            "--analysis-dir",
            str(analysis_dir),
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
    assert "Downstream smoke: OK" in completed.stdout
    assert (out_dir / "nca_smoke" / "NCA_SUMMARY.csv").exists()


@pytest.mark.parametrize("standalone_nca", [True, False])
def test_legacy_excluded_measurements_do_not_enter_nca_or_tool_adapters(tmp_path, standalone_nca):
    analysis = write_analysis_inputs(tmp_path)
    rows = read_csv(analysis / "ADPC.csv")
    excluded = {**rows[0], "TIME_H": "0.25", "AVAL": "999", "MDV": "1"}
    censored = {**rows[0], "TIME_H": "0.5", "AVAL": "777", "CENS": "1"}
    old = [rows[0], excluded, censored, rows[1]]
    write_csv(analysis / "ADPC.csv", old, list(dict.fromkeys(k for row in old for k in row)))
    if standalone_nca:
        nca = [{**r, "CONC": r["AVAL"], "CONC_UNIT": r["AVALU"]} for r in old]
        write_csv(analysis / "NCA_INPUT.csv", nca, list(dict.fromkeys(k for row in nca for k in row)))
    result = run_downstream_smoke(analysis_dir=analysis, out_dir=tmp_path / "downstream")
    summary = read_csv(result.files["nca_summary_csv"])[0]
    assert (summary["N_POINTS"], summary["CMAX"], summary["AUCLAST"]) == ("2", "50", "25")
    for filename, key in (("nca_r.csv", "CONC"), ("nca_phoenix.csv", "Concentration")):
        exported = read_csv(result.out_dir / "adapters" / filename)
        assert [r[key] for r in exported] == ["0", "", "", "50"]


@pytest.mark.parametrize(("unit", "scale"), [("ng/mL", 0.001), ("g/mL", 1e-12)])
def test_nca_summary_preserves_small_positive_values_in_the_reported_unit(tmp_path, unit, scale):
    analysis = write_analysis_inputs(tmp_path)
    rows = read_csv(analysis / "ADPC.csv")
    for row, time, concentration in zip(rows, ("0", "2"), (0.2, 0.4)):
        row.update(AVAL=str(concentration * scale), AVALU=unit, TIME_H=time)
    write_csv(analysis / "ADPC.csv", rows, list(rows[0]))
    result = run_downstream_smoke(analysis_dir=analysis, out_dir=tmp_path / "smoke")
    summary = read_csv(result.files["nca_summary_csv"])[0]
    assert summary["AUC_UNIT"] == f"{unit}*h"
    assert float(summary["CMAX"]) / scale == pytest.approx(0.4)
    assert float(summary["AUCLAST"]) / scale == pytest.approx(0.6)


@pytest.mark.parametrize("standalone_nca", [True, False])
def test_legacy_mixed_concentration_units_are_harmonized_before_nca(tmp_path, standalone_nca):
    analysis = write_analysis_inputs(tmp_path)
    first, second = read_csv(analysis / "ADPC.csv")
    first.update(AVAL="2", AVALU="ng/mL", TIME_H="0")
    second.update(AVAL="0.004", AVALU="ug/mL", TIME_H="1")
    final = {**second, "AVAL": "0.002", "TIME_H": "2"}
    write_csv(analysis / "ADPC.csv", [first, second, final], list(first))
    if standalone_nca:
        rows = [{**row, "CONC": row["AVAL"], "CONC_UNIT": row["AVALU"]} for row in [first, second, final]]
        write_csv(analysis / "NCA_INPUT.csv", rows, list(rows[0]))

    result = run_downstream_smoke(analysis_dir=analysis, out_dir=tmp_path / "downstream")
    summary = read_csv(result.files["nca_summary_csv"])[0]
    assert (summary["CMAX"], summary["TMAX_H"], summary["AUCLAST"], summary["AUC_UNIT"]) == ("4", "1", "6", "ng/mL*h")
    for filename, concentration, unit in (
        ("nca_r.csv", "CONC", "CONC_UNIT"), ("nca_phoenix.csv", "Concentration", "ConcentrationUnit"),
    ):
        values = read_csv(result.out_dir / "adapters" / filename)
        assert [(row[concentration], row[unit]) for row in values] == [("2", "ng/mL"), ("4", "ng/mL"), ("2", "ng/mL")]


@pytest.mark.parametrize(("standalone_nca", "unit_field"), [(True, "CONC_UNIT"), (False, "AVALU")])
def test_partially_missing_quantified_units_do_not_produce_an_nca_summary(tmp_path, standalone_nca, unit_field):
    analysis = write_analysis_inputs(tmp_path)
    rows = read_csv(analysis / "ADPC.csv")
    if standalone_nca:
        rows = [{**row, "CONC": row["AVAL"], "CONC_UNIT": row["AVALU"]} for row in rows]
    rows[1][unit_field] = ""
    write_csv(analysis / ("NCA_INPUT.csv" if standalone_nca else "ADPC.csv"), rows, list(rows[0]))

    with pytest.raises(ValueError, match=f"mix declared and missing {unit_field} units"):
        run_downstream_smoke(analysis_dir=analysis, out_dir=tmp_path / "downstream")
    assert not (tmp_path / "downstream/nca_smoke/NCA_SUMMARY.csv").exists()
