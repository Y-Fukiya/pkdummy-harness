#!/usr/bin/env Rscript

args <- commandArgs(trailingOnly = TRUE)

script_path <- function() {
  all_args <- commandArgs(trailingOnly = FALSE)
  file_arg <- all_args[grepl("^--file=", all_args)]
  if (length(file_arg) == 0) {
    return(file.path("tools", "render_pk_fixture_quarto.R"))
  }
  gsub("~+~", " ", sub("^--file=", "", file_arg[[1]]), fixed = TRUE)
}

repo_root <- function() {
  normalizePath(file.path(dirname(normalizePath(script_path(), mustWork = TRUE)), ".."), mustWork = TRUE)
}

source(file.path(repo_root(), "tools", "report_artifacts.R"), local = TRUE)

parse_args <- function(args) {
  out <- list(
    analysis_dir = NULL,
    adpc = NULL,
    out_dir = NULL,
    title = "PK Fixture Report",
    template = NULL,
    reference_doc = NULL,
    render = TRUE
  )
  i <- 1
  while (i <= length(args)) {
    key <- args[[i]]
    if (key %in% c("--analysis-dir", "--adpc", "--out-dir", "--title", "--template", "--reference-doc")) {
      if (i == length(args)) {
        stop(paste("Missing value for", key), call. = FALSE)
      }
      value <- args[[i + 1]]
      if (key == "--analysis-dir") out$analysis_dir <- value
      if (key == "--adpc") out$adpc <- value
      if (key == "--out-dir") out$out_dir <- value
      if (key == "--title") out$title <- value
      if (key == "--template") out$template <- value
      if (key == "--reference-doc") out$reference_doc <- value
      i <- i + 2
    } else if (key == "--no-render") {
      out$render <- FALSE
      i <- i + 1
    } else if (key %in% c("-h", "--help")) {
      cat(paste(
        "Usage:",
        "  Rscript tools/render_pk_fixture_quarto.R --analysis-dir <analysis_inputs> --out-dir <report_dir> [--title <title>]",
        "  Rscript tools/render_pk_fixture_quarto.R --adpc <ADPC.csv> --out-dir <report_dir> [--title <title>]",
        "",
        "Options:",
        "  --template <qmd>          Use a custom Quarto template with placeholders.",
        "  --reference-doc <docx>    Use a Word reference document for docx styles.",
        "  --no-render               Prepare REPORT.md, PNGs, CSVs, and QMD without rendering docx.",
        "",
        "Outputs:",
        "  pk_fixture_report.qmd",
        "  pk_fixture_report.docx    (unless --no-render is used)",
        "  QUARTO_REPORT_MANIFEST.yml",
        "  plus the lightweight REPORT.md, CSV summaries, and plot PNGs",
        sep = "\n"
      ))
      quit(status = 0)
    } else {
      stop(paste("Unknown argument:", key), call. = FALSE)
    }
  }
  out
}

read_text <- function(path) {
  paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
}

write_text <- function(path, text) {
  writeLines(strsplit(text, "\n", fixed = TRUE)[[1]], path, useBytes = TRUE)
}

strip_first_markdown_h1 <- function(text) {
  lines <- strsplit(text, "\n", fixed = TRUE)[[1]]
  if (length(lines) > 0 && grepl("^# ", lines[[1]])) {
    lines <- lines[-1]
    if (length(lines) > 0 && trimws(lines[[1]]) == "") {
      lines <- lines[-1]
    }
  }
  paste(lines, collapse = "\n")
}

read_quarto_metadata <- function(text) {
  if (!requireNamespace("yaml", quietly = TRUE)) {
    stop("Reading a custom Quarto template requires the R package yaml.", call. = FALSE)
  }
  # Quarto treats true/false as booleans and keeps !expr tags as source text.
  boolean <- function(value) {
    if (tolower(value) %in% c("true", "false")) tolower(value) == "true" else value
  }
  yaml::yaml.load(text, eval.expr = FALSE, handlers = list(
    "bool#yes" = boolean, "bool#no" = boolean, seq = identity,
    expr = function(x) structure(x, class = "quarto_expr")
  ))
}

is_quarto_path <- function(path) {
  is.character(path) && length(path) == 1L && !is.na(path) && nzchar(trimws(path)) &&
    !inherits(path, "quarto_expr")
}

is_absolute_path <- function(path) {
  startsWith(path, "/") || startsWith(path, "\\") || grepl("^[A-Za-z]:", path)
}

word_references <- function(metadata) {
  key <- "reference-doc"
  format <- metadata[["format"]]
  word <- if (is.list(format)) format[["docx"]]
  refs <- list()
  if (key %in% names(metadata)) refs["global"] <- metadata[key]
  if (key %in% names(word)) refs["docx"] <- word[key]
  refs
}

