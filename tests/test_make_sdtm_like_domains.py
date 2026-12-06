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
        {"USUBJID": "OSP_test-002", "PCTPTNUM": "1", "PCSTRESN": "70", "PCSTRESU": "ng/mL", "PCELTM": "PT0H", "PCTPT": "Pre-dose"},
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
    dose = {"EXDOSE": "100", "EXDOSU": "mg", "EXTRT": "TEST", "EXROUTE": "ORAL", "EXSTDTC": "2026-01-01T08:00:00"}
    second = "2026-01-02T08:00:00"
    exposures = [
        {**dose, "USUBJID": "OSP_test-001", "EXTIME_H": "NA"},
        {**dose, "USUBJID": "OSP_test-002", "EXTIME_H": "NaN"},
        {**dose, "USUBJID": "OSP_test-002", "EXSTDTC": second, "EXTIME_H": "Inf"},
    ]
    write_csv(ex_path, exposures, list(exposures[0]))
    pc = {"PCSTRESN": "70", "PCSTRESU": "ng/mL", "PCELTM": elapsed}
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


@pytest.mark.parametrize(("selected", "value", "unit"), [(None, "0.012", "µg/mL"), ("IPRED", "999", "ng/mL")])
def test_pc_uses_units_of_the_selected_result(tmp_path: Path, selected, value, unit):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[1].update(DV="", DV_UNIT="ng/mL", PCSTRESN="0.012", PCSTRESU="µg/mL",
                   IPRED="999", IPRED_UNIT="ng/mL")
    write_csv(samples, rows, list(rows[1]))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm",
                                    pc_conc_col=selected)
    row = read_csv(result.files["PC"])[1]
    assert (row["PCSTRESN"], row["PCSTRESU"]) == (value, unit)


def test_make_sdtm_like_domains_warns_on_partial_pc_concentration_missing(tmp_path: Path) -> None:
    samples = tmp_path / "clinical_samples.csv"
    spec = tmp_path / "spec.yml"
    out_dir = tmp_path / "sdtm"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[1]["DV"] = ""
    rows[1].update(CP="999", IPRED="999")
    write_csv(samples, rows, list(rows[1]))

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


@pytest.mark.parametrize("unit_field", ["PCORRESU", "PCSTRESU"])
@pytest.mark.parametrize("overwrite", [False, True])
def test_pc_skeleton_rejects_different_units_without_an_assay_limit(tmp_path, unit_field, overwrite):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    rows = [{"USUBJID": "OSP_test-001", "PCTPTNUM": "2", unit_field: "mg/L",
             "PCORRES": "5" if overwrite else ""}]
    write_csv(skeleton, rows, list(rows[0]))
    with pytest.raises(ValueError, match=f"{unit_field} 'mg/L' differs from sample unit 'ng/mL'"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                               out_dir=tmp_path / "sdtm", overwrite_existing_pc_conc=overwrite)


@pytest.mark.parametrize("source", ["generated", "nominal_only", "matched_visit", "measured", "uncollected"])
def test_pc_keeps_scheduled_and_actual_collection_times_separate(tmp_path, source):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    rows = read_csv(samples)
    sample = rows[1]
    sample["TIME_H"] = "0.833686607027"
    write_csv(samples, [sample], list(sample))
    write_spec(spec)
    skeleton = None
    actual = sample["TIME_H"]
    if source != "generated":
        skeleton = tmp_path / "PC.csv"
        row = {"USUBJID": sample["USUBJID"]}
        if source == "nominal_only":
            row["NOMTIME_H"] = "1"
        else:
            row["PCTPTNUM"] = "2"
        if source == "measured":
            # A retained result has its own collection time, distinct from the simulated draw.
            row.update(PCDTC="2026-01-01T09:15:00", PCSTRESN="321", PCSTRESU="ng/mL")
            actual = "1.25"
        if source == "uncollected":
            row.update(PCSTAT="NOT DONE", PCREASND="MISSED")
            actual = ""
        skeleton_rows = [row]
        if source == "uncollected":
            skeleton_rows.append({"USUBJID": sample["USUBJID"], "PCTPTNUM": "3", "TIME_H": "2", "PCSTRESN": "42", "PCSTRESU": "ng/mL"})
        write_csv(skeleton, skeleton_rows, list(dict.fromkeys(k for r in skeleton_rows for k in r)))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                    out_dir=tmp_path / "sdtm")
    pc = read_csv(result.files["PC"])[0]
    assert pc["NOMTIME_H"] == "1"
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    adpc = read_csv(analysis.files["ADPC"])[0]
    nca = read_csv(analysis.files["NCA_INPUT"])[0]
    obs = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["EVID"] == "0" and r["TPTNUM"] != "3")
    assert adpc["NOMTIME_H"] == "1"
    assert adpc["TIME_H"] == nca["TIME_H"] == obs["TIME"] == actual


