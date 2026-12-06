"""Extract PK parameters from free text (label/paper).

This module uses conservative regex heuristics. It aims to pull a *single*
representative CL and V value, plus optional half-life and bioavailability.
It also returns evidence snippets so you can audit what was extracted.

Notes:
  - Full-text tables may be messy when converted to text.
  - For PubMed abstracts, CL/V may be absent even if present in the paper.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Dict, Any, List, Tuple

from .pk_units import (
    convert_clearance,
    convert_volume,
    convert_half_life_to_h,
)

_HORIZONTAL_GROUP_SPACE = r"[\u00a0\u2007\u2009\u202f]"
_WS = re.compile(rf"(?P<digit_group>(?<=\d){_HORIZONTAL_GROUP_SPACE}(?=\d))|\s+")
_DASH = re.compile(r"[\u2010\u2011\u2012\u2013\u2212]")  # hyphen variants
_SECTION_H = re.compile(r"(?m)^\s*##\s*(.+?)\s*$")


def collapse_source_whitespace(text: str) -> str:
    """Collapse prose whitespace while retaining explicit digit-group separators."""
    return _WS.sub(lambda match: match["digit_group"] or " ", text).strip()


def normalize_text(text: str) -> str:
    # Preserve markdown section headings as tokens so scoring can prefer PK sections.
    text = _SECTION_H.sub(lambda m: f" SECTION[{m.group(1)}] ", text)
    text = _DASH.sub("-", text)
    text = text.replace("\u00b7", "/")  # middle dot
    text = text.replace("\u00d7", "x")
    return collapse_source_whitespace(text)

# numeric patterns
NUM = r"(?:\d+(?:\.\d+)?|\d*\.\d+)(?:e[-+]?\d+)?"
RANGE = rf"(?P<lo>{NUM})\s*(?:-|to)\s*(?P<hi>{NUM})"
MASS_UNIT = r"(?:mg|mcg|[µμu]g|ng|g|milligrams?|micrograms?|nanograms?|grams?)"
_DOSE_TO_MG = {
    "g": Decimal(1000),
    "gram": Decimal(1000),
    "mg": Decimal(1),
    "milligram": Decimal(1),
    "mcg": Decimal("0.001"),
    "ug": Decimal("0.001"),
    "μg": Decimal("0.001"),
    "microgram": Decimal("0.001"),
    "ng": Decimal("0.000001"),
    "nanogram": Decimal("0.000001"),
}
# Capture the whole numerical token before validating grouping. A suffix
# of a malformed dose must never be interpreted as a smaller valid dose.
_DOSE_DIGITS = rf"\d{{1,3}}(?: \d{{3}})+|\d(?:[\d,]|{_HORIZONTAL_GROUP_SPACE}(?=\d))*"
_DOSE_LITERAL = rf"(?:(?:{_DOSE_DIGITS})(?:\.\d+)?|\.\d+)(?:e[-+]?\d+)?"
_GROUPED_DOSE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:e[-+]?\d+)?", re.I)
_DOSE_AMOUNT = rf"(?:{_DOSE_LITERAL})?[\u00bc-\u00be\u2150-\u215e]|{_DOSE_LITERAL}"
_DOSE_SEPARATOR = r"(?:[/⁄x*-]|,\s+(?:(?:and|or)\b)?|(?:-\s*)?(?:to|or|and)\b)"
_INVERSE_DOSE_UNIT = r"(?:kg|kilograms?|g|m)\s*(?:\^|\*\*)?\s*[-⁻]\s*[12¹²]"
_DOSE_DENOMINATOR = (
    rf"(?:(?:[/⁄]|per\s+)\s*(?:\(\s*)*[a-z0-9]+|[.·x*]?\s*{_INVERSE_DOSE_UNIT})"
)
_DOSE_SUFFIX = rf"\s*(?:\(\s*)?{_DOSE_DENOMINATOR}"
_PLURAL_DOSE_FORM = (
    r"\s*(?:\)\s*)?(?:(?:oral|orally disintegrating|[a-z]+[- ](?:coated|release))\s+)*(?:tablets|capsules)\b"
)
_CONCENTRATION_UNIT = (
    rf"{MASS_UNIT}\s*(?:[/⁄]|per\s+)\s*(?:[dmu]?l|(?:deci|milli|micro)?lit(?:er|re)s?)\b"
)
_REPORTED_CONCENTRATION = re.compile(
    rf"\b(?:cmax|cmin|concentrations?|(?:peak\s+)?(?:plasma|serum|blood)\s+levels?)"
    rf"\)?\s*(?:was|were|of|=|:)?\s*"
    rf"(?:(?:{_DOSE_AMOUNT})(?:\s*{_CONCENTRATION_UNIT})?\s*(?:[-–]|to)\s*)?"
    rf"(?:{_DOSE_AMOUNT})\s*{_CONCENTRATION_UNIT}", re.I
)
_COUNTED_UNIT_STRENGTH = re.compile(
    r"(?<![\w.,])(?P<count>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
    r"|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:(?:oral|orally disintegrating|[a-z]+[- ](?:coated|release))\s+)*"
    r"(?:tablets?|capsules?)\b\s*[,(]?\s*"
    r"(?:(?:each(?:\s+of\s+which)?\s+)?(?:contain(?:s|ed|ing)?(?:\s+approximately)?|of)"
    r"|(?:with\s+)?(?:a\s+)?(?:unit\s+)?strength\s*(?:of|[:=])|each)?\s*$", re.I
)
_COUNT_WORDS = {word: count for count, word in enumerate(
    ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"), 1
)}
_EXPLICIT_TOTAL_DOSE = re.compile(
    rf"\s*\(\s*total\s+dose\s+of\s+(?P<amount>{_DOSE_LITERAL})\s*-?\s*"
    rf"(?P<unit>{MASS_UNIT})\s*\)", re.I
)
_COUNT_OR_AGE = re.compile(r"\b(?:n\s*[:=]|aged?|ages)\s*$", re.I)
_OCCASION_NUMBER = r"([+-]?\d+(?:\.\d+)?)\b(?!\.\d)"
_STUDY_OCCASION = re.compile(rf"\b(days?|visits?|periods?)\s*[:#]?\s*{_OCCASION_NUMBER}", re.I)
_COUNTED_SUBJECTS = (
    r"(?:(?:out\s+)?of\s+(?:the\s+)?\d[\d,]*\s+)?"
    r"(?:(?:healthy|adult|male|female|evaluable|enrolled|treated)\s+)*"
    r"(?:adults?|children|subjects?|patients?|participants?|volunteers?|men|women|males?|females?)"
)
_COUNTED_SAMPLES = r"(?:(?:serial|pk|pharmacokinetic|blood|plasma|serum|urine|saliva)\s+)*(?:samples?|specimens?|aliquots?)"
_NEXT_OCCASION = re.compile(
    rf"\s*(?P<separator>,\s*(?:(?:and|or)\b)?|(?:and|or|to)\b|-)\s*{_OCCASION_NUMBER}"
    rf"(?!\s*(?:[/⁄%]|-?\s*(?:{MASS_UNIT}|kg|h(?:rs?|ours?)?|min(?:utes?)?|seconds?"
    rf"|{_COUNTED_SUBJECTS}|{_COUNTED_SAMPLES}|tablets?|capsules?)\b))",
    re.I,
)
_IMPLICIT_SUBJECT_COUNT = re.compile(r"\s+(?:were|was|had|completed|received|underwent)\b", re.I)
PM = rf"(?P<mean>{NUM})\s*(?:\u00b1|\+/-)\s*(?P<sd>{NUM})"


def source_dose_mg(header: str, cell: str) -> Optional[Decimal]:
    """Match an absolute dose. A bare number needs an explicit mass unit in the heading."""
    number = re.fullmatch(rf"({_DOSE_LITERAL})(?:\s*-?\s*({MASS_UNIT}))?", _DASH.sub("-", cell.strip()), re.I)
    heading = re.fullmatch(
        r"(?:(?:single|oral|administered|study|nominal) )?(?:dose|dosage|strength)"
        rf"(?: (?:amount|group|level|strength))?(?:\s*[(\[,]?\s*({MASS_UNIT})\s*[)\]]?)?", header.strip(), re.I
    )
    if not number or not heading:
        return None
    amount = re.sub(rf" |{_HORIZONTAL_GROUP_SPACE}", ",", number[1])
    if "," in amount and not _GROUPED_DOSE.fullmatch(amount):
        return None
    scales = {_DOSE_TO_MG[unit.casefold().removesuffix("s")] for unit in (number[2], heading[1]) if unit}
    return Decimal(amount.replace(",", "")) * scales.pop() if len(scales) == 1 else None


def study_conditions(text: str) -> tuple[list[tuple[str, str]], set[Optional[Decimal]]]:
    """Read explicit dose, study day and treatment qualifiers from a local source statement."""
    text = _DASH.sub("-", text)
    terms = []
    occasion_numbers = set()
    for match in _STUDY_OCCASION.finditer(text):
        label = match[1].casefold()
        key = label.rstrip("s")
        terms.append((key, format(Decimal(match[2]).normalize(), "f")))
        occasion_numbers.add(match.start(2))
        # "Day 2 and 7" labels two occasions. With an explicit unit, the
        # next number has its own meaning, as in "Day 2, 7 mg".
        end = match.end()
        while following := _NEXT_OCCASION.match(text, end):
            if (end == match.end() and not label.endswith("s") and following["separator"].strip() == ","
                    and _IMPLICIT_SUBJECT_COUNT.match(text, following.end())):
                # In "On Day 2, 8 were sampled", 8 is the count of subjects.
                break
            terms.append((key, format(Decimal(following[2]).normalize(), "f")))
            occasion_numbers.add(following.start(2))
            end = following.end()
    for match in re.finditer(r"\b(treatment|regimen|arm|condition|formulation|co[- ]?administration)"
                             r"\s*[:=]\s*([^(),;]+)", text, re.I):
        terms.append((match[1].casefold(), match[2].strip().casefold()))
    # The sampling day and the treatment are independent qualifiers.
    if not any(k in {"treatment", "regimen", "arm", "condition", "coadministration", "co-administration"} for k, _ in terms):
        treatments = re.finditer(r"\b(?:alone|monotherapy|steady[- ]state|plus\s+[a-z][^,;.]*|"
                              r"co[- ]?administ\w*[^,;.]*|concomitant[^,;.]*)\b", text, re.I)
        for treatment in treatments:
            value = treatment.group().strip().casefold()
            if value in {"steady state", "steady-state"}:
                terms.append(("sampling_phase", "steady state"))
            else:
                terms.append(("study_context", "monotherapy" if value == "alone" else value))
    sex_terms = {"men": "male", "males": "male", "women": "female", "females": "female"}
    # A pooled population explicitly described as such is a single study group.
    sex_text = re.sub(r"\b(?:men and women|women and men|males? and females?|females? and males?)\b",
                      "pooled-sex", text, flags=re.I)
    for sex in re.findall(r"\b(pooled-sex|males?|females?|men|women)\b", sex_text.casefold()):
        terms.append(("sex", sex_terms.get(sex, sex)))
    for cell in re.findall(r"\b(?:sex|gender)\s*:\s*([MF])\b", text, re.I):
        terms.append(("sex", {"m": "male", "f": "female"}[cell.casefold()]))
    # An unlabeled mass (e.g. 10 mg), unlike a bare 10, carries its own units.
    # A hyphen may join a mass to its unit (10-mg tablet). Ranges and weight-normalized
    # doses still cannot supply a single absolute dose. A strength for
    # multiple dosage units is also insufficient without an explicit total.
    doses = set()
    concentration_spans = [match.span() for match in _REPORTED_CONCENTRATION.finditer(text)]
    for mass in re.finditer(
        rf"(?<![\w.])(?:(?P<leading>{_DOSE_AMOUNT})\s*{_DOSE_SEPARATOR}\s*)?"
        rf"(?P<amount>{_DOSE_AMOUNT})\s*-?\s*(?P<unit>{MASS_UNIT})\b"
        rf"(?P<qualifier>{_DOSE_SUFFIX}|{_PLURAL_DOSE_FORM})?", text, re.I
    ):
        qualifier = mass["qualifier"] or ""
        if any(start <= mass.start() and mass.end() <= end for start, end in concentration_spans):
            continue
        leading = mass.start("leading")
        multiple = leading >= 0 and leading not in occasion_numbers and not _COUNT_OR_AGE.search(text, 0, leading)
        counted = _COUNTED_UNIT_STRENGTH.search(text, 0, mass.start())
        if counted and not multiple and not qualifier:
            count_text = counted["count"].casefold()
            count = _COUNT_WORDS[count_text] if count_text in _COUNT_WORDS else Decimal(count_text.replace(",", ""))
            if count == 1:
                doses.add(source_dose_mg("Dose", f"{mass['amount']} {mass['unit']}"))
                continue
            total = _EXPLICIT_TOTAL_DOSE.match(text, mass.end())
            unit_dose = source_dose_mg("Dose", f"{mass['amount']} {mass['unit']}")
            total_dose = source_dose_mg("Dose", f"{total['amount']} {total['unit']}") if total else None
            if count > 0 and unit_dose is not None and total_dose == count * unit_dose:
                # The following separately parsed mass is the explicit total;
                # the per-unit strength is not another administered dose.
                continue
        if multiple or qualifier or counted:
            doses.add(None)
        else:
            doses.add(source_dose_mg("Dose", f"{mass['amount']} {mass['unit']}"))
    for match in re.finditer(
        rf"\b((?:dose|strength)\s*\({MASS_UNIT}\))\s*:\s*({_DOSE_AMOUNT})(?<![,.])(?![\w.])", text, re.I
    ):
        tail = text[match.end():]
        qualified = re.match(rf"{_DOSE_SUFFIX}|\s*{_DOSE_SEPARATOR}\s*(?:{_DOSE_AMOUNT})", tail, re.I)
        doses.add(None if qualified else source_dose_mg(match[1], match[2]))
    return terms, doses


def _reported_conditions(text: str) -> tuple:
    terms, doses = study_conditions(text)
    terms.extend(("dose_mg", format(d.normalize(), "f") if d is not None else "unsupported") for d in doses)
    return tuple(sorted(set(terms)))


def _conflicting_conditions(terms) -> bool:
    return len(set(terms)) != len(dict(terms)) or ("dose_mg", "unsupported") in terms


def _job_conditions(dose_mg):
    return {("dose_mg", format(Decimal(str(dose_mg)).normalize(), "f"))} if dose_mg is not None else set()


# Capture the entire denominator. Only units understood by the converter can be adopted.
_PER = r"(?:\s*/\s*|\s+per\s+)"
_WEIGHT = r"(?:70\s*)?(?:kg|kilograms?)"
_BSA = r"(?:1\.\s*73\s*)?m\s*(?:2|²|\^2)"
_SIZE = rf"(?:{_WEIGHT}|{_BSA})"
CL_UNIT = rf"m?L{_PER}(?:h(?:rs?|ours?)?|min|days?)(?:{_PER}{_SIZE})?"
V_UNIT = rf"m?L(?:{_PER}{_SIZE})?"
# An unsupported trailing denominator (per g, kg^-1, /mL, etc.) cannot be dropped.
_UNIT_END = r"(?![\w/⁻¹²^*·]|\s*(?:[/^*·]|per\b|(?:kg|g|m[l²2]?|h|hr|min)\s*[-⁻^]))"

def _conversion_unit(unit: str) -> str:
    unit = re.sub(r"\bper\b", "/", unit, flags=re.I)
    unit = re.sub(r"\bkilograms?\b", "kg", unit, flags=re.I)
    return unit.replace("²", "2")

# keyword patterns
CL_KW = r"\b(?:cl\s*/\s*f|apparent\s+(?:oral\s+)?clearance|systemic\s+clearance|oral\s+clearance|total\s+(?:body\s+)?clearance|clearance|cl)\b"
V_KW = r"\b(?:v(?:d|z|ss)?\s*/\s*f|(?:apparent\s+(?:oral\s+)?|systemic\s+)?volume\s+of\s+distribution|volume|vdss|vss|vd|vc|vp|v[12]|v)\b"
T12_KW = r"(?:half-?life|t\s*1\s*/\s*2|t½)"
F_KW = r"(?:bioavailability|\bF\b)"

@dataclass
class Evidence:
    param: str
    value_raw: str
    context: str

def _pick_value(value_str: str) -> float:
    """Pick a representative value from a matched numeric expression."""
    m = re.search(PM, value_str, flags=re.I)
    if m:
        return float(m.group("mean"))
    m = re.search(RANGE, value_str, flags=re.I)
    if m:
        lo = float(m.group("lo"))
        hi = float(m.group("hi"))
        return (lo + hi) / 2.0
    # fallback: first number
    m = re.search(NUM, value_str, flags=re.I)
    if not m:
        raise ValueError(f"no number in: {value_str}")
    return float(m.group(0))

@dataclass
class Candidate:
    value: float
    unit_raw: str
    context: str
    kw: str
    basis: str  # 'systemic' | 'apparent' | 'unknown'
    distance: int
    pos: int
    value_raw: str
    study: tuple = ()
    conditions: tuple = ()

    def evidence(self, parameter: str, context: str) -> dict:
        observation = {"param": parameter, "value_raw": self.value_raw, "context": context}
        if self.conditions:
            observation["study_conditions"] = dict(self.conditions)
        return observation


# Organ-specific or intrinsic clearance cannot stand in for whole-body clearance.
_COMPONENT_CL = re.compile(
    r"\b(?:renal|non[- ]?renal|hepatic|biliary|metabolic|urinary|dialysis|dialyzer|"
    r"intrinsic|creatinine)\s+(?:(?:plasma|blood|drug|apparent|systemic)\s+)*(?:cl|clearance)\b"
    r"(?:\s*\(\s*cl(?:\s*/\s*f)?\s*\))?",
    re.I,
)
_COMPARTMENT_V = re.compile(
    r"(?:\b(?:v[12]|vc|vp)\b|"
    r"\b(?:central|peripheral|tissue|intracellular|interstitial|compartment(?:al)?)\s+"
    r"(?:(?:compartment(?:al)?|distribution|apparent|systemic)\s+)*(?:volume(?:\s+of\s+distribution)?|vd)\b|"
    r"\bvolume\s+(?:of|in)\s+(?:the\s+)?(?:central|peripheral|tissue|compartment)\b)"
    r"(?:\s*\(\s*v(?:[12]|[dcpz]|ss)?(?:\s*/\s*f)?\s*\))?",
    re.I,
)
_IV_STUDY = r"(?:following|after)\s+(?:(?:a|an|single|the)\s+)*(?:IV|intravenous)\s+(?:administration|dosing|dose|bolus|infusion|injection)\b"


_CLAUSE_END = re.compile(rf"\.(?!\d|\s*{_INVERSE_DOSE_UNIT})|[;\n|]", re.I)
_OTHER_ANALYTE = re.compile(r"\b(?:metabolites?|metabolic products?|probe drugs?|comparator drugs?|(?-i:M[1-9]\d*))\b", re.I)
_OTHER_POPULATION = re.compile(
    r"\b(?:p(?:a?e)diatric|children|child|adolescents?|neonates?|newborns?|infants?|"
    r"pregnan(?:t|cy)|rats?|mice|mouse|rabbits?|beagles?|dogs?|monkeys?|rhesus|canine|murine|in vitro|"
    r"renal(?:ly)? impaired|hepatic(?:ally)? impaired|(?:renal|hepatic) (?:impairment|insufficiency|failure)|dialysis patients?)\b", re.I
)
_ADULT_POPULATION = re.compile(r"\b(?:healthy (?:adult[s]?|volunteers?|subjects?)|adult (?:volunteers?|subjects?|patients?)|adults?)\b", re.I)


def is_reference_population(context: str) -> bool:
    """A table row explicitly describing the modeled adult population."""
    population = re.fullmatch(
        r"(?:(?:healthy |normal |human )*(?:(?:male|female) )?adults?(?: (?:males?|females?))?"
        r"(?: (?:humans?|volunteers?|subjects?|patients?|men|women))?|"
        r"healthy (?:human )?(?:(?:male|female) )?(?:volunteers?|subjects?))"
        r"(?:\s*[,;(]?\s*(?:(?:aged?|ages?)\s+)?(?P<low>\d{1,3})\s*(?:to|[-–])\s*"
        r"(?P<high>\d{1,3})\s*(?:years?(?: of age)?|yrs?)\s*\)?)?"
        r"(?:\s*\(\s*n\s*=\s*\d+\s*\))?", context.strip(), re.I,
    )
    return bool(population and (population["low"] is None
                                or 18 <= int(population["low"]) <= int(population["high"])))


def _population_unconfirmed(context: str, multiple_populations: bool) -> bool:
    return bool(_OTHER_POPULATION.search(context) or (multiple_populations and not _ADULT_POPULATION.search(context)))


_NONSTANDARD_WEIGHT = re.compile(
    r"\b(?:(?:lean|ideal|adjusted|fat[- ]free|dry)\s+(?:body\s+)?(?:weight|mass)|LBM|LBW|FFM|IBW|AdjBW)\b", re.I
)
_POINT_ESTIMATE_CI = re.compile(
    rf"\(\s*\d{{1,2}}(?:\.\d+)?\s*%\s*(?:confidence interval|CI)\s*[:,]?\s*"
    rf"{NUM}\s*%?\s*(?:to|[-–,])\s*{NUM}\s*%?\s*\)", re.I
)


def _analyte_names(drug_name: Optional[str]) -> str:
    # Unspecified compound names must be captured too, so they can be held for review.
    fallback = r"[a-z][a-z0-9-]*"
    return rf"(?:{re.escape(drug_name)}|{fallback})" if drug_name else fallback


def _other_named_analyte(name: Optional[str], drug_name: Optional[str]) -> bool:
    return bool(name and name.casefold() not in {"about", "approximately", (drug_name or "").casefold()})


_ROUTE_TERMS = {
    "po": r"\b(?:oral(?:ly)?|per os|by mouth)\b",
    "sl": r"\bsublingual(?:ly)?\b",
}
_OTHER_F_ROUTE = re.compile(
    r"\b(?:subcutaneous(?:ly)?|intramuscular(?:ly)?|intranasal(?:ly)?|rectal(?:ly)?|"
    r"inhal(?:ed|ation)|buccal(?:ly)?|transdermal(?:ly)?|SC|IM)\b", re.I
)
_F_CHANGE = re.compile(
    r"\b(?:low(?:er|est)|high(?:er|est)|greater|smaller|less|more|decreas(?:e|ed)|increas(?:e|ed)|"
    r"reduc(?:ed|tion)|change|difference|of that (?:with|of|for|observed|obtained|after)|"
    r"(?:below|above) (?:the )?(?:baseline|reference|control)|relative to|of (?:the )?(?:baseline|reference|comparator|value|exposure))\b", re.I
)


def _fronted_other_analyte(prefix: str, drug_name: Optional[str]) -> bool:
    # Bind an explicitly named subject immediately before the estimate (e.g. "For midazolam, ...").
    named = re.search(rf"(?:^|[\],:])\s*for\s+({_analyte_names(drug_name)})\s*,\s*(?:the\s+)?$", prefix, re.I)
    return bool(named and not is_reference_population(named[1]) and _other_named_analyte(named[1], drug_name))


def _f_context_reason(context: str, route: str, multiple_populations: bool) -> Optional[str]:
    if _OTHER_ANALYTE.search(context) or _population_unconfirmed(context, multiple_populations):
        return "different_analyte_or_population"
    if len(re.findall(r"\bbioavailability\b", context, re.I)) > 1:
        return "ambiguous_bioavailability_context"
    # A labeled confidence interval describes the preceding estimate. Retain the full source in evidence.
    context = _POINT_ESTIMATE_CI.sub("", context)
    estimates = _REPORTED_CONCENTRATION.sub(" ", context)
    percentages = re.findall(rf"{NUM}\s*(?:%|percent\b)", estimates, re.I)
    if (len(percentages) > 1 or re.search(rf"{NUM}\s*%?\s*(?:[-–]|to|or|versus|vs\.?)\s*{NUM}", estimates, re.I)
            or re.search(r"\b(?:and|whereas|versus|or)\s+(?:was\s+)?0?\.\d+", estimates, re.I)):
        return "multiple_bioavailability_estimates"
    if _F_CHANGE.search(context):
        return "relative_bioavailability_change"
    route = route.lower().strip()
    expected = "sl" if route in {"sl", "s.l.", "sublingual"} else "po" if route in {"oral", "po", "p.o.", "per os"} else None
    observed = {key for key, pattern in _ROUTE_TERMS.items() if re.search(pattern, context, re.I)}
    if observed != {expected} or _OTHER_F_ROUTE.search(context):
        return "bioavailability_route_unconfirmed"
    return None


def select_study_bioavailability(pk: dict, dose_mg: Optional[float]) -> None:
    """Validate absolute F observations against the job and the selected CL/V source conditions."""
    evidence = pk.get("evidence", [])
    sources = pk.get("field_sources", {})
    reference = _job_conditions(dose_mg)
    for entry in evidence:
        field = entry.get("param")
        if field in {"clearance", "volume"} and not entry.get("reason") and entry.get("source_id") == sources.get(field):
            reference.update(entry.get("study_conditions", {}).items())

    observations = [e for e in evidence if e.get("param") == "bioavailability" and "fraction" in e]
    if not observations:
        return
    applicable = []
    for entry in observations:
        if _conflicting_conditions(reference | set(_reported_conditions(entry["context"]))):
            entry["reason"] = "different_bioavailability_study_conditions"
        else:
            entry.pop("reason", None)
            applicable.append(entry)

    # Preserve the harvester's source preference if its F actually applies to the chosen CL/V.
    preferred = [e for e in applicable if e.get("source_id") == sources.get("bioavailability_frac")]
    selected = preferred or applicable
    values = {e["fraction"] for e in selected}
    if len(values) == 1:
        pk["bioavailability_frac"] = selected[0]["fraction"]
        if "field_sources" in pk and selected[0].get("source_id"):
            sources["bioavailability_frac"] = selected[0]["source_id"]
    else:
        pk["bioavailability_frac"] = None
        sources.pop("bioavailability_frac", None)
        for entry in selected:
            entry["reason"] = "conflicting_bioavailability_values"


def _infer_basis(kind: str, label: str, *, iv_study: bool = False) -> str:
    """Use the parameter's own definition or its directly attached study qualifier."""
    parameter = r"(?:cl|clearance)" if kind == "clearance" else r"(?:v(?:d|ss|z)?|volume(?: of distribution)?)"
    if re.search(r"\b" + parameter + r"\s*/\s*f\b", label, re.I):
        return "apparent"
    if re.search(r"\bapparent\s+oral\s+" + parameter + r"\b", label, re.I):
        return "apparent"
    distribution_volume = re.search(r"\b(?:volume of distribution|distribution volume|vd|vss|vdss)\b", label, re.I)
    if re.search(r"\bsystemic\s+" + parameter + r"\b", label, re.I) or (
        iv_study and (kind == "clearance" or distribution_volume)
    ):
        return "systemic"
    return "unknown"


