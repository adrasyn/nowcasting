"""Publisher release metadata shared by model cutoffs and indicator displays."""

from datetime import date, datetime, time, timedelta
import json
from pathlib import Path
from zoneinfo import ZoneInfo

SYDNEY = ZoneInfo("Australia/Sydney")
ROOT = Path(__file__).resolve().parents[3]
CALENDAR = ROOT / "release_calendar.json"
RBA_METADATA = ROOT / "nowcasting_v2/data_raw/rba_releases.json"
ABS_METADATA = ROOT / "nowcasting_v2/data_raw/abs_releases.json"
ALIASES = {
    "building_approvals": "building_app", "exports": "export", "imports": "export",
    "employment": "emp", "unemployment_rate": "ue",
    "job_ads": "anz_ads", "nab_conditions": "nab_cond", "cpi_monthly_live": "cpi",
}


def release_calendar():
    calendar = json.loads(CALENDAR.read_text())["series"]
    for path in (RBA_METADATA, ABS_METADATA):
        if not path.exists():
            continue
        for key, months in json.loads(path.read_text())["series"].items():
            entries = calendar.setdefault(key, {})
            for month, entry in months.items():
                old = entries.get(month, {})
                # A later table can revise a value. Its date is retained as
                # retrieval evidence, never made the original release date.
                entries[month] = {**old, **entry} if path == ABS_METADATA else {**entry, **old}
    return calendar


def cutoff_bound(value: str) -> datetime:
    """Date-only publications are safe by the next Sydney midnight."""
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value) + timedelta(days=1), time(), SYDNEY)
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        raise ValueError(f"Release timestamp needs an explicit offset: {value}")
    return instant.astimezone(SYDNEY)


def display_date(value: str) -> str:
    return value if len(value) == 10 else datetime.fromisoformat(value).astimezone(SYDNEY).date().isoformat()


def apply_display_dates(row: dict, calendar: dict) -> None:
    """Apply exact metadata for the observation shown on the card."""
    key = ALIASES.get(row["id"], row["id"])
    if key == "nab_emp":
        row["name"] = "NAB Employment"
    if key == "nab_cu":
        row["name"] = "Capacity utilisation"
        row["unit"] = "%"
    if key == "nab_stocks":
        row.pop("next_release_estimate", None)
        row.pop("next_release_basis", None)
    if not row["series"]:
        return
    latest = row["series"][-1]
    month = latest["date"][:7]
    metadata = calendar.get(key, {})
    current = metadata.get(month, {})
    published = current.get("published_at")
    if published:
        row["last_release_date"] = display_date(published)
        row["release_date_source"] = current["source"]
        if len(published) != 10:
            row["last_release_at"] = published
    if current.get("provisional"):
        row["series"] = [*row["series"][:-1], {**latest, "provisional": True}]
        row["data_note"] = "Preliminary RBA estimate."
    year, number = map(int, month.split("-"))
    following = f"{year + (number == 12):04d}-{number % 12 + 1:02d}"
    next_release = metadata.get(following, {}).get("scheduled_at")
    if next_release:
        row["next_release_estimate"] = display_date(next_release)
        source = metadata[following]["source"]
        row["next_release_basis"] = "abs_calendar" if "www.abs.gov.au/" in source else "publisher_calendar"
        if len(next_release) != 10:
            row["next_release_at"] = next_release
    elif key == "aig_pmi" and month == "2026-11":
        row.pop("next_release_estimate", None)
        row.pop("next_release_basis", None)
