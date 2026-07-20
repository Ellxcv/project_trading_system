# MT5 Market Context Engine

Phase 1 of an explainable, multi-timeframe market-context pipeline for MetaTrader 5.
The current scope is data collection and integrity validation, not signals or order execution.

## Current capabilities

- Collect D1, H4, H1, M15, M5, and M1 candles.
- Separate closed candles from a genuinely forming candle.
- Collect current tick, a recent tick summary, and symbol specification.
- Collect account state, open positions, pending orders, and recent deals.
- Validate timestamp awareness, candle ordering, duplicate bars, OHLC integrity, and spread.
- Write `latest.json` atomically and append an immutable JSONL history.

## Setup

MetaTrader 5's Python package and terminal must be available on the same Windows machine.
Python 3.14 may not yet have a compatible MetaTrader5 wheel; if installation fails, use a
supported Python version such as 3.11-3.13 in a virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[mt5,dev]"
Copy-Item .env.example .env
```

Set the non-secret terminal executable path in `config/active.toml`. Environment variable
`MT5_TERMINAL_PATH` takes precedence when set. Login credentials can be omitted when MT5 is
already running and logged in; if credentials are needed, provide them through environment
variables and never commit them.

## Usage

```powershell
mt5-market-engine check --config config/active.toml
mt5-market-engine snapshot --config config/active.toml
mt5-market-engine validate data/snapshots/latest.json
```

Without installation:

```powershell
$env:PYTHONPATH = "src"
python -m mt5_market_engine --help
```

## Output

- `data/raw/`: collected snapshots before acceptance.
- `data/snapshots/latest.json`: latest accepted snapshot.
- `data/snapshots/history.jsonl`: accepted snapshot history.
- `data/rejected/`: snapshots rejected by integrity validation.
- `data/logs/`: runtime logs.