def _find_candidates(text: str, kw_pattern: str, unit_pattern: str, *, kind: str, evidence: list, drug_name: Optional[str], dose_mg: Optional[float]) -> List[Candidate]:
    """Keep the parameter label, number, unit and study context together."""
    candidates = []
    analyte_names = _analyte_names(drug_name)
    multiple_populations = bool(_OTHER_POPULATION.search(text))
    # A decimal point is part of the PK value and must not split its context.
    for clause in _CLAUSE_END.split(text):
        for match in re.finditer(kw_pattern, clause, re.I):
            keyword = match.group()
            if keyword.lower() == "v":
                continue
            tail = clause[match.end():]
            design = re.match(r"\)?\s+" + _IV_STUDY, tail, re.I)
            if design:
                tail = tail[design.end():]
            # An intervening label takes ownership of the next number.
            value = re.match(
                rf"[\s():=,~-]*(?:(?:of|for)\s+(?P<analyte>{analyte_names})\s+)?"
                rf"(?:(?:was|were|is|of|averaged|approximately|about|mean|median|estimated|at|to be)\s+)*"
                rf"(?P<number>{PM}|{RANGE}|{NUM})\s*(?P<unit>{unit_pattern}){_UNIT_END}",
                tail, re.I,
            )
            if value:
                number = _pick_value(value.group("number"))
                before = clause[:match.start()]
                after = tail[value.end():]
                # Keep the source definition and the actual number together even in a long paragraph.
                end = len(clause) - len(after)
                snippet = clause[max(0, match.start() - 145):end + 145].strip()
                raw_value = value.group("number") + " " + value.group("unit")
                qualifier = value["analyte"]
                other = _OTHER_ANALYTE.search(clause) or _population_unconfirmed(clause, multiple_populations)
                if other or (_other_named_analyte(qualifier, drug_name) and qualifier.lower() not in {"mean", "median"}):
                    evidence.append({"param": kind, "value_raw": raw_value, "context": snippet,
                                     "reason": "different_or_unconfirmed_analyte_or_population"})
                    continue
                if _fronted_other_analyte(before, drug_name):
                    evidence.append({"param": kind, "value_raw": raw_value, "context": snippet,
                                     "reason": "different_analyte_or_population"})
                    continue
                conditions = _reported_conditions(before + " " + after)
                if _conflicting_conditions(set(conditions) | _job_conditions(dose_mg)):
                    evidence.append({"param": kind, "value_raw": raw_value, "context": snippet,
                                     "reason": "unresolved_study_conditions"})
                    continue
                if "MATCHED_PKROW:" in clause:
                    study = (("matched_table", True),)
                elif "PKROW:" in clause:
                    study = ()
                else:
                    study = conditions
                unit = _conversion_unit(value.group("unit"))
                if re.search(r"kg|kilogram", unit, re.I) and _NONSTANDARD_WEIGHT.search(clause):
                    evidence.append({"param": kind, "value_raw": raw_value, "context": snippet,
                                     "reason": "different_weight_reference"})
                    continue
                converted = (convert_clearance if kind == "clearance" else convert_volume)(number, unit)
                if converted.unit not in {"L/h", "L/h/kg", "L", "L/kg"}:
                    evidence.append({"param": kind, "value_raw": raw_value, "context": snippet,
                                     "reason": "missing_or_unsupported_unit"})
                    continue
                component = _COMPONENT_CL if kind == "clearance" else _COMPARTMENT_V
                if any(part.end() >= match.start() and part.start() < match.end()
                       for part in component.finditer(clause)):
                    evidence.append({"param": kind, "value_raw": value.group().strip(), "context": clause.strip(),
                                     "reason": "component_clearance" if kind == "clearance" else "compartment_volume"})
                    continue
                iv_study = bool(
                    design or re.search(r"(?:^|[,;]|\bwhereas|\band|\])\s*" + _IV_STUDY +
                              r"\s*,?\s*(?:(?:the|mean|median)\s+)*$", before, re.I)
                    or re.match(r"\s+" + _IV_STUDY, after, re.I)
                )
                basis = _infer_basis(kind, keyword, iv_study=iv_study)
                candidates.append(Candidate(number, unit, snippet, keyword,
                                            basis, value.start("number"), match.start(), raw_value, study, conditions))
    return candidates


