yaml_quote <- function(value) {
  text <- as.character(value)
  text <- gsub("\\", "\\\\", text, fixed = TRUE)
  text <- gsub('"', '\\"', text, fixed = TRUE)
  text <- gsub("\r", "\\r", text, fixed = TRUE)
  text <- gsub("\n", "\\n", text, fixed = TRUE)
  text <- gsub("\t", "\\t", text, fixed = TRUE)
  paste0('"', text, '"')
}

report_stage <- function(out_dir) {
  stage <- tempfile(".pk-report-", tmpdir = normalizePath(out_dir, winslash = "/", mustWork = TRUE))
  if (!dir.create(stage)) stop("Cannot create the report staging directory.", call. = FALSE)
  stage
}

report_paths <- function(paths, out_dir) {
  canonical <- normalizePath(out_dir, winslash = "/", mustWork = TRUE)
  lapply(paths, function(path) if (!is.null(path)) file.path(canonical, basename(path)))
}

# The writers use quoted scalars in unindented sections. Accept exactly the
# requested entry from one such section. Never evaluate manifest text.
manifest_scalar <- function(lines, section, key) {
  at <- which(lines == paste0(section, ":"))
  if (length(at) != 1L) return(NULL)
  following <- seq_along(lines) > at
  next_header <- which(following & grepl("^[^[:space:]]", lines))
  if (length(next_header)) following <- following & seq_along(lines) < next_header[[1L]]
  prefix <- paste0("  ", key, ": ")
  entry <- lines[following & startsWith(lines, prefix)]
  if (length(entry) != 1L) return(NULL)
  quoted <- substring(entry, nchar(prefix) + 1L)
  if (!startsWith(quoted, '"')) return(NULL)
  parsed <- tryCatch(parse(text = quoted, keep.source = FALSE), error = function(e) NULL)
  if (length(parsed) != 1L || !is.character(parsed[[1L]])) return(NULL)
  value <- parsed[[1L]]
  if (!identical(yaml_quote(value), quoted)) return(NULL)
  value
}

# Earlier checksummed manifests recorded --out-dir verbatim. Match the concrete
# relative directory components against the manifest's current local directory.
matches_report_directory <- function(parent, canonical) {
  if (dir.exists(parent) && identical(normalizePath(parent, winslash = "/", mustWork = TRUE), canonical)) return(TRUE)
  if (.Platform$OS.type == "windows") parent <- chartr("\\", "/", parent)
  if (grepl("^(/|[A-Za-z]:|~)", parent)) return(FALSE)
  parts <- strsplit(parent, "/", fixed = TRUE)[[1L]]
  parts <- parts[nzchar(parts) & parts != "."]
  if (!length(parts)) return(TRUE)
  # Only leading parent references can be discarded without guessing how an
  # intermediate directory or symlink was resolved in the original run.
  while (length(parts) && parts[[1L]] == "..") parts <- parts[-1L]
  if (!length(parts)) return(TRUE)
  if (any(parts == "..")) return(FALSE)
  endsWith(canonical, paste0("/", paste(parts, collapse = "/")))
}

