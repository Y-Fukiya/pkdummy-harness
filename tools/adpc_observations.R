excluded_adpc_rows <- function(d) {
  excluded <- rep(FALSE, nrow(d))
  # Existing PC exports can retain the original status/qualifier beside AVAL.
  fields <- names(d)[toupper(names(d)) %in% c("MDV", "PCMDV", "BLQ", "CENS", "PCSTAT", "PCORRES", "PCSTRESC")]
  for (field in fields) {
    value <- toupper(trimws(as.character(d[[field]])))
    marked <- switch(toupper(field),
      PCSTAT = value %in% c("NOT DONE", "BLQ"),
      PCORRES = , PCSTRESC = value %in% c("BLQ", "BQL") |
        grepl("^<[[:space:]]*(L?LOQ|[+]?([0-9]*[.][0-9]+|[0-9]+)(E[+-]?[0-9]+)?)$", value),
      value %in% c("Y", "TRUE") | grepl("^0*1([.]0*)?$", value)
    )
    excluded <- excluded | marked
  }
  excluded
}

# Match the concentration units used by the Python NCA input writer.
concentration_scale <- function(unit) {
  key <- tolower(gsub(" ", "", unit, fixed = TRUE))
  key <- gsub("mcg", "ug", key, fixed = TRUE)
  key <- gsub("[\u00b5\u03bc]", "u", key)
  scales <- c("ng/ml" = 1000, "ug/ml" = 1, "mg/l" = 1, "mg/ml" = 0.001,
              "ug/l" = 1000, "ng/l" = 1e6, "g/l" = 0.001, "g/ml" = 1e-6)
  unname(scales[key])
}
