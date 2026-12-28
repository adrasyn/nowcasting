.release_calendar <- function(path = "../release_calendar.json",
                              rba_path = "data_raw/rba_releases.json",
                              abs_path = "data_raw/abs_releases.json") {
  read_series <- function(file) {
    if (file.exists(file)) jsonlite::fromJSON(file, simplifyVector = FALSE)$series else list()
  }
  calendar <- utils::modifyList(read_series(path), read_series(rba_path))
  utils::modifyList(calendar, read_series(abs_path))
}

.release_instant <- function(value) {
  if (is.null(value)) return(as.POSIXct(NA))
  if (grepl("^\\d{4}-\\d{2}-\\d{2}$", value)) {
    # A publication date without a clock time is only certain the next day.
    return(as.POSIXct(as.character(as.Date(value) + 1), tz = "Australia/Sydney"))
  }
  value <- sub("Z$", "+0000", sub("([+-]\\d{2}):(\\d{2})$", "\\1\\2", value))
  result <- as.POSIXct(value, format = "%Y-%m-%dT%H:%M:%S%z", tz = "UTC")
  if (is.na(result)) stop("Invalid publication timestamp: ", value)
  result
}

.released_by <- function(entry, cutoff) {
  published <- .release_instant(entry$published_at)
  scheduled <- .release_instant(entry$scheduled_at)
  observed <- .release_instant(entry$observed_at)
  bounds <- c(published, scheduled, observed)
  bounds <- bounds[!is.na(bounds)]
  length(bounds) > 0L && max(bounds) <= cutoff
}
