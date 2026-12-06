#!/usr/bin/env Rscript

# Create a lightweight ADaM-NCA-like dataset and concentration plots.
#
# This script intentionally produces a workflow fixture, not a submission-ready
# ADNCA dataset. In single-dose mode it derives basic NCA parameters from
# ADPC.csv. In repeated-dose mode it preserves the existing Python NCA adapter's
# NCA_SS_SUMMARY.csv and TROUGH_SUMMARY.csv as the source for ADNCA-like rows.

# Locate the shared observation rules for both Rscript and source() callers.
script_file <- if (sys.nframe() == 0L) {
  arg <- grep("^--file=", commandArgs(), value = TRUE)[[1L]]
  gsub("~+~", " ", sub("^--file=", "", arg), fixed = TRUE)
} else {
  callers <- Filter(function(frame) !is.null(frame$ofile), sys.frames())
  caller <- tail(callers, 1L)[[1L]]
  if (isTRUE(caller$chdir)) basename(caller$ofile) else caller$ofile
}
source(file.path(dirname(normalizePath(script_file)), "adpc_observations.R"), local = TRUE)
source(file.path(dirname(normalizePath(script_file)), "report_artifacts.R"), local = TRUE)

args <- commandArgs(trailingOnly = TRUE)

parse_args <- function(args) {
  out <- list(
    analysis_dir = NULL,
    adpc = NULL,
    out_dir = NULL,
    mode = "auto",
    title = "ADNCA PK Fixture"
  )
  i <- 1L
  while (i <= length(args)) {
    key <- args[[i]]
    if (key %in% c("--analysis-dir", "--adpc", "--out-dir", "--mode", "--title")) {
      if (i == length(args)) stop(paste("Missing value for", key), call. = FALSE)
      value <- args[[i + 1]]
      if (key == "--analysis-dir") out$analysis_dir <- value
      if (key == "--adpc") out$adpc <- value
      if (key == "--out-dir") out$out_dir <- value
      if (key == "--mode") out$mode <- tolower(value)
      if (key == "--title") out$title <- value
      i <- i + 2
    } else if (key %in% c("-h", "--help")) {
      cat(paste(
        "Usage:",
        "  Rscript tools/make_adnca.R --analysis-dir <analysis_inputs> --out-dir <adnca_dir> [options]",
        "  Rscript tools/make_adnca.R --adpc <ADPC.csv> --out-dir <adnca_dir> [options]",
        "",
        "Options:",
        "  --mode auto|single|repeated  Input mode (default: auto).",
        "  --title <text>               Report title.",
        "",
        "Outputs:",
        "  ADNCA.csv                    Long ADaM-NCA-like parameter rows.",
        "  ADNCA_WIDE.csv               One row per subject with parameter columns.",
        "  concentration_profile_linear.png",
        "  concentration_profile_log.png",
        "  steady_state_profile_linear.png (repeated mode)",
        "  steady_state_profile_log.png (repeated mode)",
        "  ADNCA_REPORT.md",
        "  ADNCA_MANIFEST.yml",
        sep = "\n"
      ))
      quit(status = 0)
    } else {
      stop(paste("Unknown argument:", key), call. = FALSE)
    }
  }
  if (!(out$mode %in% c("auto", "single", "repeated"))) {
    stop("--mode must be auto, single, or repeated.", call. = FALSE)
  }
  out
}

fmt <- function(x) {
  if (length(x) == 0 || is.na(x)) return("")
  format(x, digits = 12, scientific = FALSE, trim = TRUE)
}

as_num <- function(x) suppressWarnings(as.numeric(if (is.factor(x)) as.character(x) else x))

first_non_missing <- function(x) {
  y <- x[!is.na(x) & trimws(as.character(x)) != ""]
  if (length(y) == 0) return(NA)
  y[[1]]
}

coalesce_col <- function(df, col, default = NA) {
  if (col %in% names(df)) return(df[[col]])
  rep(default, nrow(df))
}

safe_read_csv <- function(path, as_text = FALSE) {
  if (!file.exists(path)) stop(paste("Input CSV not found:", path), call. = FALSE)
  # IDs are character fields: "001", "1", and "NA" can identify different subjects.
  data <- read.csv(path, colClasses = "character", check.names = FALSE, na.strings = "")
  if (as_text) return(data)
  other <- !names(data) %in% c("ID", "USUBJID", "SUBJID", "STUDYID")
  data[other] <- lapply(data[other], type.convert, as.is = TRUE, na.strings = c("", "NA"))
  data
}

write_csv <- function(path, data) {
  # write.csv normally formats doubles with 15 significant digits. Preserve
  # distinctions between measured values that would otherwise print identically.
  quote_columns <- which(vapply(data, is.character, logical(1)))
  for (field in names(data)[vapply(data, is.double, logical(1))]) {
    values <- data[[field]]
    text <- as.character(values)
    rounded <- is.finite(values) & as_num(text) != values
    if (any(rounded)) {
      text[rounded] <- sprintf("%.17g", values[rounded])
      data[[field]] <- text
    }
  }
  utils::write.csv(data, path, row.names = FALSE, na = "", quote = quote_columns)
}

ensure_ggplot2 <- function() {
  if (!requireNamespace("ggplot2", quietly = TRUE)) {
    stop("The R package 'ggplot2' is required. Install it before running this script.", call. = FALSE)
  }
}

auc_unit <- function(conc_unit) {
  unit <- first_non_missing(conc_unit)
  if (is.na(unit) || trimws(as.character(unit)) == "") unit <- "ng/mL"
  unit <- trimws(as.character(unit))
  parts <- strsplit(unit, "/", fixed = TRUE)[[1]]
  if (length(parts) == 2) return(paste0(parts[[1]], "*h/", parts[[2]]))
  paste0(unit, "*h")
}

