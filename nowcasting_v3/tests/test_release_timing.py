import pandas as pd
import pytest

from nyfed.au.build import Vintage
from nyfed.au.release_timing import apply_display_dates, release_calendar


def card(series, month, **fields):
    row = {"id": series, "series": [{"date": f"{month}-01", "value": 42}], **fields}
    apply_display_dates(row, release_calendar())
    return row


@pytest.mark.parametrize("series", ["credit", "credit_housing", "credit_business"])
def test_d2_november_release(series):
    row = card(series, "2026-11")
    assert row["last_release_date"] == "2026-12-21"
    assert row["next_release_at"] == "2027-01-29T11:30:00+11:00"
    assert row["next_release_basis"] == "publisher_calendar"


def test_c1_and_preliminary_i2():
    card_purchases = card("credit_card", "2026-10")
    assert card_purchases["last_release_date"] == "2026-12-07"
    assert card_purchases["next_release_at"] == "2027-01-12T11:30:00+11:00"
    commodity = card("commodity_prices", "2026-12")
    assert commodity["last_release_date"] == "2026-12-18"
    assert commodity["next_release_estimate"] == "2027-02-01"
    assert commodity["series"][-1]["provisional"] is True
    assert commodity["data_note"] == "Preliminary RBA estimate."


def test_nab_names_units_and_calendar():
    employment = card("nab_emp", "2026-11", name="NAB Employment conditions")
    capacity = card("nab_cu", "2026-11", name="Capacity utilization", unit="index")
    assert employment["name"] == "NAB Employment"
    assert (capacity["name"], capacity["unit"]) == ("Capacity utilisation", "%")
    for row in [employment, capacity, card("nab_conditions", "2026-11")]:
        assert row["last_release_date"] == "2026-12-08"
        assert row["next_release_estimate"] == "2027-01-25"
    stocks = card("nab_stocks", "2026-05", next_release_estimate="2027-01-25")
    assert "next_release_estimate" not in stocks


def test_survey_publisher_dates():
    aig = card("aig_pmi", "2026-11", next_release_estimate="2027-01-06")
    assert aig["last_release_at"] == "2026-12-02T09:00:00+11:00"
    assert "next_release_estimate" not in aig
    anz = card("job_ads", "2026-11")
    assert (anz["last_release_date"], anz["next_release_estimate"]) == ("2026-12-07", "2027-01-18")
    assert card("wmi_sent", "2026-12")["last_release_date"] == "2026-12-15"


def test_observations_wait_until_source_release_in_sydney():
    calendar = release_calendar()
    vintage = Vintage(
        series={
            "exports": pd.Series([48_037.0], index=pd.to_datetime(["2026-10-01"])),
            "household_spending": pd.Series([100.0, 101.0], index=pd.to_datetime(["2026-10-01", "2026-11-01"])),
        },
        deflator_sources={},
        release_dates={
            "exports": {"2026-10-01": calendar["export"]["2026-10"]["published_at"]},
            "household_spending": {"2026-11-01": calendar["household_spending"]["2026-11"]["scheduled_at"]},
        },
    )
    assert vintage.as_of("2026-12-03", cutoff="2026-12-03T00:29:59Z").series["exports"].empty
    assert len(vintage.as_of("2026-12-03", cutoff="2026-12-03T00:30:00Z").series["exports"]) == 1
    for day, cutoff in [("2027-01-11", "2027-01-11T23:59:59+11:00"), ("2027-01-12", "2027-01-12T00:29:59Z")]:
        assert vintage.as_of(day, cutoff=cutoff).series["household_spending"].tolist() == [100.0]
    assert vintage.as_of("2027-01-12", cutoff="2027-01-12T00:30:00Z").series["household_spending"].tolist() == [100.0, 101.0]


def test_frozen_date_only_vintage_retains_original_cutoff():
    vintage = Vintage(
        series={"exports": pd.Series([48_037.0], index=pd.to_datetime(["2026-10-01"]))},
        deflator_sources={},
        release_dates={"exports": {"2026-10-01": "2026-12-03"}},
    )
    assert len(vintage.as_of("2026-12-03").series["exports"]) == 1
    assert vintage.as_of("2026-12-03", cutoff="2026-12-03T23:59:59+11:00").series["exports"].empty
    assert len(vintage.as_of("2026-12-04", cutoff="2026-12-04T00:00:00+11:00").series["exports"]) == 1
