from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from engine.earnings.cache import EarningsCache

from engine.earnings.infosys import (
    ISSUER, RESULTS_PATH, SEC, SEC_SUBMISSIONS, VerificationError,
    build_brief, discover_quarters, extract_facts, write_brief,
)


def release(number, month, year, release_date, revenue, low="1"):
    return f"""
    Bengaluru, India – {release_date}: Infosys delivered ${revenue} million in Q{number}
    revenues, year on year growth of 1.5% and sequential growth of 1.2% in constant currency.
    Operating margin was stable at 21.0%.
    Guidance for FY 27:
    • Revenue growth of {low}%-2% in constant currency
    • Operating margin of 20%-22%
    For the quarter ended {month} {30 if month in ("June", "September") else 31}, {year}
    """


Q2 = release(2, "September", 2026, "October 23, 2026", "5,145")
Q1 = release(1, "June", 2026, "July 23, 2026", "5,082")
ACCS = ("0001067491-26-000042", "0001067491-26-000034")


class FixtureSource:
    def __init__(self, *, mismatched=False, missing_sec=False, current=Q2):
        self.pages = {}
        self.pdfs = {}
        links = []
        for number, accession, filing in zip((2, 1), ACCS, (current, Q1), strict=True):
            path = f"{RESULTS_PATH}/2026-2027/q{number}"
            links.append(f'<a href="{path}.html">Q{number}</a>')
            pdf = f"{path}/documents/ifrs-usd-press-release.pdf"
            self.pages[ISSUER + path + ".html"] = f'<a href="{pdf}">IFRS USD</a>'
            self.pdfs[ISSUER + pdf] = filing
            directory = f"/Archives/edgar/data/1067491/{accession.replace('-', '')}"
            index = f"{SEC}{directory}/{accession}-index.htm"
            exhibit = f"{directory}/ex99.htm"
            self.pages[index] = (
                "<tr>Missing document</tr>" if missing_sec and number == 2 else
                f'<tr><td>IFRS USD PRESS RELEASE</td><td><a href="{exhibit}">Doc</a></td></tr>'
            )
            self.pages[SEC + exhibit] = filing.replace("$5,145", "$5,146") if mismatched else filing
        self.pages[ISSUER + RESULTS_PATH + ".html"] = "".join(links[::-1])

    def get(self, url):
        assert url == SEC_SUBMISSIONS
        return json.dumps({"filings": {"recent": {
            "form": ["6-K", "6-K"],
            "filingDate": ["2026-10-23", "2026-07-23"],
            "accessionNumber": list(ACCS),
            "acceptanceDateTime": ["2026-10-23T15:45:11Z", "2026-07-23T16:08:54Z"],
        }}}).encode()

    def html(self, url):
        return self.pages[url]

    def pdf_text(self, url):
        return self.pdfs[url]


class InfosysEarningsTests(unittest.TestCase):
    def test_two_consecutive_quarters_agree(self):
        brief = build_brief(FixtureSource())
        self.assertEqual(brief["current"]["period_end"], "2026-09-30")
        self.assertEqual(brief["current"]["revenue_usd_mn"], 5145)
        self.assertEqual(brief["current"]["revenue_guidance_low_pct"], "1")
        self.assertEqual(brief["previous"]["revenue_usd_mn"], 5082)

    def test_wrong_issuer_period_is_rejected(self):
        with self.assertRaisesRegex(VerificationError, "Issuer period"):
            build_brief(FixtureSource(current=Q2.replace("September 30, 2026", "September 30, 2025")))

    def test_sector_or_year_confusion_does_not_select_other_host(self):
        links = """
        <a href="https://example.org/investors/reports-filings/quarterly-results/2030-2031/q4.html">Other</a>
        <a href="/investors/reports-filings/quarterly-results/2027-2029/q4.html">Bad year</a>
        <a href="/investors/reports-filings/quarterly-results/2026-2027/q1.html">Q1</a>
        <a href="/investors/reports-filings/quarterly-results/2025-2026/q4.html">Q4</a>
        """
        latest, prior = discover_quarters(links)
        self.assertEqual(latest.period_end, date(2026, 6, 30))
        self.assertEqual(prior.period_end, date(2026, 3, 31))

    def test_mismatch_and_missing_exhibit_fail_closed(self):
        with self.assertRaisesRegex(VerificationError, "disagree on revenue_usd_mn"):
            build_brief(FixtureSource(mismatched=True))
        with self.assertRaisesRegex(VerificationError, "No matching SEC"):
            build_brief(FixtureSource(missing_sec=True))

    def test_identical_snapshot_writes_once_and_rejects_downgrade(self):
        snapshot = build_brief(FixtureSource())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "brief.json"
            self.assertTrue(write_brief(path, snapshot))
            before = path.read_bytes()
            self.assertFalse(write_brief(path, snapshot))
            older = {**snapshot, "current": snapshot["previous"]}
            with self.assertRaisesRegex(VerificationError, "older quarter"):
                write_brief(path, older)
            self.assertEqual(path.read_bytes(), before)

    def test_guidance_requires_ordered_range(self):
        with self.assertRaisesRegex(VerificationError, "Invalid guidance"):
            extract_facts(Q2.replace("1%-2%", "3%-2%"))


    def test_backend_cache_preserves_verified_data_on_upstream_denial(self):
        brief = build_brief(FixtureSource())
        cache = EarningsCache(brief)
        with patch("engine.earnings.cache.build_brief", return_value=brief):
            cache.refresh()
        self.assertEqual(cache.read()["refresh_status"], "verified")
        url = f"{ISSUER}{RESULTS_PATH}.html?example=discard-me"
        with patch("engine.earnings.cache.build_brief", side_effect=HTTPError(url, 403, "", {}, None)):
            with self.assertLogs("engine.earnings.cache", level="WARNING") as logs:
                cache.refresh()
        self.assertEqual(cache.read()["refresh_status"], "verification_unavailable")
        self.assertEqual(cache.read()["brief"], brief)
        self.assertEqual(cache.read()["refresh_issue"], {
            "kind": "upstream_http", "source": "issuer_archive", "status": 403,
        })
        self.assertIn("source=issuer_archive status=403", logs.output[0])
        self.assertNotIn("discard-me", str(cache.read()) + str(logs.output))
        with patch("engine.earnings.cache.build_brief", return_value=brief):
            cache.refresh()
        self.assertNotIn("refresh_issue", cache.read())
