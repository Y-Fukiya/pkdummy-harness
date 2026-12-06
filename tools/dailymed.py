"""DailyMed (NLM) REST API helpers and SPL text extraction."""

from __future__ import annotations

import datetime as _dt
from decimal import Decimal
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple
from urllib.parse import urlencode

from .pk_extract import CL_KW, CL_UNIT, V_KW, V_UNIT, NUM, PM, RANGE, collapse_source_whitespace, is_reference_population, normalize_text, source_dose_mg, study_conditions

import requests
from lxml import etree

DAILYMED_BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"

@dataclass
class SplHit:
    setid: str
    title: str
    published_date: str
    spl_version: str

def _parse_published_date(s: str) -> Optional[_dt.date]:
    try:
        return _dt.datetime.strptime(s.strip(), "%b %d, %Y").date()
    except Exception:
        return None

def search_spls(drug_name: str, pagesize: int = 25, page: int = 1) -> List[SplHit]:
    params = {"drug_name": drug_name, "pagesize": pagesize, "page": page}
    url = f"{DAILYMED_BASE}/spls.json?{urlencode(params)}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    j = r.json()
    hits = []
    for item in j.get("data", []):
        hits.append(SplHit(
            setid=item.get("setid",""),
            title=item.get("title",""),
            published_date=item.get("published_date",""),
            spl_version=item.get("spl_version",""),
        ))
    return hits

def pick_best_setid(drug_name: str, hits: List[SplHit]) -> Optional[SplHit]:
    if not hits:
        return None
    dn = drug_name.lower()
    def score(h: SplHit) -> Tuple[int, int]:
        title = (h.title or "").lower()
        s = 0
        if dn in title:
            s += 20
        if "tablet" in title or "capsule" in title or "injection" in title:
            s += 2
        # prefer newer published_date
        d = _parse_published_date(h.published_date) or _dt.date(1900,1,1)
        return (s, int(d.strftime("%Y%m%d")))
    return sorted(hits, key=score, reverse=True)[0]

def fetch_spl_xml(setid: str) -> bytes:
    url = f"{DAILYMED_BASE}/spls/{setid}.xml"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content

@dataclass(frozen=True)
class _StudyRow:
    text: str
    conditions: tuple[tuple[str, str | Decimal], ...]
    parameter: str
    estimate: tuple[str, str | Decimal, str]


def _study_cell(header: str, cell: str) -> Optional[tuple[str, str]]:
    """Carry the row's explicit stratum into the canonical PK estimate and its evidence."""
    if re.search(r"\b(?:sex|gender)\b", header, re.I):
        values = {"m": "male", "male": "male", "men": "male", "f": "female", "female": "female",
                  "women": "female", "males": "male", "females": "female", "both sexes": "men and women",
                  "men and women": "men and women", "women and men": "men and women",
                  "male and female": "men and women", "males and females": "men and women"}
        # An annotated positive sample count does not change the reported sex.
        sex_label = re.sub(r"\s*\(\s*n\s*=\s*[1-9]\d*\s*\)\s*$", "", cell, flags=re.I)
        sex = values.get(sex_label.casefold())
        return ("sex", sex) if sex else None
    if re.fullmatch(r"(?:study day|day(?: of (?:the )?study)?)(?:\s*\(days?\))?", header, re.I):
        day = re.fullmatch(r"(?:(?:study )?day\s*)?([+-]?\d+)(\s*\([^()]+\))?", normalize_text(cell), re.I)
        if not day:
            return None
        return "day", str(int(day[1])) + (day[2] or "")
    return header, cell


