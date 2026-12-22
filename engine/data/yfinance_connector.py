"""YFinance connector — fetches OHLCV bars and options chain data."""

from __future__ import annotations

import logging
import time

import yfinance as yf

from .base_connector import BaseConnector

logger = logging.getLogger(__name__)


def compute_atr_14(ticker: str) -> float | None:
    """Compute the 14-period Average True Range from daily OHLC bars.

    Uses a 30-day window so there are enough bars for the 14-period
    calculation.  Returns ``None`` on any failure (missing data, API
    error, insufficient history) so callers can fall back to flat-%
    logic.
    """
    try:
        hist = yf.Ticker(ticker).history(period="1mo", interval="1d")
        if hist is None or len(hist) < 15:
            logger.warning("[ATR] %s: insufficient daily bars (%s)", ticker, len(hist) if hist is not None else 0)
            return None

        highs = hist["High"].values
        lows = hist["Low"].values
        closes = hist["Close"].values

        true_ranges: list[float] = []
        for i in range(1, len(highs)):
            tr = max(
                float(highs[i]) - float(lows[i]),
                abs(float(highs[i]) - float(closes[i - 1])),
                abs(float(lows[i]) - float(closes[i - 1])),
            )
            true_ranges.append(tr)

        if len(true_ranges) < 14:
            logger.warning("[ATR] %s: not enough true-range values (%s)", ticker, len(true_ranges))
            return None

        atr = sum(true_ranges[-14:]) / 14.0
        if atr <= 0:
            return None
        logger.info("[ATR] %s: ATR-14 = %.4f", ticker, atr)
        return atr
    except Exception as exc:  # noqa: BLE001
        logger.warning("[ATR] %s: computation failed - %s", ticker, exc)
        return None


_RATE_LIMIT_RETRY_SECONDS = 5
_RATE_LIMIT_COOLDOWN_SECONDS = 90
_rate_limited_until_monotonic = 0.0
_last_cooldown_log_monotonic = 0.0


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "429" in text or "too many requests" in text or "rate limit" in text


class YFinanceConnector(BaseConnector):
    """Fetches price history (OHLCV) and the options chain for a ticker.

    Uses the ``yfinance`` library which pulls data from Yahoo Finance
    without requiring an API key. By default it fetches one day of
    1-minute bars and includes the nearest-expiry options chain when available.
    """

    def __init__(self, period: str = "1d", interval: str = "1m") -> None:
        """Initialise the connector.

        Args:
            period:   yfinance period string, e.g. ``"1d"``, ``"5d"``.
            interval: Bar interval, e.g. ``"1m"``, ``"5m"``, ``"1h"``.
        """
        self.period = period
        self.interval = interval

    # ------------------------------------------------------------------
    # BaseConnector implementation
    # ------------------------------------------------------------------

    def fetch(self, ticker: str) -> list[dict]:
        """Fetch OHLCV bars and options chain for *ticker*.

        Args:
            ticker: Ticker symbol (e.g. ``"NVDA"``).

        Returns:
            A list of dicts. Each OHLCV bar is represented as one dict
            with keys ``type``, ``open``, ``high``, ``low``, ``close``,
            ``volume``, and ``timestamp``. Options records share the same
            ``type`` key (``"option_call"`` / ``"option_put"``) together
            with strike, expiry, implied-volatility and open-interest.
        """
        global _rate_limited_until_monotonic
        global _last_cooldown_log_monotonic

        now = time.monotonic()
        if now < _rate_limited_until_monotonic:
            remaining = max(1, int(_rate_limited_until_monotonic - now))
            if (now - _last_cooldown_log_monotonic) >= 30:
                logger.warning(
                    "[YFINANCE] %s: rate-limit cooldown active (%ss remaining) - skipping fetch",
                    ticker,
                    remaining,
                )
                _last_cooldown_log_monotonic = now
            raise RuntimeError(f"Yahoo Finance cooldown active ({remaining}s remaining)")

        for attempt in range(2):
            try:
                logger.info("[YFINANCE] Fetching data for %s", ticker)
                results: list[dict] = []

                tkr = yf.Ticker(ticker)

                # --- OHLCV bars ------------------------------------------------
                hist = tkr.history(period=self.period, interval=self.interval)
                if hist.empty:
                    raise ValueError(f"No OHLCV data returned for {ticker}")

                for ts, row in hist.iterrows():
                    results.append(
                        {
                            "type": "ohlcv",
                            "ticker": ticker,
                            "timestamp": ts.isoformat(),
                            "open": float(row["Open"]),
                            "high": float(row["High"]),
                            "low": float(row["Low"]),
                            "close": float(row["Close"]),
                            "volume": int(row["Volume"]),
                        }
                    )

                last_close = float(hist.iloc[-1]["Close"])
                last_volume = int(hist.iloc[-1]["Volume"])
                logger.info("[YFINANCE] %s: price=%s, volume=%s", ticker, last_close, last_volume)

                break
            except Exception as exc:  # noqa: BLE001
                if _is_rate_limit_error(exc):
                    if attempt == 0:
                        logger.warning(
                            "[YFINANCE] %s: rate limited, retrying in %ss",
                            ticker,
                            _RATE_LIMIT_RETRY_SECONDS,
                        )
                        time.sleep(_RATE_LIMIT_RETRY_SECONDS)
                        continue

                    _rate_limited_until_monotonic = max(
                        _rate_limited_until_monotonic,
                        time.monotonic() + _RATE_LIMIT_COOLDOWN_SECONDS,
                    )
                    logger.error(
                        "[YFINANCE] %s: FAILED - %s. Entering cooldown for %ss.",
                        ticker,
                        str(exc),
                        _RATE_LIMIT_COOLDOWN_SECONDS,
                    )
                    raise

                logger.error("[YFINANCE] %s: FAILED - %s", ticker, str(exc))
                raise

        return results + self._fetch_options(tkr, ticker)

    @staticmethod
    def _fetch_options(tkr: yf.Ticker, ticker: str) -> list[dict]:
        """Return the optional chain, keeping stock bars usable when it fails."""
        try:
            expiries = tkr.options
            if not expiries:
                logger.info("[YFINANCE] %s: no options expiry available", ticker)
                return []

            expiry = expiries[0]
            chain = tkr.option_chain(expiry)
            records = []
            for option_type, rows in (("option_call", chain.calls), ("option_put", chain.puts)):
                for _, row in rows.iterrows():
                    records.append(
                        {
                            "type": option_type,
                            "ticker": ticker,
                            "expiry": expiry,
                            "strike": float(row.get("strike", 0)),
                            "implied_volatility": float(row.get("impliedVolatility", 0)),
                            "open_interest": float(row.get("openInterest", 0)),
                            "volume": float(row.get("volume", 0) or 0),
                        }
                    )
            return records
        except Exception as exc:  # noqa: BLE001
            logger.warning("[YFINANCE] %s: options unavailable - %s", ticker, exc)
            return []
