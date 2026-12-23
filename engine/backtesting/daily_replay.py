"""Evaluate only the open-to-close move of the next eligible NSE session."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from engine.backtesting.earnings_replay import Session

IST = ZoneInfo("Asia/Kolkata")
METHOD = "next-nse-session-open-to-close-v1"
ROUNDING = Decimal("0.0001")


@dataclass(frozen=True)
class DailyBar:
    session_date: date
    open_price: Decimal
    close_price: Decimal


def _return_pct(bar: DailyBar) -> Decimal:
    return 100 * (bar.close_price - bar.open_price) / bar.open_price


def _pick_bar(bars: list[DailyBar], expected_date: date) -> DailyBar | None:
    matches = [bar for bar in bars if bar.session_date == expected_date]
    if len(matches) > 1:
        raise ValueError("Duplicate daily bar for the evaluation session")
    if not matches:
        return None
    return matches[0]


def _valid(bar: DailyBar) -> bool:
    return all(v.is_finite() and v > 0 for v in (bar.open_price, bar.close_price))


def score_daily_replay(
    cutoff: datetime,
    sessions: list[Session],
    stock_bars: list[DailyBar],
    benchmark_bars: list[DailyBar],
) -> dict:
    """Score one verified calendar session without substituting another day's prices."""
    if cutoff.utcoffset() is None:
        raise ValueError("Cutoff must include a timezone")
    dates = set()
    for session in sessions:
        if session.opens_at.utcoffset() is None or session.closes_at.utcoffset() is None:
            raise ValueError("Session times must include a timezone")
        start = session.opens_at.astimezone(IST)
        end = session.closes_at.astimezone(IST)
        if end <= start or start.date() != end.date() or start.date() in dates:
            raise ValueError("Provide unique, ordered NSE sessions on single India dates")
        dates.add(start.date())

    next_session = min(
        (session for session in sessions if session.opens_at > cutoff),
        key=lambda session: session.opens_at,
        default=None,
    )
    result = {"method": METHOD, "cutoff": cutoff.astimezone(IST).isoformat()}
    if next_session is None:
        return {**result, "status": "unavailable", "reason": "session_missing"}

    start = next_session.opens_at.astimezone(IST)
    day = start.date()
    result.update({
        "session_date": day.isoformat(),
        "entry_at": start.isoformat(),
        "outcome_at": next_session.closes_at.astimezone(IST).isoformat(),
    })
    stock = _pick_bar(stock_bars, day)
    if stock is None:
        return {**result, "status": "unavailable", "reason": "stock_bar_missing"}
    if not _valid(stock):
        return {**result, "status": "unavailable", "reason": "stock_price_invalid"}

    stock_return = _return_pct(stock)
    result.update({
        "status": "scored",
        "stock_open": str(stock.open_price),
        "stock_close": str(stock.close_price),
        "stock_return_pct": str(stock_return.quantize(ROUNDING)),
    })

    benchmark = _pick_bar(benchmark_bars, day)
    if benchmark is None or not _valid(benchmark):
        return {**result, "benchmark_status": "unavailable",
                "benchmark_reason": "benchmark_bar_missing" if benchmark is None else "benchmark_price_invalid"}

    benchmark_return = _return_pct(benchmark)
    return {
        **result,
        "benchmark_status": "scored",
        "benchmark_open": str(benchmark.open_price),
        "benchmark_close": str(benchmark.close_price),
        "benchmark_return_pct": str(benchmark_return.quantize(ROUNDING)),
        "excess_return_pp": str((stock_return - benchmark_return).quantize(ROUNDING)),
    }
