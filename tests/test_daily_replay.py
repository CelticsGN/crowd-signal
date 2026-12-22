from datetime import date, datetime
from decimal import Decimal
import unittest

from engine.backtesting.daily_replay import DailyBar, METHOD, score_daily_replay
from engine.backtesting.earnings_replay import Session
from scripts.dev.run_daily_replay import run_snapshot


def at(day, clock):
    return datetime.fromisoformat(f"2025-10-{day}T{clock}+05:30")


def session(day):
    return Session(at(day, "09:15:00"), at(day, "15:30:00"))


def bar(day, start, end):
    return DailyBar(date(2025, 10, day), Decimal(start), Decimal(end))


class DailyReplayTests(unittest.TestCase):
    def test_after_hours_uses_next_open_to_close_and_matched_benchmark(self):
        result = score_daily_replay(at(16, "20:50:26"), [session(17), session(16)],
                                    [bar(16, "99", "200"), bar(17, "100", "102")],
                                    [bar(17, "1000", "1005")])
        self.assertEqual(result["method"], METHOD)
        self.assertEqual(result["entry_at"], at(17, "09:15:00").isoformat())
        self.assertEqual(result["outcome_at"], at(17, "15:30:00").isoformat())
        self.assertEqual(result["stock_return_pct"], "2.0000")
        self.assertEqual(result["benchmark_return_pct"], "0.5000")
        self.assertEqual(result["excess_return_pp"], "1.5000")

    def test_weekend_and_missing_bar_do_not_fall_forward(self):
        result = score_daily_replay(at(17, "18:00:00"), [session(17), session(20), session(21)],
                                    [bar(21, "100", "102")], [])
        self.assertEqual(result["session_date"], "2025-10-20")
        self.assertEqual(result["reason"], "stock_bar_missing")

    def test_missing_benchmark_keeps_stock_result(self):
        result = score_daily_replay(at(17, "08:30:00"), [session(17)], [bar(17, "100", "99")],
                                    [bar(16, "1000", "1005")])
        self.assertEqual(result["stock_return_pct"], "-1.0000")
        self.assertEqual(result["benchmark_status"], "unavailable")
        self.assertNotIn("excess_return_pp", result)

    def test_invalid_stock_price_is_unavailable(self):
        result = score_daily_replay(at(17, "08:30:00"), [session(17)], [bar(17, "0", "102")], [])
        self.assertEqual(result["reason"], "stock_price_invalid")

    def test_duplicates_and_naive_cutoffs_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            score_daily_replay(at(17, "08:30:00"), [session(17)], [bar(17, "100", "102")] * 2, [])
        with self.assertRaisesRegex(ValueError, "timezone"):
            score_daily_replay(datetime(2025, 10, 17), [session(17)], [], [])

    def test_runner_requires_a_declared_usage_basis(self):
        with self.assertRaisesRegex(ValueError, "authorized"):
            run_snapshot({"kind": "public-download"})
        with self.assertRaisesRegex(ValueError, "Missing use_reference"):
            run_snapshot({"kind": "authorized-local", "source": "Example provider"})
