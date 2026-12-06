import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { runInNewContext } from "node:vm";

const script = readFileSync(new URL("../../shiny/samples/viewer-navigation.js", import.meta.url), "utf8");

// Model the Shinylive wrapper and the same-origin, service-worker-backed Shiny iframe.
function openViewer(href, embedded = true) {
  const events = {};
  const link = {};
  let context;
  const appDocument = {documentElement: {}, getElementById: () => link};
  const page = {location: new URL(href), document: {documentElement: {}}};
  page.parent = page;
  page.history = {replaceState: (_state, _title, url) => { page.location = new URL(url); }};
  const app = embedded ? {location: new URL("/__app__/xyz/", href), parent: page} : page;
  runInNewContext(script, {
    window: app, document: appDocument, URL,
    $: () => ({on: (name, callback) => { events[name] = callback; }}),
    Shiny: {setInputValue: (key, value) => {
      assert.equal(key, "viewer_context");
      context = value;
    }}
  });
  events["shiny:connected"]();
  return {context, appDocument, page, link, select: (name, value) => events["shiny:inputchanged"]({name, value})};
}

test("English deep link uses the Pages base and keeps the selection across languages", () => {
  const {context, page, link, select, appDocument} = openViewer(
    "https://example.org/team/pkdummy-harness/samples/index.html?lang=en&drug=cda1&tab=validation"
  );
  assert.equal(context.language, "en");
  assert.equal(context.docsBase, "/team/pkdummy-harness/");
  assert.equal(context.drug, "cda1");
  assert.equal(context.tab, "validation");
  assert.equal(appDocument.documentElement.lang, "en");
  assert.equal(page.document.documentElement.lang, "en");
  assert.match(page.document.title, /PK sample explorer/);
  select("drug", "omeprazole");
  select("viewer_tab", "settings");
  const switched = openViewer(new URL(link.href, page.location)).context;
  assert.equal(page.location.searchParams.get("lang"), "en");
  assert.equal(switched.language, "ja");
  assert.equal(switched.drug, "omeprazole");
  assert.equal(switched.tab, "settings");
});

test("Japanese default and standalone R app use the same language contract", () => {
  for (const [href, embedded] of [["https://example.org/samples/", true], ["http://localhost:8080/", false]]) {
    const {context, page} = openViewer(href, embedded);
    assert.match(page.document.title, /PKサンプルビューア/);
    assert.equal(context.language, "ja");
    assert.equal(context.docsBase, "/");
    assert.equal(new URL(context.switchUrl, href).searchParams.get("lang"), "en");
  }
});
