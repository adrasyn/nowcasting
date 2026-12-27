"""Assemble the ABS inputs already published before the December 2026 closure."""

import json
from pathlib import Path

import pandas as pd

from nyfed.au.build import Vintage, load_vintage
from nyfed.au.fetch_v2 import read_v2_series
from nyfed.au.sources import AU_SERIES

REPO = Path(__file__).resolve().parents[2]
RECORDED = REPO / "tests/fixtures/au/vintage"


def load_saved_abs(indicators_path: Path) -> Vintage:
    """Join the last published ABS observations to the same-series recording."""
    archived = load_vintage(RECORDED)
    snapshot = json.loads(indicators_path.read_text())
    if snapshot["schema"] != "v3-indicators-1" or snapshot["generated_at"][:10] != "2026-12-21":
        raise ValueError("Expected the published 21 December v3 indicator snapshot")

    rows = {row["id"]: row for row in snapshot["indicators"] if row["source"] == "ABS"}
    series = {}
    release_dates = {}
    for source in AU_SERIES:
        if source.fetcher != "abs":
            continue
        row = rows[source.key]
        dates = pd.to_datetime([item["date"] for item in row["series"]], format="%Y-%m")
        values = pd.Series([item["value"] for item in row["series"]], index=dates, dtype=float)
        history = archived.series[source.key].dropna()
        if (not dates.is_monotonic_increasing or dates.has_duplicates or values.isna().any()
                or not dates.isin(history.index).any() or dates[-1] < history.index[-1]):
            raise ValueError(f"Incomplete or incompatible ABS snapshot for {source.key}")
        series[source.key] = values.combine_first(history).sort_index()
        if source.key in {"exports", "imports"}:
            # This field came from the ABS release page, not a lag estimate.
            release_dates[source.key] = {dates[-1].date().isoformat(): row["last_release_date"]}
        print(f"  saved ABS {source.key}: through {dates[-1].date()}", flush=True)

    quarterly = read_v2_series("cpi_monthly").dropna()
    quarterly = quarterly[quarterly.index.month % 3 == 0]
    old_quarterly = archived.deflator_sources["cpi_quarterly"].dropna()
    overlap = quarterly.index.intersection(old_quarterly.index)
    if overlap.empty or not quarterly.loc[overlap].equals(old_quarterly.loc[overlap]):
        raise ValueError("Saved quarterly CPI does not match the recorded series")
    return Vintage(
        series=series,
        deflator_sources={
            **archived.deflator_sources,
            "cpi_monthly_live": series["cpi"],
            "cpi_quarterly": quarterly.combine_first(old_quarterly).sort_index(),
        },
        release_dates=release_dates,
    )