def _compatible_pair(clearances: List[Candidate], volumes: List[Candidate], evidence: list):
    """Keep explicitly conditioned CL and V together before ranking individual observations."""
    groups = {c.study for c in [*clearances, *volumes] if c.study}
    if not groups:
        return clearances, volumes
    matched = (("matched_table", True),)
    if matched in groups:
        # The SPL reader checked the rows as a pair, and other-dose prose was already excluded.
        # A contradictory remaining qualified estimate still requires source review.
        for estimates in (clearances, volumes):
            reported = {(c.value, c.unit_raw, c.basis) for c in estimates if c.study == matched}
            conflicts = [c for c in estimates if c.study and c.study != matched
                         and (c.value, c.unit_raw, c.basis) not in reported]
            if conflicts:
                for c in conflicts:
                    evidence.append({"param": "study_conditions", "value_raw": c.value_raw, "context": c.context,
                                     "reason": "conflicting_study_estimates"})
                return [], []
        groups = {matched}
    if len(groups) == 1:
        group = groups.pop()
        cl = [c for c in clearances if c.study == group]
        v = [c for c in volumes if c.study == group]
        if all(len({(c.value, c.unit_raw, c.basis) for c in estimates}) == 1 for estimates in (cl, v)):
            return cl, v
    for c in [*clearances, *volumes]:
        if c.study:
            evidence.append({"param": "study_conditions", "value_raw": c.value_raw, "context": c.context,
                             "reason": "unresolved_study_conditions"})
    return [c for c in clearances if not c.study], [c for c in volumes if not c.study]


