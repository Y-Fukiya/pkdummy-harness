// Shiny runs in an iframe in the Shinylive export and directly in local R.
function viewerWindow(current) {
  let frame = current;
  try {
    while (true) {
      if (/\/samples\/(?:index\.html)?$/.test(frame.location.pathname)) return frame;
      if (frame === frame.parent) break;
      frame = frame.parent;
    }
  } catch {
    // The site may itself be embedded in a cross-origin page.
  }
  return current;
}

const viewerPage = viewerWindow(window);
const viewerUrl = new URL(viewerPage.location.href);
const language = viewerUrl.searchParams.get("lang") === "en" ? "en" : "ja";

function languageSwitchUrl() {
  const next = new URL(viewerUrl);
  next.searchParams.set("lang", language === "en" ? "ja" : "en");
  return next.pathname + next.search + next.hash;
}

$(document).on("shiny:connected", function () {
  const title = language === "en" ? "PK sample explorer" : "PKサンプルビューア";
  document.title = viewerPage.document.title = title + " | pkdummy-harness";
  document.documentElement.lang = language;
  viewerPage.document.documentElement.lang = language;
  Shiny.setInputValue("viewer_context", {
    language,
    docsBase: new URL("../", viewerUrl).pathname,
    switchUrl: languageSwitchUrl(),
    drug: viewerUrl.searchParams.get("drug") || "",
    tab: viewerUrl.searchParams.get("tab") || ""
  });
});

$(document).on("shiny:inputchanged", function (event) {
  const key = {drug: "drug", viewer_tab: "tab"}[event.name];
  if (!key || typeof event.value !== "string" || !event.value) return;
  viewerUrl.searchParams.set(key, event.value);
  viewerPage.history.replaceState(viewerPage.history.state, "", viewerUrl);
  const link = document.getElementById("viewer-language");
  if (link) link.href = languageSwitchUrl();
});
