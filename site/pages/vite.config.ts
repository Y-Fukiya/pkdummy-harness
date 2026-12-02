import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

export default defineConfig({
  root: fileURLToPath(new URL("./", import.meta.url)),
  base: "/pkdummy-harness/",
  plugins: [react()],
  css: {
    postcss: fileURLToPath(new URL("../", import.meta.url)),
  },
  build: {
    outDir: fileURLToPath(new URL("../../docs/", import.meta.url)),
    emptyOutDir: false,
    assetsDir: "parameters/atlas-assets",
    rolldownOptions: {
      input: [
        fileURLToPath(new URL("./parameters/index.html", import.meta.url)),
        fileURLToPath(new URL("./en/parameters/index.html", import.meta.url)),
      ],
    },
  },
});