def _best(cands: List[Candidate], kind: str, text_len: int, *, route: str = "oral", prefer_basis: str = "auto") -> Optional[Candidate]:
    if not cands:
        return None

    # Decide preferred basis.
    pref = (prefer_basis or "auto").lower()
    if pref == "auto":
        pref = "any"
    if pref not in {"systemic", "apparent", "any"}:
        pref = "any"

    def score(c: Candidate) -> float:
        u2 = c.unit_raw.lower().replace(" ", "")
        ctx = c.context.lower()

        s = 0.0
        # Prefer being close to the keyword.
        s -= (c.distance / 25.0)

        # Prefer explicit L-based units.
        if "l/" in u2:
            s += 10.0
        if "ml/" in u2:
            s += 5.0
        if "kg" in u2:
            s += 2.0
        if "m2" in u2 or "1.73" in u2:
            s += 1.0
        if "70kg" in u2:
            s += 1.0

        # Prefer PK sections.
        if "section[" in ctx and any(k in ctx for k in ["clinical pharmacology", "pharmacokinet", "absorption", "distribution", "metabolism", "elimination", "excretion"]):
            s += 6.0

        # Context clues (small)
        if any(w in ctx for w in ["terminal", "elimination"]):
            s += 1.0

        # Basis preference
        if pref != "any":
            if c.basis == pref:
                s += 6.0
            elif c.basis != "unknown":
                s -= 2.5
        if "in vitro" in ctx or "reconstitut" in ctx or "vial" in ctx:
            s -= 4.0

        # Sanity checks (very gentle)
        if c.value <= 0:
            s -= 50.0
        if kind == "clearance" and c.value > 1e5:
            s -= 20.0
        if kind == "volume" and c.value > 1e7:
            s -= 20.0

        # Slight preference for later mentions (summaries often appear later).
        s += (c.pos / max(1.0, float(text_len)))
        return s

    return sorted(cands, key=score, reverse=True)[0]


