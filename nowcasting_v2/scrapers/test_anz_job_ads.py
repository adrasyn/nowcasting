import datetime as dt
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from anz_job_ads import release_links, release_info, refresh


class JobAdsTests(unittest.TestCase):
    def test_two_month_release_and_revisions_are_one_atomic_vintage(self):
        from openpyxl import Workbook
        b = Workbook()
        s = b.active
        s.title = "ANZ-Indeed Australian Job Ads"
        s.append(["ANZ-Indeed Australian Job Ads (2019=100)"])
        s.append([])
        s.append([None, "Original", "Seasonal adjusted ", "Trend"])
        for n in range(1, 13):
            s.append([dt.datetime(2025, n, 1), 100, 100, 100])
        for n, v in [(1, 101), (2, 102), (3, 103)]:
            s.append([dt.datetime(2026, n, 1), 200, v, 300])
        f = BytesIO()
        b.save(f)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            csv = root / "anz_ads.csv"
            csv.write_text("date,value\n" + "".join(f"2025-{n:02}-01,100\n" for n in range(1, 13)) + "2026-01-01,100\n")
            issued = dt.date(2026, 4, 7)
            args = (root, 'article', 'workbook', issued, f.getvalue(), issued)
            self.assertTrue(refresh(*args))
            self.assertFalse(refresh(*args))
            self.assertTrue(csv.read_text().endswith("2026-01-01,101\n2026-02-01,102\n2026-03-01,103\n"))
            m = json.loads((root / "anz_ads.releases.json").read_text())
            self.assertEqual(m['first_released'], {'2026-02-01': '2026-04-07', '2026-03-01': '2026-04-07'})
            self.assertEqual(m['releases'][0]['changes']['2026-01-01'], {'before': 100, 'after': 101})

    def test_official_links_and_dates(self):
        self.assertEqual(release_links('<a aria-label="Article tag: Job Advertisements" href="/newsroom/media/2026/x">x</a>'),
                         ['https://www.anz.com.au/newsroom/media/2026/x'])
        self.assertEqual(release_info('<p>2026-12-07</p><a href="/content/jobads/a.xlsx">Workbook</a>'),
                         (dt.date(2026, 12, 7), 'https://www.anz.com.au/content/jobads/a.xlsx'))
