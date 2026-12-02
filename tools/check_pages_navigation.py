"""Check the rendered handbook before uploading the GitHub Pages artifact."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.links = []
        self.ids = set()
        self.headings = 0
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.headings += 1
        if tag in ("a", "link") and attrs.get("href"):
            self.links.append(attrs["href"])


def check(root: Path, base_path: str) -> list[str]:
    prefix = "/" + base_path.strip("/") + "/" if base_path.strip("/") else "/"
    errors = []
    for route in ("", "guide/", "architecture/", "reference/", "dose-sources/", "dose-review/"):
        source = root / route / "index.html"
        if not source.is_file():
            errors.append(f"Missing page: {source}")
            continue
        page = Page(source)
        if page.headings != 1:
            errors.append(f"{source}: expected one h1, found {page.headings}")
        for href in page.links:
            target = urlsplit(urljoin(prefix + route, href))
            if target.scheme or target.netloc:
                continue
            if not target.path.startswith(prefix):
                errors.append(f"{source}: outside site base: {href}")
                continue
            path = root / unquote(target.path[len(prefix):])
            if path.is_dir():
                path = path / "index.html"
            if not path.is_file():
                errors.append(f"{source}: missing target: {href}")
            elif target.fragment and unquote(target.fragment) not in Page(path).ids:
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