def test_retained_original_only_result_keeps_its_unit(tmp_path):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    row = {"USUBJID": "OSP_test-001", "PCTPTNUM": "2", "PCORRES": "0.125", "PCORRESU": "mg/L"}
    write_csv(skeleton, [row], list(row))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                    out_dir=tmp_path / "sdtm")
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    retained = read_csv(analysis.files["ADPC"])[0]
    assert (retained["AVAL"], retained["AVALU"]) == ("0.125", "mg/L")


@pytest.mark.parametrize("field", ["PCTPT", "DOSE_PHASE"])
def test_skeleton_fill_respects_explicit_predose_or_postdose(tmp_path, field):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    sample = read_csv(samples)[0]
    sample.update(TPT="Post-dose", DOSE_PHASE="POSTDOSE", DV="5")
    write_csv(samples, [sample], list(sample))
    row = {"USUBJID": sample["USUBJID"], "TIME_H": "0", field: "Pre-dose"}
    write_csv(skeleton, [row], list(row))
    args = dict(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton, out_dir=tmp_path / "out")
    with pytest.raises(ValueError, match="pre-dose and post-dose"):
        make_sdtm_like_domains(**args)
    row[field] = "Post-dose"
    write_csv(skeleton, [row], list(row))
    pc = read_csv(make_sdtm_like_domains(**args).files["PC"])[0]
    assert (pc["PCSTRESN"], pc["DOSE_PHASE"]) == ("5", "POSTDOSE")


def test_skeleton_matching_intersects_all_resolved_keys(tmp_path):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    row = {"USUBJID": "OSP_test-001", "PCTPTNUM": "2", "NOMTIME_H": "0", "TIME_H": "0"}
    write_csv(skeleton, [row], list(row))
    with pytest.raises(ValueError, match="Existing PC keys conflict"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                               out_dir=tmp_path / "conflict")

    clinical = read_csv(samples)
    for sample in clinical:
        sample["TPT"] = "Visit sample"
    write_csv(samples, clinical, list(clinical[0]))
    row = {"USUBJID": "OSP_test-001", "PCTPT": "Visit sample"}
    write_csv(skeleton, [row], list(row))
    with pytest.raises(ValueError, match="multiple samples"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                               out_dir=tmp_path / "ambiguous")
    row["NOMTIME_H"] = "1"
    write_csv(skeleton, [row], list(row))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                    out_dir=tmp_path / "disambiguated")
    assert read_csv(result.files["PC"])[0]["PCSTRESN"] == "123.4"


@pytest.mark.parametrize("skeleton", [False, True])
@pytest.mark.parametrize(("flag", "limit", "qualifier"), [("CENS", "", "BLQ"), ("BLQ", "5", "<5"), ("cens", "0.5", "<0.5")])
def test_explicitly_censored_sample_is_never_a_quantified_observation(tmp_path, skeleton, flag, limit, qualifier):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    row = read_csv(samples)[1]
    row.update({flag: "1.0" if flag == "cens" else "1", "LLOQ": limit, "DV": "999" if flag == "CENS" else ""})
    write_csv(samples, [row], list(row))
    pc_file = None
    if skeleton:
        pc_file = tmp_path / "pc.csv"
        key = {"USUBJID": row["USUBJID"], "PCTPTNUM": row["TPTNUM"]}
        write_csv(pc_file, [key], list(key))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=pc_file,
                                    out_dir=tmp_path / "sdtm")
    pc = read_csv(result.files["PC"])[0]
    assert (pc["PCORRES"], pc["PCSTRESC"], pc["PCSTRESN"], pc["PCLLOQ"]) == (qualifier, qualifier, "", limit)
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    nca = read_csv(analysis.files["NCA_INPUT"])[0]
    pop = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["EVID"] == "0")
    assert (nca["CONC"], nca["BLQ"], nca["MDV"]) == ("", "1", "1")
    assert (pop["DV"], pop["CENS"], pop["MDV"], pop["LIMIT"]) == ("", "1", "1", limit)


def test_missing_observation_carries_no_numeric_placeholder(tmp_path):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    rows[1].update(MDV="1", DV="999")
    write_csv(samples, rows, list(rows[1]))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm")
    excluded = read_csv(result.files["PC"])[1]
    assert (excluded["PCMDV"], excluded["PCORRES"], excluded["PCSTRESN"]) == ("1", "", "")
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    nca = read_csv(analysis.files["NCA_INPUT"])[1]
    assert (nca["CONC"], nca["BLQ"], nca["MDV"]) == ("", "0", "1")


