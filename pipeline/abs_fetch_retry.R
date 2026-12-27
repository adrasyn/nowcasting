# Retry the live ABS batch before it can reach the model or vintage writes.
retry_abs_fetch <- function(fetch, delays = c(30, 90)) {
  for (attempt in seq_len(length(delays) + 1L)) {
    result <- tryCatch(
      withCallingHandlers(fetch(), warning = function(warning) {
        message("ABS fetch warning: ", conditionMessage(warning))
        invokeRestart("muffleWarning")
      }),
      abs_fetch_incomplete = identity
    )
    if (!inherits(result, "abs_fetch_incomplete")) return(result)
    if (attempt > length(delays)) stop(result)

    message(conditionMessage(result))
    message(sprintf("Retrying the live ABS batch in %s seconds.", delays[[attempt]]))
    Sys.sleep(delays[[attempt]])
  }
}
