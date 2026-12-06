import csv
from pathlib import Path

from tools.export_parameter_docs import main


def test_public_table_and_downloads_use_corrected_execution_parameters(tmp_path):
    root = Path(__file__).resolve().parents[1]
    assert main(["--root", str(root), "--out-dir", str(tmp_path)]) == 0
    with (tmp_path / "parameters/PARAMETER_PROVENANCE.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    adopted = {(row["drug"], row["parameter"]): row["fixture_value"] for row in rows
               if row["record_type"] == "model_parameter"}
    assert float(adopted["omeprazole", "model.theta.CL"]) == 37.44
    assert float(adopted["apixaban", "model.theta.F1"]) == 0.5
    assert float(adopted["sildenafil", "model.theta.CL"]) == 41
    assert float(adopted["clarithromycin", "model.theta.CL"]) == 58.1
    clarithromycin = {row["parameter"]: row for row in rows if row["drug"] == "clarithromycin"}
    assert clarithromycin["model.theta.CL"]["source_id"] == "source_2"
    assert "unconfirmed" in clarithromycin["model.theta.F1"]["notes"]
    assert clarithromycin["model.theta.F1"]["clinical_assessment"] == "clinical_hold"
    assert "CL_systemic_L_per_h_at_70kg" not in clarithromycin
    assert "V_systemic_L_at_70kg" not in clarithromycin
    sildenafil_cl = next(row for row in rows if row["drug"] == "sildenafil" and
                         row["parameter"] == "CL_systemic_L_per_h_at_70kg")
    assert sildenafil_cl["conversion_formula"] == "derived.CL_abs_L_per_h_at_70kg"
    table_rows = (tmp_path / "PARAMETERS.md").read_text(encoding="utf-8").splitlines()
    apixaban = next(line for line in table_rows if line.startswith("| apixaban |"))
    assert [float(value.strip()) for value in apixaban.split("|")[3:7]] == [3.3, 21, 1.2, 0.5]
    english_page = (tmp_path / "en/PARAMETERS.md").read_text(encoding="utf-8")
    assert "permalink: /en/parameter-values/" in english_page
    triazolam = next(row for row in english_page.splitlines() if row.startswith("| triazolam |"))
    assert "| clinical_hold | 1.000 within screening limits |" in triazolam
    assert "lang_pair: /parameter-values/" in english_page
    assert "lang_pair: /en/parameter-values/" in table_rows
    japanese_values = [line.split("|")[1:10] for line in table_rows if line.startswith("| ")][2:]
    english_values = [line.split("|")[1:10] for line in english_page.splitlines() if line.startswith("| ")][2:]
    # The execution-spec route is more specific than the legacy "iv" classification.
    assert [(row[0].strip(), row[1].strip()) for row in english_values if row[1].strip() == "iv_bolus"] == [
        ("abciximab", "iv_bolus"), ("alfentanil", "iv_bolus"),
    ]
    assert sum(row[1].strip() == "iv_infusion" for row in english_values) == 10
    shared = sum(row[4].strip() == "1.2" and row[6].strip() == "0.5" for row in english_values)
    assert shared == 25
    for directory, text, count_label in [
        (root / "docs", "\n".join(table_rows), f"{shared}剤"),
        (root / "docs/en", english_page, f"{shared} fixtures"),
    ]:
        for page in (text, (directory / "index.md").read_text(encoding="utf-8")):
            assert all(term in page for term in (count_label, "KA = 1.2", "ALAG1 = 0.5", "flip-flop"))
    fluvoxamine = next(row for row in english_values if row[0].strip() == "fluvoxamine")
    assert fluvoxamine[2].strip() == "65.568"
    assert float(adopted["fluvoxamine", "model.theta.CL"]) == 65.56797653945428
    assert len(english_values) == 37
    assert english_values == japanese_values
    japanese_inventory = (tmp_path / "parameters/PARAMETER_PROVENANCE.md").read_text(encoding="utf-8")
    english_inventory = (tmp_path / "en/parameters/PARAMETER_PROVENANCE.md").read_text(encoding="utf-8")
    assert "## Parameter-level checks" in english_inventory
    assert [row for row in english_inventory.splitlines() if row.startswith("|")] == [
        row for row in japanese_inventory.splitlines() if row.startswith("|")
    ]
    assert "臨床モデルとしては未承認" in "\n".join(table_rows)
    assert (tmp_path / "parameters/PARAMETER_PROVENANCE.md").read_text(encoding="utf-8").startswith("---\nlayout: page\n")
    assert not (tmp_path / "parameters/PARAMETER_PROVENANCE.yml").exists()

    assert "(https://y-fukiya.github.io/pkdummy-harness/parameters/PARAMETER_PROVENANCE.csv)" in "\n".join(table_rows)
    assert "(https://y-fukiya.github.io/pkdummy-harness/parameter-corrections/)" in "\n".join(table_rows)


def test_governance_downloads_expose_actual_doses_and_selection_rules(tmp_path):
    root = Path(__file__).resolve().parents[1]
    assert main(["--root", str(root), "--out-dir", str(tmp_path)]) == 0
    with (tmp_path / "parameters/FIXTURE_GOVERNANCE.csv").open(encoding="utf-8", newline="") as handle:
        rows = {row["drug"]: row for row in csv.DictReader(handle)}
    assert len(rows) == 37
    assert {row["clinical_assessment"] for row in rows.values()} == {"not_assessed", "clinical_hold"}
    assert all(row["dose_purpose"] == "source_referenced_simulation" and row["clinical_dose_verified"] == "False" for row in rows.values())
    assert sum(row["hold_candidate"] == "True" for row in rows.values()) == 10
    assert rows["felodipine"]["clinical_assessment"] == "clinical_hold"
    assert '"dose_mg": 0.02' in rows["ethinylestradiol"]["execution_arms"]
    with (tmp_path / "parameters/PARAMETER_SELECTIONS.csv").open(encoding="utf-8", newline="") as handle:
        selections = {(row["drug"], row["parameter"]): row for row in csv.DictReader(handle)}
    assert selections["alprazolam", "CL_abs_L_per_h_at_70kg"]["rule"] == "upper_bound"
    assert selections["efavirenz", "t_half_h"]["rule"] == "legacy_fixture_value"
    assert all(row["rule"] and row["rationale"] for row in selections.values())
