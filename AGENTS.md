# MT5 Market Engine - Agent Instructions

## Current scope

The project is analysis-only. Phase 1 collects validated MT5 snapshots; Phase 2/3 derives
explainable features and persistent market states. Do not add order execution or direct trade
signals unless the user explicitly expands the scope.

## Invariants

1. Keep collection, validation, storage, feature engineering, and decisions separate.
2. Store UTC timestamps with an explicit offset; retain broker/server metadata.
3. Never mix a forming candle into `closed_candles`.
4. Candle arrays are ordered oldest to newest and contain no duplicate timestamps.
5. Keep point, tick size, tick value, digits, and price distances unambiguous.
6. Never commit MT5 credentials. Read them from environment variables only.
7. Do not hardcode strategy thresholds; configuration owns tunable values.
8. Persist only validated snapshots as `latest.json`.
9. Treat archived snapshots and approved calibration reports as immutable evidence.
10. Every schema or validation change requires a corresponding test.
11. Forming candles and live ticks may raise warnings but cannot confirm a state transition.
12. Opposite continuation states must pass through a transition state.
13. Hysteresis persistence advances only when a new closed momentum candle appears.

## Required verification

Run before handing off code changes:

```powershell
python -m unittest discover -s tests/unit -v
$env:PYTHONPATH = "src"
python -m mt5_market_engine --help
```
