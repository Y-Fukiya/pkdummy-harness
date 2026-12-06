"""NCBI Entrez E-utilities helpers for PubMed/PMC."""

from __future__ import annotations

from collections.abc import Iterator
from typing import List
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

import requests

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

_BLOCK_TAGS = {"abstract", "caption", "list-item", "p", "sec", "td", "th", "title", "tr"}


def _text_from_xml_element(element: ET.Element) -> str:
    def fragments(node: ET.Element) -> Iterator[str]:
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"ref-list", "ref"}:
            return
        is_block = tag in _BLOCK_TAGS
        if is_block:
            yield "\n"
        if node.text:
            yield node.text
        for child in node:
            yield from fragments(child)
            if child.tail:
                yield child.tail
        if is_block:
            yield "\n"

    return "\n".join(line.strip() for line in "".join(fragments(element)).splitlines() if line.strip())


def esearch(db: str, term: str, retmax: int = 20) -> List[str]:
    params = {"db": db, "term": term, "retmax": str(retmax), "retmode": "xml"}
    url = f"{EUTILS_BASE}/esearch.fcgi?{urlencode(params)}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    return [id_el.text for id_el in root.findall(".//Id") if id_el.text]

def elink_pubmed_to_pmc(pmids: List[str]) -> List[str]:
    if not pmids:
        return []
    params = {"dbfrom": "pubmed", "db": "pmc", "linkname": "pubmed_pmc", "id": ",".join(pmids), "retmode": "xml"}
    url = f"{EUTILS_BASE}/elink.fcgi?{urlencode(params)}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    pmcids = []
    for linkset in root.findall(".//LinkSetDb"):
        for id_el in linkset.findall(".//Link/Id"):
            if id_el.text:
                pmcids.append(id_el.text)
    # Deduplicate
    return sorted(set(pmcids), key=lambda x: int(x) if x.isdigit() else x)

def efetch_pubmed_abstract(pmid: str) -> str:
    params = {"db": "pubmed", "id": pmid, "retmode": "xml"}
    url = f"{EUTILS_BASE}/efetch.fcgi?{urlencode(params)}"
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    parts = [_text_from_xml_element(ab) for ab in root.findall(".//AbstractText")]
    return "\n".join(part for part in parts if part)

def efetch_pmc_fulltext_xml(pmcid: str) -> str:
    # pmcid here is numeric id in PMC (not including 'PMC')
    params = {"db": "pmc", "id": pmcid, "rettype": "full", "retmode": "xml"}
    url = f"{EUTILS_BASE}/efetch.fcgi?{urlencode(params)}"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.text

def strip_xml_to_text(xml_text: str) -> str:
    """Read the primary PMC article's abstract and body as text."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return ""
    articles = [root] if root.tag.rsplit("}", 1)[-1] == "article" else root.findall("./{*}article")
    if len(articles) != 1:
        return ""
    article = articles[0]
    sections = article.findall("./{*}front/{*}article-meta/{*}abstract") + article.findall("./{*}body")
    return "\n".join(text for section in sections if (text := _text_from_xml_element(section)))
