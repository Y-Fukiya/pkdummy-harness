from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib  # type: ignore[no-redef]


ROOT = Path(__file__).resolve().parents[1]


def run_cli(
    *args: str, stream_encoding: str | None = None, direct_script: str | None = None,
) -> subprocess.CompletedProcess[str]:
    command = [direct_script, *args[1:]] if direct_script else ["-m", "tools.pk_fixture_cli", *args]
    return subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        env={**os.environ, "PYTHONIOENCODING": stream_encoding} if stream_encoding else None,
        text=True,
        encoding=stream_encoding,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def listed_commands(output: str) -> list[str]:
    return re.findall(r"^  ([a-z][a-z-]*) {2,}", output, re.MULTILINE)


def test_pk_fixture_cli_help_lists_core_commands() -> None:
    for args in [(), ("--help",), ("-h",), ("help",)]:
        completed = run_cli(*args)
        assert completed.returncode == 0, completed.stdout
        assert listed_commands(completed.stdout) == ["simulate", "run", "workflow", "doctor"]
        assert "--help-all" in completed.stdout


def test_full_help_lists_every_dispatchable_command_once() -> None:
    from tools.pk_fixture_cli import COMMANDS

    completed = run_cli("--help-all")
    assert completed.returncode == 0, completed.stdout
    assert sorted(listed_commands(completed.stdout)) == sorted(COMMANDS)
    optional_section = completed.stdout.split("Optional integrations and reference data:", 1)[1].split("\n\n", 1)[0]
    assert "cdisc-reference" in listed_commands(optional_section)


def test_optional_command_remains_callable_and_unknown_command_fails() -> None:
    completed = run_cli("cdisc-reference", "--help")
    assert completed.returncode == 0, completed.stdout
    assert "--domains" in completed.stdout
    unknown = run_cli("unknown-command")
    assert unknown.returncode == 2
    assert "--help-all" in unknown.stdout


@pytest.mark.parametrize("command", ["simulate", "run"])
@pytest.mark.parametrize(("encoding", "display_name"), [
    ("cp932", r"\xc9tude 試験\u301c～"),
    ("cp1252", r"Étude \u8a66\u9a13\u301c\uff5e"),
    ("utf-8", "Étude 試験〜～"),
])
def test_run_paths_in_redirected_output(
    command: str, encoding: str, display_name: str, tmp_path: Path,
) -> None:
    out = tmp_path / "Étude 試験〜～"
    if command == "simulate":
        args = ["simulate", "--drugs", "alprazolam", "--n-subjects", "1", "--out-dir", str(out)]
    else:
        config = yaml.safe_load((ROOT / "harness_examples/demo_alprazolam_50.yml").read_bytes())
        config["simulation"]["n_subjects"] = 1
        config["out_dir"] = str(out)
        path = tmp_path / "run.yml"
        path.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
        args = ["run", str(path)]

    success = run_cli(*args, stream_encoding=encoding)
    assert success.returncode == 0, success.stdout
    assert display_name in success.stdout
    assert (out / "summary.csv").is_file()

    retry = run_cli(*args, stream_encoding=encoding)
    assert retry.returncode == 1, retry.stdout
    assert "ERROR: Output directory is already in use" in retry.stdout
    assert display_name in retry.stdout
    assert "Traceback" not in retry.stdout


@pytest.mark.parametrize(("encoding", "display", "direct"), [
    ("ascii", r"\u51fa\u529b\u301c\uff5e", False),
    ("cp932", r"出力\u301c～", True),
])
def test_workflow_step_diagnostics_preserve_paths(
    tmp_path: Path, encoding: str, display: str, direct: bool,
) -> None:
    demo = tmp_path / "demo"
    generated = run_cli("simulate", "--drugs", "alprazolam", "--n-subjects", "1", "--out-dir", str(demo))
    assert generated.returncode == 0, generated.stdout
    raw = demo / "alprazolam/raw/sim_full.csv"
    out = tmp_path / "出力〜～"
    samples = out / "samples.csv"
    domains = out / "domains"
    analysis = out / "analysis"
    workflow = out / "workflow"
    out.mkdir()
    blocked = out / "blocked"
    blocked.write_text("Existing file", encoding="utf-8")
    bad_destination = blocked / "result"
    for command, script, args, destination, artifact in [
        (
            "sample-timepoints", "sample_clinical_timepoints",
            [str(raw), "--times", "0,1", "--out"], samples, samples,
        ),
        (
            "make-sdtm", "make_sdtm_like_domains",
            ["--clinical-samples", str(samples), "--spec", "drugs/alprazolam/spec_pk1_oral.yml", "--out-dir"],
            domains, domains / "PC.csv",
        ),
        (
            "make-analysis", "make_analysis_inputs",
            ["--sdtm-like-dir", str(domains), "--out-dir"], analysis, analysis / "NCA_INPUT.csv",
        ),
        (
            "workflow", "run_workflow",
            ["--sim-full", str(raw), "--drug", "alprazolam", "--times", "0,1", "--allow-validation-failed", "--out-dir"],
            workflow, workflow / "analysis_inputs/ADPC.csv",
        ),
    ]:
        entry = f"tools/{script}.py" if direct else None
        success = run_cli(command, *args, str(destination), stream_encoding=encoding, direct_script=entry)
        assert success.returncode == 0, success.stdout
        assert display in success.stdout
        assert artifact.is_file()

        failure = run_cli(command, *args, str(bad_destination), stream_encoding=encoding, direct_script=entry)
        assert failure.returncode == 1, failure.stdout
        assert "ERROR:" in failure.stdout and display in failure.stdout and "blocked" in failure.stdout
        assert "Traceback" not in failure.stdout


def test_pk_fixture_cli_dispatches_doctor_json() -> None:
    completed = run_cli("doctor", "--json")

    assert completed.returncode in {0, 2}, completed.stdout
    payload = json.loads(completed.stdout)
    assert payload["purpose"] == "pk_fixture_harness_preflight"
    assert payload["status"] in {"OK", "WARN", "FAILED"}


def test_pk_fixture_has_no_console_script_checkout_based() -> None:
    # Policy B: git-checkout / Makefile tool, not pip-distributed. The console
    # script is intentionally absent (an installed pk-fixture could not find the
    # un-shipped data); the CLI is invoked as `python -m tools.pk_fixture_cli`.
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["build-system"]["build-backend"] == "setuptools.build_meta"
    assert "scripts" not in pyproject.get("project", {}), (
        "no console script expected under the checkout-based policy"
    )
    assert "tools*" in pyproject["tool"]["setuptools"]["packages"]["find"]["include"]
