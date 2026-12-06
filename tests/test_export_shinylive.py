import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_shinylive_export_keeps_download_bytes_and_other_file_types(tmp_path):
    rscript = shutil.which("Rscript")
    if not rscript or subprocess.run(
        [rscript, "--vanilla", "-e", "quit(status=!requireNamespace('jsonlite', quietly=TRUE))"],
        capture_output=True,
    ).returncode:
        pytest.skip("Rscript with jsonlite is required")

    files = {
        "app.R": ("text", b"library(shiny)\n"),
        "data/manifest.json": ("text", b'{"subjects_per_drug": 2}\n'),
        "data/test-drug/samples.csv": ("text", b"ID,TIME_H\r\n1,0\r\n"),
        "data/test-drug/profiles.csv": ("text", b"TIME_H,N\n0,2"),
        "data/test-drug/metadata.json": ("text", '{"name": "試験"}\n'.encode()),
        "asset.bin": ("binary", b"\x00\xff"),
    }
    entries = []
    for name, (kind, content) in files.items():
        target = tmp_path / "app" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        encoded = base64.b64encode(content).decode() if kind == "binary" else content.decode()
        entries.append({"name": name, "type": kind, "content": encoded})
    path = tmp_path / "app.json"
    path.write_text(json.dumps(entries), encoding="utf-8")
    cmd = [rscript, "--vanilla", "-e",
           'a <- commandArgs(TRUE); source(a[1]); prepare_download_payload(a[2], a[3])',
           str(ROOT / "tools/export_shinylive.R"), str(path), str(tmp_path / "app")]
    subprocess.run(cmd, check=True, capture_output=True)
    prepared = json.loads(path.read_text(encoding="utf-8"))
    assert [row["name"] for row in prepared] == list(files)
    for before, after in zip(entries, prepared):
        if before["name"].startswith("data/test-drug/"):
            assert after["type"] == "binary"
            assert base64.b64decode(after["content"]) == files[before["name"]][1]
        else:
            assert after == before

    sample_name = "data/test-drug/samples.csv"
    sample = next(entry for entry in prepared if entry["name"] == sample_name)
    canonical = base64.b64encode(files[sample_name][1]).decode()
    sample["content"] = canonical[:4] + " \t\n\f\r" + canonical[4:]
    path.write_text(json.dumps(prepared), encoding="utf-8")
    subprocess.run(cmd, check=True, capture_output=True)

    # Some malformed strings decode to the expected bytes with a lenient R decoder.
    invalid_entries = [
        ("text", files[sample_name][1].decode() + "\n"),
        ("binary", canonical[:4] + "!" + canonical[4:]),
        ("binary", canonical + "\v"),
        ("binary", canonical + "\u00a0"),
        ("binary", canonical + "="),
        ("binary", canonical.rstrip("=")),
    ]
    for kind, bad in invalid_entries:
        sample.update(type=kind, content=bad)
        path.write_text(json.dumps(prepared), encoding="utf-8")
        previous = path.read_bytes()
        rejected = subprocess.run(cmd, text=True, capture_output=True)
        assert rejected.returncode != 0
        assert f"Export differs from the source file: {sample_name}" in rejected.stderr
        assert path.read_bytes() == previous
