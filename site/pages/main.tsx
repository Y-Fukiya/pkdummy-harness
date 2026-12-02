import { createRoot } from "react-dom/client";
import Home from "../app/page";
import "../app/globals.css";

const language = document.documentElement.lang === "en" ? "en" : "ja";
const url = new URL(window.location.href);
const requested = url.searchParams.get("lang");
url.searchParams.delete("lang");
if ((requested === "en" || requested === "ja") && requested !== language) {
  url.pathname = `/pkdummy-harness/${requested === "en" ? "en/" : ""}parameters/`;
  window.location.replace(url);
} else {
  if (requested !== null) window.history.replaceState(window.history.state, "", url);
  createRoot(document.getElementById("root")!).render(<Home language={language} />);
}
