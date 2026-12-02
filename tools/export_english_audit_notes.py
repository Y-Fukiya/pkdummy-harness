"""Export the English historical audit notes used by the parameter atlas."""

import argparse
import json
import re
from pathlib import Path


AUDIT = Path("research/2026-10-02-all-drug-audit")
OUTPUT = Path("site/app/audit-summaries.en.json")
DRUG_HEADING = re.compile(r"^#{2,3} ([a-z0-9_]+) — ([a-z_]+)$", re.MULTILINE)


def table_cells(line: str) -> list[str]:
    if not line.startswith("|") or not line.endswith("|"):
        raise ValueError(f"Expected a Markdown table row, found {line!r}")
    return [cell.strip() for cell in line[1:-1].split("|")]


def build_notes(root: Path) -> dict:
    snapshot = json.loads((root / "docs" / AUDIT / "all-drug-audit.json").read_text(encoding="utf-8"))
    drugs = {drug["slug"]: drug for drug in snapshot["drugs"]}
    notes = {}
    for group in ("group-a", "group-b", "group-c"):
        path = root / "docs/en" / AUDIT / f"{group}.md"
        text = path.read_text(encoding="utf-8")
        for match in DRUG_HEADING.finditer(text):
            slug, overall = match.groups()
            if slug in notes or slug not in drugs or drugs[slug]["overall"] != overall:
                raise ValueError(f"{path}: unexpected or duplicate drug/status: {slug}, {overall}")
            if not text[:match.start()].rstrip().endswith(f'<a id="drug-{slug}"></a>'):
                raise ValueError(f"{path}: missing deep-link anchor for {slug}")
            body = re.split(r"^#{1,3} ", text[match.end():], maxsplit=1, flags=re.MULTILINE)[0]
            summary, separator, tail = body.strip().partition("\n\n| Parameter |")
            if not separator or not summary or "\n\n" in summary:
                raise ValueError(f"{path}: expected one summary paragraph and a parameter table for {slug}")
            table = ("| Parameter |" + tail).split("\n\n", 1)[0].splitlines()
            header = table_cells(table[0])
            expected = {row["parameter"]: row["verdict"] for row in drugs[slug]["parameters"]}
            parameters = {}
            for line in table[2:]:
                row = dict(zip(header, table_cells(line), strict=True))
                key = row["Parameter"]
                if key not in expected or row["Verdict"] != expected[key] or key in parameters:
                    raise ValueError(f"{path}: unexpected or duplicate parameter/verdict for {slug}: {key}")
                evidence, action = row["Evidence and limitations"], row["Required action"]
                if not evidence or not action:
                    raise ValueError(f"{path}: missing English evidence or action for {slug}/{key}")
                parameters[key] = {"evidence": evidence, "action": action}
            if parameters.keys() != expected.keys():
                raise ValueError(f"{path}: incomplete parameter coverage for {slug}")
            notes[slug] = {"summary": " ".join(summary.splitlines()), "group": group, "parameters": parameters}
    if notes.keys() != drugs.keys() or len(notes) != snapshot["drug_count"]:
        raise ValueError("English audit drug coverage differs from the archived inventory")
    if sum(len(drug["parameters"]) for drug in notes.values()) != snapshot["core_parameter_count"]:
        raise ValueError("English audit parameter count differs from the archived inventory")
    return notes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true", help="Check the committed export without writing")
    args = parser.parse_args()
    text = json.dumps(build_notes(args.root), indent=2, ensure_ascii=False) + "\n"
    path = args.root / OUTPUT
    if args.check:
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{OUTPUT} is stale. Run python tools/export_english_audit_notes.py.")
        print("English atlas audit notes match the archive.")
    else:
        path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