def test_explicit_pc_unit_must_agree_with_sample_unit(tmp_path):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    for row in rows:
        row["DV_UNIT"] = "ng/mL"
    write_csv(samples, rows, list(rows[0]))
    with pytest.raises(ValueError, match="Declared sample unit 'ng/mL' differs from requested"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm",
                               pc_conc_unit="mg/L")


@pytest.mark.parametrize("use_skeleton", [False, True])
def test_single_dose_elapsed_is_relative_to_the_actual_exposure(tmp_path, use_skeleton):
    samples, spec, ex = [tmp_path / name for name in ("samples.csv", "spec.yml", "EX.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    doses = [{"USUBJID": sid, "EXTRT": "X", "EXDOSE": "100", "EXDOSU": "mg", "EXROUTE": "ORAL", "EXTIME_H": "0.5",
              "EXSTDTC": "2026-01-01T08:30:00"} for sid in ("OSP_test-001", "OSP_test-002")]
    write_csv(ex, doses, list(doses[0]))
    skeleton = None
    if use_skeleton:
        skeleton = tmp_path / "PC.csv"
        rows = [{"USUBJID": r["USUBJID"], "PCTPTNUM": r["TPTNUM"]} for r in read_csv(samples)]
        write_csv(skeleton, rows, list(rows[0]))
    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm",
                                    ex_csv=ex, pc_csv=skeleton)
    rows = read_csv(result.files["PC"])
    assert [r["PCELTM"] for r in rows[:2]] == ["-PT0.5H", "PT0.5H"]
    assert [r["PCBLFL"] for r in rows[:2]] == ["Y", ""]
    analysis = make_analysis_inputs(sdtm_like_dir=result.out_dir, out_dir=tmp_path / "analysis")
    assert [r["TIME_H"] for r in read_csv(analysis.files["ADPC"])[:2]] == ["0", "1"]


@pytest.mark.parametrize("timing", [
    {"NOMTIME_H": "90"}, {"TIME_H": "90"}, {"NOMTIME_H": "90", "TIME_H": "90"},
    {"PCDTC": "2026-01-05T02:00:00", "TIME_H": "1"}, {"PCELTM": "PT90H", "TIME_H": "1"},
])
def test_unmatched_times_cannot_relabel_a_synthetic_concentration(tmp_path, timing):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    row = {"USUBJID": "OSP_test-001", "PCTPTNUM": "2", **timing}
    write_csv(skeleton, [row], list(row))
    with pytest.raises(ValueError, match="Existing PC keys conflict"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                               out_dir=tmp_path / "sdtm")
    # Original measurements can have their own collection and visit times.
    row["PCSTRESN"] = "250"
    write_csv(skeleton, [row], list(row))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                     out_dir=tmp_path / "retained")
    assert read_csv(domains.files["PC"])[0]["PCSTRESN"] == "250"
    with pytest.raises(ValueError, match="Existing PC keys conflict"):
        make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                               out_dir=tmp_path / "overwrite", overwrite_existing_pc_conc=True)


def test_fill_time_respects_timestamp_precision_and_optional_nominal_source(tmp_path):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    observed = read_csv(samples)[1]
    observed.pop("NOMTIME_H")
    observed["TIME_H"] = "0.833686607027"  # 08:50:01.271785, rounded to seconds in existing PC.
    write_csv(samples, [observed], list(observed))
    row = {"USUBJID": observed["USUBJID"], "PCTPTNUM": "2", "NOMTIME_H": "1", "PCDTC": "2026-01-01T08:50:01"}
    write_csv(skeleton, [row], list(row))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                     out_dir=tmp_path / "sdtm")
    pc = read_csv(domains.files["PC"])[0]
    assert (pc["PCSTRESN"], pc["NOMTIME_H"], pc["PCDTC"]) == ("123.4", "1", row["PCDTC"])


