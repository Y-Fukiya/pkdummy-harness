import csv
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tools.template_gen import normalize_route, slugify

pytest.importorskip("requests")
pytest.importorskip("lxml")
from tools import harvest_and_generate as harvest
from tools import ncbi_eutils

ROOT = Path(__file__).resolve().parents[1]


def test_legacy_jobs_resolve_the_same_regimen_as_the_library():
    jobs = harvest.load_jobs(ROOT / "jobs/jobs_excluded22_v01.yml")
    with (ROOT / "INDEX.csv").open() as handle:
        directories = {row["slug"] for row in csv.DictReader(handle)}
    unknown = []
    for job in jobs:
        name = job["name"]
        slug = slugify(name)
        if slug not in directories:
            unknown.append(name)
            with pytest.raises(ValueError, match="specify dose_mg"):
                harvest.resolve_job_regimen(ROOT, name, job, None)
            continue
        spec_path = next((ROOT / "drugs" / slug).glob("spec_pk1_*.yml"))
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        route, dose, reference = harvest.resolve_job_regimen(ROOT, name, job, None)
        assert reference == spec["regimen"]["dose_reference"]
        assert normalize_route(route) == normalize_route(reference["route"])
        assert dose == spec["regimen"]["arms"]["A"]["dose_mg"]
    assert len(jobs) == 22
    assert unknown == ["S-Mephenytoin", "dAb2", "BAY794620"]


def test_inferred_route_and_nullable_dose_preserve_explicit_overrides():
    route, dose, reference = harvest.resolve_job_regimen(ROOT, "Fluconazole", {"route_inferred": "oral"}, None)
    assert (normalize_route(route), dose, reference["infusion_h"]) == ("iv", 200, 1)
    with pytest.raises(ValueError, match="disagrees"):
        harvest.resolve_job_regimen(ROOT, "Fluconazole", {"route": "oral"}, None)
    assert harvest.resolve_job_regimen(ROOT, "new", {"dose_mg": None}, 2.5) == ("oral", 2.5, None)
    assert harvest.resolve_job_regimen(ROOT, "new", {"dose_mg": 3}, 2.5) == ("oral", 3, None)


def test_unresolved_regimen_is_reported_and_next_job_is_generated(tmp_path, monkeypatch):
    name = "Motavizumab (MEDI-524)"
    slug = "motavizumab_medi_524"
    folder = tmp_path / "drugs" / slug
    shutil.copytree(ROOT / "drugs" / slug, folder)
    jobs = [{"name": "dAb2"}, {"name": name, "pubmed": False}]
    path = tmp_path / "jobs.yml"
    path.write_text(yaml.safe_dump(jobs))
    calls = []

    def fetch(drug_name, **kwargs):
        calls.append(drug_name)
        return {"ok": True, "setid": "test-id", "pk": {"clearance_basis": "apparent", "volume_basis": "apparent",
                                    "clearance": {"value": 1, "unit": "L/h"},
                                    "volume": {"value": 10, "unit": "L"}}, "text": "test input"}

    monkeypatch.setattr(harvest, "harvest_from_dailymed", fetch)
    monkeypatch.setattr(sys, "argv", ["harvest", "--jobs", str(path), "--repo", str(tmp_path)])
    assert harvest.main() == 2
    report = json.loads((tmp_path / "reports/harvest_report.json").read_text())
    assert [j["status"] for j in report["jobs"]] == ["failed", "unresolved_basis"]
    assert calls == [name]
    excluded = list(csv.DictReader((tmp_path / "EXCLUDED.csv").read_text().splitlines()))
    assert [(row["drug"], row["reason"]) for row in excluded] == [("dAb2", "UNRESOLVED_REGIMEN")]
    assert [entry.name for entry in (tmp_path / "drugs").iterdir()] == [slug]
    actual = yaml.safe_load((folder / "spec_pk1_iv.yml").read_text(encoding="utf-8"))["regimen"]
    assert actual["arms"]["A"]["dose_mg"] == 21
    assert actual["arms"]["A"]["infusion_h"] == 0.25

    # Retry the resolved job on its own and keep the other outstanding exclusion.
    path.write_text(yaml.safe_dump([{"name": "another pending drug"}, {"name": "dAb2", "dose_mg": 3, "pubmed": False}]))
    assert harvest.main() == 2
    path.write_text(yaml.safe_dump([{"name": "dAb2", "dose_mg": 3, "pubmed": False}]))
    assert harvest.main() == 0
    excluded = list(csv.DictReader((tmp_path / "EXCLUDED.csv").read_text().splitlines()))
    assert [row["drug"] for row in excluded] == ["another pending drug"]



def run_spl_job(repo, monkeypatch, body, drug="candidate", **overrides):
    setid = "test-spl-id"
    job = {"name": drug, "dose_mg": 10, "route": "oral",
           "dailymed": {"setid": setid}, "pubmed": False, **overrides}
    jobs = repo / "jobs.yml"
    jobs.write_text(yaml.safe_dump([job]), encoding="utf-8")
    xml = ('<document xmlns="urn:hl7-org:v3"><section><title>Pharmacokinetics</title>'
           f'<text>{body}</text></section></document>')
    monkeypatch.setattr(harvest, "fetch_spl_xml", lambda _: xml.encode())
    monkeypatch.setattr(sys, "argv", ["harvest", "--jobs", str(jobs), "--repo", str(repo)])
    status = harvest.main()
    report = json.loads((repo / "reports/harvest_report.json").read_text(encoding="utf-8"))
    return status, report["jobs"][0]


@pytest.mark.parametrize("body,reason", [
    ("<table><thead><tr><th>Parameter</th><th>Value</th></tr></thead><tbody>"
     "<tr><td>CL/F</td><td>10</td></tr><tr><td>V/F</td><td>50</td></tr></tbody></table>", "MISSING_CLEARANCE"),
    ("The clearance was 5 L/h. The volume of distribution was 50 L. Absolute bioavailability was 50%.",
     "UNRESOLVED_PK_BASIS"),
    ("Systemic clearance was 5 L/h. V/F was 50 L. Absolute bioavailability was 50%.", "UNRESOLVED_PK_BASIS"),
    ("CL/F was 5 L/h. The terminal half-life was 3 h.", "UNRESOLVED_PK_BASIS"),
])
def test_unconfirmed_new_drug_is_reported_without_executable_files(tmp_path, monkeypatch, body, reason):
    rc, result = run_spl_job(tmp_path, monkeypatch, body)
    assert rc == 2 and reason in result["reason_codes"]
    assert not (tmp_path / "drugs/candidate").exists()
    assert reason in (tmp_path / "EXCLUDED.csv").read_text()
    assert result["evidence"]


