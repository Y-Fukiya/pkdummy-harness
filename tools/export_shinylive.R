#!/usr/bin/env Rscript
# Run after Jekyll: keep the documentation homepage and put the app in samples/.
prepare_download_payload <- function(path, source_dir) {
  app <- jsonlite::fromJSON(path)
  files <- list.files(source_dir, recursive = TRUE)
  stopifnot(!anyDuplicated(app$name), setequal(files, app$name))

  # webR writes a Shinylive text entry with writeLines(), which appends an LF.
  # Store verbatim downloads as binary entries so webR uses writeBin().
  downloads <- grepl("^data/[^/]+/(samples[.]csv|profiles[.]csv|metadata[.]json)$", app$name)
  convert <- downloads & app$type == "text"
  app$content[convert] <- vapply(app$content[convert], function(content) {
    jsonlite::base64_enc(charToRaw(enc2utf8(content)))
  }, character(1), USE.NAMES = FALSE)
  app$type[convert] <- "binary"

  staged <- tempfile(tmpdir = dirname(path))
  on.exit(unlink(staged))
  jsonlite::write_json(app, staged, auto_unbox = TRUE)
  checked <- jsonlite::fromJSON(staged)
  stopifnot(identical(app$name, checked$name), all(checked$type[downloads] == "binary"))
  # Browser atob() permits only these ASCII whitespace characters in Base64.
  compact_base64 <- function(value) gsub("[ \t\n\f\r]", "", value)
  for (i in seq_len(nrow(checked))) {
    source <- file.path(source_dir, checked$name[[i]])
    expected <- readBin(source, "raw", n = file.size(source))
    content <- checked$content[[i]]
    matches_source <- switch(checked$type[[i]],
      text = identical(charToRaw(enc2utf8(content)), expected),
      binary = identical(compact_base64(content), compact_base64(jsonlite::base64_enc(expected))),
      stop("Unknown Shinylive file type: ", checked$type[[i]])
    )
    if (!matches_source) stop("Export differs from the source file: ", checked$name[[i]])
  }
  if (!file.rename(staged, path)) stop("Could not replace the verified app payload: ", path)
}

if (sys.nframe() == 0L) {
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
  prepare_download_payload(file.path(destination, "samples", "app.json"), "shiny/samples")
  stopifnot(all(file.exists(file.path(destination, c(
    "samples/index.html", "shinylive-sw.js", "shinylive/load-shinylive-sw.js", "shinylive/shinylive.js"
  )))))
}
