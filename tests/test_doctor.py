from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from tools import doctor


ROOT = Path(__file__).resolve().parents[1]


def test_doctor_separates_required_recommended_and_optional_checks() -> None:
    result = doctor.run_doctor(
        command_exists=lambda command: command in {"python3", "Rscript"},
        python_package_exists=lambda package: package == "yaml",
        r_package_exists=lambda package: package == "ggplot2",
    )

    assert result.status == "WARN"
    by_name = {check.name: check for check in result.checks}
    assert by_name["python3"].status == "OK"
    assert by_name["python_package:yaml"].status == "OK"
    assert by_name["Rscript"].status == "OK"
    assert by_name["R_package:ggplot2"].status == "OK"
    assert by_name["R_package:yaml"].status == "WARN"
    assert by_name["R_package:mrgsolve"].status == "WARN"
    assert by_name["quarto"].status == "WARN"
    assert by_name["R_package:simpop"].status == "WARN"


def test_doctor_cli_json_uses_the_running_interpreter_without_a_python3_alias(tmp_path: Path) -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "tools/doctor.py",
            "--json",
        ],
        cwd=ROOT,
        env={**os.environ, "PATH": str(tmp_path)},
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    payload = json.loads(completed.stdout)
    assert payload["purpose"] == "pk_fixture_harness_preflight"
    assert payload["status"] == "WARN"
    checks = {check["name"]: check for check in payload["checks"]}
    assert checks["python3"]["status"] == "OK"


def test_doctor_cli_json_preserves_r_package_timeouts(monkeypatch, capsys) -> None:
    def probe(args, **kwargs):
        if "'ggplot2'" in args[-1]:
            raise subprocess.TimeoutExpired(args, kwargs["timeout"])
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(doctor.shutil, "which", lambda name: name)
    monkeypatch.setattr(doctor.subprocess, "run", probe)
    assert doctor.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "WARN"
    checks = {check["name"]: check for check in payload["checks"]}
    assert checks["R_package:ggplot2"]["status"] == "WARN"
    assert "timed out" in checks["R_package:ggplot2"]["message"]
    assert checks["R_package:yaml"]["status"] == "OK"
