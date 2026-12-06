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
import yaml

from tools.build_shinylive_samples import AUDIT_FILE, METHOD_FILES, SAMPLE_FIELDS, check_bundle, display_route, sampling_override, summarize_csv, verified_raw_hashes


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


def test_run_cache_observes_each_context_source_on_rebuild(tmp_path):
    if shutil.which("Rscript") is None or subprocess.run(
        ["Rscript", "-e", "quit(status=!(requireNamespace('yaml', quietly=TRUE) && requireNamespace('mrgsolve', quietly=TRUE)))"],
        capture_output=True,
    ).returncode:
        pytest.skip("Rscript with mrgsolve and yaml is required")
    slug = "alprazolam"
    shutil.copytree(ROOT / "tools", tmp_path / "tools")
    drug = tmp_path / "drugs" / slug
    shutil.copytree(ROOT / "drugs" / slug, drug)
    for name, key in (("INDEX.csv", "slug"), ("docs/parameters/DOSE_CITATIONS.csv", "drug"),
                      (f"docs/parameters/{AUDIT_FILE}", "drug")):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with (ROOT / name).open(encoding="utf-8", newline="") as src, target.open("w", encoding="utf-8", newline="") as dst:
            reader = csv.DictReader(src)
            writer = csv.DictWriter(dst, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(row for row in reader if row[key] == slug)
    cli = [sys.executable, "tools/build_shinylive_samples.py", "--root", ".", "--out", "data"]

    def rebuild(seed=20261028, run_dir="runs"):
        subprocess.run([*cli, "--run-dir", run_dir, "--subjects", "2", "--seed", str(seed)], cwd=tmp_path, check=True)
        return json.loads((tmp_path / "data" / slug / "metadata.json").read_text(encoding="utf-8"))

    first = rebuild()
    assert first["run"]["fixture_context"]["simulation_validity"]["status"] == "not_assessed"
    assert rebuild()["run"] == first["run"]
    pk_path = drug / "pk.yml"
    pk = yaml.safe_load(pk_path.read_text(encoding="utf-8"))
    pk["simulation_validity"] = {"status": "clinical_hold", "reasons": ["Updated assessment"]}
    pk_path.write_text(yaml.safe_dump(pk, allow_unicode=True), encoding="utf-8")
    second = rebuild()
    assert second["run"]["fixture_context"]["simulation_validity"] == pk["simulation_validity"]
    assert second["run"]["fixture_context"]["dose_purpose"] == "source_referenced_simulation"
    target_path = drug / "targets.yml"
    targets = yaml.safe_load(target_path.read_text(encoding="utf-8"))
    targets["scenario"]["purpose"] = "computational_stress_test"
    target_path.write_text(yaml.safe_dump(targets, allow_unicode=True), encoding="utf-8")
    third = rebuild()
    assert third["run"]["fixture_context"]["dose_purpose"] == "computational_stress_test"
    assert third["run"]["fixture_context"]["simulation_validity"] == pk["simulation_validity"]
    assert first["raw_sha256"] == second["raw_sha256"] == third["raw_sha256"]

    raw_path = tmp_path / "runs" / slug / "sim_full.csv"
    previous_raw = raw_path.read_bytes()

    # A receipt can describe the requested seed while its intact, hashed R files came from an older run.
    receipt_path = tmp_path / "runs" / slug / "request.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["request"]["seed"] = 999
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    repaired = rebuild(seed=999)
    clean = rebuild(seed=999, run_dir="clean_runs")
    assert repaired["run"]["settings"]["seed"] == 999
    assert repaired["raw_sha256"] == clean["raw_sha256"] != third["raw_sha256"]
    # Keep the correct seed-999 R manifest, mix in only the old CSV, and refresh the receipt digest.
    raw_path.write_bytes(previous_raw)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["raw_sha256"] = hashlib.sha256(previous_raw).hexdigest()
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    assert rebuild(seed=999)["raw_sha256"] == clean["raw_sha256"]
    # Older R manifests do not bind the output bytes to the run settings.
    run_manifest = raw_path.with_suffix(".csv.manifest.yml")
    legacy = yaml.safe_load(run_manifest.read_text(encoding="utf-8"))
    del legacy["output_checksum"]
    run_manifest.write_text(yaml.safe_dump(legacy), encoding="utf-8")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["manifest_sha256"] = hashlib.sha256(run_manifest.read_bytes()).hexdigest()
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
    upgraded = rebuild(seed=999)
    assert upgraded["raw_sha256"] == clean["raw_sha256"]
    assert upgraded["run"]["output_checksum"] == clean["run"]["output_checksum"]
    subprocess.run([*cli, "--check"], cwd=tmp_path, check=True)


@pytest.mark.parametrize("algorithm", ["sha256", "md5"])
def test_raw_output_checksum_verifies_both_standard_r_algorithms(tmp_path, algorithm):
    raw = tmp_path / "sim.csv"
    raw.write_bytes(b"ID,TIME_H,CP\r\n1,0,0\r\n")
    digest = hashlib.new(algorithm, raw.read_bytes(), usedforsecurity=False).hexdigest()
    manifest = {"output_checksum": {"algorithm": algorithm, "digest": digest}}
    assert verified_raw_hashes(raw, manifest)["raw_" + algorithm] == digest
    raw.write_bytes(b"ID,TIME_H,CP\n1,0,0\n")
    with pytest.raises(ValueError, match="Raw CSV differs"):
        verified_raw_hashes(raw, manifest)


def test_snapshot_rejects_seed_different_from_run(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    path = data / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["seed"] += 1
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="run seed differs"):
        check_bundle(data)


@pytest.mark.parametrize("field", ["simulation_validity", "dose_purpose", "half_life_check"])
def test_snapshot_checks_run_context_even_when_metadata_checksum_matches(tmp_path, field):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    name = "alprazolam/metadata.json"
    path = data / name
    metadata = json.loads(path.read_text(encoding="utf-8"))
    context = metadata["run"]["fixture_context"]
    if field == "simulation_validity":
        context[field] = {"status": "clinical_hold", "reasons": ["Superseded assessment"]}
    elif field == "dose_purpose":
        context[field] = "computational_stress_test"
    else:
        context[field]["reported_h"] *= 2
    path.write_text(json.dumps(metadata), encoding="utf-8")
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="fixture context " + field):
        check_bundle(data)


