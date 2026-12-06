import csv
import math
from collections import Counter
from pathlib import Path

import pytest
import yaml

from tools.make_sdtm_like_domains import _pc_result
from tools.run_downstream_smoke import run_downstream_smoke
from tools.run_harness import run_harness
from tools.validate_harness_config import validate_harness_config


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "harness_examples/demo_aciclovir_blq.yml"


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_source_referenced_blq_scenario(tmp_path):
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    cfg["drugs_dir"] = str(ROOT / "drugs")
    cfg["out_dir"] = str(tmp_path / "run")
    config = tmp_path / "blq.yml"
    config.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    assert not validate_harness_config(cfg)
    run_harness(config)
    run = tmp_path / "run/aciclovir"
    wf = run / "workflow"
    spec_name = "spec_pk1_oral.yml"
    spec = yaml.safe_load((run / "inputs" / spec_name).read_text(encoding="utf-8"))
    original = yaml.safe_load((ROOT / "drugs/aciclovir" / spec_name).read_text(encoding="utf-8"))
    assert spec.pop("assay") == cfg["assays"]["aciclovir"]
    assert spec == original

    clinical = read_rows(wf / "raw/clinical_samples.csv")
    pc = read_rows(wf / "sdtm_like/PC.csv")
    adpc = read_rows(wf / "analysis_inputs/ADPC.csv")
    nca = read_rows(wf / "analysis_inputs/NCA_INPUT.csv")
    poppk = read_rows(wf / "analysis_inputs/POPPK_INPUT.csv")
    observed = {(r["USUBJID"], r["TPTNUM"]): r for r in poppk if r["EVID"] == "0"}
    assert len(clinical) == len(pc) == len(adpc) == len(nca) == len(observed) == 21
    assert len(poppk) == 24
    blq_times = Counter()
    for raw, record, analysis, nca_row in zip(clinical, pc, adpc, nca):
        key = (raw["USUBJID"], raw["TPTNUM"])
        assert key == (record["USUBJID"], record["PCTPTNUM"])
        assert key == (analysis["USUBJID"], analysis["TPTNUM"]) == (nca_row["USUBJID"], nca_row["TPTNUM"])
        pop = observed[key]
        assert record["PCLLOQ"] == analysis["LLOQ"] == nca_row["LLOQ"] == pop["LIMIT"] == "50"
        assert record["PCBLFL"] == ("Y" if raw["TPT"] == "Pre-dose" else "")
        assert record["PCSTAT"] == record["PCREASND"] == ""
        assert record["PCSTRESC"] == record["PCORRES"]
        if float(raw["DV"]) < 50:
            blq_times[raw["TPT"]] += 1
            assert record["PCORRES"] == "<50"
            assert record["PCSTRESN"] == analysis["AVAL"] == nca_row["CONC"] == pop["DV"] == ""
            assert analysis["BLQ"] == nca_row["BLQ"] == pop["CENS"] == pop["MDV"] == nca_row["MDV"] == "1"
        else:
            assert record["PCBLFL"] == ""
            assert float(nca_row["CONC"]) == pytest.approx(float(raw["DV"]))
            assert pop["CENS"] == pop["MDV"] == "0"
    assert blq_times == {"Pre-dose": 3, "8 h": 2, "12 h": 3, "24 h": 3}

    smoke = run_downstream_smoke(analysis_dir=wf / "analysis_inputs", out_dir=tmp_path / "downstream")
    assert [int(r["N_POINTS"]) for r in read_rows(smoke.files["nca_summary_csv"])] == [3, 4, 3]


def test_threshold_is_strict_and_has_concentration_units():
    assert _pc_result(50.0, "ng/mL", (50.0, "ng/mL"))["PCSTRESN"] == "50"
    assert _pc_result(0.05, "µg/mL", (50.0, "ng/mL"))["PCSTRESN"] == "0.05"
    assert _pc_result(0.025, "µg/mL", (50.0, "ng/mL"))["PCORRES"] == "<0.05"
    with pytest.raises(ValueError, match="Unsupported concentration unit"):
        _pc_result(0.1, "µg/mL", (50.0, "IU/mL"))


def test_equal_decimal_assay_limits_preserve_strict_boundary_after_unit_conversion():
    limits = [(9, "ng/mL"), (0.009, "µg/mL")]
    for limit in limits:
        assert _pc_result(0.009, "µg/mL", limit)["PCSTRESN"] == "0.009"
        just_below = math.nextafter(0.009, 0)
        assert _pc_result(just_below, "µg/mL", limit)["PCORRES"] == "<0.009"


