"""Freeze forecasts and replay exact 60-minute earnings windows offline."""

import argparse
import json
from pathlib import Path

from engine.backtesting.nse_batch import evaluate_batch, freeze_forecasts
from engine.backtesting.replay_data import LocalReplayProvider

ROOT = Path(__file__).resolve().parents[2]
PUBLIC_FIXTURE = ROOT / "data/fixtures/nse-earnings-batch.json"
PUBLIC_REPORT = ROOT / "web/data/nse-earnings-batch.json"
HOLDOUT_START = "2025-04-09"


def build_public_report() -> dict:
    provider = LocalReplayProvider(PUBLIC_FIXTURE)
    if provider.dataset.kind != "synthetic":
        raise ValueError("Only the repository's synthetic fixture can be published")
    return evaluate_batch(provider, freeze_forecasts(provider), holdout_start=HOLDOUT_START)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, help="Local normalized JSON input")
    parser.add_argument("--holdout-start", help="First holdout forecast date in IST (YYYY-MM-DD)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true", help="Print the pre-outcome forecast records")
    mode.add_argument("--score-frozen", type=Path, help="Score a previously exported forecast file")
    mode.add_argument("--publish-demo", action="store_true", help="Regenerate the bundled synthetic report")
    args = parser.parse_args()

    if args.publish_demo:
        if args.dataset or args.holdout_start:
            parser.error("--publish-demo uses only the bundled fixture and fixed cutoff")
        PUBLIC_REPORT.write_text(json.dumps(build_public_report(), indent=2) + "\n", encoding="utf-8")
        return

    provider = LocalReplayProvider(args.dataset or PUBLIC_FIXTURE)
    frozen = (
        json.loads(args.score_frozen.read_text(encoding="utf-8"))
        if args.score_frozen else freeze_forecasts(provider)
    )
    result = frozen if args.freeze else evaluate_batch(
        provider, frozen, holdout_start=args.holdout_start or (HOLDOUT_START if not args.dataset else None)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