word_reference <- function(refs) {
  if (is.null(refs[["docx"]])) refs[["global"]] else refs[["docx"]]
}

resolve_word_reference <- function(declared, directories, required = TRUE) {
  if (is.null(declared)) return(NULL)
  if (!is_quarto_path(declared)) {
    if (!required) return(NULL)
    stop("The Word reference in the custom Quarto template must be a file path.", call. = FALSE)
  }
  path <- path.expand(declared)
  candidates <- if (is_absolute_path(path)) path else file.path(directories, path)
  reference <- candidates[file.exists(candidates) & !dir.exists(candidates)][1L]
  if (is.na(reference)) {
    if (!required) return(NULL)
    stop(paste("Word reference file not found:", declared), call. = FALSE)
  }
  normalizePath(reference, winslash = "/", mustWork = TRUE)
}

prepare_template <- function(opts, custom_template) {
  template <- gsub("{{TITLE_YAML}}", yaml_quote(opts$title), read_text(opts$template), fixed = TRUE)
  reference <- opts$reference_doc
  if (!custom_template) {
    option <- if (is.null(reference)) "" else paste0("    reference-doc: ", yaml_quote(reference))
    return(list(text = gsub("{{REFERENCE_DOC_OPTION}}", option, template, fixed = TRUE), reference_doc = reference))
  }

  template <- gsub("{{REFERENCE_DOC_OPTION}}", "", template, fixed = TRUE)
  lines <- strsplit(template, "\n", fixed = TRUE)[[1L]]
  first <- which(nzchar(trimws(sub("^\ufeff", "", lines))))[1L]
  last <- which(seq_along(lines) > first & grepl("^(---|\\.\\.\\.)[ \t]*$", lines))[1L]
  has_header <- !is.na(last) && trimws(sub("^\ufeff", "", lines[[first]])) == "---" &&
    last > first + 1L && nzchar(trimws(lines[[first + 1L]]))
  metadata <- list()
  if (has_header) {
    metadata <- read_quarto_metadata(paste(lines[seq.int(first + 1L, last - 1L)], collapse = "\n"))
    if (!is.list(metadata) || is.null(names(metadata))) {
      stop("The custom Quarto template must have a YAML mapping as its front matter.", call. = FALSE)
    }
  }

  # Quarto reads metadata-file followed by metadata-files, relative to the QMD.
  single <- metadata[["metadata-file"]]
  multiple <- metadata[["metadata-files"]]
  if (!is.list(multiple) || !is.null(names(multiple))) multiple <- list()
  relative_include <- function(path) is_quarto_path(path) && !is_absolute_path(path)
  includes <- Filter(relative_include, c(list(single), multiple))
  include_files <- file.path(opts$out_dir, unlist(includes, use.names = FALSE))
  include_files <- include_files[file_test("-f", include_files)]
  included <- list()
  for (path in include_files) {
    config <- read_quarto_metadata(read_text(path))
    if (is.list(config)) {
      keys <- intersect(c("format", "reference-doc"), names(config))
      included <- utils::modifyList(included, config[keys], keep.null = TRUE)
    }
  }

  declared <- word_reference(word_references(metadata))
  rewrite_reference <- !is.null(reference)
  if (is.null(reference)) {
    reference <- resolve_word_reference(declared, c(opts$out_dir, dirname(opts$template)))
    rewrite_reference <- !identical(declared, reference)
  }

  if (rewrite_reference) {
    format <- metadata[["format"]]
    if (is.list(format) && is.list(format[["docx"]])) {
      metadata[["format"]][["docx"]][["reference-doc"]] <- reference
    } else {
      metadata[["reference-doc"]] <- reference
    }
  }
  # Native Quarto can take a different reference from the includes when the
  # published document is rendered manually without the wrapper's CLI override.
  published <- utils::modifyList(word_references(metadata), word_references(included), keep.null = TRUE)
  published_reference <- resolve_word_reference(word_reference(published), opts$out_dir, required = FALSE)
  if (is.null(reference)) reference <- published_reference

  render_template <- function(config) {
    body <- if (has_header) lines[seq_along(lines) > last] else c("", lines)
    header <- if (has_header) {
      yaml::as.yaml(config, precision = 17L, handlers = list(
        logical = function(x) structure(tolower(as.character(x)), class = "verbatim"),
        quarto_expr = function(x) structure(unclass(x), tag = "!expr")
      ))
    } else {
      paste0("reference-doc: ", yaml_quote(reference))
    }
    paste(c("---", sub("\n$", "", header), "---", body), collapse = "\n")
  }
  published_text <- if (rewrite_reference) render_template(metadata) else template
  staged_text <- NULL
  if (opts$render && length(include_files)) {
    # The staging directory is a child of the final QMD's directory.
    rebase <- function(path) if (relative_include(path)) file.path("..", path) else path
    if (!is.null(single)) metadata[["metadata-file"]] <- rebase(single)
    if (length(multiple)) metadata[["metadata-files"]] <- lapply(multiple, rebase)
    staged_text <- render_template(metadata)
  }
  list(text = published_text, staged_text = staged_text, reference_doc = reference,
       inputs = unique(c(include_files, published_reference)))
}

