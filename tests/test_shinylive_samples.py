from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tools.build_shinylive_samples import AUDIT_FILE, METHOD_FILES, SAMPLE_FIELDS, check_bundle, display_route, sampling_override, summarize_csv


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "shiny/samples/data"


def test_published_snapshot_has_all_37_drugs_and_valid_hashes():
    subprocess.run(
        [sys.executable, "tools/build_shinylive_samples.py", "--check", "--root", "."],
        cwd=ROOT,
        check=True,
    )
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    with (ROOT / "INDEX.csv").open(newline="", encoding="utf-8") as handle:
        slugs = {row["slug"] for row in csv.DictReader(handle)}
    assert {row["slug"] for row in catalog} == slugs
    assert len(catalog) == 37
    assert {row["subjects"] for row in catalog} == {50}
    for row in catalog:
        metadata = json.loads((DATA / row["slug"] / "metadata.json").read_text(encoding="utf-8"))
        assert metadata["run"]["engine"] == "mrgsolve"
        assert row["validation_status"] == metadata["validation"]["status"]
        assert row["route"] == display_route(metadata["spec"], metadata["run"]["route"])


@pytest.mark.parametrize(
    ("filename", "field"),
    [
        ("spec_pk1_oral.yml", rb"  theta:\n    CL: "),
        ("pk.yml", rb"  half_life_h: "),
        ("targets.yml", rb"  auc:\n    type: [^\n]+\n    value: "),
    ],
)
def test_snapshot_rejects_single_changed_source_value(tmp_path, filename, field):
    shutil.copytree(ROOT / "drugs", tmp_path / "drugs")
    ledger = Path("docs/parameters/DOSE_CITATIONS.csv")
    (tmp_path / ledger.parent).mkdir(parents=True)
    shutil.copyfile(ROOT / ledger, tmp_path / ledger)
    shutil.copyfile(ROOT / ledger.parent / AUDIT_FILE, tmp_path / ledger.parent / AUDIT_FILE)
    for name in METHOD_FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, tmp_path / name)

    source = tmp_path / "drugs/apixaban" / filename
    original = source.read_bytes()
    # Change just one numeric token, preserving comments and all other source bytes.
    changed, count = re.subn(rb"^(" + field + rb")([\d.]+)$", rb"\g<1>-123.45", original, flags=re.M)
    assert count == 1
    source.write_bytes(changed)
    with pytest.raises(ValueError, match="apixaban/" + re.escape(filename)):
        check_bundle(DATA, tmp_path)


def test_sublingual_route_is_not_relabeled_as_gastrointestinal_oral():
    assert display_route({"regimen": {"route": "sublingual"}}, "oral") == "sublingual"
    assert display_route({"regimen": {"route": "iv"}}, "iv_infusion") == "iv_infusion"
    catalog = json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))
    assert next(row for row in catalog if row["slug"] == "sufentanil")["route"] == "sublingual"


def test_summary_excludes_dose_events_preserves_csv_precision_and_quantiles(tmp_path):
    raw = tmp_path / "sim.csv"
    rows = []
    for subject, concentration in ((1, "1.123456789012345"), (2, "3.123456789012345")):
        base = dict.fromkeys(SAMPLE_FIELDS, "0")
        base.update(ID=str(subject), IPRED=concentration, DV="2.987654321098765", CONC_UNIT="ng/mL")
        rows.extend([{**base, "EVID": "0"}, {**base, "IPRED": "9999", "EVID": "1"}])
    with raw.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[*SAMPLE_FIELDS, "EVID"])
        writer.writeheader()
        writer.writerows(rows)
    profiles, samples = summarize_csv(raw)
    assert len(samples) == 2
    assert samples[0]["DV"] == "2.987654321098765"
    assert profiles[0]["N"] == 2
    assert profiles[0]["IPRED_MEDIAN"] == pytest.approx(2.123456789012345)
    assert profiles[0]["IPRED_P05"] == pytest.approx(1.223456789012345)
    assert profiles[0]["IPRED_P95"] == pytest.approx(3.023456789012345)


def test_nondivisible_horizon_is_extended_without_modifying_spec():
    spec = {"sampling": {"t_end_h": 3938.4000000000005, "dt_h": 0.5}}
    assert sampling_override(spec) == ["--t-end-h", "3938.5"]
    assert spec["sampling"]["t_end_h"] == 3938.4000000000005
    assert sampling_override({"sampling": {"t_end_h": 72.0, "dt_h": 0.1}}) == []


def test_method_code_change_requires_a_new_bundle(tmp_path):
    shutil.copytree(ROOT / "docs/parameters", tmp_path / "docs/parameters")
    for name in METHOD_FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, tmp_path / name)
    changed = tmp_path / "tools/nca_units.py"
    changed.write_text(changed.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="numerical method"):
        check_bundle(DATA, tmp_path)


