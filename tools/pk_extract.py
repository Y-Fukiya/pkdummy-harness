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
from typing import Optional, Dict, Any, List, Tuple

from .pk_units import (
    convert_clearance,
    convert_volume,
    convert_half_life_to_h,
)

_WS = re.compile(r"\s+")
_DASH = re.compile(r"[\u2010\u2011\u2012\u2013\u2212]")  # hyphen variants
_SECTION_H = re.compile(r"(?m)^\s*##\s*(.+?)\s*$")

def normalize_text(text: str) -> str:
    # Preserve markdown section headings as tokens so scoring can prefer PK sections.
    text = _SECTION_H.sub(lambda m: f" SECTION[{m.group(1)}] ", text)
    text = _DASH.sub("-", text)
    text = text.replace("\u00b7", "/")  # middle dot
    text = text.replace("\u00d7", "x")
    text = text.replace("\xa0", " ")
    text = _WS.sub(" ", text)
    return text.strip()

# numeric patterns
NUM = r"(?:\d+(?:\.\d+)?|\d*\.\d+)(?:e[-+]?\d+)?"
RANGE = rf"(?P<lo>{NUM})\s*(?:-|to)\s*(?P<hi>{NUM})"
PM = rf"(?P<mean>{NUM})\s*(?:\u00b1|\+/-)\s*(?P<sd>{NUM})"

# unit patterns (CL)
#
# IMPORTANT: Many sources write "hr" instead of "h" (e.g., L/hr, mL/hr/kg).
# Our regex extractor must match these forms *before* unit normalization.
CL_UNIT = r"(?:mL\s*/\s*min\s*/\s*kg|mL\s*/\s*min\s*/\s*70\s*kg|mL\s*/\s*min\s*/\s*1\.\s*73\s*m\s*2|mL\s*/\s*min\s*/\s*m\s*2|mL\s*/\s*min|mL\s*/\s*(?:h|hr)\s*/\s*70\s*kg|mL\s*/\s*(?:h|hr)\s*/\s*kg|mL\s*/\s*(?:h|hr)|L\s*/\s*(?:h|hr)\s*/\s*kg|L\s*/\s*(?:h|hr)\s*/\s*70\s*kg|L\s*/\s*(?:h|hr)\s*/\s*m\s*2|L\s*/\s*(?:h|hr)\s*/\s*1\.\s*73\s*m\s*2|L\s*/\s*(?:h|hr)|L\s*/\s*min|L\s*/\s*day)"
V_UNIT  = r"(?:mL\s*/\s*kg|mL\s*/\s*70\s*kg|L\s*/\s*kg|L\s*/\s*70\s*kg|L\s*/\s*1\.\s*73\s*m\s*2|L\s*/\s*m\s*2|mL(?!\s*/)|L(?!\s*/))"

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


def _find_candidates(text: str, kw_pattern: str, unit_pattern: str, *, kind: str, evidence: list) -> List[Candidate]:
    """Keep the parameter label, number, unit and study context together."""
    candidates = []
    # A decimal point is part of the PK value and must not split its context.
    for clause in re.split(r"(?<!\d)\.|\.(?!\d)|[;\n|]", text):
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
                rf"[\s():=,~-]*(?:(?:of|for)\s+[a-z][a-z-]*\s+)?"
                rf"(?:(?:was|were|is|of|averaged|approximately|about|mean|median|estimated|at|to be)\s+)*"
                rf"(?P<number>{PM}|{RANGE}|{NUM})\s*(?P<unit>{unit_pattern})(?![\w/]|\s*/)",
                tail, re.I,
            )
            if value:
                number = _pick_value(value.group("number"))
                before = clause[:match.start()]
                after = tail[value.end():]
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
                candidates.append(Candidate(number, value.group("unit"), clause.strip(), keyword,
                                            basis, value.start("number"), match.start()))
    return candidates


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


