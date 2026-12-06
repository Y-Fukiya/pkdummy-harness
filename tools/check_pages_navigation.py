"""Check the rendered handbook before uploading the GitHub Pages artifact."""

import argparse
import csv
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlsplit


CORE = (
    "", "guide/", "architecture/", "reference/", "dose-sources/",
    "dose-review/", "features/", "parameters/", "parameter-values/",
)


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.links = []
        self.anchors = []
        self.alternates = {}
        self.language_switches = {}
        self.ids = set()
        self.sample_drugs = []
        self.headings = 0
        self.lang = None
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "tr" and "data-sample-drug" in attrs:
            self.sample_drugs.append(attrs["data-sample-drug"])
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "h1":
            self.headings += 1
        href = attrs.get("href")
        if tag in ("a", "link") and href:
            self.links.append(href)
            lang = attrs.get("hreflang")
            if tag == "a":
                self.anchors.append(href)
                if lang:
                    self.language_switches[lang] = href
            elif lang and "alternate" in attrs.get("rel", "").split():
                self.alternates[lang] = href
        if tag in ("img", "script") and attrs.get("src"):
            self.links.append(attrs["src"])


def page_route(root: Path, path: Path) -> str:
    route = path.relative_to(root).as_posix()
    return route.removesuffix("index.html") if path.name == "index.html" else route


def check(root: Path, base_path: str) -> list[str]:
    prefix = "/" + base_path.strip("/") + "/" if base_path.strip("/") else "/"
    core = {lang + route for lang in ("", "en/") for route in CORE}
    read = lru_cache(maxsize=None)(Page)
    english_routes = {
        page_route(root, file) for file in root.rglob("*.html")
        if file.relative_to(root).parts[0] not in {"samples", "shinylive"}
        and (file.is_relative_to(root / "en") or read(file).lang == "en")
    }
    routes = core | english_routes
    errors = []
    for route in sorted(routes):
        source = root / (route + "index.html" if route in core or route.endswith("/") else route)
        if not source.is_file():
            errors.append(f"Missing page: {source}")
            continue
        page = read(source)
        base = prefix + route
        en = route.startswith("en/")
        lang = "en" if en or (route not in core and route in english_routes) else "ja"
        if page.lang != lang:
            errors.append(f"{source}: expected html lang={lang}, found {page.lang!r}")
        atlas = route in {"parameters/", "en/parameters/"}
        if atlas:
            if "root" not in page.ids:
                errors.append(f"{source}: missing React atlas mount")
        elif page.headings != 1:
            errors.append(f"{source}: expected one h1, found {page.headings}")

        if route in core:
            other_lang, pair = ("ja", route[3:]) if en else ("en", "en/" + route)
            expected = prefix + pair
            alternate = page.alternates.get(other_lang)
            if not alternate or urlsplit(urljoin(base, alternate)).path != expected:
                errors.append(f"{source}: missing {other_lang} alternate for {expected}")
            if not atlas:
                switch = page.language_switches.get(other_lang)
                if not switch or urlsplit(urljoin(base, switch)).path != expected:
                    errors.append(f"{source}: missing {other_lang} language switch to {expected}")

        if route in {"", "en/"}:
            destinations = {urlsplit(urljoin(base, href)).path for href in page.anchors}
            required = [base + name for name in ("features/", "dose-review/", "parameters/")]
            for target_path in required:
                if target_path not in destinations:
                    errors.append(f"{source}: missing link to {target_path}")

        if route in {"", "en/", "features/", "en/features/", "dose-review/", "en/dose-review/"}:
            viewers = [urlsplit(urljoin(base, href)) for href in page.anchors]
            viewer_queries = [parse_qs(url.query) for url in viewers if url.path == prefix + "samples/"]
            if not viewer_queries or any(query.get("lang", ["ja"]) != [lang] for query in viewer_queries):
                errors.append(f"{source}: missing or incorrect {lang} sample viewer link")

        if route in {"dose-review/", "en/dose-review/"}:
            audit = root / "parameters/DOSE_EVENT_AUDIT_20261202.csv"
            if audit.is_file():
                with audit.open(encoding="utf-8", newline="") as source_csv:
                    expected_drugs = sorted(row["drug"] for row in csv.DictReader(source_csv))
                if sorted(page.sample_drugs) != expected_drugs:
                    errors.append(f"{source}: viewer comparison table differs from the audited drug list")
            else:
                errors.append(f"Missing dose-event audit: {audit}")

        for href in page.links:
            target = urlsplit(urljoin(base, href))
            if target.netloc or target.scheme:
                if target.hostname != "y-fukiya.github.io" or not target.path.startswith(prefix):
                    continue
            if not target.path.startswith(prefix):
                errors.append(f"{source}: outside site base: {href}")
                continue
            path = root / unquote(target.path[len(prefix):])
            if path.is_dir():
                path = path / "index.html"
            if not path.is_file():
                errors.append(f"{source}: missing target: {href}")
            elif target.fragment and path.suffix == ".html":
                fragment = unquote(target.fragment)
                if page_route(root, path) in {"parameters/", "en/parameters/"} and (
                    fragment.startswith("drug=") or fragment == "about"
                ):
                    continue
                if fragment not in read(path).ids:
                    errors.append(f"{source}: missing anchor: {href}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("base_path")
    args = parser.parse_args()
    issues = check(args.root, args.base_path)
    if issues:
        raise SystemExit("\n".join(issues))
    print("Handbook navigation: OK")