_PKROW_SEG = re.compile(r"PKROW:\s*([^;\n]{1,240})", flags=re.I)


def _extract_pkrow_segments(text: str) -> List[str]:
    """Return PKROW segments found in (possibly flattened) text."""
    if not text:
        return []
    return [m.group(1).strip() for m in _PKROW_SEG.finditer(text)]


def extract_pk_from_pkrow(raw_text: str, *, route: str = "oral", prefer_basis: str = "auto",
                          drug_name: Optional[str] = None, dose_mg: Optional[float] = None) -> Dict[str, Any]:
    """Best-effort extraction from synthesized `PKROW:` segments.

    DailyMed extraction renders SPL tables into segments like:
      PKROW: Clearance 5.2 L/h
      PKROW: Vc 35 L

    Our main regex extractor is keyword-window based, which can miss when the
    table text is flattened. This helper parses PKROW segments directly and
    produces the same schema as `extract_pk_from_text` (partial results allowed).
    """
    multiple_populations = bool(_OTHER_POPULATION.search(raw_text or ""))
    segs = [m.group(1).strip() for m in _PKROW_SEG.finditer(raw_text or "")]
    if not segs:
        return {
            "clearance": None,
            "volume": None,
            "clearance_basis": None,
            "volume_basis": None,
            "half_life_h": None,
            "bioavailability_frac": None,
            "evidence": [],
            "notes": [],
            "diagnostics": {"pkrow_segments": 0},
        }

    pref = (prefer_basis or "auto").lower()
    if pref == "auto":
        pref = "any"
    if pref not in {"systemic", "apparent", "any"}:
        pref = "any"

    unresolved = []
    # Candidate containers
    cl_cands: List[Candidate] = []
    v_cands: List[Candidate] = []
    hl_cands: List[Tuple[float, str, str, int]] = []
    f_cands: list[dict] = []

    # Parse each segment as: label + numeric + optional unit
    # Example: "Clearance 5.2 L/h" / "Apparent oral clearance (CL/F) 1.1 L/hr".
    seg_re = re.compile(rf"^(?P<label>.+?)\s+(?P<numexpr>{PM}|{RANGE}|{NUM})(?:\s+(?P<unit>[^;]+))?$", flags=re.I)
    for i, seg in enumerate(segs):
        s = seg.strip()
        m = seg_re.match(s)
        if not m:
            continue
        label = (m.group("label") or "").strip()
        numexpr = (m.group("numexpr") or "").strip()
        unit = (m.group("unit") or "").strip()
        if not unit:
            header_unit = re.search(r"\(([^()]+)\)\s*$", label)
            if header_unit:
                unit = header_unit.group(1).strip()

        try:
            val = _pick_value(numexpr)
        except Exception:
            continue

        lbl = label.lower()
        ctx = f"PKROW: {seg}"[:480]

        # Half-life
        if any(k in lbl for k in ["half-life", "half life", "t1/2", "t 1/2"]):
            # If unit missing, try to infer from label.
            u = unit
            if re.fullmatch(r"h|hr|hours?|min|days?", u, re.I):
                score = 1
                if "terminal" in lbl or "elimination" in lbl:
                    score += 2
                hl_cands.append((val, u, ctx, score))
            continue

        # Bioavailability
        if "bioavailability" in lbl or lbl == "f":
            if unit and unit.lower() not in {"%", "percent", "fraction", "unitless", "1"}:
                unresolved.append({"param": "bioavailability", "value_raw": seg, "context": ctx,
                                   "reason": "unsupported_bioavailability_unit"})
                continue
            named = re.search(rf"\bbioavailability\s+(?:of|for)\s+({_analyte_names(drug_name)})", label, re.I)
            reason = ("different_analyte_or_population" if named and _other_named_analyte(named[1], drug_name)
                      else _f_context_reason(ctx, route, multiple_populations))
            if reason:
                unresolved.append({"param": "bioavailability", "value_raw": seg, "context": ctx, "reason": reason})
                continue
            if "absolute" not in lbl:
                unresolved.append({"param": "bioavailability", "value_raw": seg, "context": ctx,
                                   "reason": "absolute_bioavailability_unconfirmed"})
                continue
            fraction = val / 100 if unit.lower() in {"%", "percent"} else val
            if 0 < fraction <= 1:
                f_cands.append({"param": "bioavailability", "value_raw": f"{numexpr}{unit}", "context": ctx,
                                "fraction": fraction})
            continue

        # Clearance / Volume routing based on label.
        is_cl = (
            "clearance" in lbl
            or re.search(r"\bcl\b", lbl)
            or "cl/f" in lbl
            or "clt" in lbl
            or "total body" in lbl
            or "systemic clearance" in lbl
            or "oral clearance" in lbl
        )
        is_v = (
            "volume" in lbl
            or "vd" in lbl
            or "vss" in lbl
            or "vdss" in lbl
            or re.fullmatch(r"v\s*/\s*f", lbl.replace(" ", "")) is not None
            or re.search(r"\b(v1|vc|vp|v2)\b", lbl) is not None
            or "central" in lbl
            or re.fullmatch(r"v", lbl.strip()) is not None
        )

        # If neither, skip.
        if not is_cl and not is_v:
            continue

        kind = "clearance" if is_cl else "volume"
        named = re.search(
            rf"\b(?:clearance|cl(?:\s*/\s*f)?|volume of distribution|v(?:d|ss)?(?:\s*/\s*f)?)"
            rf"\s+(?:of|for)\s+({_analyte_names(drug_name)})", label, re.I
        )
        if (_OTHER_ANALYTE.search(label) or _population_unconfirmed(label, multiple_populations)
                or (named and _other_named_analyte(named[1], drug_name))):
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx,
                               "reason": "different_or_unconfirmed_analyte_or_population"})
            continue
        component = _COMPONENT_CL if is_cl else _COMPARTMENT_V
        if component.search(label):
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx,
                               "reason": "component_clearance" if is_cl else "compartment_volume"})
            continue
        expected_unit = CL_UNIT if is_cl else V_UNIT
        if not re.fullmatch(expected_unit, unit, re.I):
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx,
                               "reason": "missing_or_unsupported_unit"})
            continue
        if re.search(r"kg|kilogram", unit, re.I) and _NONSTANDARD_WEIGHT.search(ctx):
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx, "reason": "different_weight_reference"})
            continue
        source_unit = unit
        unit = _conversion_unit(unit)
        converted = (convert_clearance if is_cl else convert_volume)(val, unit)
        if converted.unit not in {"L/h", "L/h/kg", "L", "L/kg"}:
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx,
                               "reason": "missing_or_unsupported_unit"})
            continue
        row_iv = bool(re.search(_IV_STUDY + r"\s*$", label, re.I)) and not re.search(r"\boral\b", label, re.I)
        basis = _infer_basis(kind, label, iv_study=row_iv)
        conditions = _reported_conditions(label)
        if _conflicting_conditions(set(conditions) | _job_conditions(dose_mg)):
            unresolved.append({"param": kind, "value_raw": seg, "context": ctx, "reason": "unresolved_study_conditions"})
            continue
        candidate = Candidate(val, unit, ctx, label, basis, 0, i, f"{numexpr} {source_unit}",
                              study=conditions, conditions=conditions)
        (cl_cands if is_cl else v_cands).append(candidate)

    out: Dict[str, Any] = {
        "clearance": None,
        "volume": None,
        "clearance_basis": None,
        "volume_basis": None,
        "half_life_h": None,
        "bioavailability_frac": None,
        "evidence": unresolved,
        "notes": [],
        "diagnostics": {"pkrow_segments": len(segs), "clearance_candidates": len(cl_cands), "volume_candidates": len(v_cands)},
    }

    # Apply the same group and estimate selection to fallback rows.
    cl_cands, v_cands = _compatible_pair(cl_cands, v_cands, out["evidence"])
    cl = _best(cl_cands, kind="clearance", text_len=max(1, len(raw_text)), route=route, prefer_basis=pref)
    if cl:
        pq = convert_clearance(cl.value, cl.unit_raw)
        out["clearance"] = {"value": pq.value, "unit": pq.unit}
        out["clearance_basis"] = cl.basis
        out["notes"].extend(pq.notes)
        out["evidence"].append(cl.evidence("clearance", cl.context[:400]))

    v = _best(v_cands, kind="volume", text_len=max(1, len(raw_text)), route=route, prefer_basis=pref)
    if v:
        pq = convert_volume(v.value, v.unit_raw)
        out["volume"] = {"value": pq.value, "unit": pq.unit}
        out["volume_basis"] = v.basis
        out["notes"].extend(pq.notes)
        out["evidence"].append(v.evidence("volume", v.context[:400]))

    if hl_cands:
        val, unit, ctx, _ = sorted(hl_cands, key=lambda x: x[3], reverse=True)[0]
        pq = convert_half_life_to_h(val, unit)
        out["half_life_h"] = pq.value if pq.unit == "h" else val
        out["notes"].extend(pq.notes)
        out["evidence"].append({"param": "half_life", "value_raw": f"{val} {unit}", "context": ctx[:400]})

    out["evidence"].extend(f_cands)
    select_study_bioavailability(out, dose_mg)

    if out.get("clearance") or out.get("volume"):
        out["notes"].append("Extracted one or more PK parameters from DailyMed PKROW table segments.")

    return out


