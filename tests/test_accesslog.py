from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from accesslog_archive import archive_files
from accesslog_parse import (
    archive_relpath,
    parse_month_range,
    parse_query,
    parse_timestamp,
    parse_year_range,
    utc_date,
)
from accesslog_stats import collect_stats, generate_stats_web, render_html


SAMPLE = (
    "15-Dec-2026 01:30:00.000 queries: info: client @0x1 203.0.113.10#53000 "
    "(example.com): query: example.com IN A +E(0) (192.0.2.53)\n"
    "2026-12-15T08:00:00.000Z queries: info: client @0x2 198.51.100.2#53001 "
    "(www.example.net): query: www.example.net IN AAAA + (192.0.2.53)\n"
    "2026-12-16T00:15:00.000Z queries: info: client 198.51.100.2#53002 "
    "(example.com): query: example.com IN MX + (192.0.2.53)\n"
)


class ParseTests(unittest.TestCase):
    def test_local_bind_timestamp_to_utc(self) -> None:
        line = "15-Dec-2026 08:00:00.123 queries: info: hello"
        when = parse_timestamp(line, ZoneInfo("Asia/Shanghai"))
        assert when is not None
        self.assertEqual(when, datetime(2026, 12, 15, 0, 0, 0, 123000, tzinfo=timezone.utc))

    def test_iso_utc_timestamp(self) -> None:
        line = "2026-12-15T01:02:03.500Z queries: info: x"
        when = parse_timestamp(line)
        assert when is not None
        self.assertEqual(when.isoformat(), "2026-12-15T01:02:03.500000+00:00")

    def test_parse_query(self) -> None:
        ev = parse_query(SAMPLE.splitlines()[0], ZoneInfo("UTC"))
        assert ev is not None
        self.assertEqual(ev.client, "203.0.113.10")
        self.assertEqual(ev.qname, "example.com")
        self.assertEqual(ev.qtype, "A")

    def test_archive_relpath(self) -> None:
        d = utc_date(datetime(2026, 3, 5, tzinfo=timezone.utc))
        self.assertEqual(archive_relpath(d), "2026/2026-03/2026-03-05.log")
        self.assertEqual(archive_relpath(d, compressed=True), "2026/2026-03/2026-03-05.log.zst")

    def test_year_month_ranges(self) -> None:
        self.assertEqual(parse_year_range("2024"), (2024, 2024))
        self.assertEqual(parse_year_range("2022-2024"), (2022, 2024))
        self.assertIsNone(parse_year_range("all"))
        self.assertEqual(parse_month_range("3-5"), (3, 5))
        with self.assertRaises(ValueError):
            parse_month_range("0-2")


UNDATED = (
    "client @0x1 203.0.113.10#53000 (example.com): query: example.com IN A +E(0) (192.0.2.53)\n"
    "client @0x2 198.51.100.2#53001 (www.example.net): query: www.example.net IN AAAA + (192.0.2.53)\n"
)


class ArchiveStatsTests(unittest.TestCase):
    def test_archive_and_stats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "access.log"
            src.write_text(SAMPLE, encoding="utf-8")
            archive = root / "archive"
            web = root / "web"

            rc = archive_files([str(src)], archive, verbose=-1)
            self.assertEqual(rc, 0)
            day1 = archive / "2026" / "2026-12" / "2026-12-15.log"
            day2 = archive / "2026" / "2026-12" / "2026-12-16.log"
            self.assertTrue(day1.is_file())
            self.assertTrue(day2.is_file())
            self.assertEqual(len(day1.read_text(encoding="utf-8").splitlines()), 2)
            self.assertEqual(len(day2.read_text(encoding="utf-8").splitlines()), 1)

            stats = collect_stats(archive, verbose=-1)
            self.assertEqual(stats.total, 3)
            self.assertEqual(stats.by_qtype["A"], 1)
            self.assertEqual(stats.by_qtype["AAAA"], 1)
            self.assertEqual(stats.by_qtype["MX"], 1)

            rc = generate_stats_web(indir=archive, outdir=web, years_text="2026", months_text="12", verbose=-1)
            self.assertEqual(rc, 0)
            index = web / "index.html"
            self.assertTrue(index.is_file())
            html = index.read_text(encoding="utf-8")
            self.assertIn("Queries", html)
            self.assertIn("example.com", html)
            # render_html smoke
            self.assertIn("<!DOCTYPE html>", render_html(stats))

    def test_undated_requires_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "q.log"
            src.write_text(UNDATED, encoding="utf-8")
            archive = root / "archive"
            rc = archive_files([str(src)], archive, verbose=-1)
            self.assertEqual(rc, 1)
            self.assertFalse(any(archive.rglob("*.log")))

    def test_undated_with_date(self) -> None:
        from datetime import date

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "q.log"
            src.write_text(UNDATED, encoding="utf-8")
            archive = root / "archive"
            rc = archive_files(
                [str(src)],
                archive,
                fallback_date=date(2026, 7, 27),
                verbose=-1,
            )
            self.assertEqual(rc, 0)
            day = archive / "2026" / "2026-07" / "2026-07-27.log"
            self.assertTrue(day.is_file())
            self.assertEqual(len(day.read_text(encoding="utf-8").splitlines()), 2)
            stats = collect_stats(archive, verbose=-1)
            self.assertEqual(stats.total, 2)
            self.assertEqual(stats.by_day["2026-07-27"], 2)


if __name__ == "__main__":
    unittest.main()
