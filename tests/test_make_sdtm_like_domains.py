from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from tools.make_analysis_inputs import make_analysis_inputs
from tools.make_sdtm_like_domains import make_sdtm_like_domains


ROOT = Path(__file__).resolve().parents[1]


def write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_spec(path: Path) -> None:
    path.write_text(
        yaml.safe_dump(
            {
                "study": {"id": "OSP_test_drug", "title": "Test Drug"},
                "regimen": {
                    "route": "oral",
                    "arms": {"A": {"n": 2, "dose_mg": 100.0}},
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def write_clinical_samples(path: Path, dose_mg: str = "100") -> None:
    write_csv(
        path,
        [
            {
                "ID": "1",
                "USUBJID": "OSP_test-001",
                "STUDYID": "OSP_test_drug",
                "ARM": "A",
                "WT": "70",
                "AGE": "40",
                "SEX_CHAR": "M",
                "DOSE_MG": dose_mg,
                "DV": "0",
                "TIME_H": "0",
                "NOMTIME_H": "0",
                "TPT": "Pre-dose",
                "TPTNUM": "1",
            },
            {
                "ID": "1",
                "USUBJID": "OSP_test-001",
                "STUDYID": "OSP_test_drug",
                "ARM": "A",
                "WT": "70",
                "AGE": "40",
                "SEX_CHAR": "M",
                "DOSE_MG": dose_mg,
                "DV": "123.4",
                "TIME_H": "1",
                "NOMTIME_H": "1",
                "TPT": "1 h",
                "TPTNUM": "2",
            },
            {
                "ID": "2",
                "USUBJID": "OSP_test-002",
                "STUDYID": "OSP_test_drug",
                "ARM": "A",
                "WT": "60",
                "AGE": "55",
                "SEX_CHAR": "F",
                "DOSE_MG": dose_mg,
                "DV": "0",
                "TIME_H": "0",
                "NOMTIME_H": "0",
                "TPT": "Pre-dose",
                "TPTNUM": "1",
            },
            {
                "ID": "2",
                "USUBJID": "OSP_test-002",
                "STUDYID": "OSP_test_drug",
                "ARM": "A",
                "WT": "60",
                "AGE": "55",
                "SEX_CHAR": "F",
                "DOSE_MG": dose_mg,
                "DV": "45.6",
                "TIME_H": "1",
                "NOMTIME_H": "1",
                "TPT": "1 h",
                "TPTNUM": "2",
            },
        ],
        [
            "ID",
            "USUBJID",
            "STUDYID",
            "ARM",
            "WT",
            "AGE",
            "SEX_CHAR",
            "DOSE_MG",
            "DV",
            "TIME_H",
            "NOMTIME_H",
            "TPT",
            "TPTNUM",
        ],
    )


def test_make_sdtm_like_domains_writes_limited_domains(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)

    result = make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
        study_start="2026-01-01T08:00:00",
        seed=11,
    )

    assert result.files["DM"].name == "DM.csv"
    assert result.counts == {"DM": 2, "VS": 8, "LB": 2, "EX": 2, "PC": 4}
    assert result.warnings == []

    dm = read_csv(out_dir / "DM.csv")
    assert dm[0]["DOMAIN"] == "DM"
    assert dm[0]["USUBJID"] == "OSP_test-001"
    assert dm[0]["AGE"] == "40"
    assert dm[0]["SEX"] == "M"

    vs = read_csv(out_dir / "VS.csv")
    first_subject_vs = [row for row in vs if row["USUBJID"] == "OSP_test-001"]
    assert [row["VSTESTCD"] for row in first_subject_vs] == ["HEIGHT", "WEIGHT", "BMI", "BSA"]
    assert float(first_subject_vs[0]["VSSTRESN"]) > 0
    assert first_subject_vs[3]["VSSTRESU"] == "m2"

    lb = read_csv(out_dir / "LB.csv")
    assert lb[0]["LBTESTCD"] == "CREAT"
    assert lb[0]["LBSTRESU"] == "mg/dL"
    assert 0.45 <= float(lb[0]["LBSTRESN"]) <= 1.8

    ex = read_csv(out_dir / "EX.csv")
    assert ex[0]["EXTRT"] == "TEST DRUG"
    assert ex[0]["EXDOSE"] == "100"
    assert ex[0]["EXROUTE"] == "ORAL"

    pc = read_csv(out_dir / "PC.csv")
    assert pc[1]["PCTESTCD"] == "DRUGCONC"
    assert pc[1]["PCSTRESN"] == "123.4"
    assert pc[1]["PCTPT"] == "1 h"

    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "workflow_fixture_not_submission_ready_sdtm"
    assert manifest["counts"] == result.counts
    assert manifest["warnings"] == []


@pytest.mark.parametrize(
    ("slug", "dose", "expected_end", "expected_rate"),
    [
        ("inulin", "5000", "2027-01-01T00:00:30", "300000"),
        ("abciximab", "17.5", "2026-12-31T23:59:30", "0"),
    ],
)
def test_checked_ex_carries_duration_and_rate_across_midnight(
    tmp_path, slug, dose, expected_end, expected_rate,
):
    samples = tmp_path / "samples.csv"
    write_clinical_samples(samples, dose_mg=dose)
    sample_rows = read_csv(samples)
    for row in sample_rows:
        row["WT"] = "70"
    write_csv(samples, sample_rows, list(sample_rows[0]))
    result = make_sdtm_like_domains(
        clinical_samples_csv=samples, spec_yml=ROOT / f"drugs/{slug}/spec_pk1_iv.yml",
        out_dir=tmp_path / "sdtm", study_start="2026-12-31T23:59:30",
    )
    ex = read_csv(result.files["EX"])
    assert all(row["EXSTDTC"] == "2026-12-31T23:59:30" and row["EXENDTC"] == expected_end for row in ex)
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    poppk = read_csv(analysis.files["POPPK_INPUT"])
    doses = [row for row in poppk if row["EVID"] == "1"]
    assert len(doses) == len(ex)
    assert all(row["AMT"] == dose and row["RATE"] == expected_rate for row in doses)
    assert all(row["RATE"] == "0" for row in poppk if row["EVID"] == "0")


@pytest.mark.parametrize("source", ["subjects", "later_sample"])
@pytest.mark.parametrize(("field", "bad"), [("DOSE_MG", "100"), ("ARM", "other"), ("ACTARM", "other"), ("WT", "60"), ("DOSE_MG", "bad")])
def test_checked_ex_rejects_conflicting_subject_or_sample_before_export(tmp_path, source, field, bad):
    clinical = tmp_path / "clinical.csv"
    write_clinical_samples(clinical, dose_mg="17.5")
    samples = read_csv(clinical)
    for row in samples:
        row["WT"] = "70"
    subjects = [dict(row) for row in samples[::2]]
    (subjects[0] if source == "subjects" else samples[1])[field] = bad
    write_csv(clinical, samples, list(dict.fromkeys([*samples[0], field])))
    subject_file = tmp_path / "subjects.csv"
    write_csv(subject_file, subjects, list(dict.fromkeys([*subjects[0], field])))
    with pytest.raises(ValueError, match=field):
        make_sdtm_like_domains(
            clinical_samples_csv=clinical, subjects_csv=subject_file,
            spec_yml=ROOT / "drugs/abciximab/spec_pk1_iv.yml", out_dir=tmp_path / "sdtm",
        )
    assert not (tmp_path / "sdtm/EX.csv").exists()


def test_checked_ex_does_not_assign_two_valid_arms_to_one_subject(tmp_path):
    spec = yaml.safe_load((ROOT / "drugs/aciclovir/spec_pk1_oral.yml").read_text(encoding="utf-8"))
    arms = spec["regimen"]["arms"]
    arms["B"] = dict(arms["A"])
    spec_path = tmp_path / "spec.yml"
    spec_path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    clinical = tmp_path / "clinical.csv"
    write_clinical_samples(clinical, dose_mg="200")
    samples = read_csv(clinical)
    samples[1]["ARM"] = "B"
    write_csv(clinical, samples, list(samples[0]))
    with pytest.raises(ValueError, match="ARM"):
        make_sdtm_like_domains(clinical_samples_csv=clinical, spec_yml=spec_path, out_dir=tmp_path / "sdtm")


def test_checked_spec_preserves_existing_external_ex(tmp_path):
    samples = tmp_path / "samples.csv"
    write_clinical_samples(samples)
    source_ex = tmp_path / "external.csv"
    external = {"USUBJID": "OSP_test-001", "EXTRT": "OBSERVED", "EXDOSE": "19", "EXROUTE": "INTRAVENOUS"}
    write_csv(source_ex, [external], list(external))
    result = make_sdtm_like_domains(
        clinical_samples_csv=samples, ex_csv=source_ex, spec_yml=ROOT / "drugs/abciximab/spec_pk1_iv.yml",
        out_dir=tmp_path / "sdtm",
    )
    ex = read_csv(result.files["EX"])
    assert [{key: row[key] for key in external} for row in ex] == [external]


def test_make_sdtm_like_domains_preserves_input_concentration_unit(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    for row in rows:
        row["DV_UNIT"] = "ug/mL"
    write_csv(samples, rows, list(rows[0]))

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
    )

    pc = read_csv(out_dir / "PC.csv")
    assert {row["PCSTRESU"] for row in pc} == {"ug/mL"}
    assert {row["PCORRESU"] for row in pc} == {"ug/mL"}


def test_make_sdtm_like_domains_allows_explicit_concentration_unit_override(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
        pc_conc_unit="pmol/mL",
    )

    pc = read_csv(out_dir / "PC.csv")
    assert {row["PCSTRESU"] for row in pc} == {"pmol/mL"}


def test_make_sdtm_like_domains_marks_blq_when_spec_has_lloq(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    spec_data = yaml.safe_load(spec.read_text(encoding="utf-8"))
    spec_data["assay"] = {"lloq": {"value": 50, "unit": "ng/mL"}}
    spec.write_text(yaml.safe_dump(spec_data, sort_keys=False), encoding="utf-8")

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
    )

    pc = read_csv(out_dir / "PC.csv")
    predose = [row for row in pc if row["PCTPT"] == "Pre-dose"]
    assert {row["PCSTAT"] for row in predose} == {""}
    assert {row["PCREASND"] for row in predose} == {""}
    assert all(row["PCORRES"] == row["PCSTRESC"] == "<" + row["PCLLOQ"] for row in predose)
    assert {row["PCLLOQ"] for row in predose} == {"50"}
    assert {row["PCBLFL"] for row in predose} == {"Y"}


@pytest.mark.parametrize(
    ("container", "expected_lloq"),
    [
        ("model_assay", "50"),
        ("model", "40"),
    ],
)
def test_make_sdtm_like_domains_accepts_legacy_model_lloq_locations(
    tmp_path: Path,
    container: str,
    expected_lloq: str,
) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    spec_data = yaml.safe_load(spec.read_text(encoding="utf-8"))
    if container == "model_assay":
        spec_data["model"] = {"assay": {"lloq": {"value": 50, "unit": "ng/mL"}}}
    else:
        spec_data["model"] = {"lloq": 40}
    spec.write_text(yaml.safe_dump(spec_data, sort_keys=False), encoding="utf-8")

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
    )

    pc = read_csv(out_dir / "PC.csv")
    predose = [row for row in pc if row["PCTPT"] == "Pre-dose"]
    assert {row["PCSTAT"] for row in predose} == {""}
    assert {row["PCREASND"] for row in predose} == {""}
    assert all(row["PCORRES"] == row["PCSTRESC"] == "<" + row["PCLLOQ"] for row in predose)
    assert {row["PCLLOQ"] for row in predose} == {expected_lloq}


def test_make_sdtm_like_domains_carries_predose_mdv_flag(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[0]["MDV"] = "1"
    write_csv(samples, rows, list(rows[0]))

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
    )

    pc = read_csv(out_dir / "PC.csv")
    assert pc[0]["PCMDV"] == "1"
    assert pc[1]["PCMDV"] == ""


def test_make_sdtm_like_domains_uses_subject_height_when_available(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    subjects = tmp_path / "subjects.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        subjects,
        [
            {"ID": "1", "ARM": "A", "DOSE_MG": "100", "WT": "70", "AGE": "40", "SEX": "M", "HEIGHT_CM": "180"},
            {"ID": "2", "ARM": "A", "DOSE_MG": "100", "WT": "60", "AGE": "55", "SEX": "F", "HEIGHT_CM": "160"},
        ],
        ["ID", "ARM", "DOSE_MG", "WT", "AGE", "SEX", "HEIGHT_CM"],
    )

    make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
        subjects_csv=subjects,
    )

    vs = read_csv(out_dir / "VS.csv")
    heights = [row for row in vs if row["VSTESTCD"] == "HEIGHT"]
    assert [row["VSSTRESN"] for row in heights] == ["180", "160"]


def test_make_sdtm_like_domains_reuses_existing_domains_and_fills_pc_concentrations(
    tmp_path: Path,
) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    dm_csv = tmp_path / "DM_existing.csv"
    vs_csv = tmp_path / "VS_existing.csv"
    lb_csv = tmp_path / "LB_existing.csv"
    pc_csv = tmp_path / "PC_skeleton.csv"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        dm_csv,
        [
            {"STUDYID": "OSP_test_drug", "DOMAIN": "DM", "USUBJID": "OSP_test-001", "CUSTOMDM": "keep"},
            {"STUDYID": "OSP_test_drug", "DOMAIN": "DM", "USUBJID": "OSP_test-002", "CUSTOMDM": "keep"},
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "CUSTOMDM"],
    )
    write_csv(
        vs_csv,
        [
            {"STUDYID": "OSP_test_drug", "DOMAIN": "VS", "USUBJID": "OSP_test-001", "VSTESTCD": "WEIGHT", "VSSTRESN": "70"},
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "VSTESTCD", "VSSTRESN"],
    )
    write_csv(
        lb_csv,
        [
            {"STUDYID": "OSP_test_drug", "DOMAIN": "LB", "USUBJID": "OSP_test-001", "LBTESTCD": "CREAT", "LBSTRESN": "0.9"},
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "LBTESTCD", "LBSTRESN"],
    )
    write_csv(
        pc_csv,
        [
            {
                "STUDYID": "OSP_test_drug",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-001",
                "PCSEQ": "1",
                "PCTPTNUM": "1",
                "PCTPT": "Pre-dose",
                "PCSTRESN": "",
                "PCORRES": "",
            },
            {
                "STUDYID": "OSP_test_drug",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-001",
                "PCSEQ": "2",
                "PCTPTNUM": "2",
                "PCTPT": "1 h",
                "PCSTRESN": "",
                "PCORRES": "",
            },
            {
                "STUDYID": "OSP_test_drug",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-002",
                "PCSEQ": "3",
                "PCTPTNUM": "2",
                "PCTPT": "1 h",
                "PCSTRESN": "",
                "PCORRES": "",
            },
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "PCSEQ", "PCTPTNUM", "PCTPT", "PCSTRESN", "PCORRES"],
    )

    result = make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
        dm_csv=dm_csv,
        vs_csv=vs_csv,
        lb_csv=lb_csv,
        pc_csv=pc_csv,
    )

    assert result.counts["DM"] == 2
    assert result.counts["VS"] == 1
    assert result.counts["LB"] == 1
    assert result.counts["PC"] == 3
    assert result.warnings == []
    dm = read_csv(out_dir / "DM.csv")
    assert dm[0]["CUSTOMDM"] == "keep"
    pc = read_csv(out_dir / "PC.csv")
    assert pc[0]["PCSTRESN"] == "0"
    assert pc[1]["PCSTRESN"] == "123.4"
    assert pc[2]["PCORRES"] == "45.6"
    assert pc[2]["PCSTRESU"] == "ng/mL"
    manifest = yaml.safe_load((out_dir / "MANIFEST.yml").read_text(encoding="utf-8"))
    assert manifest["domain_sources"]["DM"] == "existing_csv"
    assert manifest["domain_sources"]["PC"] == "existing_pc_skeleton_filled"


