import json
from pathlib import Path

from tools.export_english_audit_notes import OUTPUT, build_notes


def test_english_notes_cover_the_archived_37_drugs_and_148_parameters():
    root = Path(__file__).resolve().parents[1]
    notes = build_notes(root)
    assert notes == json.loads((root / OUTPUT).read_text(encoding="utf-8"))
    assert len(notes) == 37
    assert sum(len(item["parameters"]) for item in notes.values()) == 148
