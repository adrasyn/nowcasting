import importlib.util
import json
from datetime import datetime
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "record_abs_releases", Path(__file__).resolve().parents[1] / "record_abs_releases.py"
)
recorder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recorder)

RELEASE = """
<meta name="dcterms.isPartOf" content="6202.0">
<meta name="dcterms.temporal" content="December 2026">
<meta name="dcterms.issued" content="Thu, 21/01/2027 - 11:30">
"""


class AbsRecordTests(unittest.TestCase):
    def test_matching_observation_only_and_preserve_history(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            for series in recorder.SERIES["6202.0"]:
                month = "2026-12" if series == "emp" else "2026-11"
                (raw / f"{series}.csv").write_text(f"date,value\n{month}-01,1\n")
            sidecar = raw / "abs_releases.json"
            old = {"published_at": "2026-12-17T11:30:00+11:00", "source": "old"}
            sidecar.write_text(json.dumps({"series": {"emp": {"2026-11": old}}}))
            now = datetime.fromisoformat("2027-01-21T11:29:59+11:00")
            recorder.record_releases(raw, fetch=lambda _: RELEASE, now=now)
            self.assertEqual(json.loads(sidecar.read_text())["series"], {"emp": {"2026-11": old}})
            now = datetime.fromisoformat("2027-01-21T11:30:00+11:00")
            recorder.record_releases(raw, fetch=lambda _: RELEASE, now=now)
            series = json.loads(sidecar.read_text())["series"]
            self.assertEqual(set(series), {"emp"})
            self.assertEqual(series["emp"]["2026-11"], old)
            self.assertEqual(series["emp"]["2026-12"]["published_at"], "2027-01-21T11:30:00+11:00")

    def test_network_failure_does_not_create_sidecar(self):
        def offline(_):
            raise OSError("offline")

        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            recorder.record_releases(raw, fetch=offline)
            self.assertFalse((raw / "abs_releases.json").exists())