@pytest.mark.parametrize(("standard", "expected"), [("<50", "<50"), ("BLQ", "BLQ"), ("7", "<50"), ("", "<50")])
def test_existing_pc_skeleton_measurement_status_and_baseline(tmp_path: Path, standard: str, expected: str) -> None:
    samples, spec, pc_path = [tmp_path / n for n in ("clinical.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    obj = yaml.safe_load(spec.read_text(encoding="utf-8"))
    obj["assay"] = {"lloq": {"value": 50, "unit": "ng/mL"}}
    spec.write_text(yaml.safe_dump(obj), encoding="utf-8")
    rows = [
        {"USUBJID": "OSP_test-001", "PCTPTNUM": "1"},
        {"USUBJID": "OSP_test-001", "PCTPTNUM": "2", "PCSTAT": "NOT DONE", "PCREASND": "MISSED"},
        {"USUBJID": "OSP_test-002", "PCTPTNUM": "1", "PCSTRESN": "70", "PCELTM": "PT0H", "PCTPT": "Pre-dose"},
        {"USUBJID": "OSP_test-002", "PCTPTNUM": "2", "PCORRES": "<0.05", "PCORRESU": "µg/mL",
         "PCSTRESC": standard, "PCSTRESU": "ng/mL", "PCLLOQ": "50", "PCBLFL": "Y",
         "PCELTM": "PT1H"},
    ]
    write_csv(pc_path, rows, list(dict.fromkeys(k for row in rows for k in row)))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm",
                                    pc_csv=pc_path)
    first, missed, quantified, censored = read_csv(result.files["PC"])
    assert first["PCORRES"] == first["PCSTRESC"] == "<50" and first["PCBLFL"] == "Y"
    assert first["PCSTAT"] == first["PCREASND"] == first["PCSTRESN"] == ""
    assert (missed["PCSTAT"], missed["PCREASND"], missed["PCSTRESC"], missed["PCBLFL"]) == ("NOT DONE", "MISSED", "", "")
    assert quantified["PCSTRESN"] == quantified["PCSTRESC"] == "70" and quantified["PCBLFL"] == "Y"
    assert (censored["PCORRES"], censored["PCORRESU"], censored["PCSTRESC"], censored["PCSTRESU"]) == (
        "<0.05", "µg/mL", expected, "ng/mL"
    )
    assert censored["PCBLFL"] == ""
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    adpc_missed = next(r for r in read_csv(analysis.files["ADPC"]) if r["PCSTAT"] == "NOT DONE")
    nca_missed = next(r for r in read_csv(analysis.files["NCA_INPUT"]) if r["PCSTAT"] == "NOT DONE")
    pop_missed = next(r for r in read_csv(analysis.files["POPPK_INPUT"])
                      if r["USUBJID"] == "OSP_test-001" and r["TPTNUM"] == "2")
    assert (adpc_missed["AVAL"], nca_missed["CONC"], pop_missed["DV"]) == ("", "", "")
    assert adpc_missed["BLQ"] == nca_missed["BLQ"] == pop_missed["CENS"] == "0"
    assert adpc_missed["MDV"] == nca_missed["MDV"] == pop_missed["MDV"] == "1"


@pytest.mark.parametrize("elapsed", ["-PT15M", "PT-0.25H"])
def test_existing_pc_uses_the_collection_reference_for_baseline_and_analysis(tmp_path, elapsed):
    samples, spec, pc_path, ex_path = [tmp_path / n for n in ("clinical.csv", "spec.yml", "PC.csv", "EX.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    dose = {"EXDOSE": "100", "EXTRT": "TEST", "EXROUTE": "ORAL", "EXSTDTC": "2026-01-01T08:00:00"}
    second = "2026-01-02T08:00:00"
    exposures = [
        {**dose, "USUBJID": "OSP_test-001", "EXTIME_H": "NA"},
        {**dose, "USUBJID": "OSP_test-002", "EXTIME_H": "NaN"},
        {**dose, "USUBJID": "OSP_test-002", "EXSTDTC": second, "EXTIME_H": "Inf"},
    ]
    write_csv(ex_path, exposures, list(exposures[0]))
    pc = {"PCSTRESN": "70", "PCELTM": elapsed}
    records = [
        {**pc, "USUBJID": "OSP_test-001"},
        {**pc, "USUBJID": "OSP_test-002", "PCTPTREF": "Day 2 dose", "PCRFTDTC": second},
        {**pc, "USUBJID": "OSP_test-002", "PCTPTREF": "Day 2 dose"},
        {**pc, "USUBJID": "OSP_test-001", "PCELTM": "PT1H15M30S"},
    ]
    write_csv(pc_path, records, list(dict.fromkeys(k for row in records for k in row)))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, ex_csv=ex_path,
                                     pc_csv=pc_path, out_dir=tmp_path / "sdtm")
    assert [r["PCBLFL"] for r in read_csv(domains.files["PC"])] == ["Y", "", "", ""]
    # Exercise standalone analysis as well as the baseline pass on the same PC rows.
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    for name in ["ADPC", "NCA_INPUT"]:
        times = [r["TIME_H"] for r in read_csv(analysis.files[name])]
        assert times[:3] == ["-0.25", "23.75", ""]
        assert float(times[3]) == pytest.approx(1 + 15 / 60 + 30 / 3600)
    second_subject = [r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["USUBJID"] == "OSP_test-002"]
    assert [r["TIME"] for r in second_subject] == ["0", "23.75", "24", ""]


def test_generated_negative_pceltm_uses_iso_duration_sign(tmp_path):
    samples, spec = tmp_path / "clinical.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[0]["TIME_H"] = "-0.25"
    write_csv(samples, rows, list(rows[0]))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm")
    row = read_csv(domains.files["PC"])[0]
    assert (row["PCELTM"], row["PCBLFL"]) == ("-PT0.25H", "Y")


def test_make_sdtm_like_domains_errors_when_existing_pc_has_no_matching_samples(
    tmp_path: Path,
) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    pc_csv = tmp_path / "PC_skeleton.csv"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        pc_csv,
        [
            {
                "STUDYID": "OSP_test_drug",
                "DOMAIN": "PC",
                "USUBJID": "OSP_test-999",
                "PCTPTNUM": "1",
                "PCSTRESN": "",
            }
        ],
        ["STUDYID", "DOMAIN", "USUBJID", "PCTPTNUM", "PCSTRESN"],
    )

    with pytest.raises(ValueError, match="Existing PC skeleton could not be matched"):
        make_sdtm_like_domains(
            clinical_samples_csv=samples,
            spec_yml=spec,
            out_dir=out_dir,
            pc_csv=pc_csv,
        )


def test_make_sdtm_like_domains_rejects_existing_dm_without_usubjid(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    dm_csv = tmp_path / "DM_existing.csv"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        dm_csv,
        [{"STUDYID": "OSP_test_drug", "DOMAIN": "DM", "SUBJID": "1"}],
        ["STUDYID", "DOMAIN", "SUBJID"],
    )

    with pytest.raises(ValueError, match="Existing DM CSV is missing required columns: USUBJID"):
        make_sdtm_like_domains(
            clinical_samples_csv=samples,
            spec_yml=spec,
            out_dir=out_dir,
            dm_csv=dm_csv,
        )


def test_make_sdtm_like_domains_rejects_pc_skeleton_without_time_match_columns(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    pc_csv = tmp_path / "PC_skeleton.csv"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        pc_csv,
        [{"STUDYID": "OSP_test_drug", "DOMAIN": "PC", "USUBJID": "OSP_test-001", "PCSTRESN": ""}],
        ["STUDYID", "DOMAIN", "USUBJID", "PCSTRESN"],
    )

    with pytest.raises(ValueError, match="Existing PC CSV needs at least one matching column"):
        make_sdtm_like_domains(
            clinical_samples_csv=samples,
            spec_yml=spec,
            out_dir=out_dir,
            pc_csv=pc_csv,
        )


def test_make_sdtm_like_domains_warns_on_subject_mismatch(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    subjects = tmp_path / "subjects.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        subjects,
        [
            {"ID": "1", "ARM": "A", "DOSE_MG": "100", "WT": "70", "AGE": "40", "SEX": "M"},
            {"ID": "3", "ARM": "A", "DOSE_MG": "100", "WT": "60", "AGE": "55", "SEX": "F"},
        ],
        ["ID", "ARM", "DOSE_MG", "WT", "AGE", "SEX"],
    )

    result = make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
        subjects_csv=subjects,
    )

    assert len(result.warnings) == 1
    assert "subject ID mismatch" in result.warnings[0]
    assert "subjects_without_pc=['3']" in result.warnings[0]
    assert "pc_without_subjects=['2']" in result.warnings[0]