def test_canonical_check_recomputes_published_auc_comparison(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(DATA, data)
    name = "alprazolam/metadata.json"
    path = data / name
    metadata = json.loads(path.read_text(encoding="utf-8"))
    row = next(item for item in metadata["validation"]["comparisons"] if item["label"] == "targets.auc")
    row["expected"] /= 10
    row["rel_error"] = abs(row["observed"] - row["expected"]) / row["expected"]
    row["status"] = "FAILED"
    path.write_text(json.dumps(metadata), encoding="utf-8")
    manifest_path = data / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="recomputed full-grid validation comparisons"):
        check_bundle(data, ROOT)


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
@pytest.mark.parametrize("language", ["ja", "en"])
def test_shiny_server_filters_and_renders_saved_results(language):
    probe = subprocess.run(["Rscript", "-e", "quit(status=ifelse(requireNamespace('shiny',quietly=TRUE) && requireNamespace('jsonlite',quietly=TRUE),0,1))"], capture_output=True)
    if probe.returncode:
        pytest.skip("shiny and jsonlite are required")
    script = r'''
      source("app.R", local=TRUE)
      language <- commandArgs(trailingOnly=TRUE)[[1]]
      en <- language == "en"
      nav_context <- list(language=language, docsBase="/project/", switchUrl="?lang=ja",
                      drug="cda1", tab="validation")
      html <- as.character(viewer_ui(nav_context, translator(language)))
      doc_base <- if (en) "/project/en/" else "/project/"
      for (path in c("", "guide/#r", "guide/#ai", "features/#blq", "dose-review/"))
        stopifnot(grepl(paste0('href="', doc_base, path, '"'), html, fixed=TRUE))
      stopifnot(grepl('value="cda1" selected', html, fixed=TRUE))
      stopifnot(grepl(if (en) "Download sampling CSV" else "採血CSVを保存", html, fixed=TRUE))
      if (en) stopifnot(!grepl("[ぁ-んァ-ン]", html))
      shiny::testServer(server, {
        session$setInputs(viewer_context=nav_context)
        for (slug in catalog$slug) {
          session$setInputs(drug=slug, scale="linear", subject="all", measure="DV", source_file="pk.yml")
          stopifnot(nrow(selected()) == 500, length(unique(selected()$ID)) == 50)
          stopifnot(nrow(profiles()) > 1, nzchar(output$source_text),
                    grepl(if (en) "Comparison" else "比較対象", output$validation),
                    grepl(if (en) "Shared sampling times" else "共通の採血時点", output$coverage),
                    grepl(if (en) "Adjusted R" else "調整済みR2", output$terminal_fits),
                    grepl(if (en) "2 Dec" else "12月2日", as.character(output$validation_notes$html)))
          stopifnot(!is.null(output$profile), !is.null(output$observations))
          assumptions <- if (en) "Clearance basis assumed for the simulation" else "モデル実行時に仮定したクリアランスの区分"
          stopifnot(grepl(assumptions, output$parameters, fixed=TRUE) == (slug == "clarithromycin"))
          if (slug == "clarithromycin") {
            stopifnot(grepl(if (en) "Unconfirmed" else "未確認", output$parameters, fixed=TRUE),
                      grepl(if (en) "Apparent" else "見かけ値", output$parameters, fixed=TRUE))
          }
          note <- as.character(output$fit_note$html)
          stopifnot(grepl(if (en) "median individual half-life" else "個人別半減期の中央値", note))
          if (slug == "alprazolam") {
            stopifnot(grepl(if (en) "arithmetic mean" else "算術平均", note))
            csv <- read.csv(output$download_samples)
            stopifnot(identical(csv, samples()))
          }
          session$setInputs(subject="1", scale="log", measure="IPRED")
          stopifnot(nrow(selected()) == 10, all(selected()$ID == 1))
          stopifnot(!is.null(output$profile), !is.null(output$observations))
        }
      })
    '''
    result = subprocess.run(["Rscript", "--vanilla", "-e", script, language], cwd=ROOT / "shiny/samples", capture_output=True, text=True)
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
