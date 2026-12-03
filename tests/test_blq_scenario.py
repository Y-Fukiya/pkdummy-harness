import csv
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
        if float(raw["DV"]) < 50:
            blq_times[raw["TPT"]] += 1
            assert record["PCBLFL"] == "Y" and record["PCORRES"] == "<50"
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
    with pytest.raises(ValueError, match="differs from concentration unit"):
        _pc_result(0.1, "µg/mL", (50.0, "ng/mL"))


def test_assay_override_rejects_wrong_drug_or_unit():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    cfg["drugs"] = ["alprazolam"]
    cfg["assays"]["aciclovir"]["lloq"]["unit"] = "µg/mL"
    issues = validate_harness_config(cfg)
    assert any("selected drug" in issue for issue in issues)
    assert any("lloq.unit" in issue for issue in issues)
