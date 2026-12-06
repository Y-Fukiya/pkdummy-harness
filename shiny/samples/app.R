library(shiny)
suppressPackageStartupMessages(library(jsonlite))

catalog <- fromJSON("data/catalog.json")
bundle <- fromJSON("data/manifest.json", simplifyVector = FALSE)
read_metadata <- function(slug) fromJSON(file.path("data", slug, "metadata.json"), simplifyVector = FALSE)
read_result <- function(slug, name) read.csv(file.path("data", slug, paste0(name, ".csv")), check.names = FALSE)
messages <- read.delim("messages.tsv", stringsAsFactors = FALSE, fileEncoding = "UTF-8", quote = "")
rownames(messages) <- messages$key
translator <- function(language) {
  dictionary <- setNames(messages[[language]], messages$key)
  function(key, ...) {
    value <- unname(dictionary[key])
    stopifnot(!anyNA(value))
    if (nargs() == 1L) value else sprintf(value, ...)
  }
}

subject_count <- function(n, tr, all = FALSE) {
  key <- if (n == 1L) "one_subject" else if (all) "all_subjects" else "subject_count"
  tr(key, n)
}

ui <- fluidPage(
  tags$head(tags$title("PK sample explorer | pkdummy-harness"),
    includeScript("viewer-navigation.js"),
    tags$style(HTML('
    :root { --ink:#173345; --teal:#007f7a; --muted:#5d7181; }
    body { background:#f3f6f8; color:var(--ink); font-family:system-ui,-apple-system,sans-serif; }
    .container-fluid { max-width:1420px; padding:0 28px 36px; }
    .hero { margin:0 -28px 26px; padding:30px 36px; background:#143448; color:white; }
    .hero h1 { font-size:32px; font-weight:650; margin:10px 0; letter-spacing:-.7px; }
    .hero p { color:#cbdde5; max-width:900px; line-height:1.8; }
    .hero a { color:#a9e5df; margin-right:22px; }
    .eyebrow { letter-spacing:2px; font-size:11px; font-weight:700; color:#a9e5df; }
    .well { background:white; border:1px solid #dce5ea; box-shadow:none; border-radius:12px; padding:22px; }
    .card { background:white; border:1px solid #dce5ea; border-radius:12px; padding:22px; margin-bottom:18px; }
    .metrics { display:flex; gap:12px; flex-wrap:wrap; margin:0 0 20px; }
    .metric { flex:1; min-width:140px; background:white; border:1px solid #dce5ea; border-radius:10px; padding:16px; }
    .metric strong { display:block; font-size:24px; color:var(--teal); margin:5px 0; }
    .muted, .metric span { color:var(--muted); font-size:12px; }
    .note { border-left:3px solid #c58824; background:#fff8e9; padding:12px 16px; margin:16px 0; line-height:1.8; }
    .nav-tabs { margin-bottom:20px; } .nav-tabs > li > a { color:var(--ink); }
    .nav-tabs > li.active > a { color:var(--teal); font-weight:700; }
    h3 { font-size:20px; } h4 { font-size:15px; font-weight:650; }
    .btn-default { border-color:#abc7c9; color:#006e69; margin:3px 0; }
    table { font-size:12px; } .table-wrap { overflow:auto; }
    pre { background:#f6f8fa; font-size:12px; max-height:460px; overflow:auto; white-space:pre-wrap; word-break:break-word; }
    @media(max-width:767px) { .container-fluid { padding:0 14px 24px; } .hero { margin:0 -14px 20px; padding:24px; } .hero h1 { font-size:27px; } }
  '))),
  uiOutput("viewer")
)

viewer_ui <- function(context, tr) {
  language <- context$language
  other_language <- if (language == "en") "ja" else "en"
  doc_link <- function(path, key) {
    prefix <- if (language == "en") "en/" else ""
    tags$a(href = paste0(context$docsBase, prefix, path), target = "_top", tr(key))
  }
  initial_drug <- if (context$drug %in% catalog$slug) context$drug else "alprazolam"
  tabs <- c("profiles", "samples", "settings", "validation", "catalog")
  initial_tab <- if (context$tab %in% tabs) context$tab else "profiles"
  tagList(
    div(class = "hero",
      div(class = "eyebrow", "PKDUMMY-HARNESS / SHINYLIVE FOR R"),
      h1(tr("title")),
      p(tr("intro")),
      doc_link("", "docs"),
      doc_link("guide/#ai", "run_ai"),
      doc_link("guide/#r", "run_r"),
      tags$a(id = "viewer-language", href = context$switchUrl, hreflang = other_language,
             lang = other_language, target = "_top", if (other_language == "ja") "日本語" else "English")
    ),
    sidebarLayout(
      sidebarPanel(width = 3,
        selectInput("drug", tr("drug"), choices = setNames(catalog$slug, paste(catalog$name, "·", catalog$route)), selected = initial_drug),
        radioButtons("scale", tr("axis"), choices = setNames(c("linear", "log"), tr(c("linear", "log"))), inline = TRUE),
        selectInput("subject", tr("subject"), choices = setNames("all", subject_count(bundle$subjects_per_drug, tr, all = TRUE))),
        radioButtons("measure", tr("measure"), choices = setNames(c("DV", "IPRED"), tr(c("dv", "ipred")))),
        hr(),
        downloadButton("download_samples", tr("download_samples")), br(),
        downloadButton("download_profiles", tr("download_profiles")), br(),
        downloadButton("download_metadata", tr("download_metadata")),
        p(class = "muted", tr("download_note")),
        hr(),
        p(class = "muted", paste(tr("generated"), bundle$created_at)),
        p(class = "muted", paste(tr("harness"), bundle$harness_version, "/ seed", bundle$seed)),
        p(class = "muted", tr("offline_note"))
      ),
      mainPanel(width = 9,
        uiOutput("metrics"),
        tabsetPanel(id = "viewer_tab", selected = initial_tab,
          tabPanel(tr("profiles"), value = "profiles",
            div(class = "card", h3(tr("distribution")),
                p(class = "muted", tr("band_note", tolower(subject_count(bundle$subjects_per_drug, tr, all = TRUE)))),
                plotOutput("profile", height = "350px"),
                p(class = "muted", tr("grid_note"))),
            div(class = "card", h3(tr("sample_concs")), plotOutput("observations", height = "300px"),
                p(class = "muted", tr("sample_times")))
          ),
          tabPanel(tr("samples"), value = "samples", div(class = "card table-wrap", h3(tr("selected_subjects")),
            p(class = "muted", tr("row_limit")), tableOutput("sample_table"))),
          tabPanel(tr("settings"), value = "settings", div(class = "card", h3(tr("simulation_settings")), tableOutput("parameters"),
            div(class = "note", tr("basis_note")),
            h4(tr("run_settings")), verbatimTextOutput("run_settings"),
            h4(tr("sources")), uiOutput("sources"),
            p(class = "muted", tr("source_note")),
            selectInput("source_file", tr("input_file"), choices = c("pk.yml", "spec", "targets.yml")),
            verbatimTextOutput("source_text"), downloadButton("download_input", tr("download_input")))),
          tabPanel(tr("validation"), value = "validation", div(class = "card", h3(tr("full_validation")),
            uiOutput("validation_notes"),
            doc_link("dose-review/", "comparison_link"),
            h4(tr("comparisons")), div(class = "table-wrap", tableOutput("validation")),
            h4(tr("auc_window")), uiOutput("window_note"),
            div(class = "table-wrap", tableOutput("coverage")),
            p(tr("auc_note")),
            h4(tr("half_life_method")), uiOutput("fit_note"),
            doc_link("features/#blq", "blq_link"),
            div(class = "table-wrap", tableOutput("terminal_fits")),
            p(class = "muted", tr("interval_download")))),
          tabPanel(tr("catalog"), value = "catalog", div(class = "card table-wrap", h3(tr("catalog_heading")), uiOutput("status_counts"), tableOutput("catalog_table"), doc_link("dose-review/", "catalog_link")))
        ),
        div(class = "note", tr("scope"))
      )
    )
  )
}

server <- function(input, output, session) {
  context <- reactive({
    ctx <- req(input$viewer_context)
    req(ctx$language %in% c("ja", "en"))
    ctx
  })
  translate <- reactive(translator(context()$language))
  tr <- function(key, ...) translate()(key, ...)
  display_value <- function(value) if (is.null(value) || !length(value)) tr("not_recorded") else as.character(value)
  table_labels <- function(data) setNames(data, tr(names(data)))
  output$viewer <- renderUI(viewer_ui(context(), translate()))
  metadata <- reactive({ req(input$drug %in% catalog$slug); read_metadata(input$drug) })
  profiles <- reactive({ req(metadata()); read_result(input$drug, "profiles") })
  samples <- reactive({ req(metadata()); read_result(input$drug, "samples") })
  observeEvent(input$drug, {
    ids <- sort(unique(samples()$ID))
    updateSelectInput(session, "subject", choices = c(setNames("all", subject_count(length(ids), tr, all = TRUE)), setNames(as.character(ids), paste("ID", ids))), selected = "all")
  })
  selected <- reactive({
    data <- samples()
    if (!is.null(input$subject) && input$subject != "all") data <- data[as.character(data$ID) == input$subject, , drop = FALSE]
    data
  })
  output$metrics <- renderUI({
    m <- metadata()
    metric <- function(label, value, detail) div(class = "metric", span(label), strong(value), span(detail))
    route <- catalog$route[match(m$slug, catalog$slug)]
    div(class = "metrics", metric(m$name, route, tr("route")),
        metric(tr("subjects"), m$run$counts$subjects, tr("single_dose")),
        metric(tr("duration"), paste0(max(profiles()$TIME_H), " h"), tr("common_end")),
        metric(tr("current"), m$validation$status, tr("full_grid_subjects", subject_count(m$run$counts$subjects, tr))),
        metric(tr("historical_date"), m$historical_python_status, tr("historical_method")))
  })
  output$profile <- renderPlot({
    p <- profiles()
    log_axis <- identical(input$scale, "log")
    if (log_axis) p <- p[p$IPRED_P05 > 0 & p$IPRED_MEDIAN > 0, , drop = FALSE]
    shiny::validate(need(nrow(p) > 1, tr("positive_error")))
    par(mar = c(4, 4.7, 1, 1), fg = "#536c7b", col.axis = "#536c7b", col.lab = "#173345")
    plot(p$TIME_H, p$IPRED_MEDIAN, type = "n", log = if (log_axis) "y" else "",
         xlab = tr("time_after_dose"), ylab = paste("IPRED (", metadata()$run$units$concentration, ")", sep = ""),
         ylim = range(p$IPRED_P05, p$IPRED_P95))
    grid(col = "#edf1f3")
    polygon(c(p$TIME_H, rev(p$TIME_H)), c(p$IPRED_P05, rev(p$IPRED_P95)), col = "#cce8e3", border = NA)
    lines(p$TIME_H, p$IPRED_MEDIAN, col = "#007f7a", lwd = 2.5)
    legend("topright", tr(c("median", "percentile_band")), col = c("#007f7a", "#cce8e3"), lwd = c(2.5, 9), bty = "n")
  }, res = 110)
  output$observations <- renderPlot({
    req(input$measure %in% c("DV", "IPRED"))
    data <- selected()
    log_axis <- identical(input$scale, "log")
    if (log_axis) data <- data[data[[input$measure]] > 0, , drop = FALSE]
    shiny::validate(need(nrow(data) > 0, tr("observation_error")))
    par(mar = c(4, 4.7, 1, 1), fg = "#536c7b", col.axis = "#536c7b", col.lab = "#173345")
    plot(data$TIME_H, data[[input$measure]], pch = 16, cex = .6, col = "#007f7a66",
         log = if (log_axis) "y" else "", xlab = tr("time_after_dose"),
         ylab = paste0(input$measure, " (", metadata()$run$units$concentration, ")"))
    grid(col = "#edf1f3")
  }, res = 110)
  output$sample_table <- renderTable(head(selected(), 100), digits = 6, striped = TRUE)
  output$status_counts <- renderUI({
    counts <- function(x) {
      by_status <- table(factor(x, levels = c("OK", "WARN", "FAILED")))
      paste(names(by_status), as.integer(by_status), sep = " ", collapse = " / ")
    }
    tagList(p(paste(tr("current_cohort", subject_count(bundle$subjects_per_drug, tr)), counts(catalog$validation_status))),
            p(paste(tr("historical_counts"), counts(catalog$historical_python_status))))
  })
  output$catalog_table <- renderTable(table_labels(data.frame(
    drug = catalog$name, route = catalog$route, end_h = catalog$t_end_h,
    current = catalog$validation_status, historical = catalog$historical_python_status
  )), striped = TRUE)

  output$parameters <- renderTable({
    m <- metadata(); theta <- m$spec$model$theta
    basis_row <- function(label, basis) {
      value <- display_value(basis)
      if (value %in% c("unknown", "systemic", "apparent")) value <- tr(paste0("basis_", value))
      setNames(list(value), tr(label))
    }
    fixture_basis <- m$spec$model$fixture_clearance_basis
    values <- c(theta,
                basis_row("source_clearance_basis", m$pk$pk_parsed$clearance_basis),
                if (!is.null(fixture_basis)) basis_row("fixture_clearance_basis", fixture_basis),
                basis_row("source_volume_basis", m$pk$pk_parsed$volume_basis),
                list(seed = m$run$settings$seed, mrgsolve_version = m$run$package_version))
    units <- c(CL = "L/h", V = "L", KA = "1/h", F1 = "fraction", ALAG1 = "h")
    unit <- unname(units[names(values)])
    unit[is.na(unit)] <- ""
    table_labels(data.frame(parameter = names(values), value = vapply(values, display_value, character(1)), unit = unit))
  }, striped = TRUE)
  output$run_settings <- renderText({
    m <- metadata()
    toJSON(list(regimen = m$spec$regimen, iiv = m$spec$iiv, residual = m$spec$residual,
                sampling = m$spec$sampling, sampling_override = m$sampling_override),
           pretty = TRUE, auto_unbox = TRUE, digits = NA)
  })
  output$sources <- renderUI({
    tagList(lapply(metadata()$pk$sources, function(source) {
      if (is.null(source$url) || !grepl("^https://", source$url)) return(NULL)
      tags$p(tags$a(href = source$url, target = "_blank", rel = "noopener noreferrer", paste(source$id, source$url)))
    }))
  })
  source_name <- reactive({
    if (identical(input$source_file, "spec")) grep("^spec_pk1_", names(metadata()$inputs), value = TRUE)[1] else input$source_file
  })
  output$source_text <- renderText({ req(source_name()); metadata()$inputs[[source_name()]]$text })
  fmt <- function(value, digits = 4L) {
    if (is.null(value) || !length(value) || !is.finite(value)) return(tr("not_estimable"))
    format(signif(value, digits), trim = TRUE)
  }
  output$validation_notes <- renderUI({
    m <- metadata()
    tagList(
      p(tr("validation_note", m$validation$status, subject_count(m$run$counts$subjects, tr))),
      p(tr("audit_note", m$historical_python_status)),
      p(tr("clinical_note", m$run$fixture_context$simulation_validity$status))
    )
  })
  output$validation <- renderTable({
    items <- metadata()$validation$comparisons
    req(length(items))
    rows <- lapply(items, function(x) {
      label <- if (x$label %in% messages$key) tr(x$label) else x$label
      status <- x$status
      if (grepl("auc", x$label, ignore.case = TRUE) && metadata()$validation$summary$n_auc_extrapolated_gt20 > 0) {
        status <- paste(status, tr("extrapolation_flag"))
      }
      data.frame(target = label, observed = fmt(x$observed), expected = fmt(x$expected), unit = x$unit,
                 rel_error = if (is.null(x$rel_error)) tr("not_estimable") else paste0(fmt(100 * x$rel_error, 3), "%"),
                 status = status)
    })
    # Combine comparisons only when the unrounded numbers and units coincide.
    key <- vapply(items, function(x) as.character(toJSON(x[names(x) != "label"], auto_unbox = TRUE, digits = NA)), character(1))
    do.call(rbind, lapply(unique(key), function(k) {
      matched <- do.call(rbind, rows[key == k])
      matched$target[1] <- paste(matched$target, collapse = " / ")
      table_labels(matched[1, , drop = FALSE])
    }))
  }, striped = TRUE)
  output$window_note <- renderUI({
    m <- metadata()
    p(tr("window_note", fmt(m$spec$sampling$t_end_h, 7), fmt(m$spec$sampling$dt_h)))
  })
  output$coverage <- renderTable({
    m <- metadata()
    coverage_row <- function(label, horizon, x) table_labels(data.frame(
      grid = label, window_end = fmt(horizon, 7), estimable = paste0(x$n_auc_inf_estimable, "/", x$n_subjects),
      median_extra = paste0(fmt(x$auc_extrapolated_pct_median), if (!is.null(x$auc_extrapolated_pct_median)) "%"),
      max_extra = paste0(fmt(x$auc_extrapolated_pct_max), if (!is.null(x$auc_extrapolated_pct_max)) "%"),
      over_20 = x$n_auc_extrapolated_gt20))
    rbind(coverage_row(tr("full_grid"), max(profiles()$TIME_H), m$validation$summary),
          coverage_row(tr("sample_grid"), max(samples()$TIME_H), m$sampled_ipred_summary))
  }, striped = TRUE)
  output$fit_note <- renderUI({
    m <- metadata(); x <- m$validation$summary
    assay <- if (is.null(x$assay_lloq)) tr("no_lloq") else tr("lloq", fmt(x$assay_lloq), x$concentration_unit)
    summary_name <- display_value(x$half_life_target_declared_summary)
    declared <- if (summary_name == "arithmetic_mean") {
      tr("arithmetic_mean", subject_count(x$n_subjects, tr), fmt(x$half_life_at_declared_target_summary_h))
    } else if (summary_name %in% messages$key) tr(summary_name) else summary_name
    p(paste(tr("fit_method"), assay,
            tr("fit_result", x$n_lambda_z_estimable, x$n_subjects, fmt(x$half_life_comparison_observed_h),
               declared, fmt(x$lambda_z_adj_r2_review_threshold), x$n_lambda_z_low_fit)))
  })
  output$terminal_fits <- renderTable({
    fits <- metadata()$validation$subject_metrics
    if (!is.null(input$subject) && input$subject != "all") fits <- fits[input$subject]
    table_labels(do.call(rbind, lapply(fits, function(x) data.frame(
      ID = x$subject_id, points = x$lambda_z_n_points, start = fmt(x$lambda_z_start_h), end = fmt(x$lambda_z_end_h),
      adj_r2 = fmt(x$lambda_z_adj_r2, 6), half_life = fmt(x$half_life_h),
      reason = if (is.null(x$lambda_z_reason)) "" else x$lambda_z_reason))))
  }, striped = TRUE)
  output$download_samples <- downloadHandler(function() paste0(input$drug, "_samples.csv"), function(file) file.copy(file.path("data", input$drug, "samples.csv"), file), contentType = "text/csv")
  output$download_profiles <- downloadHandler(function() paste0(input$drug, "_profiles.csv"), function(file) file.copy(file.path("data", input$drug, "profiles.csv"), file), contentType = "text/csv")
  output$download_metadata <- downloadHandler(function() paste0(input$drug, "_metadata.json"), function(file) file.copy(file.path("data", input$drug, "metadata.json"), file), contentType = "application/json")
  output$download_input <- downloadHandler(function() source_name(), function(file) writeLines(metadata()$inputs[[source_name()]]$text, file, sep = ""), contentType = "text/yaml")
}

shinyApp(ui, server)
