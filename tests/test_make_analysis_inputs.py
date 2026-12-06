from __future__ import annotations

import csv
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tools.make_analysis_inputs import make_analysis_inputs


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


def write_sdtm_like(tmp_path: Path) -> Path:
    sdtm = tmp_path / "sdtm_like"
    write_csv(
        sdtm / "DM.csv",
        [
            {
                "STUDYID": "OSP_test",
                "DOMAIN": "DM",
                "USUBJID": "OSP_test-001",
                "SUBJID": "1",
                "ARM": "A",
                "ACTARM": "A",
                "AGE": "40",
                "SEX": "M",
            }
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "SUBJID", "ARM", "ACTARM", "AGE", "SEX"],
    )
    write_csv(
        sdtm / "VS.csv",
        [
            {"STUDYID": "OSP_test", "DOMAIN": "VS", "USUBJID": "OSP_test-001", "VSTESTCD": "HEIGHT", "VSSTRESN": "180", "VSSTRESU": "cm"},
            {"STUDYID": "OSP_test", "DOMAIN": "VS", "USUBJID": "OSP_test-001", "VSTESTCD": "WEIGHT", "VSSTRESN": "70", "VSSTRESU": "kg"},
            {"STUDYID": "OSP_test", "DOMAIN": "VS", "USUBJID": "OSP_test-001", "VSTESTCD": "BMI", "VSSTRESN": "21.6", "VSSTRESU": "kg/m2"},
            {"STUDYID": "OSP_test", "DOMAIN": "VS", "USUBJID": "OSP_test-001", "VSTESTCD": "BSA", "VSSTRESN": "1.87", "VSSTRESU": "m2"},
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "VSTESTCD", "VSSTRESN", "VSSTRESU"],
    )
    write_csv(
        sdtm / "LB.csv",
        [
            {"STUDYID": "OSP_test", "DOMAIN": "LB", "USUBJID": "OSP_test-001", "LBTESTCD": "CREAT", "LBSTRESN": "0.9", "LBSTRESU": "mg/dL"}
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "LBTESTCD", "LBSTRESN", "LBSTRESU"],
    )
    write_csv(
        sdtm / "EX.csv",
        [
            {
                "STUDYID": "OSP_test",
                "DOMAIN": "EX",
                "USUBJID": "OSP_test-001",
                "EXSEQ": "1",
                "EXTRT": "TEST DRUG",
                "EXDOSE": "100",
                "EXDOSU": "mg",
                "EXROUTE": "ORAL",
                "EXSTDTC": "2026-01-01T08:00:00",
            }
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "EXSEQ", "EXTRT", "EXDOSE", "EXDOSU", "EXROUTE", "EXSTDTC"],
    )
    write_csv(
        sdtm / "PC.csv",
        [
            {
                "STUDYID": "OSP_test",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-001",
                "PCSEQ": "1",
                "PCSTRESN": "0",
                "PCSTRESU": "ng/mL",
                "PCTPT": "Pre-dose",
                "PCTPTNUM": "1",
                "PCELTM": "PT0H",
            },
            {
                "STUDYID": "OSP_test",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-001",
                "PCSEQ": "2",
                "PCSTRESN": "50",
                "PCSTRESU": "ng/mL",
                "PCTPT": "1 h",
                "PCTPTNUM": "2",
                "PCELTM": "PT1H",
            },
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "PCSEQ", "PCSTRESN", "PCSTRESU", "PCTPT", "PCTPTNUM", "PCELTM"],
    )
    return sdtm


def test_make_analysis_inputs_creates_adpc_nca_and_poppk_smoke_inputs(tmp_path: Path) -> None:
    sdtm = write_sdtm_like(tmp_path)
    out_dir = tmp_path / "analysis_inputs"

    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=out_dir)

    assert result.status == "OK"
    assert result.counts["adpc_rows"] == 2
    assert result.counts["nca_rows"] == 2
    assert result.counts["poppk_rows"] == 3
    assert result.warnings == []

    adpc = read_csv(out_dir / "ADPC.csv")
    assert adpc[1]["PARAMCD"] == "CONC"
    assert adpc[1]["AVAL"] == "50"
    assert adpc[1]["WT"] == "70"
    assert adpc[1]["CREAT_MG_DL"] == "0.9"

    nca = read_csv(out_dir / "NCA_INPUT.csv")
    assert nca[1]["TIME_H"] == "1"
    assert nca[1]["CONC"] == "50"
    assert nca[1]["DOSE_MG"] == "100"

    poppk = read_csv(out_dir / "POPPK_INPUT.csv")
    assert poppk[0]["EVID"] == "0"
    assert poppk[1]["AMT"] == "100"
    assert poppk[1]["EVID"] == "1"
    assert poppk[2]["DV"] == "50"

    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "analysis_input_smoke_test_fixture"
    assert manifest["status"] == "OK"
    assert manifest["counts"] == result.counts