run_system <- function(cmd, args, log_path = NULL, cwd = NULL) {
  old_wd <- NULL
  if (!is.null(cwd)) {
    old_wd <- getwd()
    setwd(cwd)
    on.exit(setwd(old_wd), add = TRUE)
  }
  quoted_args <- vapply(args, shQuote, character(1), USE.NAMES = FALSE)
  output <- system2(cmd, quoted_args, stdout = TRUE, stderr = TRUE)
  status <- attr(output, "status")
  if (is.null(status)) status <- 0
  if (!is.null(log_path)) {
    writeLines(output, log_path, useBytes = TRUE)
  }
  list(status = status, output = output)
}

write_manifest <- function(path, opts, outputs, render_status, digests) {
  lines <- c(
    "purpose: pk_fixture_quarto_docx_report",
    "status: OK",
    paste0("created_at: ", format(Sys.time(), "%Y-%m-%dT%H:%M:%S%z")),
    paste0("title: ", yaml_quote(opts$title)),
    "inputs:",
    paste0("  adpc_csv: ", yaml_quote(outputs$adpc)),
    paste0("  template_qmd: ", yaml_quote(outputs$template)),
    paste0("  reference_doc: ", if (is.null(outputs$reference_doc)) "null" else yaml_quote(outputs$reference_doc)),
    "outputs:",
    paste0("  qmd: ", yaml_quote(outputs$qmd)),
    paste0("  docx: ", if (is.null(outputs$docx)) "null" else yaml_quote(outputs$docx)),
    paste0("  markdown_report: ", yaml_quote(outputs$markdown_report)),
    paste0("  lightweight_manifest: ", yaml_quote(outputs$lightweight_manifest)),
    paste0("  quarto_render_log: ", if (is.null(outputs$render_log)) "null" else yaml_quote(outputs$render_log)),
    digests,
    "render:",
    paste0("  docx_rendered: ", tolower(as.character(render_status$docx_rendered))),
    paste0("  quarto_status: ", if (is.null(render_status$quarto_status)) "null" else render_status$quarto_status),
    "safeguards:",
    "  - Quarto DOCX is an optional presentation artifact.",
    "  - Lightweight REPORT.md, CSV summaries, and PNG plots remain the primary reproducible report artifacts.",
    "  - This is not a clinical pharmacology validation report or submission-ready ADaM output."
  )
  writeLines(lines, path, useBytes = TRUE)
}

