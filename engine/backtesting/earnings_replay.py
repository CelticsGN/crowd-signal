"""Evaluate a frozen earnings scenario against timestamped one-minute candles."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

MINUTE = timedelta(minutes=1)
METHOD = "next-minute-open-to-60-minute-close-v1"


@dataclass(frozen=True)
class Session:
    opens_at: datetime
    closes_at: datetime


@dataclass(frozen=True)
class Candle:
    starts_at: datetime
    open_price: Decimal
    close_price: Decimal


def _aware_minute(value: datetime) -> bool:
    return value.utcoffset() is not None and value.second == value.microsecond == 0


def score_earnings_replay(
    forecast_at: datetime,
    sessions: list[Session],
    candles: list[Candle],
) -> dict:
    """Score at a fixed horizon using only exact boundary candles.

    Supply sessions from the relevant exchange calendar. Candle timestamps are
    interval starts. A forecast made during the session enters at the next
    minute open. After-hours forecasts enter at the next supplied session open.
    """
    if forecast_at.utcoffset() is None:
        raise ValueError("Forecast time must include a timezone")
    if any(
        not _aware_minute(s.opens_at) or not _aware_minute(s.closes_at) or s.opens_at >= s.closes_at
        for s in sessions
    ):
        raise ValueError("Sessions must have ordered, timezone-aware minute boundaries")

    session = next((s for s in sorted(sessions, key=lambda s: s.opens_at) if forecast_at < s.closes_at), None)
    if session is None:
        return {"method": METHOD, "status": "unavailable", "reason": "session_missing"}

    next_minute = forecast_at.replace(second=0, microsecond=0) + MINUTE
    entry_at = max(session.opens_at, next_minute)
    outcome_at = entry_at + 60 * MINUTE
    result = {
        "method": METHOD,
        "entry_at": entry_at.isoformat(),
        "outcome_at": outcome_at.isoformat(),
    }
    if outcome_at > session.closes_at:
        return {**result, "status": "unavailable", "reason": "insufficient_session_time"}

    bars = {}
    for candle in candles:
        if not _aware_minute(candle.starts_at) or candle.starts_at in bars:
            raise ValueError("Candles must have unique, timezone-aware minute timestamps")
        bars[candle.starts_at] = candle
    entry = bars.get(entry_at)
    exit_bar = bars.get(outcome_at - MINUTE)
    if entry is None or exit_bar is None:
        return {**result, "status": "unavailable", "reason": "boundary_candle_missing"}

    start, end = entry.open_price, exit_bar.close_price
    if any(not value.is_finite() or value <= 0 for value in (start, end)):
        return {**result, "status": "unavailable", "reason": "invalid_price"}
    move = (end - start) / start
    return {
        **result,
        "status": "scored",
        "entry_price": str(start),
        "outcome_price": str(end),
        "return_pct": str((move * 100).quantize(Decimal("0.0001"))),
        "direction": "up" if move > 0 else "down" if move < 0 else "flat",
    }
