"""DailyMed (NLM) REST API helpers and SPL text extraction."""

from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple
from urllib.parse import urlencode

from .pk_extract import CL_UNIT, V_UNIT, NUM, PM, RANGE, is_reference_population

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

def extract_relevant_text_from_spl_xml(xml_bytes: bytes, only_pk_sections: bool = True, *,
                                       drug_name: Optional[str] = None) -> str:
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
        return re.sub(r"\s+", " ", (s or "").strip())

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

    def _table_to_lines(table_el) -> List[str]:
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
        audit = ["[[SPL_RAW_TABLE]]", *raw_lines[:200], "[[END_SPL_RAW_TABLE]]"]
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
                           and re.fullmatch(r"(?:(?:study|measured) )?(?:analyte|drug|compound)", h, re.I)]
        context_columns = [j for j, h in enumerate(headers) if j not in {param_col, val_col, unit_col}
                           and re.search(r"population|cohort|group|analyte|drug|compound|route|formulation|treatment|intervention|weight", h, re.I)]
        mean_with_sd = bool(mean_sd_header.search(column))

        # Header units on value column
        header_unit_for_val = ""
        if headers and val_col is not None and val_col < len(headers):
            header = headers[val_col]
            header_unit_for_val = _extract_unit_from_text(header)
        # 3) Synthesize canonical "PKROW" lines
        start_i = (header_idx + 1) if header_idx is not None else 0
        kv_lines: List[str] = []
        for row, _ in rows[start_i:]:
            if not row:
                continue

            if any(j >= len(row) or not is_reference_population(row[j]) for j in population_columns):
                continue
            if any(j >= len(row) or not drug_name or drug_name.casefold() != row[j].casefold() for j in analyte_columns):
                continue
            row_context = [f"{headers[j]}: {row[j]}" for j in context_columns if j < len(row) and row[j]]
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

            if table_context:
                p_clean = f"[{table_context}] {p_clean}"
            if u:
                kv_lines.append(f"{p_clean} {v} {u}")
            else:
                kv_lines.append(f"{p_clean} {v}")

        # Emit PKROW lines first to aid extraction, then the raw lines for audit.
        out_lines: List[str] = []
        for kv_line in kv_lines[:120]:
            out_lines.append("PKROW: " + kv_line)
        out_lines.extend(audit)
        return out_lines

    sections: List[Tuple[str, str]] = []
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
        table_lines: List[str] = []
        for tbl in text_el.xpath(".//*[local-name()='table']"):
            tl = _table_to_lines(tbl)
            if tl:
                table_lines.extend(tl)  # safety cap per table

        txt_parts: List[str] = []
        if narr:
            txt_parts.append(narr)
        if table_lines:
            txt_parts.append("TABLE: " + " ; ".join(table_lines))
        txt = _clean(" ".join(txt_parts))
        if not txt:
            continue
        sections.append((title, txt))

    # prioritize likely PK / clinical pharmacology sections
    keep: List[Tuple[str, str]] = []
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
    for title, txt in sections:
        t = (title or "").upper()
        if any(k in t for k in keys):
            keep.append((title, txt))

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

    if keep and only_pk_sections:
        keep_sorted = sorted(keep, key=lambda x: _order_key(x[0]))
        return "\n\n".join([f"## {t}\n{txt}" for t, txt in keep_sorted])

    # fallback: return full text (may be huge)
    return "\n\n".join([f"## {t}\n{txt}" for t, txt in sections])
