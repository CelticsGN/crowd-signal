# Crowd Signal earnings roadmap

Use a five-stock NSE watchlist to test whether users return for the next earnings event. Keep the existing simulator as the place to explore a custom catalyst.

| Phase | Deliverable | How we verify it |
| --- | --- | --- |
| 1. Clear routes | The landing page leads to NSE earnings. The simulator and legacy track record are separate destinations. | TypeScript and route checks. Verify that opening a prefilled scenario leaves the start decision with the user. |
| 2. Replay one event | Publish a link to a synthetic Infosys brief, a frozen simulation, and a 60-minute outcome computed from fixture candles. | Test exact evaluation timestamps, sessions and missing prices. Check the link in a clean session with no API credentials. |
| 3. Repeat on the watchlist | Normalize permitted filings, candles and sessions behind a small provider interface. Extend the replay scorer to more cases and batch results. Add freshness and event filters before simulation. | Run fixtures for all five stocks. Benchmark cached replay and compare against simple baselines. Keep legacy accuracy separate. |
| 4. Pilot | Publish rights-cleared briefs and outcome cards, expose provider status, and test repeat use with five NSE earnings followers. | Measure repeat use, prep time and willingness to pay. Confirm data rights before public historical or live market output. |

Use one Git commit per verified deliverable and a review branch for the sequence. Keep notes below so a reader can see what changed without reading the diff. Use synthetic examples until a historical feed is authorized for public display.

## Phase updates

- Phase 1. The homepage explains the flow in three steps. Earnings, the simulator and the legacy track record have distinct entry points. The simulator shows results before optional feed and chat details. A prefilled link gives users a chance to review the scenario before running it.
