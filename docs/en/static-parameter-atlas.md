---
layout: page
title: "Build the static drug atlas"
lang: en
lang_pair: /STATIC_PARAMETER_ATLAS.html
permalink: /en/static-parameter-atlas/
---

# Build the static drug atlas

The React atlas supports search, route filters, drug details and source inspection in the browser. A detail link preserves the drug slug in the URL fragment, for example `#drug=dapagliflozin`. [Open the atlas]({{ '/en/parameters/' | relative_url }}).

```bash
cd site
npm ci
npm run build:pages
```

Use the Node version in `site/package.json`. Run `npm run dev`, then open `/pkdummy-harness/parameters/` (Japanese) or `/pkdummy-harness/en/parameters/` (English) on the server shown in your terminal. After a build, `npm start` previews the output at the same paths.

Pages runs `npm test` to build the atlas and verify that both HTML entry points reference the bundled JavaScript and CSS. Following edits to drug YAML, run `python3 tools/build_docs_site.py` at the repository root to regenerate `site/app/drugs.json`. Review inputs, provenance, parameter basis and assessment before building. Missing scientific inputs remain missing.

The project keeps the Japanese translations of hold reasons, corrections and limitations in `docs/fixture-context-i18n.yml`. Each English source string must match the drug YAML exactly. The build checks coverage, order, limitation codes and blank text. Update the translation when changing its source. The underlying scientific fields remain independently auditable.

The October 2026 audit is read from `docs/research/2026-10-02-all-drug-audit/all-drug-audit.json` when building the site. A source-review decision describes different evidence from a numeric fixture test. The [felodipine review]({{ '/en/felodipine-label-review/' | relative_url }}) illustrates the distinction. Use the [parameter table]({{ '/en/parameter-values/' | relative_url }}) for cross-drug comparison and CSV downloads.