@pytest.mark.parametrize("sample_limit", [0.005, 0.02])
def test_sample_limit_from_qualifier_takes_precedence_over_assay_default(sample_limit):
    qualifier = {"PCORRES": f"<{sample_limit}"}
    spec_limit = (0.009, "µg/mL")
    for sample in (qualifier, {**qualifier, "PCLLOQ": sample_limit}):
        result = _pc_result(None, "µg/mL", spec_limit, sample=sample)
        assert float(result["PCLLOQ"]) == sample_limit
        assert result["PCORRES"] == qualifier["PCORRES"]
    with pytest.raises(ValueError, match="disagrees"):
        _pc_result(None, "µg/mL", spec_limit, sample={**qualifier, "PCLLOQ": 0.009})
    assert _pc_result(0.007, "µg/mL", spec_limit)["PCORRES"] == "<0.009"


def test_unused_legacy_zero_does_not_mask_a_sample_limit():
    from tools.validate_simulation import compute_subject_metrics

    rows = [{"ID": "1", "time": t, "CP": 64 * 0.5**t, "PCLLOQ": 12} for t in range(8)]
    expected = compute_subject_metrics(rows)["1"]
    assert expected.tlast_h == 2 and expected.auc0_inf is None and expected.half_life_h is None
    for row in rows:
        row["LLOQ"] = "0.00E+00"
    assert compute_subject_metrics(rows)["1"] == expected
    assert _pc_result(8, "ng/mL", None, sample=rows[3])["PCORRES"] == "<12"


@pytest.mark.parametrize("flags", [
    {"CENS": " ", "cens": "1"}, {"BLQ": "0", "blq": "Y"}, {"PCSTAT": " ", "pcstat": "BLQ"},
    {"PCSTRESC": " ", "pcstresc": "<1"}, {"PCORRES": " ", "pcorres": "BQL"},
])
def test_merged_column_does_not_mask_an_explicit_censoring_flag(flags):
    from tools.validate_simulation import compute_subject_metrics

    rows = [{"ID": 1, "TIME": t, "CP": c} for t, c in enumerate([8, 4, 2, 1])]
    assert compute_subject_metrics(rows)["1"].half_life_h == pytest.approx(1)
    rows[-1].update(flags)
    assert compute_subject_metrics(rows)["1"].half_life_h is None
    result = _pc_result(1, "ng/mL", None, sample=rows[-1])
    assert result["PCSTRESN"] == "" and result["PCSTAT"] == ""


@pytest.mark.parametrize(("extra", "error"), [
    ({"PCORRESU": "IU/mL"}, "Unsupported concentration unit"),
    ({"pcorresu": "mg/mL"}, "Conflicting PCORRESU units"),
    ({"pcorres": "<10"}, "disagrees"),
    ({"PCLLOQ": ".008"}, "disagrees"),
    ({"DV_UNIT": "ng/mL"}, "Mixed concentration units"),
])
def test_original_qualifier_does_not_hide_invalid_units_or_conflicting_limits(extra, error):
    from tools.validate_simulation import compute_subject_metrics

    row = {"ID": "01", "TIME": 1, "CP": ".009", "CONC_UNIT": "ug/mL",
           "PCORRES": "<9", "PCORRESU": "ng/mL", **extra}
    with pytest.raises(ValueError, match=error):
        compute_subject_metrics([row])


@pytest.mark.parametrize(("limits", "error"), [
    ({"PCLLOQ": 0}, "finite positive"), ({"LLOQ": -1}, "finite positive"),
    ({"PCLLOQ": "NaN"}, "finite positive"), ({"LLOQ": "inf"}, "finite positive"),
    ({"LLOQ": 2, "PCLLOQ": 3}, "Conflicting PC"),
    ({"PCLLOQ": 2, "LIMIT": 3, "CENS": 1}, "Conflicting PC"),
    ({"PCLLOQ": 2, "PCORRES": "<3"}, "disagrees"),
])
def test_validation_and_pc_export_reject_invalid_sample_limits(limits, error):
    from tools.assay import pc_limit
    from tools.validate_simulation import compute_subject_metrics

    row = {"ID": "1", "time": 1, "CP": 5, **limits}
    with pytest.raises(ValueError, match=error):
        compute_subject_metrics([row])
    with pytest.raises(ValueError, match=error):
        _pc_result(5, "ng/mL", None, sample=row)
    with pytest.raises(ValueError, match=error):
        pc_limit(row, "ng/mL")


def test_assay_override_rejects_wrong_drug_or_unit():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    cfg["drugs"] = ["alprazolam"]
    cfg["assays"]["aciclovir"]["lloq"]["unit"] = "µg/mL"
    issues = validate_harness_config(cfg)
    assert any("selected drug" in issue for issue in issues)
    assert any("lloq.unit" in issue for issue in issues)


