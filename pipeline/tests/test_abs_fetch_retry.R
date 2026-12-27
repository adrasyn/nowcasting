# Run from pipeline/ with: Rscript --vanilla tests/test_abs_fetch_retry.R
source("abs_fetch_retry.R")

counter <- 0L
messages <- capture.output(type = "message", {
  result <- retry_abs_fetch(function() {
    counter <<- counter + 1L
    if (counter == 1L) {
      warning("ABS connection failed")
      stop(errorCondition("ABS batch incomplete", class = "abs_fetch_incomplete"))
    }
    list(gdp = 10, employment = 20)
  }, delays = 0)
})
stopifnot(
  identical(counter, 2L),
  identical(result, list(gdp = 10, employment = 20)),
  any(grepl("ABS connection failed", messages, fixed = TRUE))
)

counter <- 0L
messages <- capture.output(type = "message", {
  failure <- tryCatch(retry_abs_fetch(function() {
    counter <<- counter + 1L
    stop(errorCondition("ABS batch incomplete", class = "abs_fetch_incomplete"))
  }, delays = c(0, 0)), error = identity)
})
stopifnot(identical(counter, 3L), inherits(failure, "abs_fetch_incomplete"))

counter <- 0L
failure <- tryCatch(retry_abs_fetch(function() {
  counter <<- counter + 1L
  stop("invalid input")
}, delays = c(0, 0)), error = identity)
stopifnot(identical(counter, 1L), identical(conditionMessage(failure), "invalid input"))
