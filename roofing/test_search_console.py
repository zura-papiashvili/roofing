import unittest
from unittest.mock import patch
from . import search_console as gsc


@patch.dict("os.environ", {}, clear=True)
class SearchTests(unittest.TestCase):
    def test_report(self):
        with patch.object(gsc, "post", return_value={}) as send:
            result = gsc.run("search_console_report", dict(start="2026-01-01", end="2026-01-31", country="GEO"))
            self.assertEqual(result["rows"], [])
            url, body = send.call_args.args
            self.assertIn("sc-domain%3Alimona.ge", url)
            self.assertEqual(body["dimensionFilterGroups"][0]["filters"][0]["expression"], "geo")

    def test_limits(self):
        for changes in [dict(limit=501), dict(limit=True), dict(country="ge"), dict(end="2025-01-01"), dict(dimension="x")]:
            with self.assertRaises(ValueError):
                gsc.run("search_console_report", {"start":"2026-01-01", "end":"2026-02-01", **changes})

    def test_inspection(self):
        with self.assertRaises(ValueError):
            gsc.run("inspect_limona_url", {"url":"https://limona.ge.example.org/"})
        with self.assertRaises(gsc.SearchError):
            gsc.run("inspect_limona_url", {"url":"https://limona.ge/"})
        with patch.object(gsc, "post", return_value={"inspectionResult": {}}):
            self.assertIn("inspectionResult", gsc.run("inspect_limona_url", {"url":"https://limona.ge/"}))
