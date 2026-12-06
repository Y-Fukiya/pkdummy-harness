from __future__ import annotations

import copy
import csv
import hashlib
from io import StringIO
from pathlib import Path

import pytest
import yaml

from tools.dose_regimen import validate_dose_reference
from tools.export_dose_citations import projection_matches, projections
from tools.export_fixture_context import resolve_fixture_context
from tools.run_demo_set import _arms, make_demo_sim_full, run_demo_set
from tools.template_gen import generate_drug_folder, make_targets_yml


ROOT = Path(__file__).resolve().parents[1]


def load_spec(slug):
    path = next((ROOT / "drugs" / slug).glob("spec_pk1_*.yml"))
    return path, yaml.safe_load(path.read_text(encoding="utf-8"))


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_every_drug_has_an_arithmetically_matching_source_dose():
    specs = sorted((ROOT / "drugs").glob("*/spec_pk1_*.yml"))
    assert len(specs) == 37
    for path in specs:
        spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert spec["regimen"]["dose_reference"]["status"] == "source_checked"
        assert validate_dose_reference(spec, require_citation=True) == [], path
        targets = yaml.safe_load((path.parent / "targets.yml").read_text(encoding="utf-8"))
        assert targets["scenario"]["purpose"] == "source_referenced_simulation"


def test_published_csv_distinguishes_duration_evidence_and_matches_its_checksum():
    outputs = projections(ROOT)
    directory = Path("docs/parameters")
    data = outputs[directory / "DOSE_CITATIONS.csv"]
    rows = {row["drug"]: row for row in csv.DictReader(StringIO(data))}
    assert rows["inulin"]["infusion_duration_basis"] == "reported_duration"
    assert rows["fluconazole"]["evidence_kind"] == "US_label_regimen"
    assert rows["fluconazole"]["infusion_duration_basis"] == "derived_from_rate_limit"
    assert rows["buprenorphine"]["infusion_duration_basis"] == "selected_label_minimum"
    assert rows["mexiletine"]["infusion_duration_basis"] == "not_applicable"
    digest = hashlib.sha256(data.encode("utf-8")).hexdigest()
    assert outputs[directory / "DOSE_CITATIONS.csv.sha256"] == f"{digest}  DOSE_CITATIONS.csv\n"
    japanese = outputs[Path("docs/SOURCE_REFERENCED_DOSES.md")]
    english = outputs[Path("docs/en/dose-sources.md")]
    for page in (japanese, english):
        assert digest in page
        assert page.count("\n### ") == len(rows)
        for drug, row in rows.items():
            section = page.split(f"\n### {drug} · ", 1)[1].split("\n### ", 1)[0]
            assert section.startswith(f"{float(row['dose_per_event_mg']):g} mg")
            assert f"> {row['source_quote']}\n" in section
            assert row["source_url"] in section
            assert row["source_locator"] in section
    assert "lang_pair: /en/dose-sources/" in japanese
    assert "lang_pair: /dose-sources/" in english


@pytest.mark.parametrize("filename,accept_crlf", [
    ("SOURCE_REFERENCED_DOSES.md", True), ("dose-sources.md", True),
    ("DOSE_CITATIONS.csv", False), ("DOSE_CITATIONS.csv.sha256", False),
])
def test_dose_projection_accepts_checkout_line_endings_only_for_pages(tmp_path, filename, accept_crlf):
    output = tmp_path / filename
    generated = "日本語・English\n10 mg\n".encode("utf-8")
    output.write_bytes(generated)
    assert projection_matches(output, generated)
    output.write_bytes(generated.replace(b"\n", b"\r\n"))
    assert projection_matches(output, generated) is accept_crlf
    output.write_bytes(output.read_bytes().replace(b"10 mg", b"20 mg"))
    assert not projection_matches(output, generated)