# Fixed output names come from the caller. Manifest contents can confirm
# ownership, never supply an arbitrary path for removal.
retirable_outputs <- function(out_dir, manifest, purpose, optional) {
  path <- file.path(out_dir, manifest)
  if (!length(optional) || !file_test("-f", path)) return(character())
  link <- Sys.readlink(path)
  if (!is.na(link) && nzchar(link)) return(character())
  lines <- tryCatch(readLines(path, warn = FALSE, encoding = "UTF-8"), error = function(e) character())
  if (!identical(lines[startsWith(lines, "purpose:")], paste0("purpose: ", purpose)) ||
      !identical(lines[startsWith(lines, "status:")], "status: OK")) return(character())
  canonical <- normalizePath(out_dir, winslash = "/", mustWork = TRUE)
  # A moved report still carries its old directory in every output entry.
  # Confirm this against a required sibling, independently of the optional file.
  required <- switch(purpose, pk_fixture_quarto_docx_report = c(qmd = "pk_fixture_report.qmd"),
                     adam_nca_fixture_with_concentration_plots = c(adnca_csv = "ADNCA.csv"))
  anchor <- if (length(required)) manifest_scalar(lines, "outputs", names(required))
  moved_from <- NULL
  if (!is.null(anchor) && basename(anchor) == required[[1L]] && !file.exists(anchor)) {
    local_anchor <- file.path(out_dir, required[[1L]])
    link <- Sys.readlink(local_anchor)
    if (file_test("-f", local_anchor) && (is.na(link) || !nzchar(link))) moved_from <- dirname(anchor)
  }
  owned <- vapply(names(optional), function(key) {
    name <- unname(optional[[key]])
    actual <- file.path(out_dir, name)
    declared <- manifest_scalar(lines, "outputs", key)
    if (is.null(declared) || basename(declared) != name || !file_test("-f", actual)) return(FALSE)
    link <- Sys.readlink(actual)
    if (!is.na(link) && nzchar(link)) return(FALSE)
    expected <- manifest_scalar(lines, "output_md5", key)
    local <- matches_report_directory(dirname(declared), canonical) || identical(dirname(declared), moved_from)
    !is.null(expected) && local &&
      identical(expected, unname(tools::md5sum(actual)))
  }, logical(1))
  unname(optional[owned])
}

output_digest_lines <- function(stage, optional) {
  if (!length(optional)) return("output_md5: {}")
  digests <- unname(tools::md5sum(file.path(stage, optional)))
  if (anyNA(digests)) stop("Could not checksum an optional report output.", call. = FALSE)
  c("output_md5:", paste0("  ", names(optional), ": ", yaml_quote(digests)))
}

# Install only the files owned by this report. Keep the previous generation
# for rollback until its replacement, including the final manifest, is complete.
publish_report <- function(stage, out_dir, files, manifest = NULL, purpose = NULL, optional = character(), inputs = character()) {
  targets <- file.path(out_dir, files)
  available <- file.path(stage, files)
  if (!all(file.exists(available)) || any(dir.exists(targets))) {
    stop("Missing report output or a destination is a directory.", call. = FALSE)
  }
  # Inputs can be an earlier Word output, a template, or another generated file.
  # Resolve symbolic links as well as relative paths before replacing directory entries.
  sources <- normalizePath(inputs, winslash = "/", mustWork = TRUE)
  is_input <- function(paths) {
    present <- file.exists(paths)
    present[present] <- normalizePath(paths[present], winslash = "/", mustWork = TRUE) %in% sources
    present
  }
  overlap <- targets[is_input(targets)]
  if (length(overlap)) {
    stop(paste("A report output would overwrite an input:", overlap[[1L]]), call. = FALSE)
  }
  backup <- file.path(out_dir, ".pk-report-publish")
  if (!dir.create(backup, showWarnings = FALSE)) {
    stop("Cannot reserve the report output directory for publication.", call. = FALSE)
  }
  installed <- character()
  complete <- FALSE
  on.exit({
    if (!complete) {
      unlink(installed, expand = FALSE)
      saved <- list.files(backup, full.names = TRUE)
      if (length(saved) && !all(file.rename(saved, file.path(out_dir, basename(saved))))) {
        stop(paste("Could not restore all report files. Backup:", backup), call. = FALSE)
      }
    }
    unlink(backup, recursive = TRUE, expand = FALSE)
  })
  if (length(optional)) {
    obsolete <- retirable_outputs(out_dir, manifest, purpose, optional)
    if (length(obsolete)) {
      retired <- file.path(out_dir, obsolete)
      targets <- c(targets, retired[!is_input(retired)])
    }
  }
  previous <- targets[file.exists(targets)]
  mode <- as.integer(file.info(previous)$mode)
  if (any(file.access(previous, 2L) != 0L | bitwAnd(mode, as.octmode("222")) == 0L)) {
    stop("A report output is read-only. The previous report was preserved.", call. = FALSE)
  }
  if (length(previous) && !all(file.rename(previous, file.path(backup, basename(previous))))) {
    stop("Cannot back up the previous report files.", call. = FALSE)
  }
  for (i in seq_along(files)) {
    if (!file.rename(available[[i]], targets[[i]])) stop("Cannot install a report output.", call. = FALSE)
    installed <- c(installed, targets[[i]])
  }
  complete <- TRUE
}
