"""Record verified release times for the latest observations fetched by v2."""

import csv
from datetime import datetime
import json
import math
from pathlib import Path
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nowcasting_v3"))
from nyfed.au.abs_release import ABS_RELEASES, SYDNEY, parse_abs_release

SERIES = {
    "5368.0": ("export",),
    "8731.0": ("building_app",),
    "5682.0": ("household_spending",),
    "6202.0": ("emp", "ft_emp", "pt_emp", "ue", "ud", "hours"),
}


def latest_observation(path):
    with path.open(newline="") as handle:
        return max(
            (row["date"] for row in csv.DictReader(handle) if math.isfinite(float(row["value"]))),
            default=None,
        )


def fetch_page(url):
    with urlopen(url, timeout=15) as response:
        return response.read().decode("utf-8")


def record_releases(raw, *, fetch=fetch_page, now=None):
    now = now or datetime.now(SYDNEY)
    sidecar = raw / "abs_releases.json"
    data = json.loads(sidecar.read_text()) if sidecar.exists() else {"series": {}}
    changed = False
    for catalogue, ids in SERIES.items():
        source = ABS_RELEASES[catalogue]
        try:
            month, issued = parse_abs_release(fetch(source), catalogue)
            if datetime.fromisoformat(issued) > now:
                raise ValueError("issue timestamp is in the future")
        except (OSError, ValueError) as exc:
            print(f"ABS {catalogue}: release metadata unavailable ({exc}); retaining prior dates and model fallback.", file=sys.stderr)
            continue
        for series in ids:
            if latest_observation(raw / f"{series}.csv") != month:
                continue
            periods = data["series"].setdefault(series, {})
            record = {"published_at": issued, "source": source}
            if periods.get(month[:7]) != record:
                periods[month[:7]] = record
                changed = True
    if changed:
        temp = sidecar.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        temp.replace(sidecar)


if __name__ == "__main__":
    record_releases(ROOT / "nowcasting_v2/data_raw")
