# Run from the repository root: Rscript --vanilla scripts/first_pk.R
# Simulation CSVs, manifests and the four-panel figure go in outputs/first_pk.
out_dir <- file.path("outputs", "first_pk")
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)

simulate <- function(stage, drug, flags = character()) {
  path <- file.path(out_dir, paste0(stage, ".csv"))
  args <- c("--vanilla", "tools/mrgsolve_runner.R", "--drug", drug, "--out", path,
            "--n-subjects", "3", "--t-end-h", "12", "--dt-h", "0.5", "--seed", "42", flags)
  status <- system2(file.path(R.home("bin"), "Rscript"), args)
  if (status != 0) stop(paste("Simulation failed:", stage), call. = FALSE)
  data <- read.csv(path)
  data[data$EVID == 0, ]
}

iv  <- simulate("iv",  "alfentanil", c("--no-iiv", "--no-residual"))
po  <- simulate("oral", "triazolam", c("--no-iiv", "--no-residual"))
iiv <- simulate("iiv", "triazolam", "--no-residual")
eps <- simulate("eps", "triazolam")

# Panels 3 and 4 use the same subjects, seed and observation times.
stopifnot(identical(iiv[c("ID", "time", "IPRED")], eps[c("ID", "time", "IPRED")]))
colours <- c("#006D77", "#B54929", "#6551A0")
figure <- file.path(out_dir, "first-pk.png")
png(figure, width = 1560, height = 1000, res = 145)
par(mfrow = c(2, 2), mar = c(4.1, 4.3, 3.0, 0.8), las = 1, bty = "l",
    col.axis = "#36444F", col.lab = "#263744", col.main = "#152F3A")

panel <- function(title, upper) {
  plot(NA, xlim = c(0, 12), ylim = c(0, upper), xaxs = "i", yaxs = "i",
       xlab = "Time after dose (h)", ylab = "Concentration (ng/mL)", main = title)
  abline(h = axTicks(2), col = "#E6ECEE", lwd = 0.7)
}

# IV has a predose observation at t=0. The open symbol is a calculated 0+ limit.
iv1 <- iv[iv$ID == 1 & iv$time > 0, ]
iv0 <- iv[iv$ID == 1 & iv$time == 0 & iv$DOSE_PHASE == "PREDOSE", ]
c0 <- iv0$IPRED_0PLUS
panel("1   IV bolus  |  Alfentanil", c0 * 1.08)
lines(c(0, iv1$time), c(c0, iv1$IPRED), col = colours[1], lwd = 2.4)
points(0, c0, pch = 1, col = colours[1], xpd = NA)
points(0, iv0$IPRED, pch = 16, col = colours[1], xpd = NA)
legend("topright", c("Calculated at 0+", "Predose at 0"), pch = c(1, 16),
       col = colours[1], bty = "n", cex = 0.8)

upper <- max(po$IPRED, iiv$IPRED, eps$DV) * 1.1
panel("2   Oral  |  Triazolam", upper)
po1 <- po[po$ID == 1, ]
lines(po1$time, po1$IPRED, col = colours[1], lwd = 2.4)
panel("3   Oral + IIV  |  Triazolam", upper)
for (id in unique(iiv$ID)) {
  rows <- iiv[iiv$ID == id, ]
  lines(rows$time, rows$IPRED, col = colours[id], lwd = 2, lty = id)
}
legend("topright", paste("ID", 1:3), col = colours, lwd = 2, lty = 1:3, bty = "n", cex = 0.8)
panel("4   Oral + IIV + EPS  |  ID 1", upper)
person <- eps[eps$ID == 1, ]
lines(person$time, person$IPRED, col = colours[1], lwd = 2.4)
points(person$time, person$DV, pch = 16, col = "#AE4828", cex = 0.7)
legend("topright", c("IPRED", "DV"), col = c(colours[1], "#AE4828"),
       lty = c(1, NA), pch = c(NA, 16), bty = "n", cex = 0.8)
invisible(dev.off())
cat("Figure:", figure, "\n")