@pytest.mark.parametrize("include_predose", [False, True])
def test_filling_minute_precision_pc_preserves_subminute_analysis_time(tmp_path, include_predose):
    samples = tmp_path / "samples.csv"
    predose = "TEST,TEST-001,1,A,0,0,Pre-dose,0,0,ng/mL,PREDOSE\n" if include_predose else ""
    samples.write_text(
        "STUDYID,USUBJID,ID,ARM,TIME_H,NOMTIME_H,TPT,TPTNUM,DV,DV_UNIT,DOSE_PHASE\n"
        f"{predose}"
        "TEST,TEST-001,1,A,0.01,0.01,Early Post-dose,1,47,ng/mL,POSTDOSE\n"
        "TEST,TEST-001,1,A,1,1,1 h,2,23,ng/mL,POSTDOSE\n"
        "TEST,TEST-001,1,A,2,2,2 h,3,12,ng/mL,POSTDOSE\n"
        "TEST,TEST-001,1,A,3,3,3 h,4,6,ng/mL,POSTDOSE\n",
        encoding="utf-8",
    )
    skeleton = tmp_path / "PC.csv"
    predose = "TEST,TEST-001,0,2026-01-01T08:00\n" if include_predose else ""
    skeleton.write_text(
        "STUDYID,USUBJID,PCTPTNUM,PCDTC\n"
        f"{predose}"
        "TEST,TEST-001,1,2026-01-01T08:00\n"
        "TEST,TEST-001,2,2026-01-01T09:00\n"
        "TEST,TEST-001,3,2026-01-01T10:00\n"
        "TEST,TEST-001,4,2026-01-01T11:00\n",
        encoding="utf-8",
    )
    domains = make_sdtm_like_domains(
        clinical_samples_csv=samples, spec_yml=ROOT / "drugs/alfentanil/spec_pk1_iv.yml",
        pc_csv=skeleton, out_dir=tmp_path / "domains",
    )
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    adpc = next(row for row in read_csv(analysis.files["ADPC"]) if row["DOSE_PHASE"] == "POSTDOSE")
    assert (adpc["TIME_H"], adpc["ADTM"], adpc["AVAL"], adpc["DOSE_PHASE"]) == (
        "0.01", "2026-01-01T08:00", "47", "POSTDOSE",
    )
    assert next(row for row in read_csv(analysis.files["NCA_INPUT"]) if row["DOSE_PHASE"] == "POSTDOSE")["TIME_H"] == "0.01"
    assert next(row for row in read_csv(analysis.files["POPPK_INPUT"]) if row["DOSE_PHASE"] == "POSTDOSE")["TIME"] == "0.01"


def test_pc_fill_does_not_pair_incompatible_timestamp_and_exposure_clocks(tmp_path):
    samples, pc, ex = [tmp_path / name for name in ("samples.csv", "PC.csv", "EX.csv")]
    samples.write_text(
        "STUDYID,USUBJID,ID,ARM,TIME_H,TPT,TPTNUM,DV,DV_UNIT,DOSE_PHASE\n"
        "TEST,TEST-001,1,A,0.01,Early Post-dose,1,47,ng/mL,POSTDOSE\n",
        encoding="utf-8",
    )
    pc.write_text(
        "STUDYID,USUBJID,PCTPTNUM,PCDTC,PCELTM\n"
        "TEST,TEST-001,1,2026-01-01T08:00Z,PT0.01H\n",
        encoding="utf-8",
    )
    ex.write_text(
        "STUDYID,USUBJID,EXSEQ,EXTRT,EXDOSE,EXDOSU,EXROUTE,EXSTDTC,EXTIME_H\n"
        "TEST,TEST-001,1,ALFENTANIL,0.35,mg,INTRAVENOUS,2026-01-01T08:00:00,0\n",
        encoding="utf-8",
    )
    domains = make_sdtm_like_domains(
        clinical_samples_csv=samples, spec_yml=ROOT / "drugs/alfentanil/spec_pk1_iv.yml",
        pc_csv=pc, ex_csv=ex, out_dir=tmp_path / "domains",
    )
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    adpc, = read_csv(analysis.files["ADPC"])
    assert (adpc["ADTM"], adpc["TIME_H"], adpc["AVAL"]) == ("2026-01-01T08:00Z", "0.01", "47")


@pytest.mark.parametrize(("elapsed", "expect_error"), [("PT1H", False), ("PT90H", True)])
@pytest.mark.parametrize("reference", ["PCRFTDTC", "DOSESEQ_REF"])
def test_skeleton_fill_compares_elapsed_from_the_named_repeated_dose(tmp_path, elapsed, expect_error, reference):
    samples, spec, ex, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "EX.csv", "PC.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    sample = read_csv(samples)[1]
    sample.update(TIME_H="13", NOMTIME_H="13")
    write_csv(samples, [sample], list(sample))
    doses = [{"USUBJID": sample["USUBJID"], "EXTRT": "X", "EXDOSE": "100", "EXDOSU": "mg", "EXROUTE": "ORAL",
              "EXTIME_H": h, "EXSTDTC": dt}
             for h, dt in (("0", "2026-01-01T08:00:00"), ("12", "2026-01-01T20:00:00"))]
    for seq, dose in enumerate(doses, start=1):
        dose["EXSEQ"] = str(seq)
    write_csv(ex, doses, list(doses[0]))
    row = {"USUBJID": sample["USUBJID"], "PCTPTNUM": sample["TPTNUM"], "PCELTM": elapsed,
           "PCTPTREF": "Dose 2", reference: doses[1]["EXSTDTC"] if reference == "PCRFTDTC" else "2"}
    write_csv(skeleton, [row], list(row))
    kwargs = dict(clinical_samples_csv=samples, spec_yml=spec, ex_csv=ex, pc_csv=skeleton, out_dir=tmp_path / "sdtm")
    if expect_error:
        with pytest.raises(ValueError, match="Existing PC keys conflict"):
            make_sdtm_like_domains(**kwargs)
    else:
        domains = make_sdtm_like_domains(**kwargs)
        analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
        assert read_csv(analysis.files["ADPC"])[0]["TIME_H"] == "13"


