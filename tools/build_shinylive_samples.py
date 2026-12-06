#!/usr/bin/env python3
"""Build an auditable, precomputed mrgsolve result bundle for the R viewer."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import shutil
import statistics
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import yaml

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_SCHEMA_VERSION = 3
MAX_PROFILE_TIMES = 201
SAMPLE_TIMES = (0, 0.5, 1, 2, 4, 8, 12, 24, 48, 72)
PROFILE_FIELDS = ("TIME_H", "N", "IPRED_MEDIAN", "IPRED_P05", "IPRED_P95")
SAMPLE_FIELDS = ("ID", "TIME_H", "DOSE_PHASE", "IPRED", "DV", "CONC_UNIT", "DOSE_MG", "ROUTE", "WT", "AGE", "SEX", "V_I", "IPRED_0PLUS")
AUDIT_FILE = "DOSE_EVENT_AUDIT_20261202.csv"
# Compare both published sets of model predictions using the same population
# summary, even when the source target describes another statistic.
VIEWER_HALF_LIFE_STATISTIC = "median"
METHOD_FILES = ("tools/build_shinylive_samples.py", "tools/mrgsolve_runner.R", "tools/validate_simulation.py",
                "tools/pharmacology_review.py", "tools/assay.py", "tools/nca_units.py", "tools/dose_regimen.py", "tools/pc_timing.py",
                "tools/export_fixture_context.py", "tools/simulation_assessment.py", "tools/simulation_rows.py",
                "tools/__init__.py")


def method_hashes(root: Path) -> dict[str, str]:
    # Source code may be checked out with CRLF on Windows. Hash LF text here,
    # while archived simulation inputs and result files retain their byte hashes.
    return {name: hashlib.sha256((root / name).read_text(encoding="utf-8").encode()).hexdigest()
            for name in METHOD_FILES}


def read_audit(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    audit = {row["drug"]: row["python_pk_validation_status"] for row in rows}
    if len(audit) != len(rows) or not set(audit.values()) <= {"OK", "WARN", "FAILED"}:
        raise ValueError("Invalid historical Python audit")
    return audit


def sampling_override(spec: dict) -> list[str]:
    """Extend a non-divisible horizon to the next grid point, without editing PK."""
    end = float(spec["sampling"]["t_end_h"])
    dt = float(spec["sampling"]["dt_h"])
    if math.isclose(end / dt, round(end / dt), abs_tol=1e-8, rel_tol=0):
        return []
    return ["--t-end-h", str(math.ceil(end / dt) * dt)]


def display_route(spec: dict, runner_route: str) -> str:
    # The runner uses its oral equation for the sublingual fixture as well.
    if spec["regimen"]["route"] in {"sl", "sublingual"}:
        return "sublingual"
    return runner_route


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict], fields: tuple[str, ...]) -> str:
    """Hash the exact UTF-8 projection of the verified raw rows as it is generated."""
    with io.StringIO(newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        content = stream.getvalue().encode("utf-8")
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest()


def display_times(times: list[float], limit: int) -> list[float]:
    if len(times) <= limit:
        return times
    return [times[round(i * (len(times) - 1) / (limit - 1))] for i in range(limit)]


def profile_point(time: float, observations: list[float]) -> dict:
    values = sorted(observations)

    def quantile(p: float) -> float:
        position = (len(values) - 1) * p
        low = math.floor(position)
        return values[low] + (position - low) * (values[math.ceil(position)] - values[low])

    return {"TIME_H": time, "N": len(values), "IPRED_MEDIAN": statistics.median(values),
            "IPRED_P05": quantile(0.05), "IPRED_P95": quantile(0.95)}


def summarize_csv(path: Path, max_times: int = MAX_PROFILE_TIMES) -> tuple[list[dict], list[dict]]:
    """Summarize observations only; sampled values retain their original CSV text.

    Quantiles use linear interpolation (R quantile type 7). Display thinning
    selects existing time points and retains both endpoints; it is not a new
    simulation or an NCA integration grid.
    """
    if max_times < 2:
        raise ValueError("max_times must be at least 2")
    by_time: dict[float, list[float]] = defaultdict(list)
    samples = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["EVID"] != "0":
                continue
            time = float(row["TIME_H"])
            value = float(row["IPRED"])
            if not math.isfinite(time) or not math.isfinite(value):
                raise ValueError(f"Non-finite observation in {path}")
            if value < 0:
                raise ValueError(f"Negative IPRED in {path}")
            # IV bolus samples at t=0 are predose. The mathematical concentration
            # curve starts at the right-hand limit, which is stored separately.
            right_limit = row.get("IPRED_0PLUS") if row["DOSE_PHASE"] == "PREDOSE" else None
            profile_value = float(right_limit) if time == 0 and right_limit else value
            if not math.isfinite(profile_value) or profile_value < 0:
                raise ValueError(f"Invalid post-dose right limit in {path}")
            by_time[time].append(profile_value)
            if time in SAMPLE_TIMES:
                samples.append({key: row[key] for key in SAMPLE_FIELDS})
    times = sorted(by_time)
    if not times:
        raise ValueError(f"No observations in {path}")
    return [profile_point(t, by_time[t]) for t in display_times(times, max_times)], samples


def run_seed_matches(manifest: dict, expected: int) -> bool:
    settings = manifest.get("settings")
    seed = settings.get("seed") if isinstance(settings, dict) else None
    return type(expected) is int and type(seed) is int and seed == expected


def run_checksum_field(manifest: dict) -> str:
    stamp = manifest.get("output_checksum")
    if not isinstance(stamp, dict) or stamp.get("algorithm") not in ("sha256", "md5"):
        raise ValueError("R manifest lacks a supported raw CSV checksum")
    digest = stamp.get("digest")
    size = 64 if stamp["algorithm"] == "sha256" else 32
    if not isinstance(digest, str) or len(digest) != size or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid raw CSV checksum in the R manifest")
    return "raw_" + stamp["algorithm"]


def verified_raw_hashes(raw: Path, manifest: dict) -> dict[str, str]:
    field = run_checksum_field(manifest)
    hashes = {"raw_sha256": sha256(raw)}
    if field == "raw_md5":
        hashes[field] = hashlib.md5(raw.read_bytes(), usedforsecurity=False).hexdigest()
    if hashes[field] != manifest["output_checksum"]["digest"]:
        raise ValueError("Raw CSV differs from the checksum recorded by the R runner")
    return hashes


def cached_run(receipt: Path, raw: Path, manifest_path: Path, request: dict) -> tuple[dict, dict[str, str]] | None:
    """Return the verified R manifest and raw file hashes, or rerun after a cache mismatch."""
    try:
        cached = json.loads(receipt.read_text(encoding="utf-8"))
        if cached["request"] != request or cached["manifest_sha256"] != sha256(manifest_path):
            return None
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        if isinstance(manifest, dict) and run_seed_matches(manifest, request["seed"]):
            hashes = verified_raw_hashes(raw, manifest)
            if hashes["raw_sha256"] == cached["raw_sha256"]:
                return manifest, hashes
    except (FileNotFoundError, ValueError, KeyError, TypeError, yaml.YAMLError):
        pass
    return None


def build_bundle(root: Path, destination: Path, run_dir: Path, subjects: int, seed: int) -> None:
    from tools.validate_harness_config import parse_seed
    from tools.validate_simulation import HARNESS_VERSION, NCA_RECALC_METHOD, validate_simulation

    seed = parse_seed(seed, for_r=True)

    method = method_hashes(root)
    ledger = root / "docs/parameters/DOSE_CITATIONS.csv"
    if not ledger.is_file():
        raise ValueError("Select a source checkout containing docs/parameters/DOSE_CITATIONS.csv with --root.")
    specs = sorted((root / "drugs").glob("*/spec_pk1_*.yml"))
    with (root / "INDEX.csv").open(newline="", encoding="utf-8") as handle:
        expected = {row["slug"] for row in csv.DictReader(handle)}
    if {p.parent.name for p in specs} != expected or len(specs) != len(expected):
        raise ValueError("Each catalog drug must have exactly one spec")
    destination.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    runtime = subprocess.run(
        ["Rscript", "-e", 'cat(R.version.string, as.character(packageVersion("mrgsolve")), as.character(packageVersion("yaml")), sep=" / ")'],
        check=True, capture_output=True, text=True,
    ).stdout
    # Only replace a complete bundle, so failed simulation cannot publish partial data.
    with tempfile.TemporaryDirectory(prefix="samples-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "data"
        stage.mkdir()
        shutil.copyfile(root / "tools/mrgsolve_runner.R", stage / "mrgsolve_runner.R.txt")
        shutil.copyfile(ledger, stage / "DOSE_CITATIONS.csv")
        audit_path = root / "docs/parameters" / AUDIT_FILE
        shutil.copyfile(audit_path, stage / AUDIT_FILE)
        historical = read_audit(audit_path)
        if set(historical) != expected:
            raise ValueError("Historical audit and runnable drug lists differ")
        catalog = []
        for index, spec_path in enumerate(specs, 1):
            slug = spec_path.parent.name
            print(f"[{index}/{len(specs)}] {slug}", flush=True)
            raw = run_dir / slug / "sim_full.csv"
            raw.parent.mkdir(parents=True, exist_ok=True)
            spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
            override = sampling_override(spec)
            command = ["Rscript", str(root / "tools/mrgsolve_runner.R"), "--spec", str(spec_path),
                       "--out", str(raw), "--n-subjects", str(subjects), "--seed", str(seed), *override]
            pk_path = spec_path.parent / "pk.yml"
            targets_path = spec_path.parent / "targets.yml"
            # The R run manifest records context from all three source files.
            request = {"spec_sha256": sha256(spec_path), "pk_sha256": sha256(pk_path),
                       "targets_sha256": sha256(targets_path), "runner_sha256": sha256(root / "tools/mrgsolve_runner.R"),
                       "subjects": subjects, "seed": seed, "sampling_override": override, "runtime": runtime}
            raw_manifest = Path(f"{raw}.manifest.yml")
            receipt = raw.parent / "request.json"
            cached = cached_run(receipt, raw, raw_manifest, request)
            if cached is None:
                completed = subprocess.run(command, cwd=root, capture_output=True, text=True)
                (raw.parent / "run.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
                if completed.returncode:
                    raise RuntimeError(f"mrgsolve failed for {slug}: {completed.stdout}{completed.stderr}")
                manifest = yaml.safe_load(raw_manifest.read_text(encoding="utf-8"))
                if not run_seed_matches(manifest, seed):
                    raise ValueError(f"R run seed differs from the requested seed: {slug}")
                hashes = verified_raw_hashes(raw, manifest)
                write_json(receipt, {"request": request, "raw_sha256": hashes["raw_sha256"],
                                     "manifest_sha256": sha256(raw_manifest)})
            else:
                manifest, hashes = cached
            pk = yaml.safe_load(pk_path.read_text(encoding="utf-8"))
            validation = validate_simulation(raw, pk_path, targets_path, spec_yml=spec_path,
                                             half_life_comparison_statistic=VIEWER_HALF_LIFE_STATISTIC)
            profiles, samples = summarize_csv(raw)
            folder = stage / slug
            folder.mkdir()
            if sha256(raw) != hashes["raw_sha256"]:
                raise ValueError(f"Raw CSV changed while generating the display files: {slug}")
            csv_provenance = {
                "raw_sha256": hashes["raw_sha256"],
                "profiles_sha256": write_csv(folder / "profiles.csv", profiles, PROFILE_FIELDS),
                "samples_sha256": write_csv(folder / "samples.csv", samples, SAMPLE_FIELDS),
            }
            # The ten published sampling times can cover much less than the full
            # spec grid. Check the available IPRED samples on that schedule too.
            sampled = validate_simulation(folder / "samples.csv", pk_path, targets_path, spec_yml=spec_path,
                                          solver_manifest_path=raw_manifest,
                                          half_life_comparison_statistic=VIEWER_HALF_LIFE_STATISTIC)
            inputs = {}
            for source in (pk_path, targets_path, spec_path):
                text = source.read_bytes().decode("utf-8")
                inputs[source.name] = {"sha256": sha256(source), "text": text}
            # Remove machine-specific paths; keep numerical settings unchanged.
            for key in ("spec", "output", "model_code"):
                manifest.pop(key, None)
            context = manifest.get("fixture_context", {}).get("context_source", {})
            for key, source in (("spec_path", spec_path), ("pk_path", pk_path), ("targets_path", targets_path)):
                if key in context:
                    context[key] = source.relative_to(root).as_posix()
            metadata = {"slug": slug, "name": pk["name"], "pk": pk, "spec": spec,
                        "inputs": inputs, "run": manifest, "validation": asdict(validation),
                        **hashes, "csv_provenance": csv_provenance, "display_grid_points": len(profiles),
                        "sampling_override": override, "sampled_ipred_summary": sampled.summary,
                        "historical_python_status": historical[slug]}
            write_json(folder / "metadata.json", metadata)
            catalog.append({"slug": slug, "name": pk["name"], "route": display_route(spec, manifest["route"]),
                            "subjects": manifest["counts"]["subjects"],
                            "concentration_unit": manifest["units"]["concentration"],
                            "validation_status": validation.status,
                            "historical_python_status": historical[slug],
                            "t_end_h": profiles[-1]["TIME_H"]})
        write_json(stage / "catalog.json", catalog)
        files = {p.relative_to(stage).as_posix(): sha256(p) for p in sorted(stage.rglob("*")) if p.is_file()}
        write_json(stage / "manifest.json", {
            "schema_version": SNAPSHOT_SCHEMA_VERSION, "harness_version": HARNESS_VERSION, "nca_recalc_method": NCA_RECALC_METHOD,
            "half_life_comparison_statistic": VIEWER_HALF_LIFE_STATISTIC,
            "method_file_sha256_lf": method, "historical_audit": AUDIT_FILE,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "engine": "mrgsolve", "drug_count": len(catalog), "subjects_per_drug": subjects,
            "seed": seed, "sample_times_h": SAMPLE_TIMES, "files": files,
            "profile_summary": "IPRED median and 5th/95th percentiles (R type 7), all subjects; IV bolus curve uses the right-hand limit at zero while the sample remains predose; at most 201 original grid points including endpoints.",
            "sampling_policy": "If t_end_h is not a multiple of dt_h, extend the runtime horizon to the next grid point. Record the override; never edit the source spec or PK values.",
            "scope": "Single-dose synthetic fixtures; not clinical observations. Browser displays precomputed runs; no mrgsolve compilation in webR.",
        })
        check_bundle(stage, root)
        backup = stage.parent / "previous"
        if destination.exists():
            destination.rename(backup)
        try:
            stage.rename(destination)
        except OSError:
            if backup.exists():
                backup.rename(destination)
            raise


def check_run_context(metadata: dict, slug: str) -> None:
    """Verify the R manifest against the original inputs, even in an offline snapshot."""
    from tools.export_fixture_context import validate_context
    from tools.simulation_assessment import assess_fixture

    inputs = metadata["inputs"]
    specs = [name for name in inputs if name.startswith("spec_pk1_") and name.endswith(".yml")]
    if len(specs) != 1 or set(inputs) != {"pk.yml", "targets.yml", specs[0]}:
        raise ValueError(f"Invalid fixture context inputs: {slug}")
    spec_name = specs[0]
    pk = yaml.safe_load(inputs["pk.yml"]["text"])
    targets = yaml.safe_load(inputs["targets.yml"]["text"])
    spec = yaml.safe_load(inputs[spec_name]["text"])
    if metadata["pk"] != pk or metadata["spec"] != spec:
        raise ValueError(f"Published PK or spec differs from the archived fixture inputs: {slug}")
    context = validate_context(metadata["run"].get("fixture_context"))
    validity = context["simulation_validity"]
    # R's YAML emitter can serialize one correction note as a scalar.
    if isinstance(validity.get("correction_notes"), str):
        validity["correction_notes"] = [validity["correction_notes"]]
    scenario = targets.get("scenario") or {}
    paths = {"pk_path": "pk.yml", "targets_path": "targets.yml", "spec_path": spec_name}
    expected = {
        "simulation_validity": pk.get("simulation_validity") or {"status": "not_assessed", "reasons": []},
        "dose_purpose": scenario.get("purpose", "computational_stress_test"),
        "clinical_dose_verified": scenario.get("clinical_dose_verified", False),
        "dose_reference": (spec.get("regimen") or {}).get("dose_reference"),
        "context_source": {key: f"drugs/{slug}/{name}" for key, name in paths.items()},
    }
    for key, value in expected.items():
        if context.get(key) != value:
            raise ValueError(f"Run fixture context {key} differs from the archived inputs: {slug}")
    recorded = context["half_life_check"]
    computed = assess_fixture(pk, spec, targets)["half_life_check"]
    if set(recorded) != set(computed):
        raise ValueError(f"Run fixture context half_life_check fields differ: {slug}")
    for key, value in computed.items():
        actual = recorded[key]
        if isinstance(value, float) and type(actual) in (int, float):
            if math.isclose(actual, value, rel_tol=1e-12, abs_tol=0):
                continue
        if type(actual) is not type(value) or actual != value:
            raise ValueError(f"Run fixture context half_life_check.{key} differs from the archived inputs: {slug}")


def same_result_value(expected: object, actual: object) -> bool:
    """Allow floating-point round-off across platforms while comparing published results."""
    if isinstance(expected, float) and type(actual) in (int, float):
        return math.isclose(expected, actual, rel_tol=1e-12, abs_tol=0)
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(same_result_value(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(same_result_value(x, y) for x, y in zip(expected, actual))
    return expected == actual


def check_validation(metadata: dict, samples: list[dict]) -> None:
    """Replay the sparse CSV and the saved full-grid subject metrics independently."""
    from tools.validate_simulation import SubjectMetrics, compare_subject_metrics, simulation_dose_mg, validate_simulation_rows

    saved = metadata["validation"]
    metrics = {key: SubjectMetrics(**value) for key, value in saved["subject_metrics"].items()}
    if set(metrics) != {row["ID"] for row in samples} or any(key != m.subject_id for key, m in metrics.items()):
        raise ValueError(f"Full-grid validation subjects differ from samples: {metadata['slug']}")
    targets = yaml.safe_load(metadata["inputs"]["targets.yml"]["text"])
    run = metadata["run"]
    sparse = validate_simulation_rows(samples, metadata["pk"], targets, spec=metadata["spec"], manifest=run,
                                      half_life_comparison_statistic=VIEWER_HALF_LIFE_STATISTIC)
    if not same_result_value(sparse.summary, metadata["sampled_ipred_summary"]):
        raise ValueError(f"Recomputed sampled IPRED summary differs from samples.csv: {metadata['slug']}")
    recomputed = compare_subject_metrics(
        metrics, metadata["pk"], targets, spec=metadata["spec"], concentration_unit=run["units"]["concentration"],
        dose_mg=simulation_dose_mg(targets, samples), solver_atol_mg=run["settings"]["solver_atol_mg"],
        half_life_comparison_statistic=VIEWER_HALF_LIFE_STATISTIC,
    )
    for field in ("summary", "comparisons", "status", "warnings", "failures"):
        value = getattr(recomputed, field)
        if field == "comparisons":
            value = [asdict(comparison) for comparison in value]
        if not same_result_value(value, saved.get(field)):
            raise ValueError(f"Mismatch in recomputed full-grid validation {field}: {metadata['slug']}")


def check_display_rows(data: Path, entry: dict, metadata: dict, manifest: dict, doses: set) -> None:
    slug = entry["slug"]
    run = metadata["run"]
    with (data / slug / "samples.csv").open(newline="", encoding="utf-8") as handle:
        samples = list(csv.DictReader(handle))
    if {Decimal(row["DOSE_MG"]) for row in samples} != doses:
        raise ValueError(f"Sample dose differs from the dose ledger: {slug}")
    files = manifest["files"]
    if metadata.get("csv_provenance") != {
        "raw_sha256": metadata["raw_sha256"], "profiles_sha256": files[f"{slug}/profiles.csv"],
        "samples_sha256": files[f"{slug}/samples.csv"],
    }:
        raise ValueError(f"Display CSV checksum differs from the recorded raw-data projection: {slug}")

    ids = {row["ID"] for row in samples}
    n = len(ids)
    schedule = {(sid, t) for sid in ids for t in SAMPLE_TIMES}
    if len(samples) != len(schedule) or {(row["ID"], float(row["TIME_H"])) for row in samples} != schedule:
        raise ValueError(f"Published sample times differ from the declared schedule: {slug}")
    if {row["CONC_UNIT"] for row in samples} != {run["units"]["concentration"]}:
        raise ValueError(f"Concentration unit mismatch: {slug}")
    if {row["ROUTE"] for row in samples} != {str(metadata["spec"]["regimen"]["route"]).upper()}:
        raise ValueError(f"Sample route differs from the regimen: {slug}")
    settings = run["settings"]
    grid = settings["observation_times_h"]
    if (not grid or grid[0] != 0 or any(type(t) not in (int, float) or not math.isfinite(t) for t in grid)
            or any(t1 >= t2 for t1, t2 in zip(grid, grid[1:]))):
        raise ValueError(f"Invalid R observation grid: {slug}")
    if not same_result_value(1, settings["dose_count"]):
        raise ValueError(f"Expected a single dose per subject: {slug}")
    expected_counts = {"subjects": n, "observation_rows": n * len(grid), "dose_rows": n, "output_rows": n * (len(grid) + 1)}
    if not same_result_value(expected_counts, run["counts"]) or any(
        not same_result_value(n, value) for value in (manifest["subjects_per_drug"], settings["subjects"], entry["subjects"])
    ) or n < 1:
        raise ValueError(f"Subject or row counts differ between the R run, catalog and displayed data: {slug}")
    if (metadata["slug"] != slug or entry["name"] != metadata["name"] or entry["name"] != metadata["pk"]["name"]
            or entry["route"] != display_route(metadata["spec"], run["route"])
            or entry["concentration_unit"] != run["units"]["concentration"]
            or not same_result_value(float(grid[-1]), entry["t_end_h"])):
        raise ValueError(f"Catalog entry differs from its run or drug metadata: {slug}")

    by_time = defaultdict(list)
    for row in samples:
        t, value = float(row["TIME_H"]), float(row["IPRED"])
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid sample prediction: {slug}")
        if t == 0:
            if row["DOSE_PHASE"] != "PREDOSE" or value != 0:
                raise ValueError(f"Invalid time-zero predose prediction: {slug}")
            if entry["route"] == "iv_bolus":
                value = float(row["IPRED_0PLUS"] or "nan")
                if not math.isfinite(value) or value <= 0:
                    raise ValueError(f"Missing IV bolus right limit: {slug}")
        by_time[t].append(value)
    with (data / slug / "profiles.csv").open(newline="", encoding="utf-8") as handle:
        profiles = list(csv.DictReader(handle))
    times = display_times(grid, MAX_PROFILE_TIMES)
    if len(profiles) != len(times) or not same_result_value(len(times), metadata["display_grid_points"]):
        raise ValueError(f"Display grid size differs from the R run: {slug}")
    for row, expected_time in zip(profiles, times):
        t = float(row["TIME_H"])
        if int(row["N"]) != n or not same_result_value(float(expected_time), t):
            raise ValueError(f"Display profile time or subject count differs from the R run: {slug}")
        values = {field: float(row[field]) for field in ("IPRED_P05", "IPRED_MEDIAN", "IPRED_P95")}
        if not 0 <= values["IPRED_P05"] <= values["IPRED_MEDIAN"] <= values["IPRED_P95"] < math.inf:
            raise ValueError(f"Invalid profile quantiles: {slug}")
        if t in by_time:
            expected = profile_point(t, by_time[t])
            if any(not same_result_value(expected[field], value) for field, value in values.items()):
                raise ValueError(f"Profile quantiles differ from sampled IPRED at {t:g} h: {slug}")
    check_validation(metadata, samples)


def check_bundle(data: Path, source_root: Path | None = None) -> None:
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    catalog = json.loads((data / "catalog.json").read_text(encoding="utf-8"))
    slugs = [item["slug"] for item in catalog]
    if len(slugs) != manifest["drug_count"] or len(set(slugs)) != len(slugs):
        raise ValueError("Catalog count or unique slug mismatch")
    actual = {p.relative_to(data).as_posix() for p in data.rglob("*") if p.is_file()} - {"manifest.json"}
    if actual != set(manifest["files"]):
        raise ValueError("Bundle file inventory mismatch")
    for name, digest in manifest["files"].items():
        if sha256(data / name) != digest:
            raise ValueError(f"Bundle checksum mismatch: {name}")
    ledger = data / "DOSE_CITATIONS.csv"
    if source_root is not None and ledger.read_bytes() != (source_root / "docs/parameters/DOSE_CITATIONS.csv").read_bytes():
        raise ValueError("The snapshot dose ledger differs from the source checkout")
    audit_path = data / AUDIT_FILE
    historical = read_audit(audit_path)
    if set(historical) != set(slugs):
        raise ValueError("Historical audit and sample drug lists differ")
    if not manifest.get("method_file_sha256_lf") or manifest.get("schema_version") != SNAPSHOT_SCHEMA_VERSION:
        raise ValueError("Regenerate the sample snapshot with per-drug CSV provenance (schema 3)")
    if manifest.get("sample_times_h") != list(SAMPLE_TIMES):
        raise ValueError("Snapshot sampling times differ from the common sampling schedule")
    if manifest.get("half_life_comparison_statistic") != VIEWER_HALF_LIFE_STATISTIC:
        raise ValueError("Missing or incorrect viewer half-life comparison statistic")
    runner_text = (data / "mrgsolve_runner.R.txt").read_text(encoding="utf-8")
    if hashlib.sha256(runner_text.encode()).hexdigest() != manifest["method_file_sha256_lf"]["tools/mrgsolve_runner.R"]:
        raise ValueError("Archived runner differs from the snapshot method")
    if source_root is not None:
        if audit_path.read_bytes() != (source_root / "docs/parameters" / AUDIT_FILE).read_bytes():
            raise ValueError("Historical Python audit differs from the source checkout")
        if manifest["method_file_sha256_lf"] != method_hashes(source_root):
            raise ValueError("Snapshot numerical method differs from the source checkout")
    with ledger.open(newline="", encoding="utf-8") as handle:
        doses = defaultdict(set)
        for row in csv.DictReader(handle):
            doses[row["drug"]].add(Decimal(row["dose_per_event_mg"]))
    if set(doses) != set(slugs):
        raise ValueError("Dose ledger and sample drug lists differ")
    for entry in catalog:
        slug = entry["slug"]
        metadata = json.loads((data / slug / "metadata.json").read_text(encoding="utf-8"))
        if historical[slug] != metadata["historical_python_status"] or historical[slug] != entry["historical_python_status"]:
            raise ValueError(f"Historical Python status mismatch: {slug}")
        checksum_field = run_checksum_field(metadata["run"])
        if metadata.get(checksum_field) != metadata["run"]["output_checksum"]["digest"]:
            raise ValueError(f"Published raw CSV checksum differs from the R manifest: {slug}")
        if not run_seed_matches(metadata["run"], manifest.get("seed")):
            raise ValueError(f"R run seed differs from the published seed: {slug}")
        validation = metadata["validation"]
        if validation["status"] != entry["validation_status"]:
            raise ValueError(f"Full-grid validation status mismatch: {slug}")
        for summary in (validation["summary"], metadata["sampled_ipred_summary"]):
            if (summary["harness_version"] != manifest["harness_version"]
                    or summary["nca_recalc_method"] != manifest["nca_recalc_method"]):
                raise ValueError(f"Validation version or method mismatch: {slug}")
            if (summary.get("half_life_comparison_statistic") != VIEWER_HALF_LIFE_STATISTIC
                    or summary.get("half_life_comparison_statistic_source") != "runtime_override"
                    or summary["half_life_comparison_observed_h"] != summary["half_life_h_median"]):
                raise ValueError(f"Viewer half-life comparison differs from the population median: {slug}")
        canonical = {}
        if source_root is not None:
            folder = source_root / "drugs" / slug
            specs = list(folder.glob("spec_pk1_*.yml"))
            if len(specs) != 1:
                raise ValueError(f"Expected one simulation spec in {folder}")
            canonical = {p.name: p for p in (folder / "pk.yml", folder / "targets.yml", specs[0])}
            if set(canonical) != set(metadata["inputs"]):
                raise ValueError(f"Source input list differs from the checkout: {slug}")
        for name, source in metadata["inputs"].items():
            if canonical and sha256(canonical[name]) != source["sha256"]:
                raise ValueError(f"Source input differs from the checkout: {slug}/{name}")
            if hashlib.sha256(source["text"].encode()).hexdigest() != source["sha256"]:
                raise ValueError(f"Source checksum mismatch: {slug}/{name}")
        check_run_context(metadata, slug)
        check_display_rows(data, entry, metadata, manifest, doses[slug])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Source checkout with the current dose ledger, R runner and PK validator")
    parser.add_argument("--out", type=Path, default=Path("shiny/samples/data"))
    parser.add_argument("--run-dir", type=Path, default=Path("outputs/pages_samples"))
    parser.add_argument("--subjects", type=int, default=50)
    parser.add_argument("--seed", type=int, default=20261028)
    parser.add_argument("--check", action="store_true", help="Check the published snapshot without R or network")
    args = parser.parse_args()
    if args.check:
        check_bundle(args.out, args.root)
    else:
        if args.subjects < 1:
            parser.error("--subjects must be positive")
        source_root = (args.root or ROOT).resolve()
        sys.path.insert(0, str(source_root))
        build_bundle(source_root, args.out.resolve(), args.run_dir.resolve(), args.subjects, args.seed)
    print(f"Shinylive sample bundle: OK ({args.out})")


if __name__ == "__main__":
    main()
