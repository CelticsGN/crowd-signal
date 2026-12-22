"""Score a local next-session replay without fetching or publishing prices."""

import argparse
from datetime import date
from decimal import Decimal
import json
from pathlib import Path

from engine.backtesting.daily_replay import DailyBar, score_daily_replay
from engine.backtesting.earnings_replay import Session
from engine.backtesting.replay_data import aware_time


def run_snapshot(snapshot: dict) -> dict:
    if snapshot.get("kind") not in {"synthetic", "authorized-local"}:
        raise ValueError("Use synthetic data or data you are authorized to use privately")
    for key in ("source", "use_reference", "ticker", "benchmark", "filing_url"):
        if not isinstance(snapshot.get(key), str) or not snapshot[key].strip():
            raise ValueError(f"Missing {key}")

    def bars(name: str) -> list[DailyBar]:
        return [
            DailyBar(date.fromisoformat(row["date"]), Decimal(str(row["open"])), Decimal(str(row["close"])))
            for row in snapshot[name]
        ]

    cutoff = aware_time(snapshot["cutoff"])
    sessions = [
        Session(aware_time(item["opens_at"]), aware_time(item["closes_at"]))
        for item in snapshot["sessions"]
    ]
    return {
        **{key: snapshot[key] for key in ("kind", "source", "use_reference", "ticker", "benchmark", "filing_url")},
        "outcome": score_daily_replay(cutoff, sessions, bars("stock_bars"), bars("benchmark_bars")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="Path to the synthetic or authorized local JSON input")
    args = parser.parse_args()
    result = run_snapshot(json.loads(args.snapshot.read_text(encoding="utf-8")))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