@pytest.mark.parametrize("skeleton", [False, True])
def test_quantifiable_small_concentration_and_retained_numeric_limit(tmp_path, skeleton):
    samples, spec, pc_path = [tmp_path / name for name in ("samples.csv", "spec.yml", "pc.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    row = read_csv(samples)[1]
    row.update(DV="4.351161180253535e-13", DV_UNIT="mg/mL")
    write_csv(samples, [row], list(row))
    kwargs = {}
    if skeleton:
        rows = [{"USUBJID": row["USUBJID"], "PCTPTNUM": row["TPTNUM"], "TIME_H": "1"},
                {"USUBJID": row["USUBJID"], "PCTPTNUM": "3", "TIME_H": "2", "PCORRES": "<5e-6",
                 "PCORRESU": "mg/mL", "PCSTRESU": "µg/mL"}]
        write_csv(pc_path, rows, list(rows[1]))
        kwargs["pc_csv"] = pc_path
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm", **kwargs)
    pc = read_csv(domains.files["PC"])
    assert float(pc[0]["PCSTRESN"]) == float(row["DV"])
    if skeleton:
        assert (pc[1]["PCORRES"], pc[1]["PCLLOQ"], pc[1]["PCSTRESC"]) == ("<5e-6", "0.005", "<0.005")
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    obs = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["EVID"] == "0")
    expected = float(row["DV"]) * (1e6 if skeleton else 1)
    assert float(obs["DV"]) == pytest.approx(expected, rel=1e-15, abs=0)
    assert (obs["MDV"], obs["BLQ"]) == ("0", "0")
    assert obs["CONC_UNIT"] == ("ng/mL" if skeleton else "mg/mL")


@pytest.mark.parametrize(("flags", "qualifier", "limit", "cens"), [
    ({"PCSTAT": "BLQ", "PCLLOQ": "1"}, "<1", "1", "1"),
    ({"CENS": "1", "LIMIT": "1"}, "<1", "1", "1"),
    ({"BLQ": "Y"}, "BLQ", "", "1"),
    ({"PCMDV": "1"}, "", "", "0"),
    ({"MDV": "1.0"}, "", "", "0"),
])
def test_flag_only_existing_results_survive_fill_and_explicit_overwrite(tmp_path, flags, qualifier, limit, cens):
    samples, spec, skeleton = [tmp_path / n for n in ("samples.csv", "spec.yml", "pc.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    sample = read_csv(samples)[1]
    retained = {"USUBJID": sample["USUBJID"], "PCTPTNUM": sample["TPTNUM"], "TIME_H": sample["TIME_H"],
                "PCSTRESU": "ng/mL", "PCORRESU": "ng/mL", **flags}
    control = {**retained, **dict.fromkeys(flags, ""), "PCTPTNUM": "50", "TIME_H": "50", "PCSTRESN": "2"}
    write_csv(skeleton, [retained, control], list(control))
    for overwrite in (False, True):
        root = tmp_path / str(overwrite)
        domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton,
                                         out_dir=root / "sdtm", overwrite_existing_pc_conc=overwrite)
        pc = read_csv(domains.files["PC"])[0]
        analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=root / "analysis")
        nca = read_csv(analysis.files["NCA_INPUT"])[0]
        obs = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["EVID"] == "0" and r["TIME"] == retained["TIME_H"])
        if overwrite:
            assert (pc["PCSTRESN"], obs["DV"], obs["CENS"], obs["MDV"]) == ("123.4", "123.4", "0", "0")
        else:
            assert (pc["PCSTRESN"], pc["PCSTRESC"], pc["PCLLOQ"]) == ("", qualifier, limit)
            assert (nca["CONC"], nca["BLQ"], nca["MDV"], obs["DV"], obs["CENS"], obs["LIMIT"]) == (
                "", cens, "1", "", cens, limit)


