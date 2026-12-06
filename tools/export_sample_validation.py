"""Publish the archived Python and current Python/mrgsolve checks for each drug."""

from __future__ import annotations

import argparse
import csv
import io
import json
import tempfile
from pathlib import Path

from tools import __version__
from tools.build_shinylive_samples import check_bundle
from tools.run_demo_set import make_demo_sim_full
from tools.validate_simulation import validate_simulation


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/_data/sample_validation.csv"
FIELDS = (
    "drug", "python_20261202", "python_typical", "mrgsolve_50", "simulated_to_h",
    "subjects", "half_life_estimable", "half_life_median_h", "auc_inf_estimable",
    "auc_extrapolated_median_pct", "auc_extrapolated_max_pct", "auc_extrapolated_gt20",
    "sample_72h_auc_inf_estimable", "sample_72h_auc_extrapolated_median_pct", "sample_72h_auc_extrapolated_gt20",
)


def build_table(root: Path) -> str:
    samples = root / "shiny/samples/data"
    check_bundle(samples, root)
    catalog = json.loads((samples / "catalog.json").read_text(encoding="utf-8"))
    if any(drug["subjects"] != 50 for drug in catalog):
        raise ValueError("The mrgsolve_50 comparison table requires a 50-subject run for each drug")
    with (root / "docs/parameters/DOSE_EVENT_AUDIT_20261202.csv").open(encoding="utf-8", newline="") as f:
        archived = {row["drug"]: row["python_pk_validation_status"] for row in csv.DictReader(f)}
    if sorted(archived) != sorted(drug["slug"] for drug in catalog):
        raise ValueError("Published sample drugs differ from the archived dose audit")

    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    with tempfile.TemporaryDirectory() as tmp:
        sim = Path(tmp) / "sim_full.csv"
        for drug in sorted(catalog, key=lambda item: item["slug"]):
            slug = drug["slug"]
            folder = root / "drugs" / slug
            spec, = folder.glob("spec_pk1_*.yml")
            make_demo_sim_full(spec_yml=spec, out_csv=sim, n_subjects_override=1,
                               variability={"iiv_cv": 0.0, "residual_cv": 0.0})
            typical = validate_simulation(sim, folder / "pk.yml", folder / "targets.yml", spec_yml=spec)
            metadata = json.loads((samples / slug / "metadata.json").read_text(encoding="utf-8"))
            saved = metadata["validation"]
            sampled = metadata["sampled_ipred_summary"]
            summary = saved["summary"]
            if summary["harness_version"] != __version__ or summary["nca_recalc_method"] != typical.summary["nca_recalc_method"]:
                raise ValueError(f"{slug}: regenerate the sample validation with the current method")
            if saved["status"] != drug["validation_status"] or summary["n_subjects"] != drug["subjects"]:
                raise ValueError(f"{slug}: sample catalog differs from its validation")
            row = {
                "drug": slug, "python_20261202": archived[slug], "python_typical": typical.status,
                "mrgsolve_50": saved["status"], "simulated_to_h": drug["t_end_h"],
                "subjects": summary["n_subjects"], "half_life_estimable": summary["n_lambda_z_estimable"],
                "half_life_median_h": summary["half_life_h_median"],
                "auc_inf_estimable": summary["n_auc_inf_estimable"],
                "auc_extrapolated_median_pct": summary["auc_extrapolated_pct_median"],
                "auc_extrapolated_max_pct": summary["auc_extrapolated_pct_max"],
                "auc_extrapolated_gt20": summary["n_auc_extrapolated_gt20"],
                "sample_72h_auc_inf_estimable": sampled["n_auc_inf_estimable"],
                "sample_72h_auc_extrapolated_median_pct": sampled["auc_extrapolated_pct_median"],
                "sample_72h_auc_extrapolated_gt20": sampled["n_auc_extrapolated_gt20"],
            }
            writer.writerow({name: format(value, ".6g") if isinstance(value, float) else value
                             for name, value in row.items()})
    return out.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the published CSV differs")
    args = parser.parse_args()
    table = build_table(ROOT)
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != table:
            raise SystemExit("Sample validation table differs. Run python -m tools.export_sample_validation.")
        print("Sample validation table: OK")
    else:
        OUTPUT.write_bytes(table.encode("utf-8"))


if __name__ == "__main__":
    main()
