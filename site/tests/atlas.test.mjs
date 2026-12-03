import assert from "node:assert/strict";
import { readFile, stat } from "node:fs/promises";
import test from "node:test";

const output = new URL("../../docs/", import.meta.url);
const base = "/pkdummy-harness/";

for (const [language, route] of [["ja", "parameters/"], ["en", "en/parameters/"]]) {
  test(`built ${language} atlas loads its client and stylesheet`, async () => {
    const html = await readFile(new URL(route + "index.html", output), "utf8");
    assert.ok(html.includes(`<html lang="${language}">`));
    assert.ok(html.includes('<div id="root"></div>'));

    for (const asset of [
      html.match(/<script\b[^>]*\bsrc="([^"]+\.js)"/)?.[1],
      html.match(/<link\b[^>]*\bhref="([^"]+\.css)"/)?.[1],
    ]) {
      assert.ok(asset?.startsWith(base + "parameters/atlas-assets/"));
      const path = new URL(asset.slice(base.length), output);
      assert.ok((await stat(path)).size > 0);
    }
  });
}
