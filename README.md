# MT5 Market Context Engine

An explainable, multi-timeframe market-context pipeline for MetaTrader 5. The current scope is
validated data collection, feature engineering, market-state classification, early warnings,
and transition confirmation—not direct signals or order execution.

## Current capabilities

- Collect D1, H4, H1, M15, M5, and M1 candles.
- Separate closed candles from a genuinely forming candle.
- Collect current tick, a recent tick summary, and symbol specification.
- Collect account state, open positions, pending orders, and recent deals.
- Validate timestamp awareness, candle ordering, duplicate bars, OHLC integrity, and spread.
- Write `latest.json` atomically and append an immutable JSONL history.
- Detect EA-compatible, timeframe-specific confirmed pivots with optional ATR prominence,
  including separate M5 short-term structure and momentum views.
- Label HH/HL/LH/LL/EH/EL and process BOS/CHOCH sequentially.
- Track liquidity sweeps, retest lifecycle, failed breakouts, and protected swings.
- Measure actual momentum, displacement, efficiency, and trend health.
- Produce an explainable directional score and multi-stage market state.
- Persist hysteresis without counting repeated analysis of the same closed candle.
- Build focused ChatGPT Web handoff prompts on material changes or a 15-minute heartbeat.
- Queue and send prompts through a dedicated Playwright profile without extracting responses.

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
mt5-market-engine analyze --config config/active.toml
mt5-market-engine replay --config config/active.toml --bars 50
mt5-market-engine web-watch --config config/active.toml --dry-run --once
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
- `data/analysis/latest.json`: latest explainable market context.
- `data/analysis/history.jsonl`: analysis history, deduplicated by snapshot ID.
- `data/analysis/state/`: persistent hysteresis state per symbol.
- `data/analysis/replay/`: closed-candle historical state replay reports.
- `data/chatgpt_handoff/`: focused prompts, delivery state, and persistent outbox.

## ChatGPT Web handoff

The optional browser workflow sends self-contained prompts to ChatGPT Web but does not read or
extract responses. Install it separately, initialize a dedicated browser profile, validate with
dry-run, and then start the watcher:

```powershell
python -m pip install -e ".[mt5,dev,web]"
python -m playwright install chromium
mt5-market-engine web-login --config config/active.toml
mt5-market-engine web-watch --config config/active.toml --dry-run --once
mt5-market-engine web-watch --config config/active.toml
```

`config/active.toml` uses the installed Google Chrome through `browser_channel = "chrome"` and
keeps its automation session separate under `.runtime/chatgpt-chrome-profile`.

See [`docs/chatgpt-web-handoff.md`](docs/chatgpt-web-handoff.md) for dispatch rules, browser
safety boundaries, outbox behavior, and recovery procedures.

## Runtime sequence

```powershell
mt5-market-engine snapshot --config config/active.toml
mt5-market-engine analyze --config config/active.toml
```

`broker_utc_offset_minutes` in the market configuration normalizes broker wall-clock timestamps
to UTC. Review it when the broker changes daylight-saving time. A wrong offset is rejected when
it places ticks or candles in the future.