def extract_relevant_text_from_spl_xml(xml_bytes: bytes, only_pk_sections: bool = True, *,
                                       drug_name: Optional[str] = None, dose_mg: Optional[float] = None) -> str:
    """Extract likely PK-related sections as plain text.

    Improvements in v0.5:
      - Section title fallback to <code displayName> when <title> missing.
      - Narrative text excludes table cell text to reduce noise.
      - Tables are rendered row-wise with separators so CL/V patterns survive.
    """
    # SPL namespace
    NS = {"h": "urn:hl7-org:v3"}
    root = etree.fromstring(xml_bytes)

    def _clean(s: str) -> str:
        return collapse_source_whitespace(s or "")

    _UNIT_LIKE = re.compile(rf"(?:{CL_UNIT}|{V_UNIT}|%|percent|h|hr|hours|min|day|days|ng/mL|mg/L|1/h)", re.I)

    def _extract_unit_from_text(s: str) -> str:
        s = _clean(s)
        parenthetical = re.findall(r"\(([^)]+)\)", s)
        if "," in s:
            parenthetical.append(s.rsplit(",", 1)[-1])
        for item in parenthetical:
            unit = _clean(item)
            if _UNIT_LIKE.fullmatch(unit) or re.match(r"^(?:[munµμ]?g|[munµμ]?L|kg|percent|%)\b", unit, re.I):
                return unit
        return ""

    def unit_key(unit: str) -> str:
        key = re.sub(r"\bper\b", "/", unit.lower())
        key = re.sub(r"\b(?:hours?|hrs?)\b", "h", key)
        key = re.sub(r"\bkilograms?\b", "kg", key)
        return re.sub(r"\s+", "", key).replace("percent", "%").replace("²", "2").replace("^2", "2")

    def _table_to_lines(table_el) -> list[str | _StudyRow]:
        """Render SPL tables to text, with extra synthesized 'PKROW' lines.

        Why:
          - Raw row-wise rendering is useful for humans but sometimes loses the
            (value, unit) association required by regex extractors.
          - We add lightweight header/unit inference to emit canonical lines like:
              PKROW: Clearance 5.2 L/h
              PKROW: Vd 35 L
        """
        rows: List[Tuple[List[str], List[str]]] = []  # (cells, types)
        for tr in table_el.xpath(".//*[local-name()='tr']"):
            cells = tr.xpath("./*[local-name()='th' or local-name()='td']")
            row_txt: List[str] = []
            row_typ: List[str] = []
            for c in cells:
                typ = c.tag.split("}")[-1].lower()
                ct = _clean(" ".join([t for t in c.itertext() if t and t.strip()]))
                row_txt.append(ct)
                row_typ.append(typ)
            if any(x for x in row_txt if x):
                rows.append((row_txt, row_typ))

        if not rows:
            return []

        # 1) Raw rendering (as before)
        raw_lines: List[str] = []
        for row, _ in rows:
            compact = [c for c in row if c]
            if compact:
                raw_lines.append(" | ".join(compact))

        # 2) Header inference
        header_idx: Optional[int] = None
        for i, (row, typs) in enumerate(rows[:3]):
            if any(t == "th" for t in typs):
                header_idx = i
                break
        if header_idx is None:
            r0 = " ".join(rows[0][0]).lower()
            if any(k in r0 for k in ["parameter", "unit", "mean", "value", "pk"]):
                header_idx = 0

        headers: List[str] = []
        if header_idx is not None:
            headers = [_clean(h) for h in rows[header_idx][0]]

        # Identify unit column if exists
        unit_col: Optional[int] = None
        for j, h in enumerate(headers):
            if "unit" in (h or "").lower():
                unit_col = j
                break

        # Identify likely parameter column
        param_col: int = 0
        if headers:
            for j, h in enumerate(headers):
                if any(k in (h or "").lower() for k in ["parameter", "pk parameter", "parameter (", "parameter,"]):
                    param_col = j
                    break

        # Once a table declares columns, only an identified estimate column may supply a value.
        # Multiple study columns or hierarchical headers require individual source review.
        mean_sd_header = re.compile(r"\bmean\s*\(\s*(?:SD|standard deviation)\s*\)", re.I)
        statistical_header = re.compile(r"\b(?:SD|SE|SEM|CV|CI|count|number|range|error|change|difference|contrast|delta|ratio)\b", re.I)
        estimate_header = re.compile(r"\b(?:values?|mean|median|estimate|typical)\b", re.I)
        estimates = [j for j, h in enumerate(headers) if j not in {unit_col, param_col}
                     and estimate_header.search(h) and not statistical_header.search(mean_sd_header.sub("mean", h))]
        audit = ["[[SPL_RAW_TABLE]]", *raw_lines, "[[END_SPL_RAW_TABLE]]"]
        multiple_header_rows = len(table_el.xpath("./*[local-name()='thead']/*[local-name()='tr']")) > 1
        spanned_cells = table_el.xpath(".//*[@rowspan and @rowspan != '1' or @colspan and @colspan != '1']")
        if spanned_cells or multiple_header_rows or (headers and len(estimates) != 1):
            return audit
        if not headers and any(len(row) != 2 for row, _ in rows):
            return audit
        val_col = estimates[0] if headers else 1
        caption = _clean(" ".join(table_el.xpath("./*[local-name()='caption']//text()")))
        difference = re.compile(r"\b(?:differences?|contrasts?|delta|change from baseline|fold change)\b", re.I)
        if difference.search(caption):
            return audit
        column = headers[val_col] if headers else ""
        # Carry the row's study qualifiers as well as the caption and estimate heading.
        population_columns = [j for j, h in enumerate(headers)
                              if j not in {param_col, val_col, unit_col}
                              and re.search(r"\b(?:population|cohort|age|(?:patient|subject|participant) (?:sub)?group)\b", h, re.I)]
        analyte_columns = [j for j, h in enumerate(headers) if j not in {param_col, val_col, unit_col}
                           and re.fullmatch(r"(?:(?:study|measured|active) )?(?:analyte|drug|compound|ingredient)"
                                            r"(?: name)?|name of (?:the )?(?:analyte|drug|compound|ingredient)", h, re.I)]
        dose_columns = [j for j, h in enumerate(headers) if j not in {param_col, val_col, unit_col}
                        and re.search(r"\b(?:dose|dosage|strength)\b", h, re.I)]
        condition_columns = [j for j, h in enumerate(headers) if j not in {param_col, val_col, unit_col}
                             and j not in population_columns + analyte_columns + dose_columns
                             and re.search(r"\b(?:day|period|occasion|visit|arm|group|regimen|condition|treatment|"
                                           r"intervention|formulation|co[- ]?administration|co[- ]?medication|food|meal|route|sex|gender)\b", h, re.I)]
        context_columns = sorted(set(population_columns + analyte_columns + dose_columns + condition_columns
                                     + [j for j, h in enumerate(headers) if "weight" in h.lower()]))
        heading_terms = []
        heading_doses = set()
        for heading in (caption, column):
            terms, amounts = study_conditions(heading)
            heading_terms.extend(terms)
            heading_doses.update(amounts)
        mean_with_sd = bool(mean_sd_header.search(column))

        # Header units on value column
        header_unit_for_val = ""
        if headers and val_col is not None and val_col < len(headers):
            header = headers[val_col]
            header_unit_for_val = _extract_unit_from_text(header)
        # 3) Synthesize canonical "PKROW" lines
        start_i = (header_idx + 1) if header_idx is not None else 0
        kv_lines: list[str | _StudyRow] = []
        skipped_condition = False
        for row, _ in rows[start_i:]:
            if not row:
                continue

            if any(j >= len(row) or not is_reference_population(row[j]) for j in population_columns):
                continue
            if any(j >= len(row) or not drug_name or drug_name.casefold() != row[j].casefold() for j in analyte_columns):
                continue
            if any(j >= len(row) or not row[j] for j in dose_columns + condition_columns):
                continue
            # Normalize while the original header and value are distinct. The audit block
            # below retains both. A column's coding legend (e.g. M/F) is not its row value.
            strata = {j: _study_cell(headers[j], row[j]) for j in condition_columns}
            if None in strata.values():
                skipped_condition = True
                continue
            row_context = []
            conditions = list(heading_terms)
            for j in context_columns:
                if j >= len(row) or not row[j]:
                    continue
                header, cell = strata.get(j, (headers[j], row[j]))
                row_context.append(f"{header}: {cell}")
                if j in population_columns or j in condition_columns:
                    conditions.append((header.casefold(), cell.casefold()))
            doses = {source_dose_mg(headers[j], row[j]) for j in dose_columns}
            doses.update(heading_doses)
            if doses:
                if None in doses or len(doses) != 1:
                    skipped_condition = True
                    continue
                reported_dose = doses.pop()
                if dose_mg is not None and reported_dose != Decimal(str(dose_mg)):
                    skipped_condition = True
                    continue
                conditions.append(("dose_mg", reported_dose))
            table_context = ", ".join(part for part in [caption, column, *row_context] if part)
            # Try (param, value, unit)
            p = row[param_col] if param_col < len(row) else ""
            v = row[val_col] if val_col < len(row) else ""
            if difference.search(p):
                continue
            if mean_with_sd:
                mean_sd = re.fullmatch(rf"({NUM})\s*\(\s*({NUM})\s*\)\s*(.*)", v, re.I)
                if mean_sd:
                    v = f"{mean_sd[1]} ± {mean_sd[2]} {mean_sd[3]}".strip()
            numeric = re.fullmatch(rf"(?P<estimate>{PM}|{RANGE}|{NUM})\s*(?P<unit>.*)", v, re.I)
            if not numeric:
                continue
            value_unit = numeric["unit"].strip()
            declared = [_extract_unit_from_text(p), header_unit_for_val, value_unit]
            if unit_col is not None and unit_col < len(row):
                declared.append(row[unit_col])
            units = [u for u in declared if u]
            if len({unit_key(u) for u in units}) > 1:
                continue
            u = units[0] if units else ""
            v = numeric["estimate"]

            # If param cell contains both name+unit in parentheses, strip the unit part
            p_clean = re.sub(
                r"\(([^)]+)\)",
                lambda m: "" if _UNIT_LIKE.fullmatch(m.group(1).strip()) else m.group(0),
                p,
            ).strip()

            # If unit is still empty but value contains a unit, keep as-is.
            if not p_clean or not v:
                continue

            kind = "cl" if re.search(CL_KW, p_clean, re.I) else "v" if re.search(V_KW, p_clean, re.I) else ""
            estimate = (p_clean.casefold(), Decimal(v) if re.fullmatch(NUM, v, re.I) else v, unit_key(u))
            if table_context:
                p_clean = f"[{table_context}] {p_clean}"
            line = f"PKROW: {p_clean} {v} {u}".strip()
            kv_lines.append(_StudyRow(line, tuple(sorted(set(conditions))), kind, estimate) if conditions else line)

        if not kv_lines and skipped_condition:
            kv_lines.append("[[SPL_STUDY_CONDITIONS_FOR_REVIEW]]")
        return [*kv_lines, *audit]

    sections = []
    for sec in root.xpath(".//h:section", namespaces=NS):
        title_el = sec.find("h:title", namespaces=NS)
        title = (title_el.text or "").strip() if title_el is not None else ""
        if not title:
            code_el = sec.find("h:code", namespaces=NS)
            if code_el is not None:
                title = (code_el.get("displayName") or code_el.get("code") or "").strip()

        text_el = sec.find("h:text", namespaces=NS)
        if text_el is None:
            continue

        # Narrative text excluding table cells
        narr_nodes = text_el.xpath(".//text()[not(ancestor::*[local-name()='table'])]")
        narr = _clean(" ".join([t for t in narr_nodes if t and t.strip()]))

        # Structured tables
        table_lines = []
        for tbl in text_el.xpath(".//*[local-name()='table']"):
            table_lines.extend(_table_to_lines(tbl))
        if narr or table_lines:
            sections.append((title, narr, table_lines))

    # Prioritize likely PK / clinical pharmacology sections.
    keys = [
        "CLINICAL PHARMACOLOGY",
        "PHARMACOKINETICS",
        "PHARMACOKINETIC",
        "ABSORPTION",
        "DISTRIBUTION",
        "METABOLISM",
        "ELIMINATION",
        "EXCRETION",
    ]
    def _order_key(title: str) -> int:
        t = (title or "").upper()
        if "CLINICAL PHARMACOLOGY" in t:
            return 10
        if "PHARMACOKINET" in t:
            return 20
        if "ABSORPTION" in t:
            return 30
        if "DISTRIBUTION" in t:
            return 40
        if "METABOLISM" in t:
            return 50
        if "ELIMINATION" in t or "EXCRETION" in t:
            return 60
        return 99

    if only_pk_sections:
        relevant = [entry for entry in sections if any(k in entry[0].upper() for k in keys)]
        if relevant:
            sections = sorted(relevant, key=lambda entry: _order_key(entry[0]))

    # Compare qualifiers before flattening the table. Neither row order nor proximity
    # can establish which visit/arm belongs to the requested fixture.
    study_rows = [row for _, _, lines in sections for row in lines if isinstance(row, _StudyRow)]
    pair_rows = [row for row in study_rows if row.parameter]
    # Select CL/V from their own rows. An additional F (or another PK measure)
    # from a different arm must not erase a uniquely identified pair.
    groups = {row.conditions for row in (pair_rows or study_rows)}
    selected_group = next(iter(groups)) if len(groups) == 1 else None
    complete_pair = all(len({row.estimate for row in pair_rows if row.parameter == parameter}) == 1
                        for parameter in ("cl", "v"))
    rendered = []
    for title, narrative, lines in sections:
        output = []
        for row in lines:
            if isinstance(row, _StudyRow):
                if row.conditions == selected_group and (not row.parameter or complete_pair):
                    # The pair selector keeps these qualified estimates together when prose is also present.
                    output.append("MATCHED_" + row.text if row.parameter else row.text)
                elif row.parameter or selected_group is None or not complete_pair:
                    output.append("[[SPL_STUDY_CONDITIONS_FOR_REVIEW]]")
                # A non-CL/V observation in a known different group is already retained
                # in the raw table. It does not make the selected pair unresolved.
            else:
                output.append(row)
        body = narrative + (" TABLE: " + " ; ".join(output) if output else "")
        rendered.append(f"## {title}\n{_clean(body)}")
    return "\n\n".join(rendered)
