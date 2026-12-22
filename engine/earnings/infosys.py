"""Verify Infosys quarterly earnings facts against the issuer and SEC copies."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ISSUER = "https://www.infosys.com"
RESULTS_PATH = "/investors/reports-filings/quarterly-results"
SEC = "https://www.sec.gov"
SEC_SUBMISSIONS = "https://data.sec.gov/submissions/CIK0001067491.json"
PROJECT_URL = "https://github.com/CelticsGN/crowd-signal"
ALLOWED_HOSTS = {"www.infosys.com", "www.sec.gov", "data.sec.gov"}
LIMIT = 8 * 1024 * 1024
QUARTER_PATH = re.compile(rf"{RESULTS_PATH}/(\d{{4}})-(\d{{4}})/q([1-4])\.html")
DATE_TEXT = r"[A-Za-z]+ \d{1,2}, \d{4}"
NUMBER = r"\d+(?:\.\d+)?"


class VerificationError(ValueError):
    """A release cannot safely replace the last verified brief."""


@dataclass(frozen=True)
class Quarter:
    fiscal_year: int
    number: int
    url: str

    @property
    def period_end(self) -> date:
        if self.number == 4:
            return date(self.fiscal_year, 3, 31)
        month, day = ((6, 30), (9, 30), (12, 31))[self.number - 1]
        return date(self.fiscal_year - 1, month, day)


@dataclass(frozen=True)
class EarningsFacts:
    release_date: str
    period_end: str
    revenue_usd_mn: int
    revenue_growth_cc_yoy_pct: str
    operating_margin_pct: str
    guidance_fy: int
    revenue_guidance_low_pct: str
    revenue_guidance_high_pct: str
    margin_guidance_low_pct: str
    margin_guidance_high_pct: str


class Document(HTMLParser):
    def __init__(self, html: str):
        super().__init__()
        self.parts: list[str] = []
        self.links: list[str] = []
        self.feed(html)

    def handle_data(self, data: str):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            link = dict(attrs).get("href")
            if link:
                self.links.append(link)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


def _valid_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc in ALLOWED_HOSTS


class ReleaseSource:
    """Small, paced client for public documents with no credentials."""

    def __init__(self):
        self.last_request = 0.0

    def get(self, url: str) -> bytes:
        if not _valid_url(url):
            raise VerificationError("Unsupported document host")
        time.sleep(max(0, 0.2 - (time.monotonic() - self.last_request)))
        agent = os.getenv("SEC_USER_AGENT") or f"Crowd Signal earnings notebook ({PROJECT_URL})"
        request = Request(url, headers={"User-Agent": agent})
        self.last_request = time.monotonic()
        with urlopen(request, timeout=15) as response:
            if not _valid_url(response.geturl()):
                raise VerificationError("Document redirected outside the supported hosts")
            data = response.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise VerificationError("Document exceeds the size limit")
            return data

    def html(self, url: str) -> str:
        return self.get(url).decode("utf-8", errors="replace")

    def pdf_text(self, url: str) -> str:
        data = self.get(url)
        if not data.startswith(b"%PDF-"):
            raise VerificationError("Issuer release is not a PDF")
        # The first page has the management guidance and release summary.
        result = subprocess.run(
            ["pdftotext", "-layout", "-f", "1", "-l", "1", "-", "-"],
            input=data, capture_output=True, check=True, timeout=10,
        )
        return result.stdout.decode("utf-8")


def discover_quarters(html: str) -> list[Quarter]:
    quarters = {}
    for link in Document(html).links:
        url = urljoin(ISSUER, link)
        match = QUARTER_PATH.fullmatch(urlsplit(url).path)
        if match and urlsplit(url).netloc == "www.infosys.com" and _valid_url(url):
            start, year, number = map(int, match.groups())
            if year == start + 1:
                quarters[(year, number)] = Quarter(year, number, url)
    if len(quarters) < 2:
        raise VerificationError("Fewer than two issuer quarter links found")
    return [quarters[key] for key in sorted(quarters, reverse=True)[:2]]


def _match(pattern: str, text: str, field: str) -> tuple[str, ...]:
    match = re.search(pattern, text, re.IGNORECASE)
    if match is None:
        raise VerificationError(f"Missing {field}")
    return match.groups()


def extract_facts(text: str) -> EarningsFacts:
    text = " ".join(text.split())
    text = re.sub("[–—−]", "-", text)
    release, = _match(rf"Bengaluru, India\s*-\s*({DATE_TEXT})", text, "release date")
    # Start the quarter-only section after the earnings dateline so H1 and full-year values cannot substitute.
    period, = _match(rf"For the quarter ended\s+({DATE_TEXT})", text, "quarter end")
    body = text[text.lower().index("bengaluru, india"):]
    guidance = _match(
        rf"Guidance for FY\s*(\d{{2,4}})\s*:?\s*[•·-]?\s*"
        rf"Revenue growth of ({NUMBER})%\s*-\s*({NUMBER})% in constant currency"
        rf"\s*[•·-]?\s*Operating margin of ({NUMBER})%\s*-\s*({NUMBER})%",
        body, "management guidance",
    )
    fiscal_year = int(guidance[0])
    fiscal_year = fiscal_year + 2000 if fiscal_year < 100 else fiscal_year
    low, high, margin_low, margin_high = map(Decimal, guidance[1:])
    if low > high or not Decimal(0) <= margin_low <= margin_high <= Decimal(100):
        raise VerificationError("Invalid guidance range")

    revenue, = _match(r"delivered\s*\$([\d,]+)\s*million in Q[1-4] revenues", body, "quarter revenue")
    growth, = _match(rf"year on year growth of ({NUMBER})%", body, "constant-currency growth")
    margin, = _match(rf"Operating margin was (?:stable\s+)?at ({NUMBER})%", body, "operating margin")
    if int(revenue.replace(",", "")) <= 0 or not 0 <= Decimal(margin) <= 100:
        raise VerificationError("Invalid quarterly revenue or margin")

    return EarningsFacts(
        datetime.strptime(release, "%B %d, %Y").date().isoformat(),
        datetime.strptime(period, "%B %d, %Y").date().isoformat(),
        int(revenue.replace(",", "")),
        *[format(Decimal(value).normalize(), "f") for value in (growth, margin)],
        fiscal_year,
        *[format(value.normalize(), "f") for value in (low, high, margin_low, margin_high)],
    )


def _pdf_url(quarter: Quarter, html: str) -> str:
    expected = quarter.url.removesuffix(".html") + "/documents/ifrs-usd-press-release.pdf"
    if expected not in {urljoin(ISSUER, link) for link in Document(html).links}:
        raise VerificationError("Issuer has not posted the expected IFRS USD release")
    return expected


def _sec_exhibit(index_url: str, html: str) -> str | None:
    prefix = index_url.rsplit("/", 1)[0] + "/"
    for row in re.findall(r"<tr\b[^>]*>.*?</tr>", html, re.IGNORECASE | re.DOTALL):
        doc = Document(row)
        if "IFRS USD PRESS RELEASE" in doc.text.upper():
            links = [urljoin(SEC, link) for link in doc.links]
            return next((link for link in links if link.startswith(prefix) and link.endswith(".htm")), None)
    return None


def _sec_candidates(recent: dict, released: date) -> list[tuple[str, str]]:
    candidates = []
    for form, filed, accession, accepted in zip(
        recent["form"], recent["filingDate"], recent["accessionNumber"], recent["acceptanceDateTime"], strict=True,
    ):
        if form != "6-K" or not released <= date.fromisoformat(filed) <= released + timedelta(days=7):
            continue
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
            raise VerificationError("SEC returned an invalid accession number")
        accepted_at = datetime.fromisoformat(accepted)
        if accepted_at.utcoffset() is None:
            raise VerificationError("SEC acceptance time must include a timezone")
        candidates.append((accession, accepted_at.isoformat()))
    return sorted(candidates, key=lambda item: item[1])


def _verify_quarter(source: ReleaseSource, recent: dict, quarter: Quarter) -> dict:
    issuer_url = _pdf_url(quarter, source.html(quarter.url))
    issuer = extract_facts(source.pdf_text(issuer_url))
    if issuer.period_end != quarter.period_end.isoformat():
        raise VerificationError("Issuer period does not match the quarter page")
    released = date.fromisoformat(issuer.release_date)
    if not quarter.period_end < released <= quarter.period_end + timedelta(days=90):
        raise VerificationError("Release date is outside the expected quarter window")

    for accession, accepted_at in _sec_candidates(recent, released):
        index = f"{SEC}/Archives/edgar/data/1067491/{accession.replace('-', '')}/{accession}-index.htm"
        exhibit = _sec_exhibit(index, source.html(index))
        if exhibit is None:
            continue
        sec = extract_facts(Document(source.html(exhibit)).text)
        if sec.period_end != issuer.period_end:
            continue
        if sec != issuer:
            changed = ", ".join(k for k, v in asdict(issuer).items() if asdict(sec)[k] != v)
            raise VerificationError(f"Issuer and SEC copies disagree on {changed}")
        return {
            "fiscal_year": quarter.fiscal_year,
            "quarter": quarter.number,
            **asdict(issuer),
            "issuer_url": issuer_url,
            "sec_url": index,
            "sec_exhibit_url": exhibit,
            "sec_accepted_at": accepted_at,
        }
    raise VerificationError("No matching SEC earnings exhibit for the issuer release")


def build_brief(source: ReleaseSource) -> dict:
    """Verify the newest issuer quarter and its predecessor or fail closed."""
    quarters = discover_quarters(source.html(f"{ISSUER}{RESULTS_PATH}.html"))
    recent = json.loads(source.get(SEC_SUBMISSIONS))["filings"]["recent"]
    current, previous = [_verify_quarter(source, recent, quarter) for quarter in quarters]
    expected_previous = (current["fiscal_year"], current["quarter"] - 1) if current["quarter"] > 1 else (
        current["fiscal_year"] - 1, 4
    )
    if (previous["fiscal_year"], previous["quarter"]) != expected_previous:
        raise VerificationError("Issuer archive skipped the immediately preceding quarter")
    return {"ticker": "INFY.NS", "current": current, "previous": previous}


def write_brief(path: Path, candidate: dict) -> bool:
    """Preserve the current file on no change or when the issuer archive goes backwards."""
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing["current"]["period_end"] > candidate["current"]["period_end"]:
            raise VerificationError("Refusing to replace the brief with an older quarter")
        if candidate == existing:
            return False
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(candidate, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)
    return True
