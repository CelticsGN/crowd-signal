"""Provider boundary for offline earnings research data."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from typing import Protocol

from engine.backtesting.earnings_replay import Candle, Session, index_replay_candles


def aware_time(value: str) -> datetime:
    timestamp = datetime.fromisoformat(value)
    if timestamp.utcoffset() is None:
        raise ValueError("Replay timestamps must include a timezone")
    return timestamp


@dataclass(frozen=True)
class EarningsEvent:
    event_id: str
    ticker: str
    event_type: str
    catalyst: str
    available_at: datetime
    forecast_at: datetime
    source: str


@dataclass(frozen=True)
class Dataset:
    dataset_id: str
    kind: str
    source: str
    use_reference: str
    benchmark: str


class ReplayProvider(Protocol):
    dataset: Dataset

    def events(self) -> Iterable[EarningsEvent]: ...

    def sessions(self) -> list[Session]: ...

    def candles(self, ticker: str) -> Mapping[datetime, Candle]: ...


class LocalReplayProvider:
    """Load a normalized snapshot without contacting any provider."""

    def __init__(self, path: Path) -> None:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        self.dataset = Dataset(**snapshot["dataset"])
        if self.dataset.kind not in {"synthetic", "authorized-local"}:
            raise ValueError("Dataset kind must be synthetic or authorized-local")
        if not all(value.strip() for value in (
            self.dataset.dataset_id, self.dataset.source, self.dataset.use_reference, self.dataset.benchmark,
        )):
            raise ValueError("Dataset ID, source, use reference, and benchmark are required")
        self._snapshot = snapshot
        self._candles: dict[str, dict[datetime, Candle]] = {}

    def events(self) -> Iterable[EarningsEvent]:
        for row in self._snapshot["events"]:
            yield EarningsEvent(
                event_id=row["event_id"],
                ticker=row["ticker"],
                event_type=row["event_type"],
                catalyst=row["catalyst"],
                available_at=aware_time(row["available_at"]),
                forecast_at=aware_time(row["forecast_at"]),
                source=row["source"],
            )

    def sessions(self) -> list[Session]:
        return [
            Session(aware_time(row["opens_at"]), aware_time(row["closes_at"]))
            for row in self._snapshot["sessions"]
        ]

    def candles(self, ticker: str) -> Mapping[datetime, Candle]:
        if ticker not in self._candles:
            self._candles[ticker] = index_replay_candles([
                Candle(aware_time(row["starts_at"]), Decimal(str(row["open"])), Decimal(str(row["close"])))
                for row in self._snapshot["candles"].get(ticker, [])
            ])
        return self._candles[ticker]