def test_make_analysis_inputs_allows_poppk_cmt_convention_override(tmp_path: Path) -> None:
    sdtm = write_sdtm_like(tmp_path)
    out_dir = tmp_path / "analysis_inputs"

    make_analysis_inputs(
        sdtm_like_dir=sdtm,
        out_dir=out_dir,
        dose_cmt="10",
        observation_cmt="20",
    )

    poppk = read_csv(out_dir / "POPPK_INPUT.csv")
    assert {row["CMT"] for row in poppk if row["EVID"] == "1"} == {"10"}
    assert {row["CMT"] for row in poppk if row["EVID"] == "0"} == {"20"}


def test_make_analysis_inputs_sets_poppk_rate_for_iv_infusion(tmp_path: Path) -> None:
    sdtm = write_sdtm_like(tmp_path)
    ex_path = sdtm / "EX.csv"
    ex_rows = read_csv(ex_path)
    for row in ex_rows:
        row["EXROUTE"] = "INTRAVENOUS"
        row["EXINFH"] = "2"
    write_csv(
        ex_path,
        ex_rows,
        ["STUDYID", "DOMAIN", "USUBJID", "EXSEQ", "EXTRT", "EXDOSE", "EXDOSU", "EXROUTE", "EXINFH", "EXSTDTC"],
    )
    out_dir = tmp_path / "analysis_inputs"

    make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=out_dir)

    poppk = read_csv(out_dir / "POPPK_INPUT.csv")
    assert {row["RATE"] for row in poppk if row["EVID"] == "1"} == {"50"}
    assert {row["RATE"] for row in poppk if row["EVID"] == "0"} == {"0"}


def test_make_analysis_inputs_carries_blq_flags_to_poppk(tmp_path: Path) -> None:
    sdtm = write_sdtm_like(tmp_path)
    pc_path = sdtm / "PC.csv"
    pc_rows = read_csv(pc_path)
    pc_rows[0]["PCLLOQ"] = "10"
    pc_rows[0]["PCSTAT"] = "BLQ"
    pc_rows[0]["PCBLFL"] = "Y"
    write_csv(
        pc_path,
        pc_rows,
        ["STUDYID", "DOMAIN", "USUBJID", "PCSEQ", "PCSTRESN", "PCSTRESU", "PCTPT", "PCTPTNUM", "PCELTM", "PCLLOQ", "PCSTAT", "PCBLFL"],
    )
    out_dir = tmp_path / "analysis_inputs"

    make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=out_dir)

    adpc = read_csv(out_dir / "ADPC.csv")
    assert adpc[0]["BLQ"] == "1"
    assert adpc[0]["LLOQ"] == "10"

    poppk = read_csv(out_dir / "POPPK_INPUT.csv")
    predose = poppk[0]
    assert predose["EVID"] == "0"
    assert predose["BLQ"] == "1"
    assert predose["CENS"] == "1"
    assert predose["LLOQ"] == "10"
    assert predose["LIMIT"] == "10"
    assert predose["MDV"] == "1"


def test_make_analysis_inputs_cli(tmp_path: Path) -> None:
    sdtm = write_sdtm_like(tmp_path)
    out_dir = tmp_path / "analysis_inputs"

    completed = subprocess.run(
        [
            sys.executable,
            "tools/make_analysis_inputs.py",
            "--sdtm-like-dir",
            str(sdtm),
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
    assert "Analysis input smoke fixtures written: OK" in completed.stdout
    assert (out_dir / "ADPC.csv").exists()
    assert (out_dir / "NCA_INPUT.csv").exists()
    assert (out_dir / "POPPK_INPUT.csv").exists()


def test_pc_original_units_cannot_be_used_as_standard_units(tmp_path):
    sdtm = write_sdtm_like(tmp_path)
    pc_path = sdtm / "PC.csv"
    pc = read_csv(pc_path)
    pc[1].update(PCORRES="0.204", PCORRESU="mg/L", PCSTRESN="", PCSTRESC="", PCLLOQ="50")
    fields = list(pc[1])
    write_csv(pc_path, pc, fields)
    with pytest.raises(ValueError, match="Cannot use PCORRES"):
        make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "invalid")
    pc[1]["PCSTRESC"] = "204"
    write_csv(pc_path, pc, fields)
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "valid")
    row = read_csv(result.files["ADPC"])[1]
    assert (row["AVAL"], row["AVALU"], row["BLQ"]) == ("204", "ng/mL", "0")
    assert row["NOMTIME_H"] == row["TIME_H"] == "1"  # Older PC has no schedule column.


