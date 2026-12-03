#!/usr/bin/env Rscript
# Run after Jekyll: keep the documentation homepage and put the app in samples/.
args <- commandArgs(trailingOnly = TRUE)
destination <- if (length(args)) args[[1]] else "build/pages"
if (!requireNamespace("shinylive", quietly = TRUE)) stop("Install shinylive first: install.packages('shinylive')")
if (!file.exists("shiny/samples/data/manifest.json")) stop("Build the sample bundle first.")
shinylive::export(
  "shiny/samples", destination, subdir = "samples",
  # shiny and jsonlite are already included in this pinned webR asset bundle.
  wasm_packages = FALSE,
  assets_version = "0.10.12",
  template_params = list(title = "PK sample explorer | pkdummy-harness")
)
# Verify that the app the browser receives contains each reviewed source byte.
app <- jsonlite::fromJSON(file.path(destination, "samples", "app.json"))
source_dir <- "shiny/samples"
files <- list.files(source_dir, recursive = TRUE)
stopifnot(!anyDuplicated(app$name), setequal(files, app$name))
for (i in seq_len(nrow(app))) {
  path <- file.path(source_dir, app$name[[i]])
  expected <- readBin(path, "raw", n = file.size(path))
  if (!identical(charToRaw(enc2utf8(app$content[[i]])), expected)) {
    stop("Export differs from the source file: ", app$name[[i]])
  }
}
stopifnot(all(file.exists(file.path(destination, c(
  "samples/index.html", "shinylive-sw.js", "shinylive/load-shinylive-sw.js", "shinylive/shinylive.js"
)))))