@pytest.mark.parametrize(
    "field", ["source_title", "source_quote", "source_population", "context_ja", "evidence_kind",
              "source_locator", "source_url", "citation_version"],
)
def test_partial_v1_citation_rejected_by_runtime_and_repository_gate(field):
    _, spec = load_spec("triazolam")
    reference = spec["regimen"]["dose_reference"]
    del reference[field]
    assert any(field in issue for issue in validate_dose_reference(spec, require_citation=True))
    with pytest.raises(ValueError, match=field):
        _arms(spec)


@pytest.mark.parametrize("version", [2, "1", True, 1.0, None])
def test_citation_version_is_an_explicit_supported_integer(version):
    _, spec = load_spec("triazolam")
    spec["regimen"]["dose_reference"]["citation_version"] = version
    assert any("citation_version" in issue for issue in validate_dose_reference(spec))


@pytest.mark.parametrize("field,value", [
    ("source_url", "http://example.org/study"), ("source_url", "https://:443"),
    ("source_quote", "  "), ("source_population", []), ("evidence_kind", "unclassified"),
])
def test_v1_citation_rejects_unusable_evidence(field, value):
    _, spec = load_spec("triazolam")
    spec["regimen"]["dose_reference"][field] = value
    with pytest.raises(ValueError, match=field):
        _arms(spec)


def test_legacy_reference_and_standalone_dose_remain_readable():
    _, spec = load_spec("triazolam")
    reference = spec["regimen"]["dose_reference"]
    for field in ("citation_version", "source_title", "source_quote", "source_population", "context_ja", "evidence_kind"):
        reference.pop(field)
    assert validate_dose_reference(spec) == []
    assert validate_dose_reference(spec, require_citation=True)
    del spec["regimen"]["dose_reference"]
    assert validate_dose_reference(spec) == []
    assert validate_dose_reference(spec, require_citation=True)


@pytest.mark.parametrize("spelling", ["ug", "µg", "μg", "mcg"])
@pytest.mark.parametrize("per_kg", [False, True])
def test_microgram_to_mg_conversion_preserves_original_spelling(spelling, per_kg):
    _, spec = load_spec("triazolam")
    ref = spec["regimen"]["dose_reference"]
    ref.update(source_dose=2, source_unit=spelling + ("/kg" if per_kg else ""))
    expected = 0.002
    if per_kg:
        ref["reference_weight_kg"] = 70
        spec["population"]["covariates"]["wt_kg"].update(median=70, cv=0)
        expected *= 70
    spec["regimen"]["arms"]["A"]["dose_mg"] = expected
    assert validate_dose_reference(spec) == []
    assert ref["source_unit"].startswith(spelling)
    spec["regimen"]["arms"]["A"]["dose_mg"] *= 1000
    assert any("disagrees" in issue for issue in validate_dose_reference(spec))


def test_post_simulation_context_rejects_unusable_spec_citation(tmp_path):
    _, spec = load_spec("triazolam")
    spec["regimen"]["dose_reference"]["source_quote"] = ""
    path = tmp_path / "spec.yml"
    path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="source_quote"):
        resolve_fixture_context(path)


@pytest.mark.parametrize("unit", ["ug", None])
def test_source_dose_is_executed_in_absolute_mg(unit):
    _, spec = load_spec("triazolam")
    if unit is None:
        del spec["regimen"]["units"]["dose"]
    else:
        spec["regimen"]["units"]["dose"] = unit
    with pytest.raises(ValueError, match="absolute mg"):
        _arms(spec)


@pytest.mark.parametrize("value", [None, "", "invalid", True, 0, -1, float("inf"), float("nan")])
def test_missing_or_invalid_dose_never_becomes_100_mg(value):
    spec = {"regimen": {"route": "oral", "arms": {"A": {"n": 1, "dose_mg": value}}}}
    with pytest.raises(ValueError, match="dose_mg"):
        _arms(spec)


def test_missing_arm_is_an_error():
    with pytest.raises(ValueError, match="regimen.arms"):
        _arms({})


def test_route_cannot_keep_a_conflicting_source_claim():
    _, spec = load_spec("alprazolam")
    spec["regimen"]["route"] = "iv_bolus"
    assert any("regimen.route" in issue for issue in validate_dose_reference(spec))


