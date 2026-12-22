"""Refresh the public Infosys earnings brief from verified filing facts."""

import argparse
from pathlib import Path

from engine.earnings.infosys import ReleaseSource, build_brief, write_brief

OUTPUT = Path(__file__).resolve().parents[2] / "web/data/infosys-earnings-brief.json"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    brief = build_brief(ReleaseSource())
    changed = write_brief(args.output, brief)
    action = "Updated" if changed else "Already current"
    print(f"{action}: Infosys Q{brief['current']['quarter']} FY{brief['current']['fiscal_year']}")


if __name__ == "__main__":
    main()