main <- function() {
  opts <- parse_args(args)
  root <- repo_root()
  if (is.null(opts$out_dir)) {
    stop("Provide --out-dir.", call. = FALSE)
  }
  if (is.null(opts$adpc)) {
    if (is.null(opts$analysis_dir)) {
      stop("Provide either --adpc or --analysis-dir.", call. = FALSE)
    }
    opts$adpc <- file.path(opts$analysis_dir, "ADPC.csv")
  }
  opts$adpc <- normalizePath(opts$adpc, mustWork = TRUE)
  dir.create(opts$out_dir, recursive = TRUE, showWarnings = FALSE)
  opts$out_dir <- normalizePath(opts$out_dir, mustWork = TRUE)

  custom_template <- !is.null(opts$template)
  if (!custom_template) {
    opts$template <- file.path(root, "templates", "pk_fixture_report.qmd")
  }
  opts$template <- normalizePath(opts$template, mustWork = TRUE)
  if (!is.null(opts$reference_doc)) {
    opts$reference_doc <- normalizePath(opts$reference_doc, winslash = "/", mustWork = TRUE)
  }
  template <- prepare_template(opts, custom_template)
  opts$reference_doc <- template$reference_doc

  stage <- report_stage(opts$out_dir)
  on.exit(unlink(stage, recursive = TRUE, expand = FALSE), add = TRUE)
  report_script <- file.path(root, "tools", "report_pk_fixture.R")
  rscript <- file.path(R.home("bin"), "Rscript")
  report_run <- run_system(
    rscript,
    c(report_script, "--adpc", opts$adpc, "--out-dir", stage, "--title", opts$title)
  )
  if (report_run$status != 0) {
    stop(paste(c("Lightweight report generation failed:", report_run$output), collapse = "\n"), call. = FALSE)
  }

  markdown_report <- file.path(stage, "REPORT.md")
  markdown_body <- strip_first_markdown_h1(read_text(markdown_report))
  qmd_path <- file.path(stage, "pk_fixture_report.qmd")
  docx_path <- file.path(stage, "pk_fixture_report.docx")
  manifest_path <- file.path(stage, "QUARTO_REPORT_MANIFEST.yml")
  render_log_path <- file.path(stage, "quarto_render.log")

  qmd_text <- gsub("{{REPORT_BODY}}", markdown_body, template$text, fixed = TRUE)
  staged_text <- if (is.null(template$staged_text)) qmd_text else
    gsub("{{REPORT_BODY}}", markdown_body, template$staged_text, fixed = TRUE)
  write_text(qmd_path, staged_text)

  docx_rendered <- FALSE
  quarto_status <- NULL
  if (opts$render) {
    quarto <- Sys.which("quarto")
    if (quarto == "") {
      stop("Quarto CLI is required for DOCX rendering. Use --no-render to generate only the QMD.", call. = FALSE)
    }
    render_args <- c("render", "pk_fixture_report.qmd", "--to", "docx", "--output", "pk_fixture_report.docx")
    if (custom_template) {
      # A custom template can reference images beside the final report.
      render_args <- c(render_args, "--resource-path", paste(".", opts$out_dir, sep = .Platform$path.sep))
    }
    if (!is.null(template$staged_text) && !is.null(opts$reference_doc)) {
      render_args <- c(render_args, "--reference-doc", opts$reference_doc)
    }
    render_run <- run_system(
      quarto,
      render_args,
      log_path = render_log_path,
      cwd = stage
    )
    quarto_status <- render_run$status
    if (render_run$status != 0) {
      stop(paste(c("Quarto DOCX render failed:", render_run$output), collapse = "\n"), call. = FALSE)
    }
    docx_rendered <- file.exists(docx_path)
    if (!docx_rendered) {
      stop("Quarto reported success but pk_fixture_report.docx was not created.", call. = FALSE)
    }
    if (!is.null(template$staged_text)) write_text(qmd_path, qmd_text)
  }

  # The lightweight CLI ran in staging. Its output paths must resolve after publication.
  lightweight_manifest <- file.path(stage, "REPORT_MANIFEST.yml")
  lines <- readLines(lightweight_manifest, encoding = "UTF-8")
  output_lines <- (match("outputs:", lines) + 1L):(match("counts:", lines) - 1L)
  quoted_prefix <- function(path) {
    quoted <- yaml_quote(paste0(path, "/"))
    substr(quoted, 1L, nchar(quoted) - 1L)
  }
  lines[output_lines] <- gsub(quoted_prefix(stage), quoted_prefix(opts$out_dir), lines[output_lines], fixed = TRUE)
  writeLines(lines, lightweight_manifest, useBytes = TRUE)

  files <- list(
    qmd = qmd_path,
    docx = if (docx_rendered) docx_path else NULL,
    markdown_report = markdown_report,
    lightweight_manifest = lightweight_manifest,
    render_log = if (docx_rendered) render_log_path else NULL
  )
  outputs <- c(list(adpc = opts$adpc, template = opts$template, reference_doc = opts$reference_doc),
               report_paths(files, opts$out_dir))
  render_status <- list(docx_rendered = docx_rendered, quarto_status = quarto_status)
  optional <- c(docx = basename(docx_path), quarto_render_log = basename(render_log_path))
  digests <- output_digest_lines(stage, if (docx_rendered) optional)
  write_manifest(manifest_path, opts, outputs, render_status, digests)
  generated <- c("subject_numeric_summary.csv", "subject_categorical_summary.csv", "concentration_summary.csv",
                 "concentration_profile_linear.png", "concentration_profile_log.png",
                 basename(unlist(files, use.names = FALSE)), basename(manifest_path))
  publish_report(stage, opts$out_dir, generated, basename(manifest_path), "pk_fixture_quarto_docx_report",
                 if (!docx_rendered) optional, inputs = c(opts$adpc, opts$template, opts$reference_doc, template$inputs))

  cat("Quarto PK fixture report prepared: OK\n")
  cat(paste0("qmd: ", outputs$qmd, "\n"))
  if (docx_rendered) {
    cat(paste0("docx: ", outputs$docx, "\n"))
  } else {
    cat("docx: not rendered (--no-render)\n")
  }
}

main()
