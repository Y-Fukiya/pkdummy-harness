library(shiny)
suppressPackageStartupMessages(library(jsonlite))

catalog <- fromJSON("data/catalog.json")
bundle <- fromJSON("data/manifest.json", simplifyVector = FALSE)
read_metadata <- function(slug) fromJSON(file.path("data", slug, "metadata.json"), simplifyVector = FALSE)
read_result <- function(slug, name) read.csv(file.path("data", slug, paste0(name, ".csv")), check.names = FALSE)
display_value <- function(value) if (is.null(value) || !length(value)) "未記録" else as.character(value)

ui <- fluidPage(
  tags$head(tags$title("PK sample explorer | pkdummy-harness"),
    tags$script(HTML("document.addEventListener('DOMContentLoaded', function () { const base = new URL('../', window.parent.location.href); document.querySelectorAll('[data-doc]').forEach(function (a) { a.href = new URL(a.dataset.doc, base).href; }); });")),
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
  div(class = "hero",
    div(class = "eyebrow", "PKDUMMY-HARNESS / SHINYLIVE FOR R"),
    h1("37薬剤のPKサンプルを探索する"),
    p("R/mrgsolveで生成した単回投与の仮想データ。薬剤ごとの濃度推移、採血データ、実行設定と検証結果を確認できます。"),
    tags$a(href = "../../", `data-doc` = "./", target = "_top", "ドキュメント"),
    tags$a(href = "../../guide/#ai", `data-doc` = "guide/#ai", target = "_top", "AIで実行する"),
    tags$a(href = "../../guide/#r", `data-doc` = "guide/#r", target = "_top", "AIなしでRを実行する")
  ),
  sidebarLayout(
    sidebarPanel(width = 3,
      selectInput("drug", "薬剤", choices = setNames(catalog$slug, paste(catalog$name, "·", catalog$route)), selected = "alprazolam"),
      radioButtons("scale", "濃度軸", choices = c("線形" = "linear", "対数" = "log"), inline = TRUE),
      selectInput("subject", "採血データの被験者", choices = c("全50例" = "all")),
      radioButtons("measure", "採血データの表示値", choices = c("観測fixture (DV)" = "DV", "モデル予測 (IPRED)" = "IPRED")),
      hr(),
      downloadButton("download_samples", "採血CSVを保存"), br(),
      downloadButton("download_profiles", "推移の要約CSVを保存"), br(),
      downloadButton("download_metadata", "設定・出典・検証を保存"),
      p(class = "muted", "CSVは選択薬剤の全被験者分です。表示の丸めを適用せず保存します。"),
      hr(),
      p(class = "muted", paste("生成日時 (UTC):", bundle$created_at)),
      p(class = "muted", paste("ハーネス", bundle$harness_version, "／ seed", bundle$seed)),
      p(class = "muted", "ブラウザ内ではR/Shinyが保存済み結果を読み込みます。mrgsolveの再実行はローカルRで行います。")
    ),
    mainPanel(width = 9,
      uiOutput("metrics"),
      tabsetPanel(
        tabPanel("濃度推移",
          div(class = "card", h3("モデル予測の分布"),
              p(class = "muted", "全50例のIPRED中央値と5–95パーセンタイル。帯は個体間の分布であり、信頼区間ではありません。"),
              plotOutput("profile", height = "350px"),
              p(class = "muted", "表示用に計算グリッドから最大201点を選びました。静注ボーラスの曲線は投与直後のモデル値（0+）から開始します。対数軸には正の予測値を表示します。")),
          div(class = "card", h3("採血時点の濃度"), plotOutput("observations", height = "300px"),
              p(class = "muted", "全薬剤で同じ10時点（0、0.5、1、2、4、8、12、24、48、72 h）の採血行を表示します。時刻0の採血は投与前です。CSVのIPRED_0PLUSは静注ボーラスの投与直後のモデル値です。"))
        ),
        tabPanel("採血データ", div(class = "card table-wrap", h3("選択した被験者のデータ"),
          p(class = "muted", "画面は先頭100行。全行はCSVで取得できます。"), tableOutput("sample_table"))),
        tabPanel("設定・出典", div(class = "card", h3("シミュレーション設定"), tableOutput("parameters"),
          div(class = "note", "経口のCL/VはCL/F・V/F（見かけ値）の場合があります。F1=1はモデル上の規約のことがあり、絶対バイオアベイラビリティ100%を意味しません。"),
          h4("投与・変動・採血設定"), verbatimTextOutput("run_settings"),
          h4("登録された出典"), uiOutput("sources"),
          p(class = "muted", "出典URLの登録だけでは値単位の検証済みを意味しません。保存されたpk.ymlのvalue_provenanceも確認してください。"),
          selectInput("source_file", "実行時の入力ファイル", choices = c("pk.yml", "spec", "targets.yml")),
          verbatimTextOutput("source_text"), downloadButton("download_input", "このYAMLを保存"))),
        tabPanel("検証結果", div(class = "card", h3("元の計算グリッド全体での検証"),
          uiOutput("validation_notes"),
          tags$a(href = "../../dose-review/", `data-doc` = "dose-review/", target = "_top", "37剤の比較表と過去の監査条件"),
          h4("何と比較したか"), div(class = "table-wrap", tableOutput("validation")),
          h4("AUCの外挿と観察期間"), uiOutput("window_note"),
          div(class = "table-wrap", tableOutput("coverage")),
          p("外挿率は最終評価可能時点から先の面積がAUC∞に占める割合です。20%超をこの教材の要確認条件とし、算出不能例も別に数えます。AUCの計算値が目標に近くても、観察期間が短い場合は外挿に依存します。"),
          h4("終末半減期の求め方"), uiOutput("fit_note"),
          tags$a(href = "../../features/#blq", `data-doc` = "features/#blq", target = "_top", "測定法の定量下限を使うBLQの実行例"),
          div(class = "table-wrap", tableOutput("terminal_fits")),
          p(class = "muted", "個人別の選択区間・判定は「設定・出典・検証を保存」のJSONにも収録しています。"))),
        tabPanel("37薬剤一覧", div(class = "card table-wrap", h3("公開サンプル一覧"), uiOutput("status_counts"), tableOutput("catalog_table"), tags$a(href = "../../dose-review/", `data-doc` = "dose-review/", target = "_top", "検証結果ページで37剤を比較する")))
      ),
      div(class = "note", "SDTM/ADaM/NCA/PopPK処理系の開発・検証用の合成データです。実患者の観測結果、投与量の推奨、臨床推論を提供するものではありません。")
    )
  )
)

server <- function(input, output, session) {
  metadata <- reactive({ req(input$drug %in% catalog$slug); read_metadata(input$drug) })
  profiles <- reactive({ req(metadata()); read_result(input$drug, "profiles") })
  samples <- reactive({ req(metadata()); read_result(input$drug, "samples") })
  observeEvent(input$drug, {
    ids <- sort(unique(samples()$ID))
    updateSelectInput(session, "subject", choices = c(setNames("all", paste0("全", length(ids), "例")), setNames(as.character(ids), paste("ID", ids))), selected = "all")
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
    div(class = "metrics", metric(m$name, route, "投与経路"),
        metric("仮想被験者", m$run$counts$subjects, "単回投与 / mrgsolve"),
        metric("計算期間", paste0(max(profiles()$TIME_H), " h"), "共通の採血データは72 hまで"),
        metric("今回のmrgsolve", m$validation$status, "50例・全計算グリッド"),
        metric("2026年12月2日 Python", m$historical_python_status, "変動なし・当時の判定法"))
  })
  output$profile <- renderPlot({
    p <- profiles()
    log_axis <- identical(input$scale, "log")
    if (log_axis) p <- p[p$IPRED_P05 > 0 & p$IPRED_MEDIAN > 0, , drop = FALSE]
    shiny::validate(need(nrow(p) > 1, "表示できる正の濃度がありません。線形軸を選択してください。"))
    par(mar = c(4, 4.7, 1, 1), fg = "#536c7b", col.axis = "#536c7b", col.lab = "#173345")
    plot(p$TIME_H, p$IPRED_MEDIAN, type = "n", log = if (log_axis) "y" else "",
         xlab = "Time after dose (h)", ylab = paste("IPRED (", metadata()$run$units$concentration, ")", sep = ""),
         ylim = range(p$IPRED_P05, p$IPRED_P95))
    grid(col = "#edf1f3")
    polygon(c(p$TIME_H, rev(p$TIME_H)), c(p$IPRED_P05, rev(p$IPRED_P95)), col = "#cce8e3", border = NA)
    lines(p$TIME_H, p$IPRED_MEDIAN, col = "#007f7a", lwd = 2.5)
    legend("topright", c("Median", "5–95 percentile"), col = c("#007f7a", "#cce8e3"), lwd = c(2.5, 9), bty = "n")
  }, res = 110)
  output$observations <- renderPlot({
    req(input$measure %in% c("DV", "IPRED"))
    data <- selected()
    log_axis <- identical(input$scale, "log")
    if (log_axis) data <- data[data[[input$measure]] > 0, , drop = FALSE]
    shiny::validate(need(nrow(data) > 0, "表示できる濃度がありません。"))
    par(mar = c(4, 4.7, 1, 1), fg = "#536c7b", col.axis = "#536c7b", col.lab = "#173345")
    plot(data$TIME_H, data[[input$measure]], pch = 16, cex = .6, col = "#007f7a66",
         log = if (log_axis) "y" else "", xlab = "Time after dose (h)",
         ylab = paste0(input$measure, " (", metadata()$run$units$concentration, ")"))
    grid(col = "#edf1f3")
  }, res = 110)
  output$sample_table <- renderTable(head(selected(), 100), digits = 6, striped = TRUE)
  output$status_counts <- renderUI({
    counts <- function(x) {
      by_status <- table(factor(x, levels = c("OK", "WARN", "FAILED")))
      paste(names(by_status), as.integer(by_status), sep = " ", collapse = "／")
    }
    tagList(p(paste("今回のmrgsolve（50例）", counts(catalog$validation_status))),
            p(paste("2026年12月2日のPython監査（変動なし）", counts(catalog$historical_python_status))))
  })
  output$catalog_table <- renderTable(data.frame(
    薬剤 = catalog$name, 経路 = catalog$route, 計算終了時刻h = catalog$t_end_h,
    今回のmrgsolve = catalog$validation_status, 旧Python監査 = catalog$historical_python_status,
    check.names = FALSE), striped = TRUE)

  output$parameters <- renderTable({
    m <- metadata(); theta <- m$spec$model$theta
    values <- c(theta, list(clearance_basis = m$pk$pk_parsed$clearance_basis,
                            volume_basis = m$pk$pk_parsed$volume_basis,
                            seed = m$run$settings$seed, mrgsolve_version = m$run$package_version))
    units <- c(CL = "L/h", V = "L", KA = "1/h", F1 = "fraction", ALAG1 = "h")
    unit <- unname(units[names(values)])
    unit[is.na(unit)] <- ""
    data.frame(Parameter = names(values), Value = vapply(values, display_value, character(1)), Unit = unit)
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
    if (is.null(value) || !length(value) || !is.finite(value)) return("算出不能")
    format(signif(value, digits), trim = TRUE)
  }
  output$validation_notes <- renderUI({
    m <- metadata()
    tagList(
      p(paste0("今回のmrgsolveは ", m$validation$status, "。薬剤の設定に従って個体差と残差誤差を生成し、50例のモデル予測（IPRED）を検査しました。")),
      p(paste0("12月2日のPython監査は ", m$historical_python_status,
               "。同じ典型値で個体差・残差誤差を切り、当時の終末3点と判定法で照合した記録です。対象集団、推定法、AUC外挿率の点検条件が異なります。")),
      p(paste0("臨床評価の登録状態：", m$run$fixture_context$simulation_validity$status,
               "。以下の判定は合成データの数値検査です。"))
    )
  })
  output$validation <- renderTable({
    items <- metadata()$validation$comparisons
    req(length(items))
    labels <- c("targets.auc" = "設定の目標AUC", "targets.t_half" = "設定の目標半減期",
                "pk_parsed.half_life_h" = "出典から採用した半減期",
                "derived.ke_1_per_h implied half-life" = "CL/Vによる消失半減期",
                "derived.CL_abs implied AUC" = "用量・F・CLによるAUC",
                "targets.cmax" = "設定の目標Cmax", "targets.tmax" = "設定の目標Tmax")
    rows <- lapply(items, function(x) {
      label <- if (x$label %in% names(labels)) unname(labels[x$label]) else x$label
      status <- x$status
      if (grepl("auc", x$label, ignore.case = TRUE) && metadata()$validation$summary$n_auc_extrapolated_gt20 > 0) {
        status <- paste(status, "（外挿率要確認）")
      }
      data.frame(比較対象 = label, 計算値 = fmt(x$observed), 比較値 = fmt(x$expected), 単位 = x$unit,
                 相対差 = if (is.null(x$rel_error)) "算出不能" else paste0(fmt(100 * x$rel_error, 3), "%"),
                 判定 = status, check.names = FALSE)
    })
    # Combine comparisons only when the unrounded numbers and units coincide.
    key <- vapply(items, function(x) as.character(toJSON(x[names(x) != "label"], auto_unbox = TRUE, digits = NA)), character(1))
    do.call(rbind, lapply(unique(key), function(k) {
      matched <- do.call(rbind, rows[key == k]); matched$比較対象[1] <- paste(matched$比較対象, collapse = " ／ ")
      matched[1, , drop = FALSE]
    }))
  }, striped = TRUE)
  output$window_note <- renderUI({
    m <- metadata()
    p(paste0("共通の採血は72 hまでの10時点です。濃度曲線と上段の判定には各薬剤のspecの計算終了時刻（",
      fmt(m$spec$sampling$t_end_h, 7), " h）と刻み（", fmt(m$spec$sampling$dt_h),
      " h）を使用し、端数は次の刻みまで延長します。この期間は当時のテンプレートに由来し、薬剤ごとの臨床採血期間を示すものではありません。下段は共通の10時点のモデル値（ボーラスの時刻0は0+）だけを使った結果です。疎な採血ではAUCの台形近似や終末相の推定も変わります。"))
  })
  output$coverage <- renderTable({
    m <- metadata()
    coverage_row <- function(label, horizon, x) data.frame(
      時点 = label, 終了時刻h = fmt(horizon, 7), 算出可能例 = paste0(x$n_auc_inf_estimable, "/", x$n_subjects),
      外挿率中央値 = paste0(fmt(x$auc_extrapolated_pct_median), if (!is.null(x$auc_extrapolated_pct_median)) "%"),
      外挿率最大 = paste0(fmt(x$auc_extrapolated_pct_max), if (!is.null(x$auc_extrapolated_pct_max)) "%"),
      `外挿率20%超の例数` = x$n_auc_extrapolated_gt20, check.names = FALSE)
    rbind(coverage_row("元の計算グリッド", max(profiles()$TIME_H), m$validation$summary),
          coverage_row("共通の採血時点", max(samples()$TIME_H), m$sampled_ipred_summary))
  }, striped = TRUE)
  output$fit_note <- renderUI({
    m <- metadata(); x <- m$validation$summary
    assay <- if (is.null(x$assay_lloq)) "測定法の定量下限は未設定です。" else
      paste0("測定法の定量下限は ", fmt(x$assay_lloq), " ", x$concentration_unit, " です。")
    declared <- switch(display_value(x$half_life_target_declared_summary),
      arithmetic_mean = paste0("算術平均（同じ50例の算術平均は ", fmt(x$half_life_at_declared_target_summary_h), " h）"),
      range_midpoint_fixture = "出典範囲の中点", reported_approximate = "出典の概数",
      display_value(x$half_life_target_declared_summary))
    p(paste0("個人ごとにピーク後の評価可能な末尾3点以上から、負の傾きと調整済みR²で連続区間を選びます。数値誤差域と定量下限未満の値を除きます。", assay,
             " 半減期を推定できたのは ", x$n_lambda_z_estimable, "/", x$n_subjects, " 例です。ビューアは全薬剤で明示的に個人別半減期の中央値（", fmt(x$half_life_comparison_observed_h), " h）を目標値と比較します。targets.ymlに記録された目標の要約は", declared, "です。選んだ区間の調整済みR²が",
             fmt(x$lambda_z_adj_r2_review_threshold), "未満の要確認例は", x$n_lambda_z_low_fit, "例です。"))
  })
  output$terminal_fits <- renderTable({
    fits <- metadata()$validation$subject_metrics
    if (!is.null(input$subject) && input$subject != "all") fits <- fits[input$subject]
    do.call(rbind, lapply(fits, function(x) data.frame(
      ID = x$subject_id, 点数 = x$lambda_z_n_points, 開始h = fmt(x$lambda_z_start_h), 終了h = fmt(x$lambda_z_end_h),
      調整済みR2 = fmt(x$lambda_z_adj_r2, 6), 半減期h = fmt(x$half_life_h),
      除外理由 = if (is.null(x$lambda_z_reason)) "" else x$lambda_z_reason, check.names = FALSE)))
  }, striped = TRUE)
  output$download_samples <- downloadHandler(function() paste0(input$drug, "_samples.csv"), function(file) file.copy(file.path("data", input$drug, "samples.csv"), file), contentType = "text/csv")
  output$download_profiles <- downloadHandler(function() paste0(input$drug, "_profiles.csv"), function(file) file.copy(file.path("data", input$drug, "profiles.csv"), file), contentType = "text/csv")
  output$download_metadata <- downloadHandler(function() paste0(input$drug, "_metadata.json"), function(file) file.copy(file.path("data", input$drug, "metadata.json"), file), contentType = "application/json")
  output$download_input <- downloadHandler(function() source_name(), function(file) writeLines(metadata()$inputs[[source_name()]]$text, file, sep = ""), contentType = "text/yaml")
}

shinyApp(ui, server)
