"""Produce the public synthetic example without credentials or network data."""

from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
import random
from unittest.mock import patch

from engine.backtesting.earnings_replay import Candle, Session, score_earnings_replay
from engine.sim import llm_parser, runner

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "data/fixtures/infosys-earnings-example.json"
OUTPUT = ROOT / "web/data/infosys-earnings-example.json"


def build_demo() -> dict:
    fixture = json.loads(FIXTURE.read_text())
    if fixture["data_kind"] != "synthetic":
        raise ValueError("Only synthetic inputs are supported by the public demo generator")

    # Freeze the simulation from the catalyst alone before loading outcome bars.
    def analyze_offline(catalyst: str, _ticker: str) -> dict:
        return llm_parser._build_graph_bias(llm_parser._keyword_extraction_fallback(catalyst))

    with (
        patch.object(runner, "random", random.Random(fixture["seed"])),
        patch.object(runner, "parse_catalyst_analysis_llm", analyze_offline),
        patch.object(runner, "compute_memory_bias", side_effect=lambda _ticker, bias: (bias, [])),
        patch.object(runner, "save_simulation_run"),
        patch.object(runner, "generate_crowd_narrative", return_value=[]),
    ):
        simulation = runner.run_simulation(fixture["ticker"], fixture["catalyst"], horizon_minutes=60)

    snapshot = {
        "engine": "crowd-simulation-keywords-v1",
        "seed": fixture["seed"],
        "ticks": simulation["ticks_run"],
        "mean_stance": round(simulation["mean_stance"], 4),
        "persona_stances": {
            persona: round(stance, 4) for persona, stance in simulation["persona_mean_stance"].items()
        },
    }
    sessions = [
        Session(datetime.fromisoformat(row["opens_at"]), datetime.fromisoformat(row["closes_at"]))
        for row in fixture["sessions"]
    ]
    candles = [
        Candle(datetime.fromisoformat(row["starts_at"]), Decimal(row["open_price"]), Decimal(row["close_price"]))
        for row in fixture["candles"]
    ]
    outcome = score_earnings_replay(datetime.fromisoformat(fixture["forecast_at"]), sessions, candles)
    return {
        "kind": fixture["data_kind"],
        **{key: fixture[key] for key in ("ticker", "company", "currency", "forecast_at", "catalyst", "watch", "research_links")},
        "simulation": snapshot,
        "outcome": outcome,
    }


if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(build_demo(), indent=2, ensure_ascii=False) + "\n")