def test_quantified_baseline_and_character_censoring_are_independent():
    from tools.make_analysis_inputs import _pc_blq
    from tools.validate_simulation import compute_subject_metrics

    # A baseline at the limit is a quantified result even with PCBLFL=Y.
    assert _pc_blq({"PCBLFL": "Y", "PCSTRESN": "50", "PCLLOQ": "50"}) == "0"
    for field in ("PCORRES", "PCSTRESC"):
        assert _pc_blq({field: "<50", "PCBLFL": "", "PCLLOQ": "50"}) == "1"
    assert _pc_blq({"PCSTAT": "BLQ"}) == "1"  # Historical export.
    assert _pc_blq({"PCSTAT": "NOT DONE", "PCLLOQ": "50"}) == "0"

    rows = [{"ID": "1", "time": i, "IPRED": 64 / 2**i} for i in range(6)]
    reference = compute_subject_metrics(rows)["1"]
    rows[0]["PCBLFL"] = "Y"
    assert compute_subject_metrics(rows)["1"] == reference
    rows[-1]["PCSTRESC"] = "<4"
    assert compute_subject_metrics(rows)["1"].tlast_h == 4


def test_last_measured_pre_first_dose_per_analyte():
    from datetime import datetime
    from tools.make_sdtm_like_domains import _flag_pc_baseline

    records = [
        {"PCTESTCD": "P", "TIME_H": "-2", "PCSTRESN": "3"},
        {"PCTESTCD": "P", "TIME_H": "-1", "PCSTRESN": "4"},
        {"PCTESTCD": "P", "TIME_H": "0", "PCSTAT": "NOT DONE", "DOSE_PHASE": "PREDOSE"},
        {"PCTESTCD": "P", "TIME_H": "0", "PCSTRESN": "7", "DOSE_PHASE": "POSTDOSE"},
        {"PCTESTCD": "M", "TIME_H": "0", "PCSTRESC": "<2", "DOSE_PHASE": "PREDOSE"},
        {"PCTESTCD": "M", "TIME_H": "24", "PCSTRESC": "<2", "DOSE_PHASE": "PREDOSE"},
    ]
    for row in records:
        row["USUBJID"] = "S"
    _flag_pc_baseline(records, [{"USUBJID": "S", "EXTIME_H": "0"}, {"USUBJID": "S", "EXTIME_H": "24"}],
                      datetime(2026, 1, 1, 8))
    assert [r["PCBLFL"] for r in records] == ["", "Y", "", "", "Y", ""]


def test_baseline_compares_timezone_aware_datetimes_with_a_naive_study_origin():
    from datetime import datetime
    from tools.make_sdtm_like_domains import _flag_pc_baseline

    pc = [
        {"USUBJID": "S", "PCDTC": "2026-01-01T16:59:00+09:00", "PCSTRESN": "5"},
        {"USUBJID": "S", "PCDTC": "2026-01-01T17:01:00+09:00", "PCSTRESN": "6"},
    ]
    _flag_pc_baseline(pc, [{"USUBJID": "S", "EXSTDTC": "2026-01-01T08:00:00Z"}], datetime(2026, 1, 1))
    assert [r["PCBLFL"] for r in pc] == ["Y", ""]


@pytest.mark.parametrize(("dv", "limits", "expected", "blq"), [
    ("20", {"PCLLOQ": ".010"}, "0.02", "0"),
    ("20", {"LLOQ": "10"}, "0.02", "0"),
    ("20", {"LLOQ": "10", "PCLLOQ": ".010"}, "0.02", "0"),
    ("10", {"LLOQ": "10", "PCLLOQ": ".010"}, "0.01", "0"),
    ("9", {"LLOQ": "10", "PCLLOQ": ".010"}, "", "1"),
    ("", {"CENS": "1", "LIMIT": "10", "PCLLOQ": ".010"}, "", "1"),
    ("", {"PCMDV": "1", "LLOQ": "10", "PCLLOQ": ".010"}, "", "0"),
    ("", {"LLOQ": "10", "PCLLOQ": ".010"}, "", "0"),
])
def test_legacy_limit_follows_the_selected_measurement_in_clinical_and_external_pc(dv, limits, expected, blq):
    from tools.make_analysis_inputs import _pc_observation

    row = {"DV": dv, "DV_UNIT": "ng/mL", "PCSTRESN": "", "PCSTRESU": "µg/mL", "IPRED": "777", **limits}
    pc = _pc_result(float(dv) if dv else None, "ng/mL", None, sample=row, field="DV")
    assert (pc["PCSTRESN"], pc["PCSTRESU"], pc["PCLLOQ"]) == (expected, "µg/mL", "0.01")
    assert _pc_observation(row) == _pc_observation(pc) == (expected, "µg/mL", blq, .01)


@pytest.mark.parametrize("mismatch", [{"LLOQ": "11"}, {"CENS": "1", "LIMIT": "11"}])
def test_legacy_and_standard_limits_disagree_after_converting_their_units(mismatch):
    from tools.make_analysis_inputs import _pc_observation

    row = {"DV": "20", "DV_UNIT": "ng/mL", "PCSTRESN": "", "PCSTRESU": "µg/mL", "PCLLOQ": ".010", **mismatch}
    with pytest.raises(ValueError, match="Conflicting PC censoring limits"):
        _pc_result(20, "ng/mL", None, sample=row, field="DV")
    with pytest.raises(ValueError, match="Conflicting PC censoring limits"):
        _pc_observation(row)