profile_concentrations <- function(values, units, fallback_unit, unit_column) {
  units <- trimws(as.character(units))
  missing_unit <- is.na(units) | !nzchar(units)
  if (all(missing_unit)) {
    units <- rep(fallback_unit, length(values))
  } else if (any(missing_unit)) {
    stop(paste("Partially labelled concentrations require", unit_column, "on every quantified row."), call. = FALSE)
  }
  labels <- unique(units)
  scales <- setNames(concentration_scale(labels), labels)
  if (anyNA(scales)) stop(paste("Unsupported concentration unit:", paste(labels[is.na(scales)], collapse = ", ")), call. = FALSE)
  if (length(labels) == 1L) return(list(values = values, unit = labels[[1L]]))
  values <- values * (concentration_scale("ng/mL") / unname(scales[units]))
  if (any(!is.finite(values))) stop(paste("Unit conversion produced a non-finite concentration using", unit_column), call. = FALSE)
  list(values = values, unit = "ng/mL")
}

read_adpc_records <- function(path) {
  d <- safe_read_csv(path)
  required <- c("USUBJID", "TIME_H")
  missing <- setdiff(required, names(d))
  if (length(missing) > 0) stop(paste("ADPC.csv is missing:", paste(missing, collapse = ", ")), call. = FALSE)
  if (!"AVAL" %in% names(d)) stop("ADPC.csv must contain AVAL.", call. = FALSE)
  d$USUBJID <- as.character(d$USUBJID)
  if (any(is.na(d$USUBJID) | trimws(d$USUBJID) == "")) stop("ADPC.csv must contain non-empty USUBJID values.", call. = FALSE)
  if ("PARAMCD" %in% names(d)) {
    keep_param <- is.na(d$PARAMCD) | trimws(as.character(d$PARAMCD)) == "" | d$PARAMCD == "CONC"
    d <- d[keep_param, , drop = FALSE]
  }
  d
}

profile_from_adpc <- function(d) {
  d <- d[!excluded_adpc_rows(d), , drop = FALSE]
  d$TIME_H_NUM <- as_num(d$TIME_H)
  d$CONC_NUM <- as_num(d$AVAL)
  if (any(!is.finite(d$TIME_H_NUM) | !is.finite(d$CONC_NUM))) {
    stop("ADPC.csv contains missing or non-finite TIME_H/AVAL values after MDV/BLQ filtering.", call. = FALSE)
  }
  if (any(d$CONC_NUM < 0)) stop("ADPC.csv contains negative concentrations after MDV/BLQ filtering.", call. = FALSE)
  if (nrow(d) == 0) stop("No usable concentration rows in ADPC.csv.", call. = FALSE)
  profile <- profile_concentrations(d$CONC_NUM, coalesce_col(d, "AVALU", ""), "ng/mL", "AVALU")
  d$CONC_NUM <- profile$values
  d$AVALU <- profile$unit
  # Multiple records at the same nominal time are reduced to their arithmetic
  # mean before NCA.  The original ADPC rows remain untouched on disk.
  pieces <- split(d, paste(d$USUBJID, sprintf("%.17g", d$TIME_H_NUM + 0), sep = "\r"))
  reduced <- lapply(pieces, function(x) {
    first <- x[1, , drop = FALSE]
    first$CONC_NUM <- mean(x$CONC_NUM, na.rm = TRUE)
    first
  })
  out <- do.call(rbind, reduced)
  rownames(out) <- NULL
  out[order(out$USUBJID, out$TIME_H_NUM), , drop = FALSE]
}

log_down_trap <- function(t1, c1, t2, c2) {
  dt <- t2 - t1
  if (dt <= 0) stop("NCA profile times must be strictly increasing.", call. = FALSE)
  if (c1 > 0 && c2 > 0 && c2 < c1) {
    change <- c1 - c2
    relative_change <- change / c2
    log_ratio <- if (is.finite(relative_change)) log1p(relative_change) else log(c1) - log(c2)
    return((change / log_ratio) * dt)
  }
  (c1 + (c2 - c1) / 2) * dt
}

auc_profile <- function(time, conc) {
  if (length(time) < 2) return(NA_real_)
  sum(vapply(seq_len(length(time) - 1), function(i) {
    log_down_trap(time[[i]], conc[[i]], time[[i + 1]], conc[[i + 1]])
  }, numeric(1)))
}

terminal_fit <- function(time, conc, min_points = 3) {
  positive <- which(conc > 0)
  if (length(positive) < min_points) return(NULL)
  # Prefer the longest trailing sequence that is strictly decreasing.  This is
  # deliberately conservative for a lightweight fixture; it is not a
  # replacement for a validated NCA package's lambda-z selection rules.
  chosen <- integer()
  for (start in seq_len(length(positive) - min_points + 1)) {
    idx <- positive[start:length(positive)]
    if (length(idx) >= min_points && all(diff(idx) == 1) && all(diff(conc[idx]) < 0)) chosen <- idx
  }
  if (length(chosen) < min_points) return(NULL)
  fit <- stats::lm(log(conc[chosen]) ~ time[chosen])
  slope <- unname(stats::coef(fit)[[2]])
  if (is.na(slope) || slope >= 0) return(NULL)
  lambda_z <- -slope
  r2 <- summary(fit)$r.squared
  list(lambda_z = lambda_z, half_life = log(2) / lambda_z, r2 = r2, n = length(chosen), last_idx = tail(chosen, 1))
}

subject_covariates <- function(d, select_value = function(values) values[1]) {
  fields <- c("STUDYID", "SUBJID", "ARM", "ACTARM", "AGE", "SEX", "WT", "BSA", "DOSE_MG", "DOSE_UNIT", "ROUTE")
  fields <- intersect(fields, names(d))
  if (length(fields) == 0) return(data.frame(USUBJID = unique(d$USUBJID), stringsAsFactors = FALSE))
  pieces <- lapply(split(d, d$USUBJID), function(x) {
    row <- as.data.frame(lapply(x[fields], select_value), stringsAsFactors = FALSE)
    row$USUBJID <- x$USUBJID[[1]]
    row
  })
  out <- do.call(rbind, pieces)
  rownames(out) <- NULL
  out
}