def test_make_sdtm_like_domains_can_fail_on_subject_mismatch(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    subjects = tmp_path / "subjects.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    write_csv(
        subjects,
        [{"ID": "1", "ARM": "A", "DOSE_MG": "100", "WT": "70", "AGE": "40", "SEX": "M"}],
        ["ID", "ARM", "DOSE_MG", "WT", "AGE", "SEX"],
    )

    with pytest.raises(ValueError, match="subject ID mismatch"):
        make_sdtm_like_domains(
            clinical_samples_csv=samples,
            spec_yml=spec,
            out_dir=out_dir,
            subjects_csv=subjects,
            strict_subject_match=True,
        )


def test_make_sdtm_like_domains_warns_on_partial_pc_concentration_missing(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[1]["DV"] = ""
    write_csv(samples, rows, list(rows[0].keys()))

    result = make_sdtm_like_domains(
        clinical_samples_csv=samples,
        spec_yml=spec,
        out_dir=out_dir,
    )

    assert result.warnings == [
        "PC concentration missing for 1/4 rows; PCORRES/PCSTRESN are blank for those rows."
    ]
    pc = read_csv(out_dir / "PC.csv")
    assert pc[1]["PCSTRESN"] == ""


def test_make_sdtm_like_domains_fails_when_all_pc_concentrations_missing(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    for row in rows:
        row["DV"] = ""
    write_csv(samples, rows, list(rows[0].keys()))

    with pytest.raises(ValueError, match="No usable PC concentration values"):
        make_sdtm_like_domains(
            clinical_samples_csv=samples,
            spec_yml=spec,
            out_dir=out_dir,
        )


def test_make_sdtm_like_domains_cli(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)

    completed = subprocess.run(
        [
            sys.executable,
            "tools/make_sdtm_like_domains.py",
            "--clinical-samples",
            str(samples),
            "--spec",
            str(spec),
            "--out-dir",
            str(out_dir),
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout
    assert "SDTM-like domains written" in completed.stdout
    assert (out_dir / "DM.csv").exists()
    assert (out_dir / "VS.csv").exists()
    assert (out_dir / "LB.csv").exists()
    assert (out_dir / "EX.csv").exists()
    assert (out_dir / "PC.csv").exists()
    assert (out_dir / "MANIFEST.yml").exists()
