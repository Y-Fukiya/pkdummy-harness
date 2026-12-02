"""Reconcile the 2026-12-02 event audit with both published sets of PK specifications."""
from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
from collections import Counter
from io import StringIO
from math import isclose
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
BASELINE = "1861c8a56ecbf484cd2f6df0a39d6e7b98b93d38"
RELEASE = "a35869e773412ba0771b0a53a58cebf69facd1c2"
AUDIT = "docs/parameters/DOSE_EVENT_AUDIT_20261202.csv"


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.PIPE)


def spec_paths(commit: str) -> dict[str, str]:
    paths = git("ls-tree", "-r", "--name-only", commit, "drugs").decode().splitlines()
    specs = {}
    for path in map(Path, paths):
        if path.match("drugs/*/spec_pk1_*.yml"):
            slug = path.parent.name
            if slug in specs:
                raise ValueError(f"{slug}: multiple executable specifications at {commit}")
            specs[slug] = path.as_posix()
    return specs


def arm_a(content: bytes) -> dict:
    arms = yaml.safe_load(content)["regimen"]["arms"]
    if set(arms) != {"A"}:
        raise ValueError(f"Expected exactly arm A; found {list(arms)}")
    return arms["A"]


def verify(audit: Path) -> None:
    old_paths = spec_paths(BASELINE)
    new_paths = spec_paths(RELEASE)
    payload = audit.read_bytes()
    if payload != git("show", f"{RELEASE}:{AUDIT}"):
        raise ValueError(f"{audit.name}: bytes differ from the published audit at {RELEASE}")
    rows = list(csv.DictReader(StringIO(payload.decode("utf-8"))))
    drugs = {row["drug"] for row in rows}
    if len(rows) != len(drugs) or drugs != old_paths.keys() or drugs != new_paths.keys():
        raise ValueError("Drug identifiers differ between the two releases and the archived audit")

    counts = Counter()
    statuses = Counter()
    subjects_per_drug = Counter()
    remaining_100_mg = []
    for row in rows:
        slug = row["drug"]
        old_mass = arm_a(git("show", f"{BASELINE}:{old_paths[slug]}"))["dose_mg"]
        audited_spec = git("show", f"{RELEASE}:{new_paths[slug]}")
        arm = arm_a(audited_spec)
        new_mass = arm["dose_mg"]
        if hashlib.sha256(audited_spec).hexdigest() != row["revision_spec_sha256"]:
            raise ValueError(f"{slug}: audited specification SHA-256 mismatch")
        if str(old_mass != new_mass) != row["dose_changed"] or row["result"] != "PASS":
            raise ValueError(f"{slug}: inconsistent dose-change flag or event audit result")
        duration_h = arm.get("infusion_h", 0)
        rate = new_mass / duration_h if duration_h else 0
        for column, expected in {
            "baseline_1861c8a_mg": old_mass, "expected_mg": new_mass,
            "python_ex_mg": new_mass, "python_poppk_amt_mg": new_mass, "r_event_amt_mg": new_mass,
            "expected_infusion_min": duration_h * 60, "python_ex_infusion_min": duration_h * 60,
            "python_poppk_rate_mg_h": rate, "r_event_rate_mg_h": rate,
        }.items():
            if not isclose(float(row[column]), expected, rel_tol=1e-12):
                raise ValueError(f"{slug}: {column}={row[column]} vs {expected} in the specification")
        counts["previous_100_mg"] += old_mass == 100
        counts["previous_100_mg_changed"] += old_mass == 100 and new_mass != old_mass
        counts["changed"] += new_mass != old_mass
        subjects_per_drug[int(row["n_per_engine"])] += 1
        statuses[row["python_pk_validation_status"]] += 1
        if new_mass == 100:
            remaining_100_mg.append(slug)
    print(f"Compared {len(drugs)} arm-A specifications with the archived event audit.")
    print(f"Previously 100 mg: {counts['previous_100_mg']}; changed within that set: {counts['previous_100_mg_changed']}.")
    print(f"Total doses changed: {counts['changed']}; 100 mg after revision: {', '.join(remaining_100_mg)}.")
    events = sum(n * drugs_at_n for n, drugs_at_n in subjects_per_drug.items())
    design = ", ".join(f"{drugs_at_n} drugs × {n} subjects" for n, drugs_at_n in subjects_per_drug.items())
    print(f"{design} × one administration = {events} events per engine.")
    print("Python PK checks: " + ", ".join(f"{status} {statuses[status]}" for status in ("OK", "WARN", "FAILED")))
    print(f"Audit SHA-256: {hashlib.sha256(payload).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-csv", type=Path, default=ROOT / AUDIT, help="downloaded event audit to verify")
    args = parser.parse_args()
    try:
        verify(args.audit_csv)
    except subprocess.CalledProcessError as exc:
        raise SystemExit("The historical Git objects are required. In a shallow clone run git fetch --unshallow origin.\n"
                         + exc.stderr.decode(errors="replace").strip()) from exc
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