@pytest.mark.parametrize(("flags", "status"), [
    ({"PCSTAT": "NOT DONE", "PCREASND": "MISSED"}, "NOT DONE"),
    ({"pcstat": "Not Done", "pcreasnd": "MISSED"}, "NOT DONE"),
    ({"pcmdv": "1", "MDV": "0"}, ""),
])
@pytest.mark.parametrize("skeleton", [False, True])
def test_source_missing_flags_are_carried_through_pc_and_analysis(tmp_path, flags, status, skeleton):
    samples, spec = tmp_path / "clinical.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    valid, missing = read_csv(samples)[:2]
    missing.update(DV="", CP="", **flags)
    write_csv(samples, [valid, missing], list(missing))
    pc_file = None
    if skeleton:
        pc_file = tmp_path / "skeleton.csv"
        keys = [{"USUBJID": r["USUBJID"], "PCTPTNUM": r["TPTNUM"]} for r in (valid, missing)]
        write_csv(pc_file, keys, list(keys[0]))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, pc_csv=pc_file, out_dir=tmp_path / "domains")
    row = read_csv(domains.files["PC"])[1]
    assert (row["PCSTRESN"], row["PCMDV"], row["PCSTAT"], row["PCREASND"]) == ("", "1", status, "MISSED" if status else "")
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    adpc = read_csv(analysis.files["ADPC"])[1]
    nca = read_csv(analysis.files["NCA_INPUT"])[1]
    pop = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["TIME"] == "1" and r["EVID"] == "0")
    assert (adpc["AVAL"], adpc["MDV"], nca["CONC"], nca["MDV"], pop["DV"], pop["MDV"], pop["CENS"]) == ("", "1", "", "1", "", "1", "0")


@pytest.mark.parametrize(("flags", "expected"), [({"PCMDV": "1", "DV": ""}, ""),
                                                  ({"PCSTAT": "NOT DONE", "DV": "0"}, ""),
                                                  ({"MDV": "1", "DV": "0"}, "0")])
def test_excluded_predose_does_not_substitute_a_model_zero_for_missing_measurement(tmp_path, flags, expected):
    samples, spec = tmp_path / "clinical.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    records = read_csv(samples)
    records[0].update(CP="0", **flags)
    write_csv(samples, records, list(records[0]))
    domains = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "domain")
    predose = read_csv(domains.files["PC"])[0]
    assert predose["PCSTRESN"] == expected
    assert predose["PCMDV"] == "1"


@pytest.mark.parametrize(("selected", "override", "shell"), [
    (None, "ug/mL", False), (None, "mg/L", False),
    ("PCORRES", "ng/mL", False), (None, None, True),
])
def test_original_and_standard_results_keep_their_units_and_sample_limit(tmp_path, selected, override, shell):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)
    for row, original, standardized in zip(rows, ("0", "12.0", "", "9"), ("0", ".012", "", ".009")):
        row.update(DV="", DV_UNIT="ng/mL", PCORRES=original, PCORRESU="ng/mL",
                   PCSTRESN=standardized, PCSTRESU="µg/mL",
                   PCLLOQ=".010" if row["TIME_H"] == "1" else "")
    write_csv(samples, rows, list(rows[0]))
    skeleton = None
    if shell:
        skeleton = tmp_path / "skeleton.csv"
        visits = [dict(USUBJID=row["USUBJID"], PCTPTNUM=row["TPTNUM"], PCORRESU="ng/mL", PCSTRESU="ug/mL")
                  for row in rows]
        write_csv(skeleton, visits, list(visits[0]))

    result = make_sdtm_like_domains(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm",
                                    pc_conc_col=selected, pc_conc_unit=override, pc_csv=skeleton)
    output = read_csv(result.files["PC"])
    standard_unit = "ug/mL" if shell else ("µg/mL" if selected == "PCORRES" else override)
    assert (output[1]["PCORRES"], output[1]["PCORRESU"], output[1]["PCSTRESN"], output[1]["PCSTRESU"]) == (
        "12.0", "ng/mL", "0.012", standard_unit)
    assert (output[3]["PCORRES"], output[3]["PCSTRESC"], output[3]["PCLLOQ"], output[3]["PCSTRESN"]) == (
        "<10", "<0.01", "0.01", "")


def test_skeleton_keeps_the_time_of_a_missing_measurement_and_distinguishes_unmatched_visits(tmp_path):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "skeleton.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)[:2]
    missing = {**rows[1], "TPTNUM": "5", "TPT": "4 h", "TIME_H": "4", "NOMTIME_H": "4", "DV": "", "IPRED": "777"}
    write_csv(samples, [*rows, missing], list(missing))
    visits = [{"USUBJID": missing["USUBJID"], "PCTPTNUM": number} for number in ("1", "2", "5", "6")]
    write_csv(skeleton, visits, list(visits[0]))
    kwargs = dict(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton, out_dir=tmp_path / "sdtm")

    domains = make_sdtm_like_domains(**kwargs)
    missing_pc, unmatched = read_csv(domains.files["PC"])[2:]
    assert (missing_pc["TIME_H"], missing_pc["PCELTM"], missing_pc["PCMDV"], missing_pc["PCSTRESN"]) == ("4.0", "PT4H", "1", "")
    assert unmatched["TIME_H"] == unmatched["PCSTRESN"] == ""
    assert any("1/4 blank concentration rows without a matching clinical sample" in w for w in domains.warnings)
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    adpc = next(row for row in read_csv(analysis.files["ADPC"]) if row["TPTNUM"] == "5")
    nca = next(row for row in read_csv(analysis.files["NCA_INPUT"]) if row["TIME_H"] == "4")
    pop = next(row for row in read_csv(analysis.files["POPPK_INPUT"]) if row["TIME"] == "4")
    assert (adpc["TIME_H"], adpc["MDV"], adpc["AVAL"]) == ("4", "1", "")
    assert (nca["MDV"], nca["CONC"], pop["MDV"], pop["DV"]) == ("1", "", "1", "")

    write_csv(samples, [*rows, missing, missing], list(missing))
    with pytest.raises(ValueError, match="multiple samples"):
        make_sdtm_like_domains(**kwargs)
    write_csv(samples, [*rows, missing], list(missing))
    visits[2]["TIME_H"] = "7"
    write_csv(skeleton, visits, list(visits[2]))
    with pytest.raises(ValueError, match="Existing PC keys conflict"):
        make_sdtm_like_domains(**kwargs)


