"""Refresh ANZ's official Australian seasonal-adjusted job ads workbook."""
import argparse
import csv
from datetime import date, datetime
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit, unquote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE = "https://www.anz.com.au"
ARCHIVE = BASE + "/newsroom/media/archive/"
ROOT = Path(__file__).resolve().parents[1] / "data_raw"


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            a = dict(attrs)
            if a.get("href"):
                self.links.append(a)


def download(url):
    if urlsplit(url).hostname != "www.anz.com.au" or urlsplit(url).scheme != "https":
        raise ValueError("Expected an HTTPS ANZ source")
    with urlopen(Request(url, headers={"User-Agent": "Nowcast-ANZ/1.0"}), timeout=35) as res:
        if urlsplit(res.url).hostname not in ("www.anz.com.au", "www.exclusives.anz.com.au"):
            raise ValueError("Unexpected ANZ redirect target")
        data = res.read(8_000_001)
        if len(data) > 8_000_000:
            raise ValueError("ANZ download exceeds expected size")
        return data


def release_links(html):
    return list(dict.fromkeys(urljoin(BASE, a["href"]) for a in Links(html).links
                              if a.get("aria-label", "").casefold() == "article tag: job advertisements"
                              and re.match(r"^/newsroom/media/\d{4}/", a["href"])))


def release_info(html):
    dates = set(re.findall(r">\s*(\d{4}-\d{2}-\d{2})\s*<", html))
    workbooks = set(urljoin(BASE, a["href"]) for a in Links(html).links
                    if re.search(r"/jobads/.+\.xlsx$", unquote(urlsplit(a["href"]).path), re.I))
    if len(dates) != 1 or len(workbooks) != 1:
        raise ValueError("Expected one publication date and one official XLSX in the ANZ release")
    return date.fromisoformat(dates.pop()), workbooks.pop()


def shift_month(d, offset):
    y, m = divmod(d.year * 12 + d.month - 1 + offset, 12)
    return date(y, m + 1, 1)


def parse_workbook(data, issued):
    from openpyxl import load_workbook
    book = load_workbook(BytesIO(data), data_only=True, read_only=True)
    try:
        rows = iter(book["ANZ-Indeed Australian Job Ads"].values)
        if "2019=100" not in str(next(rows)[0]):
            raise ValueError("Unexpected ANZ index base")
        next(rows)
        if [str(v).strip().casefold() for v in next(rows)[1:4]] != ["original", "seasonal adjusted", "trend"]:
            raise ValueError("Unexpected ANZ column layout")
        result = {}
        for row in rows:
            when, value = row[0], row[2]
            if when is None or (isinstance(when, str) and when.startswith("Source:") and value is None):
                continue
            if not isinstance(when, datetime) or when.day != 1 or not isinstance(value, (int, float)) or not 1 < value < 400:
                raise ValueError("Invalid ANZ monthly level")
            key = when.date()
            if key in result or key >= issued.replace(day=1):
                raise ValueError("Duplicate or unreleased ANZ month")
            result[key] = value
        if not result or any(shift_month(a, 1) != b for a, b in zip(sorted(result), sorted(result)[1:])):
            raise ValueError("ANZ workbook has a gap")
        return result
    finally:
        book.close()


def refresh(root, release, workbook, issued, data, today):
    if issued > today:
        raise ValueError("ANZ release is dated in the future")
    source = parse_workbook(data, issued)
    series = root / "anz_ads.csv"
    ledger = root / "anz_ads.releases.json"
    with series.open(newline="") as f:
        old = {date.fromisoformat(row["date"]): row["value"] for row in csv.DictReader(f)}
    meta = json.loads(ledger.read_text()) if ledger.exists() else {"releases": [], "first_released": {}}
    previous_last, latest = max(old), max(source)
    digest = sha256(data).hexdigest()
    prior = meta["releases"][-1] if meta["releases"] else None
    if latest < previous_last or (prior and issued.isoformat() < prior["issued"]):
        return False
    if prior and prior["sha256"] == digest:
        return False
    if len(set(old) & set(source)) < 12:
        raise ValueError("Insufficient ANZ overlap")
    if shift_month(previous_last, 3) < latest:
        raise ValueError("More than three missing ANZ months; check release provenance manually")
    # Adopt the latest workbook's recent seasonal revisions together, not just
    # the new rows. Keep the older history and prior vintage values intact.
    new = dict(old)
    changes = {}
    for month, value in sorted(source.items()):
        if month < shift_month(previous_last, -2):
            continue
        before = old.get(month)
        if before is not None and abs(float(before) - value) > 15:
            raise ValueError(f"Unexpectedly large ANZ revision at {month}")
        if before is not None and abs(float(before) - value) < 1e-9:
            continue
        changes[month.isoformat()] = {"before": float(before) if before is not None else None, "after": value}
        new[month] = repr(value)
        if before is None:
            meta["first_released"][month.isoformat()] = issued.isoformat()
    if not changes:
        return False
    meta["releases"].append({"issued": issued.isoformat(), "release": release, "workbook": workbook,
                              "sha256": digest, "changes": changes})
    with series.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(("date", "value"))
        out.writerows(sorted(new.items()))
    ledger.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release")
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args()
    candidates = [args.release] if args.release else release_links(download(ARCHIVE).decode())
    if not candidates:
        raise ValueError("No Job Advertisements releases found in the official ANZ archive")
    release = candidates[0]
    issued, workbook = release_info(download(release).decode())
    today = datetime.now(ZoneInfo("Australia/Sydney")).date()
    changed = refresh(args.root, release, workbook, issued, download(workbook), today)
    print(f"ANZ Job Ads {issued}: {'updated' if changed else 'already current'}")


if __name__ == "__main__":
    main()