def test_explicit_apparent_parameters_in_spl_headers_generate_a_candidate(tmp_path, monkeypatch):
    body = ("<table><thead><tr><th>Parameter</th><th>Value</th><th>Unit</th></tr></thead><tbody>"
            "<tr><td>Clearance (CL/F)</td><td>10</td><td>mL/min</td></tr>"
            "<tr><td>Volume of distribution (V/F)</td><td>2000</td><td>mL</td></tr></tbody></table>")
    rc, result = run_spl_job(tmp_path, monkeypatch, body)
    assert rc == 0 and result["status"] == "ok"
    folder = tmp_path / "drugs/candidate"
    pk = yaml.safe_load((folder / "pk.yml").read_text())
    theta = yaml.safe_load((folder / "spec_pk1_oral.yml").read_text())["model"]["theta"]
    assert (theta["CL"], theta["V"], theta["F1"]) == (0.6, 2, 1)
    assert pk["sources"][0]["url"].endswith("setid=test-spl-id")
    assert {item["source_id"] for item in pk["pk_parsed"]["evidence"]} == {"dailymed"}


def test_registered_sildenafil_reharvest_preserves_hold_and_both_ledgers(tmp_path, monkeypatch):
    folder = tmp_path / "drugs/sildenafil"
    shutil.copytree(ROOT / "drugs/sildenafil", folder)
    for name in ("INDEX.csv", "EXCLUDED.csv"):
        shutil.copyfile(ROOT / name, tmp_path / name)
    paths = [*folder.glob("*.yml"), tmp_path / "INDEX.csv", tmp_path / "EXCLUDED.csv"]
    original = {p: p.read_bytes() for p in paths}
    assert yaml.safe_load(original[folder / "pk.yml"])["simulation_validity"]["status"] == "clinical_hold"
    body = ("Systemic clearance was 41 L/h. Systemic volume of distribution was 105 L. "
            "Absolute oral bioavailability was 41%.")
    rc, result = run_spl_job(tmp_path, monkeypatch, body, drug="Sildenafil", dose_mg=50)
    assert rc == 0 and result["status"] == "review_only"
    assert result["pk"]["clearance"] == {"value": 41, "unit": "L/h"}
    rc, result = run_spl_job(tmp_path, monkeypatch, "There were no estimates.", drug="Sildenafil", dose_mg=50)
    assert rc == 2 and result["status"] == "missing_params"
    assert {p: p.read_bytes() for p in paths} == original


def test_source_merging_does_not_borrow_basis_from_a_different_value():
    a = {"clearance": {"value": 2, "unit": "L/h"}}
    b = {"clearance": {"value": 4, "unit": "L/h"}, "clearance_basis": "systemic"}
    merged = harvest.merge_pk(a, b)
    assert merged["clearance"] == a["clearance"]
    assert merged["clearance_basis"] is None



@pytest.mark.parametrize("parameter", [
    "Renal clearance was 5 L/h after IV administration.",
    "Renal clearance (CL/F) was 5 L/h.",
    "<table><thead><tr><th>Parameter</th><th>Value</th><th>Unit</th></tr></thead>"
    "<tbody><tr><td>Renal clearance following IV administration</td><td>5</td><td>L/h</td></tr></tbody></table>",
])
def test_component_clearance_is_not_total_systemic_cl(tmp_path, monkeypatch, parameter):
    body = parameter + " Systemic volume of distribution was 50 L. Absolute bioavailability was 40%."
    rc, result = run_spl_job(tmp_path, monkeypatch, body)
    assert rc == 2 and result["pk"]["clearance"] is None
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("f_statement", [
    "Absolute bioavailability of 0.5 mg has not been evaluated.",
    "<table><thead><tr><th>Parameter</th><th>Value</th><th>Unit</th></tr></thead>"
    "<tbody><tr><td>Absolute bioavailability</td><td>0.5</td><td>mg</td></tr></tbody></table>",
])
def test_dose_cannot_be_used_as_absolute_f(tmp_path, monkeypatch, f_statement):
    body = "Systemic clearance was 5 L/h. Systemic volume of distribution was 50 L. " + f_statement
    rc, result = run_spl_job(tmp_path, monkeypatch, body)
    assert rc == 2 and result["pk"]["bioavailability_frac"] is None
    assert not (tmp_path / "drugs/candidate").exists()



@pytest.mark.parametrize("label", ["Peripheral volume of distribution", "Tissue volume", "Vp", "V2",
                                   "Central compartment volume", "Vc", "V1",
                                   "Peripheral volume of distribution (V/F)", "Central volume (Vd/F)"])
@pytest.mark.parametrize("is_table", [False, True])
def test_compartment_volumes_are_candidates_for_review(tmp_path, monkeypatch, label, is_table):
    definition = f"{label} following IV administration"
    volume = (f"<table><tbody><tr><th>Parameter</th><th>Value</th><th>Unit</th></tr>"
              f"<tr><td>{definition}</td><td>19</td><td>L</td></tr></tbody></table>"
              if is_table else f"{definition} was 19 L.")
    body = "Systemic clearance was 6 L/h. Absolute oral bioavailability was 40%. " + volume
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and job["pk"]["volume"] is None
    assert any(item.get("reason") == "compartment_volume" for item in job["evidence"])
    assert not (tmp_path / "drugs/candidate").exists()


def test_abbreviation_belongs_to_its_compartment_even_without_iv_qualifier(tmp_path, monkeypatch):
    body = "CL/F was 5 L/h. Peripheral volume of distribution (V/F) was 19 L."
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and job["pk"]["volume"] is None
    assert any(item.get("reason") == "compartment_volume" for item in job["evidence"])
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("definition", ["Following IV administration, Vss was 19 L.",
                                        "Vd following IV administration was 19 L."])
def test_whole_body_volume_with_iv_context_still_generates(tmp_path, monkeypatch, definition):
    code, result = run_spl_job(tmp_path, monkeypatch,
                               "Systemic clearance was 6 L/h. Absolute oral bioavailability was 40%. " + definition)
    assert code == 0 and result["pk"]["volume_basis"] == "systemic"
    spec = yaml.safe_load((tmp_path / "drugs/candidate/spec_pk1_oral.yml").read_text())
    assert spec["model"]["theta"]["V"] == 19 and spec["model"]["theta"]["F1"] == 0.4


