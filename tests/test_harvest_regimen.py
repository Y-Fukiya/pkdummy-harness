import csv
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

from tools.template_gen import normalize_route, slugify

pytest.importorskip("requests")
pytest.importorskip("lxml")
from tools import harvest_and_generate as harvest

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
        spec = yaml.safe_load(next((ROOT / "drugs" / slug).glob("spec_pk1_*.yml")).read_text())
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
        return {"ok": True, "pk": {"clearance": {"value": 1, "unit": "L/h"},
                                    "volume": {"value": 10, "unit": "L"}}, "text": "test input"}

    monkeypatch.setattr(harvest, "harvest_from_dailymed", fetch)
    monkeypatch.setattr(sys, "argv", ["harvest", "--jobs", str(path), "--repo", str(tmp_path)])
    assert harvest.main() == 2
    report = json.loads((tmp_path / "reports/harvest_report.json").read_text())
    assert [j["status"] for j in report["jobs"]] == ["failed", "ok"]
    assert calls == [name]
    excluded = list(csv.DictReader((tmp_path / "EXCLUDED.csv").read_text().splitlines()))
    assert [(row["drug"], row["reason"]) for row in excluded] == [("dAb2", "UNRESOLVED_REGIMEN")]
    assert [entry.name for entry in (tmp_path / "drugs").iterdir()] == [slug]
    actual = yaml.safe_load((folder / "spec_pk1_iv.yml").read_text())["regimen"]
    assert actual["arms"]["A"]["dose_mg"] == 21
    assert actual["arms"]["A"]["infusion_h"] == 0.25

    # Retry the resolved job on its own and keep the other outstanding exclusion.
    path.write_text(yaml.safe_dump([{"name": "another pending drug"}, {"name": "dAb2", "dose_mg": 3, "pubmed": False}]))
    assert harvest.main() == 2
    path.write_text(yaml.safe_dump([{"name": "dAb2", "dose_mg": 3, "pubmed": False}]))
    assert harvest.main() == 0
    excluded = list(csv.DictReader((tmp_path / "EXCLUDED.csv").read_text().splitlines()))
    assert [row["drug"] for row in excluded] == ["another pending drug"]