def extract_pk_from_pkrow(raw_text: str, *, route: str = "oral", prefer_basis: str = "auto") -> Dict[str, Any]:
    """Best-effort extraction from synthesized `PKROW:` segments.

    DailyMed extraction renders SPL tables into segments like:
      PKROW: Clearance 5.2 L/h
      PKROW: Vc 35 L

    Our main regex extractor is keyword-window based, which can miss when the
    table text is flattened. This helper parses PKROW segments directly and
    produces the same schema as `extract_pk_from_text` (partial results allowed).
    """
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
    f_cands: List[Tuple[float, bool, str, str, int]] = []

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
            if "absolute" not in lbl:
                unresolved.append({"param": "bioavailability", "value_raw": seg, "context": ctx,
                                   "reason": "absolute_bioavailability_unconfirmed"})
                continue
            is_percent = False
            if unit.strip().startswith("%") or "percent" in unit.lower():
                is_percent = True
            score = 1
            if "absolute" in lbl:
                score += 2
            f_cands.append((val, is_percent, f"{numexpr}{unit}".strip(), ctx, score))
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
        row_iv = bool(re.search(_IV_STUDY + r"\s*$", label, re.I)) and not re.search(r"\boral\b", label, re.I)
        basis = _infer_basis(kind, label, iv_study=row_iv)
        candidate = Candidate(val, unit, ctx, label, basis, 0, i)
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

    # Select best candidates with the same scorer as the main extractor.
    cl = _best(cl_cands, kind="clearance", text_len=max(1, len(raw_text)), route=route, prefer_basis=pref)
    if cl:
        pq = convert_clearance(cl.value, cl.unit_raw)
        out["clearance"] = {"value": pq.value, "unit": pq.unit}
        out["clearance_basis"] = cl.basis
        out["notes"].extend(pq.notes)
        out["evidence"].append({"param": "clearance", "value_raw": f"{cl.value} {cl.unit_raw}", "context": cl.context[:400]})

    v = _best(v_cands, kind="volume", text_len=max(1, len(raw_text)), route=route, prefer_basis=pref)
    if v:
        pq = convert_volume(v.value, v.unit_raw)
        out["volume"] = {"value": pq.value, "unit": pq.unit}
        out["volume_basis"] = v.basis
        out["notes"].extend(pq.notes)
        out["evidence"].append({"param": "volume", "value_raw": f"{v.value} {v.unit_raw}", "context": v.context[:400]})

    if hl_cands:
        val, unit, ctx, _ = sorted(hl_cands, key=lambda x: x[3], reverse=True)[0]
        pq = convert_half_life_to_h(val, unit)
        out["half_life_h"] = pq.value if pq.unit == "h" else val
        out["notes"].extend(pq.notes)
        out["evidence"].append({"param": "half_life", "value_raw": f"{val} {unit}", "context": ctx[:400]})

    if f_cands:
        val, is_percent, value_raw, ctx, _ = sorted(f_cands, key=lambda x: x[4], reverse=True)[0]
        if is_percent:
            val = val / 100.0
        if 0 < val <= 1:
            out["bioavailability_frac"] = float(val)
            out["evidence"].append({"param": "bioavailability", "value_raw": value_raw or str(val), "context": ctx[:400]})

    if out.get("clearance") or out.get("volume"):
        out["notes"].append("Extracted one or more PK parameters from DailyMed PKROW table segments.")

    return out


# Backward-compatible alias (internal)
_extract_pk_from_pkrow = extract_pk_from_pkrow