@pytest.mark.parametrize(("value", "clinical_limit", "shell_limits", "expected"), [
    ("13", "", {"PCLLOQ": ".020"}, ""),
    ("13", "", {"LLOQ": "20"}, ""),
    ("13", "", {"LIMIT": "20"}, ""),
    ("13", "20", {"PCLLOQ": ".020", "LLOQ": "20"}, ""),
    ("20", "20", {"PCLLOQ": ".020", "LLOQ": "20", "DV_UNIT": "ng/mL"}, "0.02"),
    ("21", "20", {"PCLLOQ": ".020", "LLOQ": ".020", "DV_UNIT": "ug/mL"}, "0.021"),
    ("", "20", {"PCLLOQ": ".020", "LLOQ": "20"}, ""),
    ("13", "10", {"PCLLOQ": ".020"}, None),
    ("13", "", {"PCLLOQ": ".010", "LLOQ": "20"}, None),
])
def test_fill_reconciles_sample_and_skeleton_limits_before_the_study_default(tmp_path, value, clinical_limit, shell_limits, expected):
    samples, spec, skeleton = [tmp_path / name for name in ("samples.csv", "spec.yml", "skeleton.csv")]
    write_clinical_samples(samples)
    write_spec(spec)
    study = yaml.safe_load(spec.read_text(encoding="utf-8"))
    study["assay"] = {"lloq": {"value": 5, "unit": "ng/mL"}}
    spec.write_text(yaml.safe_dump(study), encoding="utf-8")
    rows = read_csv(samples)[:2]
    for row in rows:
        row.update(DV_UNIT="ng/mL", PCSTRESU="µg/mL", PCORRESU="ng/mL", LLOQ="")
    rows[1].update(DV=value, LLOQ=clinical_limit)
    write_csv(samples, rows, list(rows[0]))
    visits = [{"USUBJID": rows[0]["USUBJID"], "PCTPTNUM": t, "PCSTRESU": "ug/mL"} for t in ("1", "2")]
    visits[1].update(shell_limits)
    write_csv(skeleton, visits, list(visits[1]))
    kwargs = dict(clinical_samples_csv=samples, spec_yml=spec, pc_csv=skeleton, out_dir=tmp_path / "sdtm")
    if expected is None:
        with pytest.raises(ValueError, match="Conflicting .*censoring limits"):
            make_sdtm_like_domains(**kwargs)
        return
    domains = make_sdtm_like_domains(**kwargs)
    pc = read_csv(domains.files["PC"])[1]
    assert (pc["PCSTRESN"], pc["PCLLOQ"]) == (expected, "0.02")
    if value == "13":
        assert (pc["PCORRES"], pc["PCORRESU"], pc["PCSTRESC"], pc["PCSTRESU"]) == ("<20", "ng/mL", "<0.02", "ug/mL")
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    adpc = read_csv(analysis.files["ADPC"])[1]
    pop = next(r for r in read_csv(analysis.files["POPPK_INPUT"]) if r["EVID"] == "0" and r["TIME"] == "1")
    blq = "1" if value == "13" else "0"
    mdv = "1" if expected == "" else "0"
    assert (adpc["AVAL"], adpc["LLOQ"], adpc["BLQ"], adpc["MDV"]) == (expected, "0.02", blq, mdv)
    assert (pop["DV"], pop["LIMIT"], pop["CENS"], pop["MDV"]) == (expected, "0.02", blq, mdv)