single_nca <- function(adpc, covs) {
  # Explicit levels keep subjects with no quantified profile as empty groups.
  profiles <- split(adpc, factor(adpc$USUBJID, levels = sort(covs$USUBJID)))
  concentration_unit <- adpc$AVALU[[1]]
  rows <- list()
  for (usubjid in names(profiles)) {
    d <- profiles[[usubjid]][order(profiles[[usubjid]]$TIME_H_NUM), , drop = FALSE]
    # Single-dose estimates start at administration. The descriptive plot retains predose observations.
    at_or_after_dose <- d$TIME_H_NUM >= 0
    time <- d$TIME_H_NUM[at_or_after_dose]
    conc <- d$CONC_NUM[at_or_after_dose]
    cmax_idx <- which.max(conc)
    terminal <- terminal_fit(time, conc)
    last_idx <- tail(which(conc > 0), 1)
    clast <- if (length(last_idx)) conc[[last_idx]] else NA_real_
    tlast <- if (length(last_idx)) time[[last_idx]] else NA_real_
    auc0tl <- NA_real_
    if (length(last_idx) && time[[1]] == 0) {
      interval <- seq_len(last_idx)
      auc0tl <- auc_profile(time[interval], conc[interval])
    }
    auc0inf <- if (!is.null(terminal)) auc0tl + clast / terminal$lambda_z else NA_real_
    metric_values <- list(
      AUC0TL = auc0tl,
      CMAX = if (length(cmax_idx)) conc[[cmax_idx]] else NA_real_,
      TMAX = if (length(cmax_idx)) time[[cmax_idx]] else NA_real_,
      CLAST = clast,
      TLAST = tlast,
      AUC0INF = auc0inf,
      LAMZ = if (!is.null(terminal)) terminal$lambda_z else NA_real_,
      HL_LAMZ = if (!is.null(terminal)) terminal$half_life else NA_real_,
      AUCEXTRAP = if (!is.na(auc0inf) && auc0inf > 0) (auc0inf - auc0tl) / auc0inf * 100 else NA_real_,
      N_OBS = length(time)
    )
    for (paramcd in names(metric_values)) {
      value <- metric_values[[paramcd]]
      if (!is.finite(value)) value <- NA_real_
      unit <- if (paramcd == "AUCEXTRAP") "%" else if (grepl("AUC", paramcd)) auc_unit(concentration_unit) else if (paramcd %in% c("CMAX", "CLAST")) concentration_unit else if (paramcd %in% c("TMAX", "TLAST", "HL_LAMZ")) "h" else if (paramcd == "N_OBS") "count" else "1/h"
      rows[[length(rows) + 1]] <- data.frame(
        USUBJID = usubjid,
        PARAMCD = paramcd,
        PARAM = paste0(paramcd, " (single-dose NCA)"),
        AVAL = value,
        AVALU = unit,
        ANL01FL = if (is.finite(value)) "Y" else "N",
        NCA_METHOD = "linear-up/log-down; terminal fit if >=3 decreasing points",
        stringsAsFactors = FALSE
      )
    }
  }
  out <- do.call(rbind, rows)
  merge(out, covs, by = "USUBJID", all.x = TRUE, sort = FALSE)
}

concentration_unit_from_auc <- function(auc_unit) {
  unit <- trimws(as.character(auc_unit))
  parts <- strsplit(unit, "*h/", fixed = TRUE)[[1]]
  if (length(parts) == 2L && all(nzchar(parts))) return(paste0(parts[[1]], "/", parts[[2]]))
  stop(paste0("AUC_UNIT must use '<concentration>*h/<volume>' notation; got: ", unit), call. = FALSE)
}

repeated_metric_map <- function(ss, concentration_unit, auc_sources) {
  if (length(auc_sources) == 0) stop("NCA_SS_SUMMARY.csv must contain at least one partial-AUC column.", call. = FALSE)
  auc_unit_value <- first_non_missing(ss$AUC_UNIT)
  auc_rows <- data.frame(
    source = auc_sources,
    paramcd = sub("_SS$", "SS", auc_sources),
    param = vapply(auc_sources, function(source) {
      interval <- sub("^AUC", "", sub("_SS$", "", source))
      bounds <- strsplit(interval, "_", fixed = TRUE)[[1]]
      paste0("AUC ", gsub("P", ".", bounds[[1]]), "-", gsub("P", ".", bounds[[2]]), " h at steady state")
    }, character(1)),
    unit = rep(as.character(auc_unit_value), length(auc_sources)),
    stringsAsFactors = FALSE
  )
  fixed <- data.frame(
    source = c("AUCTAU_SS", "CMAX_SS", "TMAX_SS_H", "CPREDOSE_SS", "CTROUGH_SS", "CMIN_SS", "CAVG_SS", "FLUCT_PCT_SS"),
    paramcd = c("AUCTAUSS", "CMAXSS", "TMAXSS", "CPREDOSES", "CTROUGHS", "CMINSS", "CAVGSS", "FLUCTSS"),
    param = c("AUC tau at steady state", "Cmax at steady state", "Tmax at steady state", "Predose concentration at steady state", "Trough concentration at steady state", "Cmin at steady state", "Cavg at steady state", "Fluctuation at steady state"),
    unit = c(as.character(auc_unit_value), concentration_unit, "h", concentration_unit, concentration_unit, concentration_unit, concentration_unit, "%"),
    stringsAsFactors = FALSE
  )
  rbind(auc_rows, fixed)
}