@pytest.mark.parametrize("unit_cl,unit_v", [
    ("L/h/kg", "L/kg"), ("L/h per kg", "L per kilogram"), ("L per hour per kg", "L per kg"),
])
@pytest.mark.parametrize("table", [False, True])
def test_weight_denominators_survive_harvest(tmp_path, monkeypatch, unit_cl, unit_v, table):
    if table:
        body = ("<table><tr><th>Parameter</th><th>Mean</th><th>N</th><th>Unit</th></tr>"
                f"<tr><td>Systemic clearance</td><td>2</td><td>24</td><td>{unit_cl}</td></tr>"
                f"<tr><td>Systemic volume of distribution</td><td>0.7</td><td>18</td><td>{unit_v}</td></tr></table>")
    else:
        body = f"Systemic clearance was 2 {unit_cl}. Systemic volume of distribution was 0.7 {unit_v}."
    code, _ = run_spl_job(tmp_path, monkeypatch, body + " Absolute oral bioavailability was 40%.")
    folder = tmp_path / "drugs/candidate"
    assert code == 0
    theta = yaml.safe_load((folder / "spec_pk1_oral.yml").read_text(encoding="utf-8"))["model"]["theta"]
    assert (theta["CL"], theta["V"], theta["F1"]) == (140, 49, 0.4)
    target = yaml.safe_load((folder / "targets.yml").read_text(encoding="utf-8"))["targets"]["auc"]
    assert target["value"] == pytest.approx(10 * 1000 * 0.4 / 140)


@pytest.mark.parametrize("unit", ["L/h per gram", "L/h per mL", "L/h/kg/day", "L/h kg⁻¹"])
def test_unrecognized_denominator_is_not_an_absolute_clearance(tmp_path, monkeypatch, unit):
    body = f"CL/F was 2 {unit}. V/F was 49 L."
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and result["pk"]["clearance"] is None
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("header,estimate", [("Mean", "Not estimable"), ("Median", "NA"), ("SD", "1.4")])
def test_spl_sample_count_and_dispersion_are_not_estimates(tmp_path, monkeypatch, header, estimate):
    body = (f"<table><tr><th>Parameter</th><th>{header}</th><th>N</th><th>Unit</th></tr>"
            f"<tr><td>CL/F</td><td>{estimate}</td><td>24</td><td>L/h</td></tr></table>"
            " V/F was 50 L.")
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and result["pk"]["clearance"] is None
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("statement", [
    "After subcutaneous injection, absolute bioavailability was 80%. Absolute oral bioavailability is unknown.",
    "Absolute oral bioavailability was 40% lower than the reference formulation.",
    "Absolute oral bioavailability was 70% in infants.",
    "In this study the subjects were rats. Absolute oral bioavailability was 60%.",
    "Absolute oral bioavailability of the metabolite was 60%.",
    "Absolute sublingual bioavailability was 40%.",
    "Absolute bioavailability was 40%.",
    "Absolute oral bioavailability was 60%. Absolute oral bioavailability was 30%.",
    "Absolute oral bioavailability was 40% to 60%.",
    "Absolute oral bioavailability was 40% with food and 80% when fasting.",
    "Absolute oral bioavailability was 0.4 with food and 0.8 when fasting.",
    "<table><caption>Children</caption><tr><th>Parameter</th><th>Mean</th><th>Unit</th></tr>"
    "<tr><td>Absolute oral bioavailability</td><td>60</td><td>%</td></tr></table>",
])
def test_systemic_oral_exposure_needs_applicable_absolute_f(tmp_path, monkeypatch, statement):
    body = ("In healthy adults, systemic clearance was 5 L/h. In healthy adults, systemic volume of distribution was 20 L. "
            + statement)
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and result["pk"]["bioavailability_frac"] is None
    assert "UNCONFIRMED_BIOAVAILABILITY" in result["reason_codes"]
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("affected,statement", [
    ("clearance", "Systemic clearance of metabolite was 12 L/h. Systemic volume of distribution was 20 L."),
    ("volume", "Systemic clearance was 5 L/h. Metabolite systemic volume of distribution was 20 L."),
    ("clearance", "<table><tr><th>Parameter</th><th>Mean</th><th>Unit</th></tr>"
     "<tr><td>Systemic clearance of M1</td><td>12</td><td>L/h</td></tr></table> Systemic volume of distribution was 20 L."),
])
def test_metabolite_cannot_supply_parent_drug_cl_or_v(tmp_path, monkeypatch, affected, statement):
    code, result = run_spl_job(tmp_path, monkeypatch, statement + " Absolute oral bioavailability was 40%.")
    assert code == 2 and result["pk"][affected] is None
    assert not (tmp_path / "drugs/candidate").exists()


def test_long_source_keeps_the_selected_definition_and_raw_number(tmp_path, monkeypatch):
    definition = "systemic clearance was 5.20 L/h"
    body = "additional study variables were recorded " * 650 + f"and {definition}. "
    body += "Systemic volume of distribution was 20 L. After oral administration, absolute bioavailability was 40%."
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 0
    pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
    assert definition in pk["pk_raw"]["text"]
    evidence = next(item for item in result["evidence"] if item["param"] == "clearance")
    assert evidence["source_id"] == "dailymed" and definition in evidence["context"]
    assert evidence["value_raw"] == "5.20 L/h"


@pytest.mark.parametrize("label,header,value,unit", [
    ("Systemic clearance (mL/min)", "Mean", "100", "L/h"),
    ("Systemic clearance", "Mean (mL/min)", "100", "L/h"),
    ("Systemic clearance", "Mean", "100 mL/min", "L/h"),
])
def test_inconsistent_units_on_one_estimate_require_review(tmp_path, monkeypatch, label, header, value, unit):
    table = (f"<table><tr><th>Parameter</th><th>{header}</th><th>Unit</th></tr>"
             f"<tr><td>{label}</td><td>{value}</td><td>{unit}</td></tr></table>")
    code, job = run_spl_job(tmp_path, monkeypatch,
                            table + " Systemic volume of distribution was 20 L. Absolute oral bioavailability was 40%.")
    assert code == 2 and job["pk"]["clearance"] is None
    assert not (tmp_path / "drugs/candidate").exists()


def test_population_and_named_analyte_stay_with_their_spl_row(tmp_path, monkeypatch):
    header = "<tr><th>Parameter</th><th>Population</th><th>Analyte</th><th>Mean</th><th>Unit</th></tr>"
    table = ["<table>", header]
    for label, unit, adult, child in [("CL/F", "L/h", 5, 1.7), ("V/F", "L", 20, 5)]:
        for population, analyte, value in [("Children", "candidate", child), ("Adults", "midazolam", 13),
                                          ("adult macaques", "candidate", 8), ("Adults", "candidate", adult)]:
            table.append(f"<tr><td>{label}</td><td>{population}</td><td>{analyte}</td>"
                         f"<td>{value}</td><td>{unit}</td></tr>")
    code, job = run_spl_job(tmp_path, monkeypatch, "".join([*table, "</table>"]))
    assert code == 0 and job["pk"]["clearance"]["value"] == 5 and job["pk"]["volume"]["value"] == 20
    pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
    assert "Children" in pk["pk_raw"]["text"]
    selected = next(item for item in pk["pk_parsed"]["evidence"] if item["param"] == "clearance")
    assert "Population: Adults" in selected["context"] and "Analyte: candidate" in selected["context"]


@pytest.mark.parametrize("header,group", [("Population", "Infants"), ("Subject group", "Group B"),
                                         ("Age cohort", "4–11 years")])