def extract_pk_from_text(text: str, *, route: str = "oral", prefer_basis: str = "auto") -> Dict[str, Any]:
    """Extract CL, V, half-life, F from text.

    Args:
      route: the product administration route, retained for audit.
      prefer_basis: "auto" (default), "apparent", "systemic", or "any".

    Rationale:
      - auto ranks candidates without using the product route to infer basis.
    """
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

    # Diagnostics helpers
    pkrow_segs = _extract_pkrow_segments(text)
    res["diagnostics"].update({
        "has_pkrow": bool(pkrow_segs),
        "pkrow_segments": len(pkrow_segs),
    })

    # Clearance
    cl_cands = _find_candidates(text, CL_KW, CL_UNIT, kind="clearance", evidence=res["evidence"])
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
        res["evidence"].append({"param": "clearance", "value_raw": f"{val} {unit_raw}", "context": ctx[:400]})

    # Volume
    v_cands = _find_candidates(text, V_KW, V_UNIT, kind="volume", evidence=res["evidence"])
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
        res["evidence"].append({"param": "volume", "value_raw": f"{val} {unit_raw}", "context": ctx[:400]})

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
        rf"\b(?P<label>(?:(?:absolute|relative)\s+)?(?:oral\s+)?bioavailability)\b"
        rf"\s*(?:(?:of|for)\s+[a-z][a-z-]*\s+)?(?:\(F\)\s*)?(?:was|is|of|=|:)?\s*"
        rf"(?:(?:about|approximately|estimated at|estimated to be)\s+)?"
        rf"(?P<number>{PM}|{RANGE}|{NUM})\s*(?P<pct>%|percent)?(?![\w%]|\.\d)",
        re.I,
    )
    for match in pattern.finditer(text):
        number = _pick_value(match.group("number"))
        fraction = number / 100 if match.group("pct") else number
        evidence = {"param": "bioavailability", "value_raw": match.group("number") + (match.group("pct") or ""),
                    "context": match.group().strip()}
        suffix = text[match.end():].lstrip()
        # A dose (e.g. "bioavailability of 0.5 mg") is not a dimensionless fraction.
        dimensionless = (
            match.group("pct") or not re.match(r"[a-zµμ/]", suffix, re.I)
            or re.match(r"(?:in|after|following|at|for|with|when|and|versus|vs)\b", suffix, re.I)
        )
        if not dimensionless:
            evidence["reason"] = "unsupported_bioavailability_unit"
        elif "absolute" not in match.group("label").lower():
            evidence["reason"] = "absolute_bioavailability_unconfirmed"
        elif not 0 < fraction <= 1:
            evidence["reason"] = "outside_fraction_range"
        else:
            res["bioavailability_frac"] = fraction
            res["evidence"].append(evidence)
            break
        res["evidence"].append(evidence)

    return res


def rescue_extract_pk_from_text(text: str, *, route: str = "oral", prefer_basis: str = "auto") -> Dict[str, Any]:
    """Run main extractor, then fallback to PKROW parsing if still missing.

    Returns the same schema as extract_pk_from_text, plus notes/diagnostics.
    """
    base = extract_pk_from_text(text, route=route, prefer_basis=prefer_basis)
    if all(base.get(field) is not None for field in ("clearance", "volume", "half_life_h", "bioavailability_frac")):
        return base

    if base.get("diagnostics", {}).get("has_pkrow"):
        pkrow = extract_pk_from_pkrow(text, route=route, prefer_basis=prefer_basis)
        # Merge, preferring base then pkrow for gaps
        merged = dict(base)
        for field in ("clearance", "volume"):
            if not merged.get(field):
                merged[field] = pkrow.get(field)
                merged[field + "_basis"] = pkrow.get(field + "_basis")
        for field in ("half_life_h", "bioavailability_frac"):
            if merged.get(field) is None:
                merged[field] = pkrow.get(field)
        merged["evidence"] = (base.get("evidence") or []) + (pkrow.get("evidence") or [])
        merged["notes"] = (base.get("notes") or []) + (pkrow.get("notes") or [])
        md = dict(base.get("diagnostics") or {})
        md.update({"pkrow_rescue_used": True})
        if pkrow.get("diagnostics"):
            md.update({f"pkrow_{k}": v for k, v in pkrow["diagnostics"].items()})
        merged["diagnostics"] = md
        return merged

    return base