check_repeated_intervals <- function(manifest_path, fields, schedules) {
  tol <- 1e-9
  pairs <- strsplit(sub("_SS$", "", sub("^AUC", "", fields)), "_", fixed = TRUE)
  bounds <- t(vapply(pairs, function(pair) as_num(gsub("P", ".", pair, fixed = TRUE)), numeric(2)))
  sorted <- bounds[order(bounds[, 1], bounds[, 2]), , drop = FALSE]
  if (any(!is.finite(sorted)) || any(sorted[, 1] >= sorted[, 2]) || abs(sorted[1, 1]) > tol ||
      any(abs(tail(sorted[, 1], -1) - head(sorted[, 2], -1)) > tol)) {
    stop("Partial-AUC columns must cover contiguous, increasing intervals starting at 0 h.", call. = FALSE)
  }
  has_manifest <- !is.null(manifest_path)
  if (has_manifest) {
    settings <- yaml::read_yaml(manifest_path, eval.expr = FALSE)$settings
    tau <- settings$interval_h
    planned <- unlist(settings$ss_times_after_dose_h, use.names = FALSE)
    partials <- settings$partial_intervals_h
    if (!is.numeric(tau) || length(tau) != 1L || !is.finite(tau) || tau <= 0 ||
        !is.numeric(planned) || length(planned) < 2 || any(!is.finite(planned)) || any(diff(planned) <= 0) ||
        abs(planned[1]) > tol || abs(tail(planned, 1) - tau) > tol ||
        length(partials) != nrow(sorted) || !all(vapply(partials, function(pair) is.numeric(pair) && length(pair) == 2L && all(is.finite(pair)), logical(1)))) {
      stop("Invalid interval or schedule in REPEATED_NCA_MANIFEST.yml.", call. = FALSE)
    }
    if (any(abs(t(vapply(partials, identity, numeric(2))) - sorted) > tol)) {
      stop("Partial-AUC columns differ from REPEATED_NCA_MANIFEST.yml.", call. = FALSE)
    }
    if (any(vapply(schedules, function(d) {
      actual <- sort(d$TAD_H_NUM)
      length(actual) != length(planned) || any(abs(actual - planned) > tol)
    }, logical(1)))) stop("NCA_SS_INPUT.csv times differ from REPEATED_NCA_MANIFEST.yml.", call. = FALSE)
  } else {
    # Legacy imports can lack interior boundary samples. Their scheduled TAD
    # values still define the range in which a partial AUC can be reported.
    tau <- max(vapply(schedules, function(d) max(d$TAD_H_NUM), numeric(1)))
  }
  if (abs(tail(sorted[, 2], 1) - tau) > tol ||
      any(vapply(schedules, function(d) any(d$TAD_H_NUM < -tol), logical(1)))) {
    stop("Partial-AUC columns must span the steady-state interval supported by the sampling schedule.", call. = FALSE)
  }
  list(tau = tau, bounds = bounds, has_manifest = has_manifest)
}

# Preserve literal NaN, Inf, and malformed tokens; only an empty CSV cell
# carries the Python repeated-dose writer's "not estimable" result.
repeated_values <- function(x, field, allow_empty = TRUE) {
  empty <- is.na(x) | !nzchar(trimws(x))
  values <- as_num(x)
  if (any((!empty & !is.finite(values)) | (empty & !allow_empty))) {
    stop(paste("Missing/non-finite or invalid values in", field), call. = FALSE)
  }
  values[empty] <- NA_real_
  values
}

read_steady_state <- function(path) {
  d <- safe_read_csv(path, as_text = TRUE)
  absent <- setdiff(c("USUBJID", "TAD_H", "DV"), names(d))
  if (length(absent)) stop(paste("NCA_SS_INPUT.csv is missing:", paste(absent, collapse = ", ")), call. = FALSE)
  d$excluded <- excluded_adpc_rows(d)
  d$TAD_H_NUM <- repeated_values(d$TAD_H, "TAD_H", allow_empty = FALSE)
  d$CONC_NUM <- repeated_values(d$DV, "DV", allow_empty = d$excluded)
  if (any(is.na(d$USUBJID) | trimws(d$USUBJID) == "") || any(d$CONC_NUM < 0, na.rm = TRUE)) {
    stop("NCA_SS_INPUT.csv contains missing IDs or negative plot values.", call. = FALSE)
  }
  d
}

