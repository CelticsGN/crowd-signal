from datetime import datetime
from decimal import Decimal
import json
import unittest

from engine.backtesting.earnings_replay import Candle, Session, score_earnings_replay
from scripts.dev.build_earnings_demo import OUTPUT, build_demo


def at(clock: str) -> datetime:
    return datetime.fromisoformat(f"2025-01-15T{clock}+05:30")


class EarningsReplayTests(unittest.TestCase):
    session = Session(at("09:15:00"), at("15:30:00"))

    def test_exact_entry_and_exit(self):
        bars = [
            Candle(at("09:30:00"), Decimal("900"), Decimal("900")),
            Candle(at("09:31:00"), Decimal("100"), Decimal("101")),
            Candle(at("10:30:00"), Decimal("101"), Decimal("102")),
            Candle(at("10:31:00"), Decimal("800"), Decimal("800")),
        ]
        result = score_earnings_replay(at("09:30:20"), [self.session], bars)
        self.assertEqual(result["return_pct"], "2.0000")
        self.assertEqual(result["entry_at"], at("09:31:00").isoformat())
        self.assertEqual(result["outcome_at"], at("10:31:00").isoformat())

    def test_missing_exact_boundary_does_not_use_a_later_quote(self):
        result = score_earnings_replay(at("09:30:20"), [self.session], [
            Candle(at("09:31:00"), Decimal("100"), Decimal("101")),
            Candle(at("10:31:00"), Decimal("101"), Decimal("102")),
        ])
        self.assertEqual(result["reason"], "boundary_candle_missing")

    def test_late_forecast_does_not_spill_into_next_session(self):
        result = score_earnings_replay(at("14:45:00"), [self.session], [])
        self.assertEqual(result["reason"], "insufficient_session_time")

    def test_after_hours_uses_next_supplied_session(self):
        next_session = Session(
            datetime.fromisoformat("2025-01-17T09:15:00+05:30"),
            datetime.fromisoformat("2025-01-17T15:30:00+05:30"),
        )
        result = score_earnings_replay(at("19:00:00"), [self.session, next_session], [])
        self.assertEqual(result["entry_at"], next_session.opens_at.isoformat())
        self.assertEqual(result["reason"], "boundary_candle_missing")

    def test_published_fixture_matches_offline_generator(self):
        result = build_demo()
        self.assertEqual(json.loads(OUTPUT.read_text()), result)
        self.assertEqual(result["simulation"]["ticks"], 12)
        self.assertEqual(result["outcome"]["return_pct"], "1.0000")
