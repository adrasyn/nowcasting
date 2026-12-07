import pandas as pd
from nyfed.au.build import Vintage


def test_double_release_uses_observed_dates_and_preserves_earlier_vintage():
    ads = pd.Series([122.4, 127.4, 123.3], index=pd.to_datetime(
        ["2026-09-01", "2026-10-01", "2026-11-01"]))
    dates = {"job_ads": {"2026-10-01": "2026-12-07", "2026-11-01": "2026-12-07"}}
    editions = [{"issued": "2026-12-07", "changes": {
        "2026-09-01": {"before": 125.3, "after": 122.4},
        "2026-10-01": {"before": None, "after": 127.4},
        "2026-11-01": {"before": None, "after": 123.3},
    }}]
    vintage = Vintage(series={"job_ads": ads}, deflator_sources={},
                      release_dates=dates, job_ads_releases=editions)
    assert list(vintage.as_of("2026-12-06").series["job_ads"]) == [125.3]
    assert list(vintage.as_of("2026-12-07").series["job_ads"]) == list(ads)