repeated_nca <- function(analysis_dir, scheduled, covs, manifest_path, adpc_unit) {
  summary_path <- file.path(analysis_dir, "NCA_SS_SUMMARY.csv")
  trough_path <- file.path(analysis_dir, "TROUGH_SUMMARY.csv")
  if (!file.exists(summary_path)) stop(paste("Repeated mode requires:", summary_path), call. = FALSE)
  if (!file.exists(trough_path)) stop(paste("Repeated mode requires:", trough_path), call. = FALSE)
  ss <- safe_read_csv(summary_path, as_text = TRUE)
  trough <- safe_read_csv(trough_path, as_text = TRUE)
  if (!"USUBJID" %in% names(ss) || !"USUBJID" %in% names(trough)) stop("Repeated NCA summaries must contain USUBJID.", call. = FALSE)
  ss_ids <- unique(as.character(ss$USUBJID))
  trough_ids <- unique(as.character(trough$USUBJID))
  if (any(is.na(ss$USUBJID) | trimws(as.character(ss$USUBJID)) == "") || any(is.na(trough$USUBJID) | trimws(as.character(trough$USUBJID)) == "")) stop("Repeated NCA summaries must have non-empty USUBJID.", call. = FALSE)
  if (nrow(ss) != length(ss_ids) || nrow(trough) != length(trough_ids)) stop("Repeated NCA summaries must contain one row per USUBJID.", call. = FALSE)
  if (!setequal(ss_ids, trough_ids)) stop("Repeated NCA summary subject sets do not match.", call. = FALSE)
  if (!"AUC_UNIT" %in% names(ss) || any(is.na(ss$AUC_UNIT) | trimws(as.character(ss$AUC_UNIT)) == "")) stop("NCA_SS_SUMMARY.csv has missing AUC_UNIT.", call. = FALSE)
  auc_units <- unique(trimws(as.character(ss$AUC_UNIT)))
  if (length(auc_units) != 1L) stop("NCA_SS_SUMMARY.csv must use one AUC_UNIT across subjects.", call. = FALSE)
  concentration_unit <- concentration_unit_from_auc(auc_units[[1]])
  time_label <- "[+-]?[0-9]+(P[0-9]+)?([eE][+-]?[0-9]+)?"
  auc_sources <- grep(paste0("^AUC", time_label, "_", time_label, "_SS$"), names(ss), value = TRUE)
  map <- repeated_metric_map(ss, concentration_unit, auc_sources)
  missing_summary <- setdiff(map$source, names(ss))
  if (length(missing_summary) > 0) stop(paste("NCA_SS_SUMMARY.csv is missing:", paste(missing_summary, collapse = ", ")), call. = FALSE)
  required_aux <- c("N_POINTS", "AUC_UNIT")
  missing_aux <- setdiff(required_aux, names(ss))
  if (length(missing_aux) > 0) stop(paste("NCA_SS_SUMMARY.csv is missing:", paste(missing_aux, collapse = ", ")), call. = FALSE)
  if (!setequal(unique(scheduled$USUBJID), ss_ids)) stop("NCA_SS_INPUT.csv subjects do not match NCA_SS_SUMMARY.csv.", call. = FALSE)
  schedules <- split(scheduled, factor(scheduled$USUBJID, levels = ss_ids))
  interval <- check_repeated_intervals(manifest_path, auc_sources, schedules)
  n_points <- repeated_values(ss$N_POINTS, "N_POINTS", allow_empty = FALSE)
  observed <- vapply(schedules, function(d) sum(!d$excluded), integer(1))
  if (any(n_points != observed)) stop("NCA_SS_INPUT.csv point counts do not match NCA_SS_SUMMARY.csv N_POINTS.", call. = FALSE)
  for (field in map$source) ss[[field]] <- repeated_values(ss[[field]], field)

  # Older imported summaries need not schedule every partial-AUC boundary.
  # Where a scheduled boundary is explicitly missing, the result must be absent.
  boundary_available <- function(d, time, interpolate = FALSE) {
    if (!is.finite(time)) return(FALSE)
    distance <- abs(d$TAD_H_NUM - time)
    closest <- order(distance, d$TAD_H_NUM)[1L]
    if (distance[[closest]] <= 1e-9) return(!d$excluded[[closest]])
    observed <- d$TAD_H_NUM[!d$excluded]
    interpolate && any(observed < time) && any(observed > time)
  }
  at_boundary <- function(time, interpolate = FALSE) vapply(schedules, boundary_available, logical(1), time, interpolate)
  available <- list()
  for (j in seq_along(auc_sources)) {
    bounds <- interval$bounds[j, ]
    available[[auc_sources[j]]] <- n_points >= 2 & at_boundary(bounds[1], !interval$has_manifest) & at_boundary(bounds[2], !interval$has_manifest)
  }
  full_auc <- Reduce(`&`, available)
  available$AUCTAU_SS <- available$CAVG_SS <- full_auc
  available$FLUCT_PCT_SS <- full_auc & !is.na(ss$AUCTAU_SS) & ss$AUCTAU_SS > 0
  available$CMAX_SS <- available$TMAX_SS_H <- available$CMIN_SS <- n_points > 0
  available$CPREDOSE_SS <- at_boundary(0)
  available$CTROUGH_SS <- at_boundary(interval$tau)
  for (field in names(available)) {
    if (any(is.finite(ss[[field]]) != available[[field]])) {
      stop(paste("NCA_SS_SUMMARY.csv has missing/non-finite values in", field, "or reports an unquantifiable result."), call. = FALSE)
    }
  }
  if (any(n_points > 0 & !mapply(boundary_available, schedules, ss$TMAX_SS_H))) {
    stop("TMAX_SS_H must match a quantified steady-state observation time.", call. = FALSE)
  }
  for (i in which(n_points > 0)) {
    d <- schedules[[i]][!schedules[[i]]$excluded, , drop = FALSE]
    units <- coalesce_col(d, "CONC_UNIT", "")
    profile <- profile_concentrations(d$CONC_NUM, units, adpc_unit, "CONC_UNIT")
    peak <- max(profile$values)
    selected <- order(abs(d$TAD_H_NUM - ss$TMAX_SS_H[i]), d$TAD_H_NUM)[1L]
    # An older rounded export can tie distinct concentrations at their printed maximum.
    at_peak <- profile$values[selected] == peak
    # Unit conversion can put equivalent decimals one binary rounding step apart.
    if (!at_peak && length(unique(concentration_scale(units))) > 1L) {
      largest <- which.max(profile$values)
      at_peak <- concentration_scale(units[selected]) != concentration_scale(units[largest]) &&
        (peak - profile$values[selected]) <= 2 * .Machine$double.eps * peak
    }
    measured <- peak * (concentration_scale(concentration_unit) / concentration_scale(profile$unit))
    # Earlier Python fixtures printed their summaries with 12 significant digits.
    if (!at_peak || !is.finite(measured) || (measured == 0 && peak > 0) ||
        abs(ss$CMAX_SS[i] - measured) > 5e-12 * measured) {
      stop("CMAX_SS and TMAX_SS_H must describe the observed maximum concentration.", call. = FALSE)
    }
  }
  auc_sum <- rowSums(ss[auc_sources])[full_auc]
  auc_total <- ss$AUCTAU_SS[full_auc]
  auc_scale <- pmax(abs(auc_total), abs(auc_sum))
  if (any(!is.finite(auc_sum) | abs(auc_total - auc_sum) > 1e-8 * auc_scale)) {
    stop("NCA_SS_SUMMARY.csv AUCTAU_SS does not equal the sum of its partial-AUC columns.", call. = FALSE)
  }
  rows <- list()
  for (i in seq_len(nrow(ss))) {
    for (j in seq_len(nrow(map))) {
      source <- map$source[[j]]
      value <- ss[[source]][[i]]
      rows[[length(rows) + 1]] <- data.frame(
        USUBJID = as.character(ss$USUBJID[[i]]),
        PARAMCD = map$paramcd[[j]],
        PARAM = map$param[[j]],
        AVAL = value,
        AVALU = map$unit[[j]],
        ANL01FL = if (is.na(value)) "N" else "Y",
        NCA_METHOD = "Python repeated-dose fixture; DV; linear-up/log-down",
        stringsAsFactors = FALSE
      )
    }
  }
  trough_cols <- grep("^DV_TROUGH_", names(trough), value = TRUE)
  if (length(trough_cols) == 0) stop("TROUGH_SUMMARY.csv must contain DV_TROUGH_* columns.", call. = FALSE)
  for (source in trough_cols) {
    values <- repeated_values(trough[[source]], source)
    trough[[source]] <- values
    if (any(values < 0, na.rm = TRUE)) stop(paste("TROUGH_SUMMARY.csv has negative concentrations in", source), call. = FALSE)
  }
  if (length(trough_cols) > 0) {
    for (i in seq_len(nrow(trough))) {
      for (source in trough_cols) {
        suffix <- sub("^DV_TROUGH_", "", source)
        rows[[length(rows) + 1]] <- data.frame(
          USUBJID = as.character(trough$USUBJID[[i]]),
          PARAMCD = paste0("TRG", suffix),
          PARAM = paste0("Observed trough concentration at ", gsub("P", ".", sub("H$", " h", suffix))),
          AVAL = as_num(trough[[source]][[i]]),
          AVALU = concentration_unit,
          ANL01FL = if (suffix == "0H" || is.na(trough[[source]][[i]])) "N" else "Y",
          NCA_METHOD = if (suffix == "0H") "Python repeated-dose baseline; excluded from NCA" else "Python repeated-dose trough summary; DV",
          stringsAsFactors = FALSE
        )
      }
    }
  }
  out <- do.call(rbind, rows)
  if (!setequal(ss_ids, covs$USUBJID)) stop("Repeated NCA summary subjects do not match ADPC subjects.", call. = FALSE)
  merge(out, covs, by = "USUBJID", all.x = TRUE, sort = FALSE)
}