# Backward-compatible alias (internal)
_extract_pk_from_pkrow = extract_pk_from_pkrow

def extract_pk_from_text(text: str, *, route: str = "oral", prefer_basis: str = "auto",
                         drug_name: Optional[str] = None, dose_mg: Optional[float] = None) -> Dict[str, Any]:
    """Extract CL, V, half-life, F from text.

    Args:
      route: the product administration route, retained for audit.
      prefer_basis: "auto" (default), "apparent", "systemic", or "any".

    Rationale:
      - auto ranks candidates without using the product route to infer basis.
    """
    # Raw table rows remain in pk_raw for audit. Only the matched estimate column is executable.
    text = re.sub(r"\[\[SPL_RAW_TABLE\]\].*?\[\[END_SPL_RAW_TABLE\]\]", "", text, flags=re.S)
    text = normalize_text(text)

    res: Dict[str, Any] = {
        "clearance": None,
        "volume": None,
        "clearance_basis": None,
        "volume_basis": None,
        "half_life_h": None,
        "bioavailability_frac": None,
        "evidence": [],
        "notes": [],
        "diagnostics": {},
    }

    if "[[SPL_STUDY_CONDITIONS_FOR_REVIEW]]" in text:
        res["evidence"].append({"param": "study_conditions", "reason": "unresolved_study_conditions",
                                "context": "The SPL rows do not establish a unique matched study group for these estimates."})

    # Diagnostics helpers
    pkrow_segs = _extract_pkrow_segments(text)
    res["diagnostics"].update({
        "has_pkrow": bool(pkrow_segs),
        "pkrow_segments": len(pkrow_segs),
    })

    # Clearance
    cl_cands = _find_candidates(text, CL_KW, CL_UNIT, kind="clearance", evidence=res["evidence"], drug_name=drug_name, dose_mg=dose_mg)
    v_cands = _find_candidates(text, V_KW, V_UNIT, kind="volume", evidence=res["evidence"], drug_name=drug_name, dose_mg=dose_mg)
    cl_cands, v_cands = _compatible_pair(cl_cands, v_cands, res["evidence"])
    if any(item.get("reason") == "conflicting_study_estimates" for item in res["evidence"]):
        res["diagnostics"]["conflicting_study_estimates"] = True
    res["diagnostics"].update({
        "clearance_kw_hits": len(list(re.finditer(CL_KW, text, flags=re.I))),
        "clearance_candidates": len(cl_cands),
    })
    cl = _best(cl_cands, kind="clearance", text_len=len(text), route=route, prefer_basis=prefer_basis)
    if cl:
        val, unit_raw, ctx = cl.value, cl.unit_raw, cl.context
        pq = convert_clearance(val, unit_raw)
        res["clearance"] = {"value": pq.value, "unit": pq.unit}
        res["clearance_basis"] = cl.basis
        res["notes"].extend(pq.notes)
        res["evidence"].append(cl.evidence("clearance", ctx))

    # Volume
    res["diagnostics"].update({
        "volume_kw_hits": len(list(re.finditer(V_KW, text, flags=re.I))),
        "volume_candidates": len(v_cands),
    })
    v = _best(v_cands, kind="volume", text_len=len(text), route=route, prefer_basis=prefer_basis)
    if v:
        val, unit_raw, ctx = v.value, v.unit_raw, v.context
        pq = convert_volume(val, unit_raw)
        res["volume"] = {"value": pq.value, "unit": pq.unit}
        res["volume_basis"] = v.basis
        res["notes"].extend(pq.notes)
        res["evidence"].append(v.evidence("volume", ctx))

    # Add a note on basis selection when we succeeded.
    if res.get("clearance") or res.get("volume"):
        pref = (prefer_basis or "auto").lower()
        if pref == "auto":
            pref = "any"
        res["notes"].append(
            f"Basis preference used for extraction: prefer_basis={prefer_basis} (resolved to '{pref}' for route='{route}')."
        )

    # Half-life (t1/2)
    # We capture "half-life ... 3 h" etc.
    hl_cands: List[Tuple[float, str, str, int]] = []
    for m in re.finditer(rf"{T12_KW}[^\d]{{0,90}}(?P<numexpr>{PM}|{RANGE}|{NUM})\s*(?P<u>h|hr|hours|min|day|days)", text, flags=re.I):
        try:
            val = _pick_value(m.group("numexpr"))
        except Exception:
            continue
        unit = m.group("u")
        ctx = text[max(0, m.start() - 140): min(len(text), m.end() + 140)]
        # Prefer terminal/elimination half-life when present.
        s = 0
        clx = ctx.lower()
        if "terminal" in clx or "elimination" in clx or "t1/2" in clx or "half-life" in clx:
            s += 2
        if "distribution" in clx or "alpha" in clx:
            s -= 1
        hl_cands.append((val, unit, ctx, s))
    if hl_cands:
        val, unit, ctx, _ = sorted(hl_cands, key=lambda x: x[3], reverse=True)[0]
        pq = convert_half_life_to_h(val, unit)
        res["half_life_h"] = pq.value if pq.unit == "h" else val
        res["notes"].extend(pq.notes)
        res["evidence"].append({"param": "half_life", "value_raw": f"{val} {unit}", "context": ctx[:400]})

    # Only an absolute F attached to its own number can parameterize oral systemic CL.
    # Keep other bioavailability observations visible for manual review.
    pattern = re.compile(
        rf"\b(?P<label>(?:(?:absolute|relative)\s+)?(?:(?:oral|sublingual)\s+)?bioavailability)\b"
        rf"\s*(?:(?:of|for)\s+(?P<analyte>{_analyte_names(drug_name)})\s+)?(?:\(F\)\s*)?(?:was|is|of|=|:)?\s*"
        rf"(?:(?:about|approximately|estimated at|estimated to be)\s+)?"
        rf"(?P<number>{PM}|{RANGE}|{NUM})\s*(?P<pct>%|percent)?(?![\w%]|\.\d)",
        re.I,
    )
    multiple_populations = bool(_OTHER_POPULATION.search(text))
    for clause in _CLAUSE_END.split(text):
        for match in pattern.finditer(clause):
            number = _pick_value(match.group("number"))
            fraction = number / 100 if match.group("pct") else number
            evidence = {"param": "bioavailability", "value_raw": match.group("number") + (match.group("pct") or ""),
                        "context": clause.strip()}
            suffix = clause[match.end():].lstrip()
            # A dose (e.g. "bioavailability of 0.5 mg") is not a dimensionless fraction.
            dimensionless = (
                match.group("pct") or not re.match(r"[a-zµμ/]", suffix, re.I)
                or re.match(r"(?:in|after|following|at|for|with|when|and|versus|vs)\b", suffix, re.I)
            )
            reason = ("different_analyte_or_population" if (_other_named_analyte(match["analyte"], drug_name)
                                                               or _fronted_other_analyte(clause[:match.start()], drug_name))
                      else _f_context_reason(clause, route, multiple_populations))
            if reason:
                evidence["reason"] = reason
            elif not dimensionless:
                evidence["reason"] = "unsupported_bioavailability_unit"
            elif "absolute" not in match.group("label").lower():
                evidence["reason"] = "absolute_bioavailability_unconfirmed"
            elif not 0 < fraction <= 1:
                evidence["reason"] = "outside_fraction_range"
            else:
                evidence["fraction"] = fraction
            res["evidence"].append(evidence)
    select_study_bioavailability(res, dose_mg)
    return res


