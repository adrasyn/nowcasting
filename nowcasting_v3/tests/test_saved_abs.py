import json

import pandas as pd
import pytest

from nyfed.au import build, saved_abs
from nyfed.au.sources import AU_SERIES

def test_saved_abs_uses_recorded_history_and_preserves_publication_dates(tmp_path, monkeypatch):
    recorded = build.load_vintage(saved_abs.RECORDED)
    rows = []
    for source in AU_SERIES:
        if source.fetcher != "abs":
            continue
        values = recorded.series[source.key].dropna().tail(2)
        if source.key == "gdp":
            values.loc["2026-08-01"] = values.iloc[-1]
            values.loc["2026-09-01"] = 720867
        if source.key in {"exports", "imports"}:
            values.loc["2026-08-01"] = values.iloc[-1]
            values.loc["2026-09-01"] = values.iloc[-1]
            values.loc["2026-10-01"] = values.iloc[-1]
        rows.append({
            "id": source.key,
            "source": "ABS",
            "last_release_date": "2026-12-03",
            "series": [
                {"date": index.strftime("%Y-%m"), "value": value}
                for index, value in values.items()
            ],
        })
    quarter_cpi = recorded.deflator_sources["cpi_quarterly"].copy()
    quarter_cpi.loc["2026-09-01"] = 103.64
    monkeypatch.setattr(saved_abs, "read_v2_series", lambda name: quarter_cpi)
    snapshot = {
        "schema": "v3-indicators-1",
        "generated_at": "2026-12-21T00:00:00Z",
        "indicators": rows,
    }
    archived = tmp_path / "indicators_v3.json"
    archived.write_text(json.dumps(snapshot))
    saved = saved_abs.load_saved_abs(archived)
    assert set(saved.series) == {s.key for s in AU_SERIES if s.fetcher == "abs"}
    assert saved.series["gdp"].index[0] == pd.Timestamp("1959-09-01")
    assert saved.series["gdp"].index[-1] == pd.Timestamp("2026-09-01")
    assert saved.series["gdp"].iloc[-1] == 720867
    assert saved.deflator_sources["cpi_quarterly"].loc["2026-09-01"] == 103.64
    assert saved.as_of("2026-12-02").series["exports"].index[-1] == pd.Timestamp("2026-09-01")
    assert saved.as_of("2026-12-03").series["exports"].index[-1] == pd.Timestamp("2026-10-01")

    snapshot["generated_at"] = "2026-12-14T00:00:00Z"
    archived.write_text(json.dumps(snapshot))
    with pytest.raises(ValueError, match="21 December"):
        saved_abs.load_saved_abs(archived)


def test_saved_abs_bypasses_only_abs_fetches(monkeypatch):
    observed = pd.Series([1.0], index=pd.to_datetime(["2026-09-01"]))
    def unexpected(*args):
        pytest.fail("The ABS must not be contacted in saved mode")

    remote = []

    def fetch_non_abs(source):
        assert source.fetcher != "abs"
        remote.append(source.key)
        return observed

    monkeypatch.setattr(build, "_fetch_one", fetch_non_abs)
    monkeypatch.setattr(build, "fetch_trade_release", unexpected)
    monkeypatch.setattr(build, "fetch_deflator_sources", unexpected)
    saved = build.Vintage(
        series={s.key: observed for s in AU_SERIES if s.fetcher == "abs"},
        deflator_sources={"cpi_quarterly": observed},
        release_dates={"exports": {"2026-09-01": "2026-11-05"}},
    )
    result = build.fetch_vintage(saved_abs=saved)
    assert set(result.series) == {s.key for s in AU_SERIES}
    assert remote == [s.key for s in AU_SERIES if s.fetcher != "abs"]
    assert result.deflator_sources == saved.deflator_sources
    assert result.release_dates["exports"] == saved.release_dates["exports"]