wide_from_long <- function(long) {
  if (nrow(long) == 0) return(long)
  id_cols <- intersect(c("USUBJID", "STUDYID", "SUBJID", "ARM", "ACTARM", "AGE", "SEX", "WT", "BSA", "DOSE_MG", "DOSE_UNIT", "ROUTE"), names(long))
  value_cols <- c("PARAMCD", "AVAL")
  if (length(id_cols) == 0) return(long)
  split_rows <- split(long, long$USUBJID)
  out <- lapply(split_rows, function(d) {
    base <- d[1, id_cols, drop = FALSE]
    for (i in seq_len(nrow(d))) base[[as.character(d$PARAMCD[[i]])]] <- d$AVAL[[i]]
    base
  })
  result <- do.call(rbind, out)
  rownames(result) <- NULL
  result
}

plot_profile <- function(adpc, out_dir, prefix = "concentration_profile", x_col = "TIME_H_NUM", y_col = "CONC_NUM", title_suffix = "", concentration_unit = "ng/mL") {
  ensure_ggplot2()
  gg <- asNamespace("ggplot2")
  d <- adpc
  d$USUBJID_VALUE <- as.character(d$USUBJID)
  d[[x_col]] <- as_num(d[[x_col]])
  d[[y_col]] <- as_num(d[[y_col]])
  d$PLOT_TIME <- d[[x_col]]
  d$PLOT_CONC <- d[[y_col]]
  d <- d[!is.na(d$PLOT_TIME) & !is.na(d$PLOT_CONC), , drop = FALSE]
  if (nrow(d) == 0) stop("No plottable concentration rows.", call. = FALSE)
  d <- d[order(d$USUBJID_VALUE, d[[x_col]]), , drop = FALSE]
  mean_df <- stats::aggregate(PLOT_CONC ~ PLOT_TIME, data = d, FUN = mean)
  names(mean_df)[2] <- "mean_conc"
  linear_path <- file.path(out_dir, paste0(prefix, "_linear.png"))
  p <- gg$ggplot(d, gg$aes(x = PLOT_TIME, y = PLOT_CONC, group = USUBJID_VALUE)) +
    gg$geom_line(color = "grey55", alpha = 0.4, linewidth = 0.35) +
    gg$geom_point(color = "grey35", alpha = 0.45, size = 1.0) +
    gg$geom_line(data = mean_df, gg$aes(x = PLOT_TIME, y = mean_conc, group = 1), inherit.aes = FALSE, color = "#b2182b", linewidth = 1.0) +
    gg$geom_point(data = mean_df, gg$aes(x = PLOT_TIME, y = mean_conc), inherit.aes = FALSE, color = "#b2182b", size = 1.5) +
    gg$labs(x = ifelse(x_col == "TAD_H", "Time after dose (h)", "Time (h)"), y = paste0("Concentration (", concentration_unit, ")"), title = paste("Concentration-time profile", title_suffix)) +
    gg$theme_minimal(base_size = 12)
  gg$ggsave(linear_path, p, width = 8, height = 5, dpi = 150)

  log_path <- file.path(out_dir, paste0(prefix, "_log.png"))
  log_d <- d[d$PLOT_CONC > 0, , drop = FALSE]
  if (nrow(log_d) == 0) {
    grDevices::png(log_path, width = 1200, height = 750, res = 150)
    graphics::plot.new(); graphics::text(0.5, 0.5, "No positive concentrations available for log-scale plot"); grDevices::dev.off()
  } else {
    log_mean <- stats::aggregate(PLOT_CONC ~ PLOT_TIME, data = log_d, FUN = mean)
    names(log_mean)[2] <- "mean_conc"
    p_log <- gg$ggplot(log_d, gg$aes(x = PLOT_TIME, y = PLOT_CONC, group = USUBJID_VALUE)) +
      gg$geom_line(color = "grey55", alpha = 0.4, linewidth = 0.35) +
      gg$geom_point(color = "grey35", alpha = 0.45, size = 1.0) +
      gg$geom_line(data = log_mean, gg$aes(x = PLOT_TIME, y = mean_conc, group = 1), inherit.aes = FALSE, color = "#2166ac", linewidth = 1.0) +
      gg$geom_point(data = log_mean, gg$aes(x = PLOT_TIME, y = mean_conc), inherit.aes = FALSE, color = "#2166ac", size = 1.5) +
      gg$scale_y_log10() +
      gg$labs(x = ifelse(x_col == "TAD_H", "Time after dose (h)", "Time (h)"), y = paste0("Concentration (", concentration_unit, "), log10"), title = paste("Concentration-time profile", title_suffix, "log scale")) +
      gg$theme_minimal(base_size = 12)
    gg$ggsave(log_path, p_log, width = 8, height = 5, dpi = 150)
  }
  c(linear = linear_path, log = log_path)
}

