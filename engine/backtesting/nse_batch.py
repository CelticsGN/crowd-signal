"""Freeze and score a small point-in-time NSE earnings experiment."""

from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import json
from random import Random
from typing import Literal
from zoneinfo import ZoneInfo

from engine.backtesting.earnings_replay import METHOD, plan_replay_window, score_replay_window
from engine.backtesting.replay_data import EarningsEvent, ReplayProvider
from engine.sim.llm_parser import _build_graph_bias, _keyword_extraction_fallback
from engine.sim.runner import spawn_agents, tick_update

WATCHLIST = ("RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS")
MODELS = ("always_flat", "catalyst_only", "crowd")
MODEL_VERSION = "nse-keyword-crowd-v1"
STANCE_BAND = 0.10
RETURN_BAND_PCT = Decimal("0.10")
MARKET_TIME = ZoneInfo("Asia/Kolkata")
Direction = Literal["up", "down", "flat"]


def direction(value, band) -> Direction:
    return "up" if value > band else "down" if value < -band else "flat"


@dataclass(frozen=True)
class Forecast:
    event_id: str
    ticker: str
    catalyst: str
    source: str
    available_at: str
    forecast_at: str
    seed: int
    model_version: str
    catalyst_bias: float
    crowd_stance: float

    def as_record(self) -> dict:
        record = asdict(self)
        return {
            **record,
            "forecast_id": sha256(json.dumps(record, sort_keys=True).encode()).hexdigest(),
            "directions": {
                "always_flat": "flat",
                "catalyst_only": direction(self.catalyst_bias, STANCE_BAND),
                "crowd": direction(self.crowd_stance, STANCE_BAND),
            },
        }


def _exclusion(event: EarningsEvent) -> str | None:
    if event.ticker not in WATCHLIST:
        return "outside_watchlist"
    if event.event_type != "earnings":
        return "not_earnings"
    if event.available_at > event.forecast_at:
        return "source_unavailable_at_forecast"
    if not event.catalyst.strip() or not event.source.strip():
        return "missing_evidence"
    return None


def freeze_forecasts(provider: ReplayProvider) -> dict:
    """Compute directions exclusively from timestamped catalyst inputs."""
    records, excluded = [], []
    seen = set()
    for event in sorted(provider.events(), key=lambda item: (item.forecast_at, item.event_id)):
        if not event.event_id.strip() or event.event_id in seen:
            raise ValueError("Replay event IDs must be nonempty and unique")
        seen.add(event.event_id)
        reason = _exclusion(event)
        if reason:
            excluded.append({"event_id": event.event_id, "ticker": event.ticker, "reason": reason})
            continue
        seed = int.from_bytes(sha256(event.event_id.encode()).digest()[:4], "big")
        bias = _build_graph_bias(_keyword_extraction_fallback(event.catalyst))["final_bias"]
        agents = spawn_agents(catalyst_bias=bias, rng=Random(seed))
        for _ in range(12):
            agents = tick_update(agents, catalyst_bias=bias)
        forecast = Forecast(
            event.event_id, event.ticker, event.catalyst, event.source, event.available_at.isoformat(),
            event.forecast_at.isoformat(), seed, MODEL_VERSION, round(bias, 6),
            round(sum(agent["stance"] for agent in agents) / len(agents), 6),
        )
        records.append(forecast.as_record())
    return {
        "dataset": asdict(provider.dataset),
        "model_version": MODEL_VERSION,
        "stance_band": STANCE_BAND,
        "forecasts": records,
        "excluded": excluded,
    }


def _return_pct(outcome: dict) -> Decimal:
    entry = Decimal(outcome["entry_price"])
    return 100 * (Decimal(outcome["outcome_price"]) - entry) / entry


def evaluate_batch(provider: ReplayProvider, frozen: dict, *, holdout_start: str | None = None) -> dict:
    """Score only the frozen directions, using cached stock and benchmark bars."""
    if frozen["dataset"] != asdict(provider.dataset):
        raise ValueError("Forecasts and outcome data must identify the same dataset")
    if frozen["model_version"] != MODEL_VERSION or frozen["stance_band"] != STANCE_BAND:
        raise ValueError("Frozen forecasts use an unsupported model or stance rule")
    seen = set()
    for record in frozen["forecasts"]:
        forecast = Forecast(**{field.name: record[field.name] for field in fields(Forecast)})
        if (
            forecast.model_version != MODEL_VERSION or forecast.event_id in seen
            or forecast.ticker not in WATCHLIST or forecast.as_record() != record
        ):
            raise ValueError("Invalid or duplicate frozen forecast")
        seen.add(forecast.event_id)
    split_at = date.fromisoformat(holdout_start) if holdout_start else None
    sessions = provider.sessions()
    rows = []
    for record in frozen["forecasts"]:
        forecast_at = datetime.fromisoformat(record["forecast_at"])
        window = plan_replay_window(forecast_at, sessions)
        benchmark = None
        if isinstance(window, dict):
            outcome = window
        else:
            outcome = score_replay_window(window, provider.candles(record["ticker"]))
            if outcome["status"] == "scored":
                benchmark = score_replay_window(window, provider.candles(provider.dataset.benchmark))
                stock_return = _return_pct(outcome)
                if benchmark["status"] == "scored":
                    outcome["excess_return_pp"] = str(
                        (stock_return - _return_pct(benchmark)).quantize(Decimal("0.0001"))
                    )
                outcome["label"] = direction(stock_return, RETURN_BAND_PCT)
        holdout = split_at is not None and forecast_at.astimezone(MARKET_TIME).date() >= split_at
        rows.append({
            **record,
            "cohort": "all" if split_at is None else "holdout" if holdout else "earlier",
            "outcome": outcome,
            "benchmark": benchmark,
        })

    metrics = {}
    for cohort in ("all",) if split_at is None else ("all", "earlier", "holdout"):
        matching = [row for row in rows if cohort == "all" or row["cohort"] == cohort]
        scored = [row for row in matching if row["outcome"]["status"] == "scored"]
        metrics[cohort] = {
            "eligible": len(matching),
            "scored": len(scored),
            "unavailable": len(matching) - len(scored),
            "benchmark_scored": sum("excess_return_pp" in row["outcome"] for row in scored),
            "models": {
                model: {
                    "correct": sum(row["directions"][model] == row["outcome"]["label"] for row in scored),
                    "total": len(scored),
                }
                for model in MODELS
            },
        }

    return {
        "dataset": frozen["dataset"],
        "watchlist": list(WATCHLIST),
        "method": METHOD,
        "model_version": frozen["model_version"],
        "stance_band": frozen["stance_band"],
        "return_band_pct": str(RETURN_BAND_PCT),
        "holdout_start": holdout_start,
        "screened_out": frozen["excluded"],
        "metrics": metrics,
        "events": rows,
    }
