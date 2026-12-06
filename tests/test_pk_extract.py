from __future__ import annotations

import math

from tools.pk_extract import extract_pk_from_pkrow, extract_pk_from_text


def test_extracts_bsa_normalized_clearance_from_text() -> None:
    text = (
        "Clinical pharmacokinetics: apparent clearance CL/F was "
        "327 mL/min/1.73 m2 and volume of distribution Vd was 0.6 L/kg. "
        "Terminal half-life was 2.5 hours. Absolute oral bioavailability was 10%."
    )
    pk = extract_pk_from_text(text, route="oral")
    assert pk["clearance"] == {"value": 19.62, "unit": "L/h"}
    assert pk["volume"] == {"value": 0.6, "unit": "L/kg"}
    assert math.isclose(pk["half_life_h"], 2.5)
    assert math.isclose(pk["bioavailability_frac"], 0.1)
    assert pk["clearance_basis"] == "apparent"


def test_extract_pkrow_rescue_handles_compact_table_rows() -> None:
    text = "PKROW: Clearance 5.2 L/hr; PKROW: Vd 35 L; PKROW: Terminal half-life 4 h;"
    pk = extract_pk_from_pkrow(text, route="iv", prefer_basis="systemic")
    assert pk["clearance"] == {"value": 5.2, "unit": "L/h"}
    assert pk["volume"] == {"value": 35.0, "unit": "L"}
    assert pk["half_life_h"] == 4.0
    assert pk["diagnostics"]["pkrow_segments"] == 3



def test_basis_is_local_to_the_parameter_and_source_design():
    text = ("CL/F was 5 L/h and the volume of distribution was 50 L. "
            "An intravenous formulation is available.")
    for route in ("iv", "oral"):
        pk = extract_pk_from_text(text, route=route)
        assert pk["clearance_basis"] == "apparent"
        assert pk["volume_basis"] == "unknown"
    pk = extract_pk_from_text("Following an intravenous infusion, total clearance was 5 L/h.")
    assert pk["clearance_basis"] == "systemic"
    pk = extract_pk_from_text("Total clearance was 5 L/h. Vss was 50 L.")
    assert pk["clearance_basis"] == pk["volume_basis"] == "unknown"


def test_table_units_come_from_the_matching_parameter():
    from tools.pk_extract import rescue_extract_pk_from_text

    text = "PKROW: CL/F 10; PKROW: V/F 50; PKROW: Half-life 4;"
    for extract in (extract_pk_from_pkrow, rescue_extract_pk_from_text):
        pk = extract(text)
        assert pk["clearance"] is pk["volume"] is pk["half_life_h"] is None
        assert len([item for item in pk["evidence"] if item.get("reason") == "missing_or_unsupported_unit"]) == 2
    pk = extract_pk_from_pkrow("PKROW: CL/F (mL/min) 10; PKROW: V/F 2000 mL;")
    assert pk["clearance"] == {"value": 0.6, "unit": "L/h"}
    assert pk["volume"] == {"value": 2, "unit": "L"}
    assert pk["clearance_basis"] == pk["volume_basis"] == "apparent"
    assert pk["bioavailability_frac"] is None



def test_iv_and_oral_qualifiers_do_not_cross_between_values_in_one_sentence_or_table():
    text = ("Following IV administration, total clearance was 10 L/h, "
            "whereas oral clearance was 20 L/h and V/F was 40 L.")
    assert extract_pk_from_text(text, prefer_basis="systemic")["clearance"] == {"value": 10, "unit": "L/h"}
    assert extract_pk_from_text("Oral clearance was 20 L/h.")["clearance_basis"] == "unknown"
    text = ("Oral clearance was 20 L/h, whereas following IV administration, "
            "volume of distribution was 35 L.")
    pk = extract_pk_from_text(text)
    assert pk["clearance_basis"] == "unknown" and pk["volume_basis"] == "systemic"
    pk = extract_pk_from_pkrow("PKROW: Oral clearance 20 L/h; PKROW: Vd following IV administration 35 L;")
    assert pk["clearance_basis"] == "unknown" and pk["volume_basis"] == "systemic"



def test_missing_or_relative_bioavailability_is_not_used_for_systemic_exposure():
    assert extract_pk_from_text("Absolute bioavailability was not measured. The dose was 0.2 mg.")["bioavailability_frac"] is None
    pk = extract_pk_from_text("Relative oral bioavailability was 90%. Absolute oral bioavailability was 41%.")
    assert pk["bioavailability_frac"] == 0.41
    assert extract_pk_from_pkrow("PKROW: Relative oral bioavailability 90 %;")["bioavailability_frac"] is None
    assert extract_pk_from_pkrow("PKROW: Absolute bioavailability 41;")["bioavailability_frac"] is None