@pytest.mark.parametrize("explicit", ["DV", "IPRED", "CUSTOM"])
def test_explicit_column_must_exist_and_partial_missing_values_stay_missing(tmp_path, explicit):
    samples, spec = tmp_path / "samples.csv", tmp_path / "spec.yml"
    write_clinical_samples(samples)
    write_spec(spec)
    rows = read_csv(samples)[:2]
    for row in rows:
        del row["DV"]
        row.update(PCSTRESN="71", PCSTRESU="ng/mL", CP="77")
    write_csv(samples, rows, list(rows[0]))
    kwargs = dict(clinical_samples_csv=samples, spec_yml=spec, out_dir=tmp_path / "sdtm")
    assert read_csv(make_sdtm_like_domains(**kwargs).files["PC"])[1]["PCSTRESN"] == "71"
    with pytest.raises(ValueError, match=explicit):
        make_sdtm_like_domains(**kwargs, pc_conc_col=explicit)
    rows[0][explicit], rows[1][explicit] = "66", ""
    write_csv(samples, rows, list(rows[0]))
    pc = read_csv(make_sdtm_like_domains(**kwargs, pc_conc_col=explicit).files["PC"])
    assert (pc[0]["PCSTRESN"], pc[1]["PCSTRESN"], pc[1]["PCMDV"]) == ("66", "", "1")


@pytest.mark.parametrize("limit_unit_field", ["IPRED_0PLUS_UNIT", "IPRED_UNIT"])
def test_iv_bolus_right_limit_keeps_value_in_pc_and_analysis_units(tmp_path, limit_unit_field):
    raw = tmp_path / "clinical.csv"
    rows = [
        {"ID": "1", "ARM": "A", "TIME_H": "0", "DV": "0", "DV_UNIT": "ng/mL",
         "DOSE_PHASE": "PREDOSE", "IPRED_0PLUS": "0.047", limit_unit_field: "mg/L"},
        {"ID": "1", "ARM": "A", "TIME_H": "1", "DV": "23", "DV_UNIT": "ng/mL"},
    ]
    write_csv(raw, rows, list(rows[0]))
    domains = make_sdtm_like_domains(
        clinical_samples_csv=raw, spec_yml=ROOT / "drugs/alfentanil/spec_pk1_iv.yml", out_dir=tmp_path / "domains",
    )
    pc = read_csv(domains.files["PC"])
    assert (float(pc[0]["IPRED_0PLUS"]), pc[0]["PCSTRESU"]) == (47, "ng/mL")

    for variant in ("generated", "imported"):
        if variant == "imported":
            for row in pc:
                row[limit_unit_field] = ""
            pc[0].update({"IPRED_0PLUS": "0.047", limit_unit_field: "mg/L"})
            write_csv(domains.files["PC"], pc, list(pc[0]))
        inputs = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / variant)
        for table, unit_column in (("ADPC", "AVALU"), ("NCA_INPUT", "CONC_UNIT"), ("POPPK_INPUT", "CONC_UNIT")):
            predose = next(row for row in read_csv(inputs.files[table]) if row["IPRED_0PLUS"])
            assert (float(predose["IPRED_0PLUS"]), predose[unit_column]) == (47, "ng/mL")


@pytest.mark.parametrize("right_limit", ["47", ""])
def test_overwriting_pc_replaces_lowercase_bolus_right_limit(tmp_path, right_limit):
    samples = tmp_path / "samples.csv"
    samples.write_text(
        "STUDYID,USUBJID,ID,ARM,TIME_H,TPT,TPTNUM,DV,DV_UNIT,DOSE_PHASE,IPRED_0PLUS\n"
        f"TEST,TEST-001,1,A,0,Pre-dose,1,0,ng/mL,PREDOSE,{right_limit}\n"
        "TEST,TEST-001,1,A,1,1 h,2,23,ng/mL,POSTDOSE,\n",
        encoding="utf-8",
    )
    skeleton = tmp_path / "PC.csv"
    skeleton.write_text(
        "STUDYID,USUBJID,PCTPTNUM,TIME_H,PCSTRESN,PCSTRESU,ipred_0plus,ipred_0plus_unit\n"
        "TEST,TEST-001,1,0,1,ng/mL,999,ng/mL\n"
        "TEST,TEST-001,2,1,22,ng/mL,,\n",
        encoding="utf-8",
    )
    domains = make_sdtm_like_domains(
        clinical_samples_csv=samples, spec_yml=ROOT / "drugs/alfentanil/spec_pk1_iv.yml",
        pc_csv=skeleton, out_dir=tmp_path / "domains", overwrite_existing_pc_conc=True,
    )
    analysis = make_analysis_inputs(sdtm_like_dir=domains.out_dir, out_dir=tmp_path / "analysis")
    for table in ("ADPC", "NCA_INPUT", "POPPK_INPUT"):
        predose = next(row for row in read_csv(analysis.files[table]) if row["DOSE_PHASE"] == "PREDOSE")
        assert predose["IPRED_0PLUS"] == right_limit, table