def test_f_restricted_to_another_or_unidentified_population_is_held(tmp_path, monkeypatch, header, group):
    body = ("Systemic clearance was 5 L/h. Systemic volume of distribution was 20 L. "
            f"<table><tr><th>Parameter</th><th>{header}</th><th>Mean</th><th>Unit</th></tr>"
            f"<tr><td>Absolute oral bioavailability</td><td>{group}</td><td>60</td><td>%</td></tr></table>")
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and job["pk"]["bioavailability_frac"] is None
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("header,cl,v,expected", [
    ("Mean difference (treatment minus placebo)", "2", "7", None),
    ("Mean (SD)", "5 (0.5)", "20 (2)", (5, 20)),
    ("Mean (standard deviation)", "5 (0.5)", "20 (2)", (5, 20)),
])
def test_spl_point_estimate_with_dispersion_and_between_group_difference(tmp_path, monkeypatch, header, cl, v, expected):
    body = (f"<table><tr><th>Parameter</th><th>{header}</th><th>Unit</th></tr>"
            f"<tr><td>CL/F</td><td>{cl}</td><td>L/h</td></tr><tr><td>V/F</td><td>{v}</td><td>L</td></tr></table>")
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    if expected is None:
        assert code == 2 and not (tmp_path / "drugs/candidate").exists()
    else:
        assert code == 0 and (job["pk"]["clearance"]["value"], job["pk"]["volume"]["value"]) == expected
        pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
        assert "5 (0.5)" in pk["pk_raw"]["text"]


@pytest.mark.parametrize("statement", [
    "Absolute oral bioavailability of midazolam was 80%. The bioavailability of the study drug was not measured.",
    "For midazolam, absolute oral bioavailability was 80%. The bioavailability of candidate was not measured.",
    "Absolute oral bioavailability was 60% of that with solution.",
    "<table><tr><th>Parameter</th><th>Mean</th><th>Unit</th></tr>"
    "<tr><td>Absolute oral bioavailability of midazolam</td><td>80</td><td>%</td></tr></table>",
])
def test_other_drug_or_formulation_comparison_cannot_set_f1(tmp_path, monkeypatch, statement):
    body = "Systemic clearance was 5 L/h. Systemic volume of distribution was 20 L. " + statement
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and job["pk"]["bioavailability_frac"] is None
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("f_text", [
    "Absolute oral bioavailability was 40% (95% confidence interval 35% to 45%).",
    "Absolute oral bioavailability of namedparent was .4.",
    "For namedparent, absolute oral bioavailability was 40%.",
])
def test_named_parent_and_point_estimate_can_parameterize_the_fixture(tmp_path, monkeypatch, f_text):
    body = "Systemic clearance of namedparent was 5 L/h. Systemic volume of distribution of namedparent was 20 L. " + f_text
    code, job = run_spl_job(tmp_path, monkeypatch, body, drug="namedparent")
    assert code == 0 and job["pk"]["bioavailability_frac"] == 0.4
    pk = yaml.safe_load((tmp_path / "drugs/namedparent/pk.yml").read_text(encoding="utf-8"))
    assert f_text in pk["pk_raw"]["text"]
    theta = yaml.safe_load((tmp_path / "drugs/namedparent/spec_pk1_oral.yml").read_text(encoding="utf-8"))["model"]["theta"]
    assert (theta["CL"], theta["V"], theta["F1"]) == (5, 20, 0.4)


@pytest.mark.parametrize("ref,expected", [("lean body mass", None), ("fat-free mass", None),
                                        ("ideal body weight", None), ("total body weight", (140, 49))])
def test_weight_descriptor_controls_adult_scaling(tmp_path, monkeypatch, ref, expected):
    body = f"CL/F was 2 L/h per kg of {ref}. V/F was 0.7 L per kg of {ref}."
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    if expected is None:
        assert code == 2 and {item["param"] for item in job["evidence"] if item.get("reason") == "different_weight_reference"} == {"clearance", "volume"}
        assert not (tmp_path / "drugs/candidate").exists()
    else:
        assert code == 0
        theta = yaml.safe_load((tmp_path / "drugs/candidate/spec_pk1_oral.yml").read_text(encoding="utf-8"))["model"]["theta"]
        assert (theta["CL"], theta["V"]) == expected


def stratified_spl(header, rows):
    return ("<table><tr><th>Parameter</th><th>" + header + "</th><th>Mean</th><th>Unit</th></tr>" + "".join(
        f"<tr><td>{parameter}</td><td>{group}</td><td>{value}</td><td>{unit}</td></tr>"
        for parameter, group, value, unit in rows) + "</table>")


@pytest.mark.parametrize("header,group1,group2,expected", [
    ("Dose (mg)", "100", "10", (5, 20)),
    ("Dose", "0.1 g", "10 mg", (5, 20)),
    ("Dose (mg/kg)", "100", "10", None),
    ("Study day", "Day 10 (steady state)", "Day 1 (single dose)", None),
    ("Treatment", "10 mg plus inhibitor", "10 mg alone", None),
    ("Analyte name", "midazolam", "candidate", (5, 20)),
    ("Compound name", "midazolam", "candidate", (5, 20)),
])
@pytest.mark.parametrize("reverse", [False, True])
def test_qualifiers_and_row_order_cannot_create_a_hybrid_spec(tmp_path, monkeypatch, header, group1, group2, expected, reverse):
    rows = [("CL/F", group1, "2", "L/h"), ("CL/F", group2, "5", "L/h"),
            ("V/F", group2, "20", "L"), ("V/F", group1, "40", "L")]
    body = stratified_spl(header, reversed(rows) if reverse else rows)
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    folder = tmp_path / "drugs/candidate"
    if expected:
        assert code == 0
        theta = yaml.safe_load((folder / "spec_pk1_oral.yml").read_text(encoding="utf-8"))["model"]["theta"]
        assert (theta["CL"], theta["V"]) == expected
        assert yaml.safe_load((folder / "targets.yml").read_text(encoding="utf-8"))["targets"]["auc"]["value"] == 2000
    else:
        assert code == 2 and "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
        assert not folder.exists()


def test_separate_tables_do_not_join_different_study_days(tmp_path, monkeypatch):
    body = (stratified_spl("Study day", [("CL/F", "1", "5", "L/h")]) +
            stratified_spl("Study day", [("V/F", "7", "40", "L")]))
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
    assert not (tmp_path / "drugs/candidate").exists()