def rescue_extract_pk_from_text(text: str, *, route: str = "oral", prefer_basis: str = "auto",
                                drug_name: Optional[str] = None, dose_mg: Optional[float] = None) -> Dict[str, Any]:
    """Run main extractor, then fallback to PKROW parsing if still missing.

    Returns the same schema as extract_pk_from_text, plus notes/diagnostics.
    """
    base = extract_pk_from_text(text, route=route, prefer_basis=prefer_basis, drug_name=drug_name, dose_mg=dose_mg)
    if all(base.get(field) is not None for field in ("clearance", "volume", "half_life_h", "bioavailability_frac")):
        return base

    if base.get("diagnostics", {}).get("has_pkrow"):
        pkrow = extract_pk_from_pkrow(text, route=route, prefer_basis=prefer_basis, drug_name=drug_name, dose_mg=dose_mg)
        # Merge, preferring base then pkrow for gaps
        merged = dict(base)
        for field in ("clearance", "volume"):
            if not merged.get(field) and not base["diagnostics"].get("conflicting_study_estimates"):
                merged[field] = pkrow.get(field)
                merged[field + "_basis"] = pkrow.get(field + "_basis")
        if merged.get("half_life_h") is None:
            merged["half_life_h"] = pkrow.get("half_life_h")
        merged["evidence"] = (base.get("evidence") or []) + (pkrow.get("evidence") or [])
        select_study_bioavailability(merged, dose_mg)
        merged["notes"] = (base.get("notes") or []) + (pkrow.get("notes") or [])
        md = dict(base.get("diagnostics") or {})
        md.update({"pkrow_rescue_used": True})
        if pkrow.get("diagnostics"):
            md.update({f"pkrow_{k}": v for k, v in pkrow["diagnostics"].items()})
        merged["diagnostics"] = md
        return merged

    return base
