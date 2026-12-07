import pandas as pd
from nyfed.au.build import _as_of


def test_double_release_uses_observed_dates_not_the_ordinary_lag():
    ads = pd.Series([122.4, 127.4, 123.3], index=pd.to_datetime(
        ["2026-09-01", "2026-10-01", "2026-11-01"]))
    dates = {"job_ads": {"2026-10-01": "2026-12-07", "2026-11-01": "2026-12-07"}}
    assert list(_as_of({"job_ads": ads}, pd.Timestamp("2026-12-06"), {"job_ads": 37}, dates)["job_ads"]) == [122.4]
    assert list(_as_of({"job_ads": ads}, pd.Timestamp("2026-12-07"), {"job_ads": 37}, dates)["job_ads"]) == list(ads)