write_manifest <- function(path, opts, mode, inputs, outputs, counts, digests) {
  lines <- c(
    "purpose: adam_nca_fixture_with_concentration_plots",
    "status: OK",
    paste0("created_at: ", format(Sys.time(), "%Y-%m-%dT%H:%M:%S%z")),
    paste0("title: ", yaml_quote(opts$title)),
    paste0("mode: ", mode),
    "inputs:",
    paste0("  analysis_dir: ", ifelse(is.null(inputs$analysis_dir), "null", yaml_quote(inputs$analysis_dir))),
    paste0("  adpc_csv: ", ifelse(is.null(inputs$adpc_csv), "null", yaml_quote(inputs$adpc_csv))),
    paste0("  nca_ss_input_csv: ", if (is.null(inputs$nca_ss_input_csv)) "null" else yaml_quote(inputs$nca_ss_input_csv)),
    paste0("  repeated_nca_manifest_yml: ", if (is.null(inputs$repeated_nca_manifest_yml)) "null" else yaml_quote(inputs$repeated_nca_manifest_yml)),
    paste0("  nca_ss_summary_csv: ", ifelse(is.null(inputs$nca_ss_summary_csv), "null", yaml_quote(inputs$nca_ss_summary_csv))),
    paste0("  trough_summary_csv: ", ifelse(is.null(inputs$trough_summary_csv), "null", yaml_quote(inputs$trough_summary_csv))),
    "outputs:",
    paste0("  adnca_csv: ", yaml_quote(outputs$adnca_csv)),
    paste0("  adnca_wide_csv: ", yaml_quote(outputs$adnca_wide_csv)),
    paste0("  report_md: ", yaml_quote(outputs$report_md)),
    paste0("  concentration_profile_linear_png: ", yaml_quote(outputs$concentration_profile_linear_png)),
    paste0("  concentration_profile_log_png: ", yaml_quote(outputs$concentration_profile_log_png)),
    paste0("  steady_state_profile_linear_png: ", ifelse(is.null(outputs$steady_state_profile_linear_png), "null", yaml_quote(outputs$steady_state_profile_linear_png))),
    paste0("  steady_state_profile_log_png: ", ifelse(is.null(outputs$steady_state_profile_log_png), "null", yaml_quote(outputs$steady_state_profile_log_png))),
    digests,
    "counts:",
    paste0("  subjects: ", counts$subjects),
    paste0("  adnca_rows: ", counts$adnca_rows),
    paste0("  adnca_wide_rows: ", counts$adnca_wide_rows),
    paste0("  concentration_rows: ", counts$concentration_rows),
    "safeguards:",
    "  - ADNCA.csv is an ADaM-NCA-like workflow fixture, not submission-ready ADaM.",
    "  - Single-dose terminal lambda-z is reported only when a conservative decreasing tail is available.",
    "  - Repeated-dose NCA values are carried from the Python repeated-dose fixture summaries.",
    "  - Repeated-dose baseline trough rows are retained with ANL01FL=N and excluded from NCA.",
    "  - Partial-AUC columns are mapped from the summary column names and checked against AUCTAU_SS.",
    "  - Plots are descriptive and do not establish clinical model validity."
  )
  writeLines(lines, path, useBytes = TRUE)
}

write_report <- function(path, opts, mode, outputs, counts) {
  lines <- c(
    paste0("# ", opts$title),
    "",
    "This is a lightweight ADNCA-like descriptive artifact for PK fixture workflow testing. It is not a submission-ready ADaM dataset or clinical pharmacology validation.",
    "",
    paste0("- Mode: `", mode, "`"),
    paste0("- Subjects: ", counts$subjects),
    paste0("- ADNCA-like rows: ", counts$adnca_rows),
    "",
    "## Outputs",
    "",
    paste0("- `", basename(outputs$adnca_csv), "`: long parameter records"),
    paste0("- `", basename(outputs$adnca_wide_csv), "`: one row per subject"),
    paste0("- `", basename(outputs$concentration_profile_linear_png), "`: linear concentration-time plot"),
    paste0("- `", basename(outputs$concentration_profile_log_png), "`: log concentration-time plot")
  )
  if (!is.null(outputs$steady_state_profile_linear_png)) lines <- c(lines, paste0("- `", basename(outputs$steady_state_profile_linear_png), "`: repeated-dose steady-state interval plot"))
  writeLines(lines, path, useBytes = TRUE)
}