def test_snapshot_rejects_corrupted_csv(tmp_path):
    copy = tmp_path / "data"
    shutil.copytree(DATA, copy)
    with (copy / "apixaban/samples.csv").open("a", encoding="utf-8") as handle:
        handle.write("corruption\n")
    with pytest.raises(ValueError, match="checksum mismatch"):
        check_bundle(copy)


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="Rscript is required")
def test_shiny_server_filters_and_renders_saved_results():
    probe = subprocess.run(["Rscript", "-e", "quit(status=ifelse(requireNamespace('shiny',quietly=TRUE) && requireNamespace('jsonlite',quietly=TRUE),0,1))"], capture_output=True)
    if probe.returncode:
        pytest.skip("shiny and jsonlite are required")
    script = r'''
      source("app.R", local=TRUE)
      shiny::testServer(server, {
        for (slug in catalog$slug) {
          session$setInputs(drug=slug, scale="linear", subject="all", measure="DV", source_file="pk.yml")
          stopifnot(nrow(selected()) == 500, length(unique(selected()$ID)) == 50)
          stopifnot(nrow(profiles()) > 1, nzchar(output$source_text),
                    grepl("比較対象", output$validation), grepl("共通の採血時点", output$coverage),
                    grepl("調整済みR2", output$terminal_fits), grepl("12月2日", as.character(output$validation_notes$html)))
          stopifnot(!is.null(output$profile), !is.null(output$observations))
          note <- as.character(output$fit_note$html)
          stopifnot(grepl("個人別半減期の中央値", note))
          if (slug == "alprazolam") stopifnot(grepl("算術平均", note))
          session$setInputs(subject="1", scale="log", measure="IPRED")
          stopifnot(nrow(selected()) == 10, all(selected()$ID == 1))
          stopifnot(!is.null(output$profile), !is.null(output$observations))
        }
      })
    '''
    result = subprocess.run(["Rscript", "-e", script], cwd=ROOT / "shiny/samples", capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_sample_dose_is_checked_even_when_csv_checksum_matches(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    path = data / "aciclovir" / "samples.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = reader.fieldnames
    rows[0]["DOSE_MG"] = "100"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"]["aciclovir/samples.csv"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (data / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Sample dose differs"):
        check_bundle(data)


@pytest.mark.parametrize("which", ["validation", "sampled_ipred_summary"])
def test_snapshot_verifies_the_explicit_median_for_both_grids(tmp_path, which):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    path = data / "alprazolam/metadata.json"
    metadata = json.loads(path.read_text(encoding="utf-8"))
    summary = metadata[which]["summary"] if which == "validation" else metadata[which]
    assert summary["half_life_target_declared_summary"] == "arithmetic_mean"
    assert summary["half_life_comparison_statistic_source"] == "runtime_override"
    summary["half_life_comparison_statistic_source"] = "fixture_default"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"]["alprazolam/metadata.json"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="half-life comparison"):
        check_bundle(data)


def test_profiles_use_iv_bolus_right_limit_but_samples_retain_predose(tmp_path):
    row = dict.fromkeys(SAMPLE_FIELDS, "0")
    row.update(ID="1", DOSE_PHASE="PREDOSE", IPRED_0PLUS="12.5", EVID="0")
    path = tmp_path / "simulation.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=row)
        writer.writeheader()
        writer.writerow(row)
    profiles, samples = summarize_csv(path)
    assert profiles[0]["IPRED_MEDIAN"] == 12.5
    assert samples[0]["IPRED"] == "0"
    assert samples[0]["DOSE_PHASE"] == "PREDOSE"


def test_snapshot_historical_audit_is_distinct_from_new_coverage_check():
    catalog = {row["slug"]: row for row in json.loads((DATA / "catalog.json").read_text(encoding="utf-8"))}
    for slug in ("motavizumab_yte", "motavizumab_medi_524", "tefibazumab"):
        metadata = json.loads((DATA / slug / "metadata.json").read_text(encoding="utf-8"))
        summary = metadata["validation"]["summary"]
        assert catalog[slug]["historical_python_status"] == "OK"
        assert catalog[slug]["validation_status"] in {"WARN", "FAILED"}
        assert summary["n_auc_extrapolated_gt20"] == 50
        assert summary["auc_extrapolated_pct_median"] > 70
    cda1 = json.loads((DATA / "cda1/metadata.json").read_text(encoding="utf-8"))
    assert cda1["sampled_ipred_summary"]["n_auc_extrapolated_gt20"] == 50
    assert cda1["validation"]["summary"]["n_auc_extrapolated_gt20"] == 0
