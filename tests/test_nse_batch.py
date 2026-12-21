from copy import deepcopy
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from engine.backtesting.nse_batch import MODELS, WATCHLIST, evaluate_batch, freeze_forecasts
from engine.backtesting.replay_data import LocalReplayProvider
from scripts.dev.run_nse_backtest import HOLDOUT_START, PUBLIC_FIXTURE, PUBLIC_REPORT, build_public_report


class NSEBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.provider = LocalReplayProvider(PUBLIC_FIXTURE)
        cls.frozen = freeze_forecasts(cls.provider)
        cls.report = evaluate_batch(cls.provider, cls.frozen, holdout_start=HOLDOUT_START)

    def test_screen_uses_only_inputs_available_before_the_forecast(self):
        with (
            patch.object(self.provider, "sessions", side_effect=AssertionError("Read a session during freeze")),
            patch.object(self.provider, "candles", side_effect=AssertionError("Read a candle during freeze")),
        ):
            self.assertEqual(freeze_forecasts(self.provider), self.frozen)
        self.assertEqual({row["ticker"] for row in self.frozen["forecasts"]}, set(WATCHLIST))
        self.assertEqual(self.frozen["excluded"], [{
            "event_id": "example-screened-future-tcs",
            "ticker": "TCS.NS",
            "reason": "source_unavailable_at_forecast",
        }])

    def test_batch_uses_same_cases_for_every_model_and_keeps_missing_outcomes(self):
        metrics = self.report["metrics"]["all"]
        self.assertEqual((metrics["eligible"], metrics["scored"], metrics["unavailable"]), (20, 18, 2))
        self.assertEqual({score["total"] for score in metrics["models"].values()}, {18})
        self.assertEqual(set(metrics["models"]), set(MODELS))
        self.assertEqual(metrics["benchmark_scored"], 14)
        self.assertEqual({
            row["outcome"]["reason"]
            for row in self.report["events"] if row["outcome"]["status"] == "unavailable"
        }, {"boundary_candle_missing", "insufficient_session_time"})

    def test_holdout_uses_ist_and_excess_return_uses_matched_boundaries(self):
        self.assertEqual(self.report["metrics"]["holdout"]["scored"], 9)
        row = next(row for row in self.report["events"] if row["event_id"] == "example-2025-04-07-reliance.ns")
        self.assertEqual(row["outcome"]["excess_return_pp"], "0.8000")
        self.assertEqual(row["outcome"]["entry_at"], row["benchmark"]["entry_at"])
        self.assertEqual(row["outcome"]["outcome_at"], row["benchmark"]["outcome_at"])
        self.assertTrue(any(
            row["outcome"]["status"] == "scored" and row["benchmark"]["status"] == "unavailable"
            for row in self.report["events"]
        ))

    def test_whole_ist_date_stays_in_holdout_for_utc_inputs(self):
        local_dataset = json.loads(PUBLIC_FIXTURE.read_text())
        local_dataset["events"][0].update({
            "event_id": "local-midnight",
            "available_at": "2025-04-06T18:30:00+00:00",
            "forecast_at": "2025-04-06T19:00:00+00:00",
        })
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(json.dumps(local_dataset))
            provider = LocalReplayProvider(path)
            result = evaluate_batch(provider, freeze_forecasts(provider), holdout_start="2025-04-07")
        self.assertEqual(result["events"][0]["cohort"], "holdout")
        self.assertEqual(datetime.fromisoformat(result["events"][0]["outcome"]["entry_at"]).hour, 9)

    def test_reject_edited_directions_and_duplicate_forecasts(self):
        edited = deepcopy(self.frozen)
        edited["forecasts"][0]["directions"]["always_flat"] = "up"
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate frozen forecast"):
            evaluate_batch(self.provider, edited)
        repeated = deepcopy(self.frozen)
        repeated["forecasts"].append(repeated["forecasts"][0])
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate frozen forecast"):
            evaluate_batch(self.provider, repeated)

    def test_frozen_forecasts_do_not_change_when_outcomes_change(self):
        fixture = json.loads(PUBLIC_FIXTURE.read_text())
        fixture["candles"]["RELIANCE.NS"][1]["close"] = "1200.00"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(json.dumps(fixture))
            changed = LocalReplayProvider(path)
            self.assertEqual(freeze_forecasts(changed), self.frozen)
            with patch("engine.backtesting.nse_batch.spawn_agents", side_effect=AssertionError("Scoring reran simulation")):
                result = evaluate_batch(changed, self.frozen, holdout_start=HOLDOUT_START)
        row = next(row for row in result["events"] if row["event_id"] == "example-2025-04-07-reliance.ns")
        self.assertEqual(Decimal(row["outcome"]["return_pct"]), Decimal("-4.0"))

    def test_demo_publish_refuses_authorized_local_data(self):
        fixture = json.loads(PUBLIC_FIXTURE.read_text())
        fixture["dataset"]["kind"] = "authorized-local"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "snapshot.json"
            path.write_text(json.dumps(fixture))
            with patch("scripts.dev.run_nse_backtest.PUBLIC_FIXTURE", path):
                with self.assertRaisesRegex(ValueError, "synthetic fixture"):
                    build_public_report()

    def test_static_report_matches_fixture(self):
        self.assertEqual(json.loads(PUBLIC_REPORT.read_text()), self.report)
