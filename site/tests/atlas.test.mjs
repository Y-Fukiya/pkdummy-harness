import assert from "node:assert/strict";
import { readFile, stat } from "node:fs/promises";
import test from "node:test";
import { fileURLToPath } from "node:url";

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

test("both atlas languages distinguish administration routes and the shared absorption assumption", async () => {
  const { createServer } = await import("vite");
  const { createElement } = await import("react");
  const { renderToStaticMarkup } = await import("react-dom/server");
  const server = await createServer({
    root: fileURLToPath(new URL("../", import.meta.url)),
    configFile: false,
    server: { middlewareMode: true, ws: false, watch: null },
    oxc: { jsx: { runtime: "automatic" } },
  });
  try {
    const { default: Home } = await server.ssrLoadModule("/app/page.tsx");
    for (const [language, bolus, infusion, shared] of [
      ["ja", "静注ボーラス", "静脈内点滴", "25剤"],
      ["en", "IV bolus", "IV infusion", "25 fixtures"],
    ]) {
      const html = renderToStaticMarkup(createElement(Home, { language }));
      const badges = [...html.matchAll(/<span class="route-badge">([^<]+)<\/span>/g)].map(match => match[1]);
      assert.equal(badges.filter(route => route === bolus).length, 2);
      assert.equal(badges.filter(route => route === infusion).length, 10);
      for (const text of [shared, "KA = 1.2", "ALAG1 = 0.5", "flip-flop", ">65.568<"]) {
        assert.ok(html.includes(text), `Missing ${text} in ${language} atlas`);
      }
    }
  } finally {
    await server.close();
  }
});
