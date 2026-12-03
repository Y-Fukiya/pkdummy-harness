"""Render the Mermaid blocks emitted by Jekyll into standalone Pages assets."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
from html import escape, unescape
from pathlib import Path
from xml.etree import ElementTree

BLOCK = re.compile(r'<pre\b[^>]*>\s*<code class="language-mermaid">(.*?)</code>\s*</pre>', re.DOTALL)
FENCE = re.compile(r"^ {0,3}(?:`{3,}|~{3,})mermaid[ \t]*$", re.MULTILINE)


def render_svg(source: str, work: Path, assets: Path, cli: str) -> tuple[Path, int, int]:
    definition = work / "chart.mmd"
    output = work / "chart.svg"
    definition.write_text(source, encoding="utf-8")
    subprocess.run([
        cli, "-i", str(definition), "-o", str(output), "-c", str(work / "mermaid.json"),
        "-p", str(work / "browser.json"), "-b", "white", "-q",
    ], check=True)
    data = output.read_bytes()
    svg = ElementTree.fromstring(data)
    if svg.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Mermaid did not produce an SVG")
    _, _, width, height = map(float, svg.attrib["viewBox"].split())
    if not (width > 0 and height > 0):
        raise ValueError("Mermaid produced an empty diagram")
    name = hashlib.sha256(data).hexdigest()[:16] + ".svg"
    path = assets / name
    path.write_bytes(data)
    return path, math.ceil(width), math.ceil(height)


def render_site(site: Path, docs: Path, cli: str, chrome: str) -> None:
    expected = sum(len(FENCE.findall(p.read_text(encoding="utf-8"))) for p in docs.rglob("*.md"))
    assets = site / "assets" / "workflow-charts"
    assets.mkdir(parents=True, exist_ok=True)
    cache = {}
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "mermaid.json").write_text(json.dumps({
            "theme": "neutral", "htmlLabels": False, "flowchart": {"htmlLabels": False, "useMaxWidth": False},
            "fontFamily": "Arial, Noto Sans CJK JP, sans-serif", "deterministicIds": True,
        }))
        (work / "browser.json").write_text(json.dumps({"executablePath": chrome, "args": ["--no-sandbox"]}))
        for page in sorted(site.rglob("*.html")):
            original = page.read_text(encoding="utf-8")
            if "language-mermaid" not in original:
                continue
            english = '<html lang="en">' in original
            zoom = "Open full-size diagram" if english else "図を原寸で開く"
            alt = "Workflow diagram" if english else "ワークフロー図"

            def figure(match: re.Match) -> str:
                source = unescape(match[1]).strip()
                if source not in cache:
                    try:
                        cache[source] = render_svg(source, work, assets, cli)
                    except (subprocess.CalledProcessError, ValueError) as exc:
                        raise RuntimeError(f"Could not render diagram in {page}: {source[:120]}") from exc
                path, width, height = cache[source]
                url = escape(os.path.relpath(path, page.parent), quote=True)
                title = re.search(r"^\s*accTitle:\s*(.+)$", source, re.MULTILINE)
                label = escape(title[1].strip() if title else alt, quote=True)
                return (
                    f'<figure class="workflow-chart"><div role="region" aria-label="{label}" tabindex="0">'
                    f'<img src="{url}" alt="{label}" width="{width}" height="{height}" '
                    f'style="min-width:{math.ceil(width * 0.85)}px"></div>'
                    f'<figcaption><a href="{url}">{zoom}</a></figcaption></figure>'
                )

            result, blocks = BLOCK.subn(figure, original)
            if 'class="language-mermaid"' in result:
                raise ValueError(f"Unrendered Mermaid block in {page}")
            count += blocks
            page.write_text(result, encoding="utf-8")
    if not expected or count != expected:
        raise ValueError(f"Rendered {count} of {expected} Mermaid blocks")
    print(f"Rendered {count} Mermaid blocks as {len(cache)} unique SVGs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("docs", type=Path)
    parser.add_argument("--cli", default="mmdc")
    parser.add_argument("--chrome", required=True)
    args = parser.parse_args()
    render_site(args.site, args.docs, args.cli, args.chrome)
