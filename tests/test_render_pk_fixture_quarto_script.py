from __future__ import annotations

import csv
import os
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_demo_adpc(path: Path) -> None:
    fieldnames = ["USUBJID", "AGE", "SEX", "WT", "ROUTE", "AVAL", "AVALU", "TIME_H", "TPT", "TPTNUM"]
    write_csv(
        path,
        [
            {"USUBJID": "DEMO-001", "AGE": "40", "SEX": "M", "WT": "70", "ROUTE": "ORAL", "AVAL": "0", "AVALU": "ng/mL", "TIME_H": "0", "TPT": "Pre-dose", "TPTNUM": "1"},
            {"USUBJID": "DEMO-001", "AGE": "40", "SEX": "M", "WT": "70", "ROUTE": "ORAL", "AVAL": "50", "AVALU": "ng/mL", "TIME_H": "1", "TPT": "1 h", "TPTNUM": "2"},
            {"USUBJID": "DEMO-002", "AGE": "50", "SEX": "F", "WT": "60", "ROUTE": "ORAL", "AVAL": "0", "AVALU": "ng/mL", "TIME_H": "0", "TPT": "Pre-dose", "TPTNUM": "1"},
            {"USUBJID": "DEMO-002", "AGE": "50", "SEX": "F", "WT": "60", "ROUTE": "ORAL", "AVAL": "70", "AVALU": "ng/mL", "TIME_H": "1", "TPT": "1 h", "TPTNUM": "2"},
        ],
        fieldnames,
    )