@pytest.mark.parametrize("original_unit", ["ug/mL", "μg/mL", "mcg/mL", "mg/L"])
def test_original_numeric_value_can_supply_an_equivalent_standard_unit(tmp_path, original_unit):
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    pc[1].update(PCORRES="0.009", PCORRESU=original_unit, PCSTRESU="µg/mL", PCSTRESN="")
    write_csv(path, pc, list(pc[1]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    adpc = read_csv(result.files["ADPC"])[1]
    assert (adpc["AVAL"], adpc["AVALU"], adpc["MDV"]) == ("0.009", "µg/mL", "0")
    nca = read_csv(result.files["NCA_INPUT"])[1]
    assert (nca["CONC"], nca["CONC_UNIT"], nca["MDV"]) == ("9", "ng/mL", "0")


def test_unmarked_missing_concentration_and_measured_zero_in_each_analysis_input(tmp_path):
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    pc[0]["PCSTRESN"] = "0"
    pc[1]["PCSTRESN"] = ""
    pc[1].update(CP="888", IPRED="999")
    write_csv(path, pc, list(pc[1]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    assert result.status == "WARN" and any("1/2" in warning for warning in result.warnings)
    for dataset, field in [("ADPC", "AVAL"), ("NCA_INPUT", "CONC"), ("POPPK_INPUT", "DV")]:
        observations = [r for r in read_csv(result.files[dataset]) if r.get("EVID", "0") == "0"]
        assert [(r[field], r["MDV"], r["BLQ"]) for r in observations] == [("0", "0", "0"), ("", "1", "0")]


@pytest.mark.parametrize(("column", "expected"), [("IPRED", "9"), ("CP", "8")])
def test_legacy_pc_without_measurement_columns_uses_model_value(tmp_path, column, expected):
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    for row in pc:
        del row["PCSTRESN"]
        row["IPRED"] = "9"
        row[column] = expected
    write_csv(path, pc, list(pc[0]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    assert [(r["AVAL"], r["MDV"]) for r in read_csv(result.files["ADPC"])] == [(expected, "0")] * 2


def test_r_cmax_excludes_prediction_when_measured_pc_result_is_blank(tmp_path):
    rscript = shutil.which("Rscript")
    if rscript is None or subprocess.run(
        [rscript, "--vanilla", "-e", "quit(status=!requireNamespace('ggplot2', quietly=TRUE))"],
        capture_output=True,
    ).returncode:
        pytest.skip("Rscript with ggplot2 is required")
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    pc.append({**pc[1], "PCSEQ": "3", "PCTPTNUM": "3", "PCTPT": "8 min", "PCELTM": "PT8M",
               "PCORRES": "", "PCSTRESC": "", "PCSTRESN": "", "DV": "", "IPRED": "999"})
    write_csv(path, pc, list(pc[-1]))
    analysis = tmp_path / "analysis"
    make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=analysis)
    output = tmp_path / "nca"
    subprocess.run([rscript, "--vanilla", str(ROOT / "tools/make_adnca.R"),
                    "--analysis-dir", str(analysis), "--out-dir", str(output)], check=True)
    subject, = read_csv(output / "ADNCA_WIDE.csv")
    assert (subject["CMAX"], subject["TMAX"], subject["N_OBS"]) == ("50", "1", "2")


def test_not_done_status_alias_overrides_stale_censoring_indicator(tmp_path):
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    pc[1].update(PCSTAT=" ", pcstat=" not done ", PCORRES="204", PCLLOQ="3", CENS="1")
    write_csv(path, pc, list(pc[1]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    for dataset in ("ADPC", "NCA_INPUT"):
        r = read_csv(result.files[dataset])[1]
        assert (r["PCSTAT"], r["MDV"], r["BLQ"]) == ("NOT DONE", "1", "0")
    obs = [r for r in read_csv(result.files["POPPK_INPUT"]) if r["EVID"] == "0"][1]
    assert (obs["DV"], obs["MDV"], obs["CENS"]) == ("", "1", "0")
    write_csv(path, pc[1:], list(pc[1]))
    with pytest.raises(ValueError, match="no usable concentration values"):
        make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "uncollected")


def test_external_analysis_normalizes_mixed_results_limits_and_predictions(tmp_path):
    sdtm = write_sdtm_like(tmp_path)
    pc = read_csv(sdtm / "PC.csv")
    pc[0].update(PCSTRESN="7", IPRED_0PLUS="8")
    pc[1].update(PCSTRESN="0.007", PCSTRESU="µg/mL", IPRED_0PLUS="0.008")
    third = {**pc[1], "PCSTRESN": "", "PCSTRESC": "BLQ", "PCORRES": "<5e-6", "PCORRESU": "mg/mL"}
    write_csv(sdtm / "PC.csv", [*pc, third], list(third))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    adpc = read_csv(result.files["ADPC"])
    assert [(r["AVAL"], r["AVALU"], r["LLOQ"]) for r in adpc] == [
        ("7", "ng/mL", ""), ("0.007", "µg/mL", ""), ("", "µg/mL", "0.005")]
    for file, result_key in (("NCA_INPUT", "CONC"), ("POPPK_INPUT", "DV")):
        obs = [r for r in read_csv(result.files[file]) if r.get("EVID", "0") == "0"]
        assert [r[result_key] for r in obs] == ["7", "7", ""]
        assert {r["CONC_UNIT"] for r in obs} == {"ng/mL"}
        assert {r["IPRED_0PLUS"] for r in obs} == {"8"}
        assert obs[-1]["LLOQ"] == "5"
    assert (obs[-1]["CENS"], obs[-1]["LIMIT"], obs[-1]["MDV"]) == ("1", "5", "1")
    third["PCLLOQ"] = "0.5"
    write_csv(sdtm / "PC.csv", [third], list(third))
    with pytest.raises(ValueError, match="disagrees"):
        make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "conflict")


@pytest.mark.parametrize("unit", ["", "mg/kg", "IU"])
def test_analysis_rejects_external_dose_without_an_absolute_mass_unit(tmp_path, unit):
    sdtm = write_sdtm_like(tmp_path)
    ex = read_csv(sdtm / "EX.csv")[0]
    ex.update(EXDOSU=unit)
    write_csv(sdtm / "EX.csv", [ex], list(ex))
    with pytest.raises(ValueError, match="EXDOSU"):
        make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")


def test_dates_only_iv_doses_share_the_collection_clock_and_preserve_event_order(tmp_path):
    sdtm = write_sdtm_like(tmp_path)
    ex = read_csv(sdtm / "EX.csv")[0]
    first = {**ex, "EXDOSE": "1000", "EXDOSU": "µg", "EXROUTE": "IV INFUSION",
             "EXSTDTC": "2026-01-01T08:30:00+01:00", "EXENDTC": "2026-01-01T07:45:00Z"}
    second = {**first, "EXSEQ": "2", "EXDOSE": "0.002", "EXDOSU": "g", "EXROUTE": "IV",
              "EXSTDTC": "2026-01-02T08:30:00+01:00", "EXENDTC": "2026-01-02T09:00:00+01:00"}
    write_csv(sdtm / "EX.csv", [second, first], list(second))
    pc = read_csv(sdtm / "PC.csv")
    pc[0].update(PCDTC="2026-01-01T07:15:00Z", TIME_H="0.25")
    pc[1].update(PCDTC="2026-01-02T09:00:00+01:00", TIME_H="25")
    write_csv(sdtm / "PC.csv", pc, list(pc[0]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    nca = read_csv(result.files["NCA_INPUT"])
    assert [(row["DOSE_MG"], row["DOSE_UNIT"]) for row in nca] == [("1", "mg"), ("2", "mg")]
    pop = read_csv(result.files["POPPK_INPUT"])
    assert [(r["EVID"], r["TIME"], r["AMT"], r["RATE"]) for r in pop] == [
        ("0", "0.25", "0", "0"), ("1", "0.5", "1", "4"), ("1", "24.5", "2", "4"), ("0", "25", "0", "0")]
    assert read_csv(sdtm / "EX.csv") == [second, first]
    for delta in ({"EXINFH": "2"}, {"EXENDTC": "2026-01-01T06:45:00Z"}, {"EXINFH": "nan"}):
        changed = {**first, **delta}
        write_csv(sdtm / "EX.csv", [changed], list(changed))
        with pytest.raises(ValueError, match="EXINFH|precedes"):
            make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "invalid")
    write_csv(sdtm / "EX.csv", [first], list(first))
    pc[0]["TIME_H"] = "1"
    write_csv(sdtm / "PC.csv", pc, list(pc[0]))
    with pytest.raises(ValueError, match="study start"):
        make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "inconsistent-clock")


@pytest.mark.parametrize(("pre_phase", "post_phase"), [("PREDOSE", "POSTDOSE"), ("", ""), ("Pre-dose", "Postdose")])
def test_fractional_hour_predose_uses_the_previous_amount_at_the_recorded_time(tmp_path, pre_phase, post_phase):
    sdtm = write_sdtm_like(tmp_path)
    ex = read_csv(sdtm / "EX.csv")[0]
    hours = "0.3333333333333333"
    first = {**ex, "EXDOSE": "1", "EXTIME_H": "0"}
    second = {**ex, "EXSEQ": "2", "EXDOSE": "2", "EXTIME_H": hours, "EXSTDTC": "2026-01-01T08:20:00"}
    write_csv(sdtm / "EX.csv", [second, first], list(first))
    pc = read_csv(sdtm / "PC.csv")[0]
    pre = {**pc, "PCELTM": "", "TIME_H": hours, "DOSE_PHASE": pre_phase}
    post = {**pre, "PCTPT": "Post-dose", "DOSE_PHASE": post_phase}
    write_csv(sdtm / "PC.csv", [pre, post], list(pre))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    nca = read_csv(result.files["NCA_INPUT"])
    assert [(r["TIME_H"], r["DOSE_MG"]) for r in nca] == [(hours, "1"), (hours, "2")]
    events = read_csv(result.files["POPPK_INPUT"])
    assert [(r["DOSE_PHASE"], r["TIME"], r["DOSE_MG"]) for r in events[1:]] == [
        (pre_phase, hours, "1"), ("DOSE", hours, "2"), (post_phase, hours, "2")]


@pytest.mark.parametrize(("label", "expected"), [("Pre-dose", ["0", "1"]), ("Post-dose", ["1", "0"]), ("0 h", ["1", "0"])])
def test_single_subject_tie_depends_on_its_label_and_not_other_subjects(tmp_path, label, expected):
    sdtm = write_sdtm_like(tmp_path)
    pc = read_csv(sdtm / "PC.csv")[0]
    pc.update(TIME_H="0", PCTPT=label, PCDTC="2026-01-01T08:00:00")
    write_csv(sdtm / "PC.csv", [pc], list(pc))
    ex = read_csv(sdtm / "EX.csv")[0]
    ex.update(EXROUTE="INTRAVENOUS")
    write_csv(sdtm / "EX.csv", [ex], list(ex))
    for other in (False, True):
        if other:
            other_pc = {**pc, "USUBJID": "B"}
            write_csv(sdtm / "PC.csv", [pc, other_pc], list(pc))
            other_dose = {**ex, "USUBJID": "B"}
            write_csv(sdtm / "EX.csv", [ex, other_dose, {**other_dose, "EXSEQ": "2", "EXSTDTC": "2026-01-01T09:00:00"}], list(ex))
        result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / str(other))
        assert [r["EVID"] for r in read_csv(result.files["POPPK_INPUT"]) if r["USUBJID"] == pc["USUBJID"]] == expected


@pytest.mark.parametrize(("dv", "aval", "mdv", "blq"), [
    ("9", "", "1", "1"), ("10", "0.01", "0", "0"), ("12", "0.012", "0", "0"),
    ("", "", "1", "0"),
])
def test_external_dv_and_standard_lloq_use_their_respective_units(tmp_path, dv, aval, mdv, blq):
    sdtm = write_sdtm_like(tmp_path)
    path = sdtm / "PC.csv"
    pc = read_csv(path)
    pc[0]["PCSTRESU"] = "µg/mL"
    pc[1].update(PCSTRESN="", PCSTRESU="µg/mL", PCORRES="", PCORRESU="ng/mL",
                 DV=dv, DV_UNIT="ng/mL", PCLLOQ="0.010", IPRED="999")
    write_csv(path, pc, list(pc[1]))
    result = make_analysis_inputs(sdtm_like_dir=sdtm, out_dir=tmp_path / "analysis")
    adpc = read_csv(result.files["ADPC"])[1]
    assert (adpc["AVAL"], adpc["AVALU"], adpc["MDV"], adpc["BLQ"], adpc["LLOQ"]) == (aval, "µg/mL", mdv, blq, "0.01")
    nca = read_csv(result.files["NCA_INPUT"])[1]
    assert (nca["CONC"], nca["CONC_UNIT"], nca["BLQ"]) == (aval, "µg/mL", blq)
    pop = next(row for row in read_csv(result.files["POPPK_INPUT"]) if row["EVID"] == "0" and row["TIME"] == "1")
    assert (pop["DV"], pop["CONC_UNIT"], pop["MDV"], pop["CENS"], pop["LIMIT"]) == (aval, "µg/mL", mdv, blq, "0.01")