def test_stratified_group_with_conflicting_estimates_is_held(tmp_path, monkeypatch):
    body = stratified_spl("Dose (mg)", [("CL/F", "10", "5", "L/h"), ("CL/F", "10", "10", "L/h"),
                                      ("V/F", "10", "20", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("population,eligible", [("Healthy adult male volunteers", True),
                                               ("Healthy adults aged 18 to 55 years", True),
                                               ("Adults (18–65 years)", True),
                                               ("Healthy volunteers aged 14 to 55 years", False)])
def test_adult_demographics_in_table_cells(tmp_path, monkeypatch, population, eligible):
    body = stratified_spl("Population", [("CL/F", population, "5", "L/h"), ("V/F", population, "20", "L")])
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == (0 if eligible else 2)
    assert (result["pk"]["clearance"] is not None) == eligible


@pytest.mark.parametrize("statement", ["40% greater following administration with food",
                                      "40% of the value obtained with oral solution",
                                      "40% below baseline after coadministration with the inhibitor"])
def test_f_change_cannot_be_used_as_absolute_f(tmp_path, monkeypatch, statement):
    body = "Systemic clearance was 5 L/h. Systemic volume of distribution was 20 L. Absolute oral bioavailability was " + statement + "."
    code, result = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and result["pk"]["bioavailability_frac"] is None
    assert "UNCONFIRMED_BIOAVAILABILITY" in result["reason_codes"]


@pytest.mark.parametrize("heading1,heading2", [("Study day 1", "Study day 10"),
                                              ("Treatment: tablet alone", "Treatment: tablet plus inhibitor"),
                                              ("Dose: 10 mg", "Dose: 100 mg"),
                                              ("Day 1, candidate alone", "Day 1, candidate plus inhibitor")])
@pytest.mark.parametrize("in_caption", [False, True])
def test_scope_on_table_or_value_heading_is_applied_to_each_row(tmp_path, monkeypatch, heading1, heading2, in_caption):
    def single_value(heading, parameter, value, unit):
        caption = f"<caption>{heading}</caption>" if in_caption else ""
        estimate = "Mean" if in_caption else f"Mean ({heading})"
        return (f"<table>{caption}<tr><th>Parameter</th><th>{estimate}</th><th>Unit</th></tr>"
                f"<tr><td>{parameter}</td><td>{value}</td><td>{unit}</td></tr></table>")
    cl = single_value(heading1, "CL/F", 5, "L/h")
    correct_v = single_value(heading1, "V/F", 20, "L")
    code, job = run_spl_job(tmp_path, monkeypatch, cl + single_value(heading2, "V/F", 40, "L"))
    assert code == 2 and not (tmp_path / "drugs/candidate").exists()
    code, job = run_spl_job(tmp_path, monkeypatch, cl + correct_v)
    assert code == 0 and (job["pk"]["clearance"]["value"], job["pk"]["volume"]["value"]) == (5, 20)

@pytest.mark.parametrize("group", ["Population", "Subject group"])
def test_disjoint_adult_groups_cannot_supply_half_a_pair_each(tmp_path, monkeypatch, group):
    body = stratified_spl(group, [("CL/F", "Healthy adult male volunteers", "5", "L/h"),
                                 ("V/F", "Healthy adult female volunteers", "20", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
    assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("clearance_dose,expected", [(10, 0), (100, 2)])
def test_text_estimates_must_match_the_job_and_each_other(tmp_path, monkeypatch, clearance_dose, expected):
    body = f"After a {clearance_dose} mg dose, CL/F was 2 L/h. After a 10 mg dose, V/F was 20 L."
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == expected
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
        assert not (tmp_path / "drugs/candidate").exists()
    else:
        assert (job["pk"]["clearance"]["value"], job["pk"]["volume"]["value"]) == (2, 20)


@pytest.mark.parametrize("table_first", [False, True])
def test_matching_table_survives_other_dose_narrative(tmp_path, monkeypatch, table_first):
    table = stratified_spl("Dose (mg)", [("CL/F", "10", "5", "L/h"), ("V/F", "10", "20", "L")])
    other_dose = "After a 100 mg dose, CL/F was 2 L/h."
    body = table + other_dose if table_first else other_dose + table
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 0
    assert (job["pk"]["clearance"]["value"], job["pk"]["volume"]["value"]) == (5, 20)
    folder = tmp_path / "drugs/candidate"
    assert yaml.safe_load((folder / "targets.yml").read_text(encoding="utf-8"))["targets"]["auc"]["value"] == 2000
    pk = yaml.safe_load((folder / "pk.yml").read_text(encoding="utf-8"))
    assert other_dose in pk["pk_raw"]["text"]


@pytest.mark.parametrize("reported_cl,expected", [(5, 0), (2, 2)])
def test_matching_dose_prose_and_table_estimates_must_agree(tmp_path, monkeypatch, reported_cl, expected):
    table = stratified_spl("Dose (mg)", [("CL/F", "10", "5", "L/h"), ("V/F", "10", "20", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, f"After a 10 mg dose, CL/F was {reported_cl} L/h." + table)
    assert code == expected
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
        assert not (tmp_path / "drugs/candidate").exists()
    else:
        assert job["pk"]["clearance"]["value"] == 5


@pytest.mark.parametrize("header", ["Sex", "Gender"])
@pytest.mark.parametrize("volume_group,expected", [("Female", 2), ("Male", 0)])
def test_sex_column_selects_one_group_for_the_pair(tmp_path, monkeypatch, header, volume_group, expected):
    table = stratified_spl(header, [("CL/F", "Male", "5", "L/h"), ("V/F", volume_group, "20", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, table)
    assert code == expected
    assert (tmp_path / "drugs/candidate/spec_pk1_oral.yml").exists() == (expected == 0)
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]


@pytest.mark.parametrize("volume_day,expected", [(1, 0), (7, 2)])
def test_same_sentence_must_resolve_to_one_study_day(tmp_path, monkeypatch, volume_day, expected):
    code, job = run_spl_job(tmp_path, monkeypatch, f"On day 1, CL/F was 5 L/h and on day {volume_day}, V/F was 20 L.")
    assert code == expected
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
        assert not (tmp_path / "drugs/candidate").exists()


@pytest.mark.parametrize("statement,expected", [
    ("After a 100 mg dose, absolute oral bioavailability was 80%.", None),
    ("After a 10 mg dose, absolute oral bioavailability was 80%.", 0.8),
    ("Absolute oral bioavailability was 80% of baseline.", None),
    ("In healthy adult women, absolute oral bioavailability was 80%.", None),
    ("In healthy adult men, absolute oral bioavailability was 80%.", 0.8),
    ("In healthy adult women, absolute oral bioavailability was 80%. "
     "In healthy adult men, absolute oral bioavailability was 60%.", 0.6),
])
@pytest.mark.parametrize("from_pubmed", [False, True])
def test_f_must_apply_to_selected_cl_and_v(tmp_path, monkeypatch, statement, expected, from_pubmed):
    table = stratified_spl("Population", [("Systemic clearance", "Healthy adult men", "5", "L/h"),
                                         ("Systemic volume of distribution", "Healthy adult men", "20", "L")])
    if from_pubmed:
        monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: [])
        monkeypatch.setattr(harvest, "efetch_pubmed_abstract", lambda pmid: statement)
        code, job = run_spl_job(tmp_path, monkeypatch, table, pubmed={"pmid": "1234"})
    else:
        code, job = run_spl_job(tmp_path, monkeypatch, table + statement)
    assert job["pk"]["bioavailability_frac"] == expected
    spec = tmp_path / "drugs/candidate/spec_pk1_oral.yml"
    if expected is None:
        assert code == 2 and "UNCONFIRMED_BIOAVAILABILITY" in job["reason_codes"]
        assert not spec.exists()
    else:
        assert code == 0 and yaml.safe_load(spec.read_text(encoding="utf-8"))["model"]["theta"]["F1"] == expected
        assert job["field_sources"]["bioavailability_frac"] == ("pubmed" if from_pubmed else "dailymed")


@pytest.mark.parametrize("first_group,expected_f,source", [("women", 0.6, "pubmed"), ("men", 0.8, "dailymed")])
def test_f_source_follows_the_measurement_compatible_with_the_final_pair(tmp_path, monkeypatch, first_group, expected_f, source):
    first = f"In healthy adult {first_group}, absolute oral bioavailability was 80%."
    second = ("In healthy adult men, systemic clearance was 5 L/h. In healthy adult men, systemic volume of distribution was 20 L. "
              "In healthy adult men, absolute oral bioavailability was 60%.")
    monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: [])
    monkeypatch.setattr(harvest, "efetch_pubmed_abstract", lambda pmid: second)
    code, job = run_spl_job(tmp_path, monkeypatch, first, pubmed={"pmid": "1234"})
    assert code == 0 and job["pk"]["bioavailability_frac"] == expected_f
    pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
    assert pk["pk_parsed"]["field_sources"]["bioavailability_frac"] == job["field_sources"]["bioavailability_frac"] == source
    assert {e["fraction"] for e in pk["pk_parsed"]["evidence"] if e["param"] == "bioavailability"
            and e["source_id"] == source and not e.get("reason")} == {expected_f}


@pytest.mark.parametrize("cl_dose,status", [("10-mg", 0), ("0.01-g", 0), ("100-mg", 2),
                                            ("5–10-mg", 2), ("5- or 10-mg", 2), ("10-mg/kg", 2)])
def test_hyphenated_doses_apply_to_the_pair(tmp_path, monkeypatch, cl_dose, status):
    body = f"After a single {cl_dose} dose, CL/F was 4 L/h. After a single 10-mg dose, V/F was 18 L."
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == status
    assert (tmp_path / "drugs/candidate/spec_pk1_oral.yml").exists() == (status == 0)
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]


@pytest.mark.parametrize("header,cell,rejected,accepted,condition,value", [
    ("Sex (M/F)", "M", "In healthy adult women", "In healthy adult men", "sex", "male"),
    ("Day of study", "1", "On Day 7", "On Day 1", "day", "1"),
    ("Dose (mg)", "10", "After a single 100-mg dose", "After a single 10-mg dose", "dose_mg", "10"),
])
@pytest.mark.parametrize("other_source", [False, True])
def test_f_keeps_explicit_table_strata_and_source(tmp_path, monkeypatch, header, cell, rejected, accepted, condition, value, other_source):
    table = stratified_spl(header, [("Systemic clearance", cell, "4", "L/h"), ("Systemic volume of distribution", cell, "18", "L")])
    wrong = f"{rejected}, absolute oral bioavailability was 64%."
    right = f"{accepted}, absolute oral bioavailability was 50%."
    if other_source:
        monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: [])
        monkeypatch.setattr(harvest, "efetch_pubmed_abstract", lambda pmid: right)
        code, job = run_spl_job(tmp_path, monkeypatch, table + wrong, pubmed={"pmid": "1234"})
    else:
        code, job = run_spl_job(tmp_path, monkeypatch, table + right + " " + wrong)
    assert code == 0 and job["pk"]["bioavailability_frac"] == 0.5
    pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
    assert header in pk["pk_raw"]["text"]
    assert pk["pk_parsed"]["field_sources"]["bioavailability_frac"] == ("pubmed" if other_source else "dailymed")
    for param in ("clearance", "volume"):
        selected = [e for e in job["evidence"] if e.get("param") == param and not e.get("reason")]
        assert selected and all(e["study_conditions"][condition] == value for e in selected)


@pytest.mark.parametrize("header,cell", [("Sex (M/F)", "Unknown"), ("Day of study", "1–7")])
def test_uncertain_table_stratum_is_held(tmp_path, monkeypatch, header, cell):
    body = stratified_spl(header, [("CL/F", cell, "4", "L/h"), ("V/F", cell, "18", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 2 and "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
    assert not (tmp_path / "drugs/candidate/spec_pk1_oral.yml").exists()


@pytest.mark.parametrize("dose_token,job_dose,expected", [
    ("1,250-mg", 250, 2), ("1,250-mg", 1250, 0), ("1,25-mg", 25, 2),
])
def test_grouped_dose_cannot_supply_a_different_cl(tmp_path, monkeypatch, dose_token, job_dose, expected):
    body = f"After a {dose_token} dose, CL/F was 4 L/h. After a {job_dose}-mg dose, V/F was 18 L."
    code, job = run_spl_job(tmp_path, monkeypatch, body, dose_mg=job_dose)
    assert code == expected
    if code:
        assert "UNRESOLVED_STUDY_CONDITIONS" in job["reason_codes"]
        assert not (tmp_path / "drugs/candidate/spec_pk1_oral.yml").exists()
    else:
        assert job["pk"]["clearance"]["value"] == 4


@pytest.mark.parametrize("header,cell,job_dose,wrong,right", [
    ("Dose (mg)", "250", 250, "After a 1,250-mg dose", "After a 250-mg dose"),
    ("Dose (mg)", "250", 250, "After a 1 250-mg dose", "After a 250-mg dose"),
    ("Dose (mg)", "250", 250, "After a 1 250-mg dose", "After a 250-mg dose"),
    ("Dose (mg)", "250", 250, "After a 1 250-mg dose", "After a 250-mg dose"),
    ("Dose (mg)", "250", 250, "After a 1 250-mg dose", "After a 250-mg dose"),
    ("Dose (milligrams)", "1 250", 1250, "After a 250-mg dose", "After 1 250 milligrams"),
    ("Dose (mg)", "25", 25, "After a 1 25-mg dose", "After a 25-mg dose"),
    ("Dose (mg)", "250", 250, "After a dose of 500 milligrams", "After a quarter-dose of 0.25 grams"),
    ("Dose (mg)", "10", 10, "After a dose of 10 milligrams per kilogram", "After 10,000 micrograms"),
    ("Dose (mg)", "10", 10, "After a 10 mg kg⁻¹ dose", "After a 10-mg dose"),
    ("Dose (mg)", "10", 10, "After a 10 mg kg-1 dose", "After a 10-mg dose"),
    ("Dose (mg)", "2.4", 2.4, "After a 2.4 mg/(kg body weight) dose", "After a 2.4-mg dose"),
    ("Dose (mg)", "2.4", 2.4, "After 75 nanograms", "After a 2.4-mg dose"),
    ("Dose (mg)", "0.000075", 0.000075, "After a 2.4-mg dose", "After 75 nanograms"),
    ("Dose (mg)", "2.4", 2.4, "After two 2.4 mg tablets", "After a 2.4 mg tablet"),
    ("Dose (mg)", "2.4", 2.4, "After two 2.4 mg film-coated tablets", "After a 2.4 mg tablet"),
    ("Dose (mg)", "2.4", 2.4, "After a 12-mg dose", "After a 2.4-mg dose, Cmax was 100 ng/mL"),
    ("Day of study", "4", 2.4, "On Day 16", "On Day 4, 16 plasma samples were assayed"),
    ("Day of study", "4", 2.4, "On Day 16", "On Day 4, 16 PK plasma samples were assayed"),
    ("Dose (mg)", "2.4", 2.4, "After a 2.4 mg × kg−1 dose", "After a 2.4-mg dose"),
    ("Dose (mg)", "2.4", 2.4, "After a 2.4 mg/(kg (actual body weight)) dose", "After a 2.4-mg dose"),
    ("Dose (mg)", "2.4", 2.4, "After two 2.4 mg orally disintegrating tablets", "After a 2.4 mg tablet"),
    ("Dose (mg)", "2.4", 2.4, "After 2 × 2.4 mg", "After 2.4 mg"),
    ("Day of study", "1", 10, "On Days 2 and 7", "On Day 1"),
    ("Dose (mg)", "10", 10, "Pooling the groups given 2, 5, 10 mg", "On Day 1, 10 mg was administered"),
    ("Day of study", "1", 10, "Pooling samples on Day 1 and 7", "On Day 1, 8 healthy adults were studied"),
    ("Day of study", "1", 10, "On Day 7", "On Day 1, 8 of 10 evaluable healthy adults had complete profiles"),
    ("Day of study", "1", 10, "On Day 7", "On Day 1, 8 out of the 10 enrolled subjects completed follow-up"),
    ("Day of study", "1", 10, "Days 1, 7 were sampled", "On Day 1, 8 were sampled for pharmacokinetics"),
    ("Day of study", "1", 10, "Day 1, 7, and 10 were sampled", "On Day 1, 8 completed the study"),
    ("Day of study", "1", 10, "On Day 1.5", "On Day 1.0"),
    ("Dose (mg)", "10", 10, "After a 10 mg (per kg body weight) dose", "After a 10-mg dose (2 tablets)"),
    ("Dose (mg)", "10", 10, "Dose (mg): 2, 5, 10", "Dose (mg): 10"),
    ("Dose (mg)", "2", 2, "After a 1/2-mg dose", "After a 2-mg dose"),
    ("Dose (mg)", "2", 2, "After a 1⁄2-mg dose", "After a 2-mg dose"),
    ("Dose (mg)", "2", 2, "After a ½-mg dose", "After a 2-mg dose"),
])
def test_qualified_f_selects_the_applicable_source(tmp_path, monkeypatch, header, cell, job_dose, wrong, right):
    table = stratified_spl(header, [("Systemic clearance", cell, "4", "L/h"), ("Systemic volume of distribution", cell, "18", "L")])
    body = table + f"{wrong}, absolute oral bioavailability was 64%."
    monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: [])
    monkeypatch.setattr(harvest, "efetch_pubmed_abstract", lambda pmid: f"{right}, absolute oral bioavailability was 50%.")
    code, job = run_spl_job(tmp_path, monkeypatch, body, pubmed={"pmid": "1234"}, dose_mg=job_dose)
    assert code == 0 and job["pk"]["bioavailability_frac"] == 0.5
    folder = tmp_path / "drugs/candidate"
    pk = yaml.safe_load((folder / "pk.yml").read_text(encoding="utf-8"))
    assert yaml.safe_load((folder / "spec_pk1_oral.yml").read_text(encoding="utf-8"))["model"]["theta"]["F1"] == 0.5
    assert pk["pk_parsed"]["field_sources"]["bioavailability_frac"] == "pubmed"
    assert wrong in pk["pk_raw"]["text"]


@pytest.mark.parametrize("pmc", [False, True])
@pytest.mark.parametrize(("markup", "expected_text", "eligible"), [
    ("<i>Absolute oral</i> bioavailability was 50% after a 5-mg dose.",
     "Absolute oral bioavailability was 50% after a 5-mg dose.", True),
    ("In this <italic>in vivo</italic> study, absolute oral bioavailability was 50% after a 5-mg dose.",
     "In this in vivo study, absolute oral bioavailability was 50% after a 5-mg dose.", True),
    ("Absolute oral bioavailability was 50% after a dose of 5 mg kg<sup>−1</sup>.",
     "Absolute oral bioavailability was 50% after a dose of 5 mg kg−1.", False),
    ("Absolute oral bioavailability was 50% after a dose of 5 mg.kg<sup>−1</sup>.",
     "Absolute oral bioavailability was 50% after a dose of 5 mg.kg−1.", False),
])
def test_ncbi_xml_keeps_inline_dose_qualifiers(tmp_path, monkeypatch, pmc, markup, expected_text, eligible):
    xml = (f"<article><body><p>{markup}</p></body></article>" if pmc
           else f"<PubmedArticle><Abstract><AbstractText>{markup}</AbstractText></Abstract></PubmedArticle>")

    def fetch(url, timeout):
        assert "efetch.fcgi" in url and f"db={'pmc' if pmc else 'pubmed'}" in url
        return SimpleNamespace(text=xml, raise_for_status=lambda: None)

    monkeypatch.setattr(ncbi_eutils.requests, "get", fetch)
    monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: ["4321"] if pmc else [])
    text = ncbi_eutils.strip_xml_to_text(ncbi_eutils.efetch_pmc_fulltext_xml("4321")) if pmc else ncbi_eutils.efetch_pubmed_abstract("1234")
    assert text == expected_text
    table = stratified_spl("Dose (mg)", [("Systemic clearance", "5", "4", "L/h"), ("Systemic volume of distribution", "5", "18", "L")])
    code, job = run_spl_job(tmp_path, monkeypatch, table, pubmed={"pmid": "1234"}, dose_mg=5)
    folder = tmp_path / "drugs/candidate"
    if eligible:
        assert code == 0 and job["pk"]["bioavailability_frac"] == 0.5
        pk = yaml.safe_load((folder / "pk.yml").read_text(encoding="utf-8"))
        assert expected_text in pk["pk_raw"]["text"]
        assert pk["pk_parsed"]["field_sources"]["bioavailability_frac"] == "pubmed"
    else:
        assert code == 2 and "UNCONFIRMED_BIOAVAILABILITY" in job["reason_codes"]
        assert not (folder / "spec_pk1_oral.yml").exists()
        assert any(item.get("param") == "bioavailability" and item.get("reason") == "different_bioavailability_study_conditions"
                   and "kg-1" in item.get("context", "") for item in job["evidence"])


def test_pmc_xml_keeps_inline_text_in_its_paragraph():
    xml = "<article><body><p>At 5 mg<sup>−1</sup>.</p><p>In <italic>one</italic> group.</p></body></article>"
    assert ncbi_eutils.strip_xml_to_text(xml).splitlines() == ["At 5 mg−1.", "In one group."]


@pytest.mark.parametrize("body_f", [None, 0.5])
def test_pmc_reference_cannot_supply_bioavailability(tmp_path, monkeypatch, body_f):
    result = ("Absolute oral bioavailability was 50% after a 2.4-mg dose."
              if body_f is not None else "We did not measure absolute bioavailability.")
    xml = (
        '<pmc-articleset><article xmlns="urn:example:jats">'
        f'<body><sec><title>Results</title><p>{result}</p></sec></body>'
        '<back><ref-list><ref><element-citation publication-type="journal">'
        '<article-title>Absolute oral bioavailability was 59% after a 2.4-mg dose.</article-title>'
        '<pub-id pub-id-type="pmid">45681</pub-id>'
        '</element-citation></ref></ref-list></back></article></pmc-articleset>'
    )
    monkeypatch.setattr(harvest, "elink_pubmed_to_pmc", lambda ids: ["4321"])
    monkeypatch.setattr(harvest, "efetch_pmc_fulltext_xml", lambda pmcid: xml)
    table = stratified_spl("Dose (mg)", [
        ("Systemic clearance", "2.4", "4", "L/h"),
        ("Systemic volume of distribution", "2.4", "18", "L"),
    ])
    status, job = run_spl_job(tmp_path, monkeypatch, table, pubmed={"pmid": "1234"}, dose_mg=2.4)
    assert job["pk"]["bioavailability_frac"] == body_f
    spec = tmp_path / "drugs/candidate/spec_pk1_oral.yml"
    if body_f is None:
        assert status == 2 and "UNCONFIRMED_BIOAVAILABILITY" in job["reason_codes"]
        assert not spec.exists()
    else:
        assert status == 0
        assert yaml.safe_load(spec.read_text(encoding="utf-8"))["model"]["theta"]["F1"] == body_f
        assert job["field_sources"]["bioavailability_frac"] == "pubmed"


@pytest.mark.parametrize("header,selected,other,condition,value", [
    ("Sex (M/F)", "M (n=8)", "F", "sex", "male"),
    ("Day of study", "−1", "7", "day", "-1"),
])
@pytest.mark.parametrize("separate", [False, True])
def test_extra_structured_f_group_preserves_the_complete_pair(tmp_path, monkeypatch, header, selected, other, condition, value, separate):
    pair = [("Systemic clearance", selected, "4", "L/h"), ("Systemic volume of distribution", selected, "18", "L")]
    fs = [("Absolute oral bioavailability", other, "64", "%"), ("Absolute oral bioavailability", selected, "50", "%")]
    body = stratified_spl(header, fs) + stratified_spl(header, pair) if separate else stratified_spl(header, pair + fs)
    code, job = run_spl_job(tmp_path, monkeypatch, body)
    assert code == 0 and "UNRESOLVED_STUDY_CONDITIONS" not in job["reason_codes"]
    assert job["pk"]["bioavailability_frac"] == 0.5
    for param in ("clearance", "volume"):
        estimate = next(e for e in job["evidence"] if e["param"] == param and not e.get("reason"))
        assert estimate["study_conditions"][condition] == value
    pk = yaml.safe_load((tmp_path / "drugs/candidate/pk.yml").read_text(encoding="utf-8"))
    assert selected in pk["pk_raw"]["text"] and pk["pk_parsed"]["field_sources"]["bioavailability_frac"] == "dailymed"


@pytest.mark.parametrize("statement,expected", [
    ("Absolute oral bioavailability was 50% after a 2.4 mg dose, with Cmax of 100 ng/mL.", 0.5),
    ("Absolute oral bioavailability was 50% after a 2.4 mg dose, with peak plasma levels of 100 ng/mL.", 0.5),
    ("Absolute oral bioavailability was 50% after a 2.4 mg dose, with serum levels of 100 ng/mL.", 0.5),
    ("Absolute oral bioavailability was 50% after a 2.4 mg dose, with peak plasma levels of 100 to 200 ng/mL.", 0.5),
    ("Absolute oral bioavailability was 50% after a 2.4 mg dose, with peak plasma levels of 100 ng/mL to 200 ng/mL.", 0.5),
    ("Absolute oral bioavailability was 50% after two tablets each containing 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after two tablets, each containing 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after two tablets, each of which contained 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after two tablets with a strength of 2.4 mg each.", None),
    ("Absolute oral bioavailability was 50% after two tablets, 2.4 mg each.", None),
    ("Absolute oral bioavailability was 50% after 2,001 tablets each containing 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after 0.1 tablet containing 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after 2 capsules each containing 2.4 mg.", None),
    ("Absolute oral bioavailability was 50% after two 2.4 mg tablets.", None),
    ("Absolute oral bioavailability was 50% after one tablet containing 2.4 mg.", 0.5),
    ("Absolute oral bioavailability was 50% after 1 tablet containing 2.4 mg.", 0.5),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.2 mg (total dose of 2.4 mg).", 0.5),
    ("Absolute oral bioavailability was 50% after 2 capsules each containing 1200 micrograms (total dose of 2.4 mg).", 0.5),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.3 mg (total dose of 2.4 mg).", None),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.2 mg (total dose of 4.8 mg).", None),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.2 mg and a 2.4 mg dose.", None),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.2 mg (total dose of 2.4 mg/kg).", None),
    ("Absolute oral bioavailability was 50% after two tablets each containing 1.2 mg (total dose of 2.4 mg), and 5 mg was also administered.", None),
])
def test_f_requires_matching_total_dose_not_concentration_or_tablet_strength(tmp_path, monkeypatch, statement, expected):
    body = "Systemic clearance was 5 L/h. Systemic volume of distribution was 50 L. " + statement
    code, job = run_spl_job(tmp_path, monkeypatch, body, dose_mg=2.4)
    assert job["pk"]["bioavailability_frac"] == expected
    spec = tmp_path / "drugs/candidate/spec_pk1_oral.yml"
    if expected is None:
        assert code == 2 and "UNCONFIRMED_BIOAVAILABILITY" in job["reason_codes"]
        assert not spec.exists()
    else:
        assert code == 0 and yaml.safe_load(spec.read_text(encoding="utf-8"))["model"]["theta"]["F1"] == expected