def test_sublingual_systemic_target_includes_bioavailability():
    result = make_targets_yml("Example", "sublingual", 0.03, 12, 40,
                              clearance_basis="systemic", bioavailability_frac=0.5)
    assert result["targets"]["auc"]["value"] == pytest.approx(0.375)


@pytest.mark.parametrize("field, value", [("dose_mg", 100), ("infusion_h", 1)])
def test_changing_a_dose_or_duration_cannot_keep_a_conflicting_source_claim(field, value):
    _, spec = load_spec("amikacin")
    spec["regimen"]["arms"]["A"][field] = value
    assert any("disagrees" in issue for issue in validate_dose_reference(spec))
    with pytest.raises(ValueError, match="disagrees"):
        _arms(spec)


def test_weight_based_dose_and_subject_weight_use_the_same_reference(tmp_path):
    path, spec = load_spec("cda1")
    output = tmp_path / "sim_full.csv"
    make_demo_sim_full(spec_yml=path, out_csv=output, n_subjects_override=3)
    rows = read_csv(output)
    assert {float(row["DOSE_MG"]) for row in rows} == {70}
    assert {float(row["WT"]) for row in rows} == {70}
    spec["population"]["covariates"]["wt_kg"]["cv"] = 0.25
    assert validate_dose_reference(spec)


def test_selected_drug_doses_survive_sdtm_and_analysis_outputs(tmp_path):
    doses = {"triazolam": 0.25, "tizanidine": 2, "amikacin": 500}
    run_demo_set(drugs=list(doses), drugs_dir=ROOT / "drugs", out_dir=tmp_path, n_subjects_override=2)
    for slug, dose in doses.items():
        folder = tmp_path / slug
        assert {float(row["DOSE_MG"]) for row in read_csv(folder / "raw/sim_full.csv")} == {dose}
        assert {float(row["EXDOSE"]) for row in read_csv(folder / "workflow/sdtm_like/EX.csv")} == {dose}
        manifest = yaml.safe_load((folder / "workflow/MANIFEST.yml").read_text(encoding="utf-8"))
        _, spec = load_spec(slug)
        assert manifest["fixture_context"]["dose_reference"] == spec["regimen"]["dose_reference"]


def test_referenced_short_infusion_includes_the_end_of_infusion(tmp_path):
    path, spec = load_spec("inulin")
    output = tmp_path / "inulin.csv"
    make_demo_sim_full(spec_yml=path, out_csv=output, n_subjects_override=1)
    rows = read_csv(output)
    end = spec["regimen"]["arms"]["A"]["infusion_h"]
    peak = max(rows, key=lambda row: float(row["IPRED"]))
    assert float(peak["time"]) == pytest.approx(end)


def test_sublingual_dose_uses_the_absorption_depot(tmp_path):
    _, spec = load_spec("sufentanil")
    spec["model"]["theta"]["ALAG1"] = 0.5
    path = tmp_path / "spec.yml"
    path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    output = tmp_path / "sim.csv"
    make_demo_sim_full(spec_yml=path, out_csv=output, n_subjects_override=1)
    assert float(read_csv(output)[0]["IPRED"]) == 0


def test_invalid_reference_does_not_replace_existing_scientific_files(tmp_path):
    _, spec = load_spec("cda1")
    drug_dir = tmp_path / "drugs/test"
    drug_dir.mkdir(parents=True)
    (drug_dir / "pk.yml").write_text("existing data\n", encoding="utf-8")
    reference = copy.deepcopy(spec["regimen"]["dose_reference"])
    with pytest.raises(ValueError, match="disagrees"):
        generate_drug_folder(tmp_path, "Test", "iv", 100, "", [],
                             {"clearance": {"value": 1, "unit": "L/h"}, "volume": {"value": 10, "unit": "L"},
                              "clearance_basis": "systemic", "volume_basis": "systemic"},
                             dose_reference=reference)
    assert (drug_dir / "pk.yml").read_text(encoding="utf-8") == "existing data\n"