main <- function() {
  opts <- parse_args(args)
  if (is.null(opts$out_dir)) stop("Provide --out-dir.", call. = FALSE)
  if (is.null(opts$analysis_dir) && is.null(opts$adpc)) stop("Provide either --analysis-dir or --adpc.", call. = FALSE)
  ensure_ggplot2()
  dir.create(opts$out_dir, recursive = TRUE, showWarnings = FALSE)

  analysis_dir <- opts$analysis_dir
  if (!is.null(analysis_dir)) analysis_dir <- normalizePath(analysis_dir, mustWork = TRUE)
  adpc_path <- opts$adpc
  if (is.null(adpc_path) && !is.null(analysis_dir)) adpc_path <- file.path(analysis_dir, "ADPC.csv")
  if (!is.null(adpc_path)) adpc_path <- normalizePath(adpc_path, mustWork = TRUE)

  repeated_markers <- if (!is.null(analysis_dir)) file.path(analysis_dir, c("NCA_SS_SUMMARY.csv", "TROUGH_SUMMARY.csv", "NCA_SS_INPUT.csv", "TROUGH_INPUT.csv")) else character()
  repeated_available <- length(repeated_markers) > 0 && all(file.exists(repeated_markers[1:2]))
  repeated_trace_present <- length(repeated_markers) > 0 && any(file.exists(repeated_markers))
  if (opts$mode == "auto" && repeated_trace_present && !repeated_available) stop("Repeated-dose artifacts are incomplete; provide both NCA_SS_SUMMARY.csv and TROUGH_SUMMARY.csv or remove repeated artifacts.", call. = FALSE)
  mode <- if (opts$mode == "auto") if (repeated_available) "repeated" else "single" else opts$mode
  if (mode == "repeated" && !repeated_available) stop("Repeated mode requires NCA_SS_SUMMARY.csv and TROUGH_SUMMARY.csv under --analysis-dir.", call. = FALSE)
  if (is.null(adpc_path) || !file.exists(adpc_path)) stop("ADPC.csv is required for concentration plots.", call. = FALSE)

  adpc_raw <- read_adpc_records(adpc_path)
  adpc <- profile_from_adpc(adpc_raw)
  covs <- subject_covariates(adpc)
  missing_subject <- !adpc_raw$USUBJID %in% covs$USUBJID
  if (any(missing_subject)) {
    excluded_records <- adpc_raw[missing_subject, , drop = FALSE]
    covs <- rbind(covs, subject_covariates(excluded_records, select_value = first_non_missing))
  }
  settings_path <- NULL
  if (mode == "single") {
    adnca <- single_nca(adpc, covs)
  } else {
    ss_input_path <- file.path(analysis_dir, "NCA_SS_INPUT.csv")
    scheduled <- read_steady_state(ss_input_path)
    path <- file.path(analysis_dir, "REPEATED_NCA_MANIFEST.yml")
    if (file.exists(path) && requireNamespace("yaml", quietly = TRUE)) settings_path <- normalizePath(path, mustWork = TRUE)
    adnca <- repeated_nca(analysis_dir, scheduled, covs, settings_path, adpc$AVALU[[1]])
  }
  adnca$STUDYID <- if ("STUDYID" %in% names(adnca)) adnca$STUDYID else first_non_missing(coalesce_col(adpc, "STUDYID", ""))
  adnca$SOURCE_MODE <- mode
  adnca <- adnca[, c(intersect(c("STUDYID", "USUBJID", "SUBJID", "PARAMCD", "PARAM", "AVAL", "AVALU", "ANL01FL", "NCA_METHOD", "SOURCE_MODE", "ARM", "ACTARM", "AGE", "SEX", "WT", "BSA", "DOSE_MG", "DOSE_UNIT", "ROUTE"), names(adnca))), drop = FALSE]

  stage <- report_stage(opts$out_dir)
  on.exit(unlink(stage, recursive = TRUE, expand = FALSE), add = TRUE)
  adnca_path <- file.path(stage, "ADNCA.csv")
  adnca_wide_path <- file.path(stage, "ADNCA_WIDE.csv")
  report_path <- file.path(stage, "ADNCA_REPORT.md")
  manifest_path <- file.path(stage, "ADNCA_MANIFEST.yml")
  write_csv(adnca_path, adnca)
  write_csv(adnca_wide_path, wide_from_long(adnca))
  plot_unit <- adpc$AVALU[[1]]
  concentration_paths <- plot_profile(adpc, stage, prefix = "concentration_profile", title_suffix = ifelse(mode == "repeated", "(repeated dose)", ""), concentration_unit = as.character(plot_unit))

  steady_linear <- NULL
  steady_log <- NULL
  if (mode == "repeated" && any(!scheduled$excluded)) {
    ss <- scheduled[!scheduled$excluded, , drop = FALSE]
    ss_profile <- profile_concentrations(ss$CONC_NUM, coalesce_col(ss, "CONC_UNIT", ""), plot_unit, "CONC_UNIT")
    ss$CONC_NUM <- ss_profile$values
    steady_paths <- plot_profile(ss, stage, prefix = "steady_state_profile", x_col = "TAD_H_NUM", y_col = "CONC_NUM", title_suffix = "(repeated dose steady-state interval)", concentration_unit = ss_profile$unit)
    steady_linear <- unname(steady_paths[["linear"]])
    steady_log <- unname(steady_paths[["log"]])
  }

  outputs <- list(
    adnca_csv = adnca_path,
    adnca_wide_csv = adnca_wide_path,
    report_md = report_path,
    concentration_profile_linear_png = unname(concentration_paths[["linear"]]),
    concentration_profile_log_png = unname(concentration_paths[["log"]]),
    steady_state_profile_linear_png = steady_linear,
    steady_state_profile_log_png = steady_log
  )
  counts <- list(
    subjects = length(unique(adnca$USUBJID)),
    adnca_rows = nrow(adnca),
    adnca_wide_rows = nrow(wide_from_long(adnca)),
    concentration_rows = nrow(adpc)
  )
  write_report(report_path, opts, mode, outputs, counts)
  inputs <- list(
    analysis_dir = analysis_dir,
    repeated_nca_manifest_yml = settings_path,
    adpc_csv = adpc_path,
    nca_ss_input_csv = if (mode == "repeated") ss_input_path else NULL,
    nca_ss_summary_csv = if (mode == "repeated") file.path(analysis_dir, "NCA_SS_SUMMARY.csv") else NULL,
    trough_summary_csv = if (mode == "repeated") file.path(analysis_dir, "TROUGH_SUMMARY.csv") else NULL
  )
  optional <- c(steady_state_profile_linear_png = "steady_state_profile_linear.png",
                steady_state_profile_log_png = "steady_state_profile_log.png")
  digests <- output_digest_lines(stage, if (!is.null(steady_linear)) optional)
  write_manifest(manifest_path, opts, mode, inputs, report_paths(outputs, opts$out_dir), counts, digests)
  generated <- c(basename(unlist(outputs, use.names = FALSE)), basename(manifest_path))
  publish_report(stage, opts$out_dir, generated, basename(manifest_path), "adam_nca_fixture_with_concentration_plots",
                 if (is.null(steady_linear)) optional, inputs = unlist(inputs, use.names = FALSE))
  cat(paste0("ADNCA fixture written: OK\nmode: ", mode, "\nout_dir: ", opts$out_dir, "\n"))
}

main()