def has_r_packages(*packages: str) -> bool:
    if shutil.which("Rscript") is None:
        return False
    checks = " && ".join(f"requireNamespace('{package}', quietly = TRUE)" for package in packages)
    completed = subprocess.run(
        ["Rscript", "-e", f"quit(status = if ({checks}) 0 else 1)"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return completed.returncode == 0


@pytest.mark.skipif(not has_r_packages("ggplot2"), reason="Rscript with ggplot2 is required")
def test_render_pk_fixture_quarto_prepares_qmd_without_rendering_docx(tmp_path: Path) -> None:
    checkout = tmp_path / "レポート checkout"
    for relpath in (
        "tools/render_pk_fixture_quarto.R",
        "tools/report_pk_fixture.R",
        "tools/adpc_observations.R",
        "tools/report_artifacts.R",
        "templates/pk_fixture_report.qmd",
    ):
        destination = checkout / relpath
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relpath, destination)
    adpc = tmp_path / "analysis_inputs" / "ADPC.csv"
    write_demo_adpc(adpc)
    relative_output = Path("new reports") / ('試験 "速報"' if os.name != "nt" else "試験 速報")
    out_dir = tmp_path / relative_output

    title = 'Demo Quarto "PK" Fixture Report'
    completed = subprocess.run(
        [
            "Rscript",
            str(checkout / "tools/render_pk_fixture_quarto.R"),
            "--adpc",
            str(adpc),
            "--out-dir",
            str(relative_output),
            "--title",
            title,
            "--no-render",
        ],
        cwd=tmp_path,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "Quarto PK fixture report prepared: OK" in completed.stdout
    assert (out_dir / "pk_fixture_report.qmd").exists()
    assert (out_dir / "REPORT.md").exists()
    assert (out_dir / "concentration_profile_linear.png").exists()
    assert (out_dir / "concentration_profile_log.png").exists()
    assert (out_dir / "QUARTO_REPORT_MANIFEST.yml").exists()
    assert not (out_dir / "pk_fixture_report.docx").exists()

    qmd = (out_dir / "pk_fixture_report.qmd").read_text(encoding="utf-8")
    assert yaml.safe_load(qmd.split("---")[1])["title"] == title
    assert "format:" in qmd
    assert "docx:" in qmd
    assert "concentration_profile_linear.png" in qmd
    assert "concentration_profile_log.png" in qmd

    manifest = yaml.safe_load((out_dir / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "pk_fixture_quarto_docx_report"
    assert manifest["title"] == title
    lightweight = yaml.safe_load((out_dir / "REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert lightweight["title"] == title
    assert all(Path(v).parent == out_dir.resolve() for v in lightweight["outputs"].values())
    assert manifest["status"] == "OK"
    assert manifest["render"]["docx_rendered"] is False
    assert Path(manifest["outputs"]["qmd"]) == out_dir.resolve() / "pk_fixture_report.qmd"


@pytest.mark.skipif(not has_r_packages("ggplot2"), reason="Rscript with ggplot2 is required")
def test_render_pk_fixture_quarto_can_render_docx_when_quarto_is_available(tmp_path: Path) -> None:
    if shutil.which("quarto") is None:
        pytest.skip("Quarto CLI is not available")

    adpc = tmp_path / "analysis_inputs" / "ADPC.csv"
    write_demo_adpc(adpc)
    relative_output = Path("new reports") / "PK fixture"
    out_dir = tmp_path / relative_output

    completed = subprocess.run(
        [
            "Rscript",
            str(ROOT / "tools/render_pk_fixture_quarto.R"),
            "--adpc",
            str(adpc),
            "--out-dir",
            str(relative_output),
            "--title",
            "Demo Quarto PK Fixture Report",
        ],
        cwd=tmp_path,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    if completed.returncode != 0 and "Quarto DOCX render failed" in completed.stdout:
        probe = tmp_path / "probe.qmd"
        probe.write_text("DOCX rendering check.\n", encoding="utf-8")
        control = subprocess.run(
            ["quarto", "render", probe.name, "--to", "docx"],
            cwd=tmp_path,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if control.returncode != 0:
            pytest.skip(f"Quarto could not render a minimal DOCX:\n{control.stdout}")
    assert completed.returncode == 0, completed.stdout
    assert (out_dir / "pk_fixture_report.docx").exists()
    manifest = yaml.safe_load((out_dir / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["render"]["docx_rendered"] is True
    log_path = out_dir.resolve() / "quarto_render.log"
    assert Path(manifest["outputs"]["quarto_render_log"]) == log_path
    assert log_path.is_file()


@pytest.fixture
def fake_quarto(tmp_path, monkeypatch):
    renderer = tmp_path / ("quarto.bat" if os.name == "nt" else "quarto")
    if os.name == "nt":
        renderer.write_text('@echo off\nif "%FAIL_RENDER%"=="yes" exit /b 1\necho docx>"%~6"\n')
    else:
        renderer.write_text('#!/bin/sh\n[ "$FAIL_RENDER" != yes ] || exit 1\necho docx > "$6"\n')
        renderer.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])


@pytest.mark.skipif(not has_r_packages("ggplot2"), reason="Rscript with ggplot2 is required")
def test_quarto_failed_rerun_preserves_report_and_no_render_retires_word_outputs(tmp_path, monkeypatch, fake_quarto):
    adpc = tmp_path / "input" / "ADPC.csv"
    write_demo_adpc(adpc)
    out = tmp_path / "report [A]"
    other_lock = tmp_path / "report A" / ".pk-report-publish"
    other_lock.mkdir(parents=True)
    neighbor = other_lock / "user data.txt"
    neighbor.write_text("unrelated")
    out.mkdir()
    (out / "my-notes.txt").write_text("preserve me")
    cmd = ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir", str(out)]
    subprocess.run(cmd + ["--title", "First"], cwd=tmp_path, check=True, capture_output=True)
    baseline = {f.name: f.read_bytes() for f in out.iterdir()}
    monkeypatch.setenv("FAIL_RENDER", "yes")
    rerun = subprocess.run(cmd + ["--title", "Second"], cwd=tmp_path, capture_output=True)
    assert rerun.returncode != 0
    assert {f.name: f.read_bytes() for f in out.iterdir()} == baseline
    subprocess.run(cmd + ["--title", "Second", "--no-render"], cwd=tmp_path, check=True, capture_output=True)
    manifest = yaml.safe_load((out / "QUARTO_REPORT_MANIFEST.yml").read_text())
    assert manifest["title"] == "Second"
    assert manifest["outputs"]["docx"] is None and manifest["outputs"]["quarto_render_log"] is None
    assert not (out / "pk_fixture_report.docx").exists() and not (out / "quarto_render.log").exists()
    assert (out / "my-notes.txt").read_text() == "preserve me"

    assert neighbor.read_text() == "unrelated"
    assert not (out / ".pk-report-publish").exists()
    (out / "pk_fixture_report.docx").write_bytes(b"user-supplied")
    (out / "quarto_render.log").write_bytes(b"user-log")
    subprocess.run(cmd + ["--no-render"], cwd=tmp_path, check=True, capture_output=True)
    assert (out / "pk_fixture_report.docx").read_bytes() == b"user-supplied"
    assert (out / "quarto_render.log").read_bytes() == b"user-log"

    # A newly generated file can have been replaced, or its old receipt may point elsewhere.
    monkeypatch.delenv("FAIL_RENDER")
    subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    (out / "pk_fixture_report.docx").write_bytes(b"user replacement")
    previous = out / "QUARTO_REPORT_MANIFEST.yml"
    before = previous.read_text()
    other_log = tmp_path / "quarto_render.log"
    other_log.write_text("external log")
    previous.write_text(before.replace(f'quarto_render_log: "{out.resolve() / "quarto_render.log"}"',
                                       f'quarto_render_log: "{other_log.resolve()}"'))
    subprocess.run(cmd + ["--no-render"], cwd=tmp_path, check=True, capture_output=True)
    assert (out / "pk_fixture_report.docx").read_bytes() == b"user replacement"
    assert (out / "quarto_render.log").exists() and other_log.read_text() == "external log"

    # A path-only receipt cannot establish whether the old file was replaced.
    subprocess.run(cmd, cwd=tmp_path, check=True, capture_output=True)
    before = previous.read_text()
    legacy = before.split("output_md5:")[0] + "render:" + before.split("\nrender:", 1)[1]
    previous.write_text(legacy)
    (out / "pk_fixture_report.docx").write_bytes(b"replacement after older render")
    old_log = (out / "quarto_render.log").read_bytes()
    subprocess.run(cmd + ["--no-render"], cwd=tmp_path, check=True, capture_output=True)
    assert (out / "pk_fixture_report.docx").read_bytes() == b"replacement after older render"
    assert (out / "quarto_render.log").read_bytes() == old_log


@pytest.mark.skipif(not has_r_packages("ggplot2", "yaml"), reason="Rscript with ggplot2 and yaml is required")
def test_quarto_protects_current_inputs_and_retires_moved_outputs(tmp_path, fake_quarto):
    adpc = tmp_path / "ADPC.csv"
    write_demo_adpc(adpc)
    original = tmp_path / "first result"
    cmd = ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir"]
    subprocess.run(cmd + [str(original)], check=True, capture_output=True)
    moved = tmp_path / "moved [report]"
    original.rename(moved)
    word = moved / "pk_fixture_report.docx"
    before = {f.name: f.read_bytes() for f in moved.iterdir()}
    for extra in (["--reference-doc", str(word)], ["--no-render", "--template", str(moved / "pk_fixture_report.qmd")]):
        result = subprocess.run(cmd + [str(moved), *extra], text=True, capture_output=True)
        assert result.returncode != 0 and "overwrite an input" in result.stderr
        assert {f.name: f.read_bytes() for f in moved.iterdir()} == before

    for _ in range(2):
        subprocess.run(cmd + [str(moved), "--no-render", "--reference-doc", str(word)],
                       check=True, capture_output=True)
        receipt = yaml.safe_load((moved / "QUARTO_REPORT_MANIFEST.yml").read_text())
        assert Path(receipt["inputs"]["reference_doc"]) == word.resolve()
        assert receipt["outputs"]["docx"] is None and word.read_bytes() == before[word.name]
        assert not (moved / "quarto_render.log").exists()

    subprocess.run(cmd + [str(moved)], check=True, capture_output=True)
    moved.rename(original)
    subprocess.run(cmd + [str(original), "--no-render"], check=True, capture_output=True)
    assert not (original / word.name).exists() and not (original / "quarto_render.log").exists()


@pytest.mark.skipif(not has_r_packages("ggplot2", "yaml"), reason="Rscript with ggplot2 and yaml is required")
@pytest.mark.parametrize("reference_style", ["absolute", "relative"])
def test_quarto_protects_reference_declared_in_custom_qmd(tmp_path, fake_quarto, reference_style):
    adpc = tmp_path / "ADPC.csv"
    write_demo_adpc(adpc)
    out = tmp_path / "Word reports [A]"
    cmd = ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    word = out / "pk_fixture_report.docx"
    template = tmp_path / "custom report.qmd"
    reference = word.name if reference_style == "relative" else word.as_posix()
    content = (ROOT / "templates/pk_fixture_report.qmd").read_text(encoding="utf-8")
    template.write_text(content.replace("{{REFERENCE_DOC_OPTION}}", f"    reference-doc: '{reference}'"), encoding="utf-8")
    custom_cmd = [*cmd, "--template", str(template)]

    before = {file.name: file.read_bytes() for file in out.iterdir()}
    result = subprocess.run(custom_cmd, text=True, capture_output=True)
    assert result.returncode != 0 and "overwrite an input" in result.stderr
    assert {file.name: file.read_bytes() for file in out.iterdir()} == before

    subprocess.run([*custom_cmd, "--no-render"], check=True, capture_output=True)
    assert word.read_bytes() == before[word.name]
    receipt = yaml.safe_load((out / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert Path(receipt["inputs"]["reference_doc"]) == word.resolve()
    assert receipt["outputs"]["docx"] is None
    qmd = (out / "pk_fixture_report.qmd").read_text(encoding="utf-8")
    options = yaml.safe_load(qmd.split("---", 2)[1])["format"]["docx"]
    assert options["toc"] is True
    assert (out / options["reference-doc"]).resolve() == word.resolve()


@pytest.mark.skipif(not has_r_packages("ggplot2", "yaml"), reason="Rscript with ggplot2 and yaml is required")
def test_quarto_cli_reference_overrides_custom_yaml_reference(tmp_path, fake_quarto):
    adpc = tmp_path / "ADPC.csv"
    write_demo_adpc(adpc)
    out = tmp_path / "report"
    template = tmp_path / "custom.qmd"
    template.write_text(
        "---\ntitle: {{TITLE_YAML}}\nformat: {docx: {toc: true, reference-doc: missing.docx}}\n"
        "params: {threshold: 0.12345678901234567}\n---\n\n{{REPORT_BODY}}\n",
        encoding="utf-8",
    )
    reference = ROOT / "templates/pk_fixture_reference.docx"
    result = subprocess.run(
        ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir", str(out),
         "--template", str(template), "--reference-doc", str(reference)],
        text=True, capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    receipt = yaml.safe_load((out / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    qmd = (out / "pk_fixture_report.qmd").read_text(encoding="utf-8")
    options = yaml.safe_load(qmd.split("---", 2)[1])["format"]["docx"]
    assert Path(options["reference-doc"]) == Path(receipt["inputs"]["reference_doc"]) == reference.resolve()
    assert yaml.safe_load(qmd.split("---", 2)[1])["params"]["threshold"] == 0.12345678901234567
    assert options["toc"] is True


@pytest.mark.skipif(not has_r_packages("ggplot2", "yaml"), reason="Rscript with ggplot2 and yaml is required")
def test_quarto_keeps_word_reference_from_relative_metadata_files(tmp_path):
    if shutil.which("quarto") is None:
        pytest.skip("Quarto CLI is not available")

    adpc = tmp_path / "ADPC.csv"
    write_demo_adpc(adpc)
    out = tmp_path / "PK reports [A]"
    cmd = ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir", str(out)]
    generated = subprocess.run(cmd, text=True, capture_output=True)
    if generated.returncode != 0 and "Quarto DOCX render failed" in generated.stderr:
        probe = tmp_path / "probe.qmd"
        probe.write_text("DOCX rendering check.\n", encoding="utf-8")
        control = subprocess.run(["quarto", "render", str(probe), "--to", "docx"], text=True, capture_output=True)
        if control.returncode != 0:
            pytest.skip(f"Quarto could not render a minimal DOCX:\n{control.stderr}")
    assert generated.returncode == 0, generated.stderr
    word = out / "pk_fixture_report.docx"
    previous_word = word.read_bytes()
    template = tmp_path / "custom.qmd"
    content = "---\nformat: docx\nmetadata-files: [defaults.yml, styles.yml]\n---\n\n{{REPORT_BODY}}\n"
    template.write_text(content, encoding="utf-8")
    (out / "defaults.yml").write_text("reference-doc: absent.docx\n", encoding="utf-8")
    styles = out / "styles.yml"
    styles.write_text(f"reference-doc: {word.name}\n", encoding="utf-8")

    control = out / "control.qmd"
    control.write_text(content.replace("{{REPORT_BODY}}", "Word reference control."), encoding="utf-8")
    render = ["--to", "docx", "--output", "control.docx"]
    valid = subprocess.run(["quarto", "render", control.name, *render], cwd=out, text=True, capture_output=True)
    assert valid.returncode == 0, valid.stderr
    styles.rename(out / "styles.disabled.yml")
    invalid = subprocess.run(["quarto", "render", control.name, *render], cwd=out, text=True, capture_output=True)
    assert invalid.returncode != 0 and "absent.docx" in invalid.stderr, invalid.stderr
    (out / "styles.disabled.yml").rename(styles)

    custom = [*cmd, "--template", str(template)]
    prepared = subprocess.run([*custom, "--no-render"], text=True, capture_output=True)
    assert prepared.returncode == 0, prepared.stderr
    assert word.is_file(), "--no-render deleted the prior DOCX used by styles.yml"
    assert word.read_bytes() == previous_word
    assert not (out / "quarto_render.log").exists()
    receipt = yaml.safe_load((out / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert Path(receipt["inputs"]["reference_doc"]) == word.resolve()
    assert receipt["outputs"]["docx"] is None

    rendered = subprocess.run(["quarto", "render", "pk_fixture_report.qmd", *render], cwd=out, text=True, capture_output=True)
    assert rendered.returncode == 0, rendered.stderr
    assert word.read_bytes() == previous_word

    replaced = subprocess.run(custom, text=True, capture_output=True)
    assert replaced.returncode != 0 and "overwrite an input" in replaced.stderr, replaced.stderr
    assert word.read_bytes() == previous_word

    shutil.copyfile(word, out / "other.docx")
    styles.write_text("reference-doc: other.docx\nsubtitle: Metadata styles applied\n", encoding="utf-8")
    rendered = subprocess.run(custom, text=True, capture_output=True)
    assert rendered.returncode == 0, rendered.stderr
    with ZipFile(word) as archive:
        assert b"Metadata styles applied" in archive.read("word/document.xml")


@pytest.mark.skipif(not has_r_packages("ggplot2", "yaml"), reason="Rscript with ggplot2 and yaml is required")
def test_quarto_retires_word_output_when_overridden_in_metadata(tmp_path, fake_quarto):
    adpc = tmp_path / "ADPC.csv"
    write_demo_adpc(adpc)
    out = tmp_path / "reports"
    cmd = ["Rscript", str(ROOT / "tools/render_pk_fixture_quarto.R"), "--adpc", str(adpc), "--out-dir", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    (out / "defaults.yml").write_text("reference-doc: pk_fixture_report.docx\n", encoding="utf-8")
    style = out / "style.docx"
    style.write_bytes(b"user style")
    (out / "styles.yml").write_text("format: {docx: {reference-doc: style.docx}}\n", encoding="utf-8")
    template = tmp_path / "custom.qmd"
    template.write_text(
        "---\nformat: docx\nmetadata-file: defaults.yml\nmetadata-files: [styles.yml]\n---\n\n{{REPORT_BODY}}\n",
        encoding="utf-8",
    )

    subprocess.run([*cmd, "--template", str(template), "--no-render"], check=True, capture_output=True)
    assert not (out / "pk_fixture_report.docx").exists()
    assert style.read_bytes() == b"user style"
    receipt = yaml.safe_load((out / "QUARTO_REPORT_MANIFEST.yml").read_text(encoding="utf-8"))
    assert Path(receipt["inputs"]["reference_doc"]) == style.resolve()
