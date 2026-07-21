# ChatGPT Web Handoff

This optional workflow automates prompt delivery to ChatGPT Web using a dedicated Playwright
browser profile. It sends only. It does not inspect, scrape, export, or feed ChatGPT responses
back into the market engine.

The deterministic market engine remains the source of market facts. ChatGPT is an explanation
layer and cannot change state, warning, confirmation, or execution permissions.

## Pipeline

```text
MT5 collection -> validation -> deterministic analysis
    -> material projection -> event/heartbeat decision
    -> focused payload -> persistent outbox
    -> visible ChatGPT browser -> prompt sent
```

Collection and analysis continue if the browser is unavailable. An invalid snapshot never
creates a handoff prompt, and stale M5 data never creates an event or heartbeat.

## Dispatch rules

The watcher polls at the configured interval. A material event is created when one of these
categories changes:

- volatility regime;
- structure trend, phase, leg, transition, protected status, retest, failed breakout, or latest
  event identity on H4, H1, M15, M5, or M1;
- higher/external alignment;
- momentum direction or strength;
- trend-health status;
- directional-score classification;
- persisted or raw market-state candidate;
- warning or confirmation state.

Raw score decimals, tick imbalance, distance drift, snapshot ID, and bars-in-state do not create
an event. If no material event was successfully sent for 15 minutes, one heartbeat is queued.
An event and heartbeat are never queued for the same evaluation, and a pending prompt suppresses
new heartbeats.

## Focused payload

`payload_mode = "focused"` includes all decision outputs plus the configured number of recent
accepted swings and structure events. Long raw pivot/event histories, account data, positions,
orders, deals, and candle arrays are excluded. `full_analysis` is available for explicit audit
runs. Raw candles remain opt-in and disabled by default.

Each prompt is self-contained and asks ChatGPT to return an Indonesian analysis with a conclusion,
current condition, material changes, evidence, conflicts, conditional scenarios, fields to watch,
and the fixed action `ANALYSIS_ONLY`.

## Browser profile and login

Install the optional dependency and browser once:

```powershell
python -m pip install -e ".[mt5,dev,web]"
python -m playwright install chromium
```

Set `browser_channel = "chrome"` to use an installed Google Chrome while retaining a dedicated
automation profile. Then create the dedicated session:

```powershell
mt5-market-engine web-login --config config/active.toml
```

Complete login in the visible browser, then return to the terminal and press Enter. The profile
is stored under `.runtime/`, ignored by Git, and must not be replaced with a normal personal
browser profile. The project never stores a ChatGPT password.

Automation stops safely when the composer is unavailable. Login challenges, CAPTCHA, consent,
and account notices always require manual handling; the sender does not bypass them.

## Dry-run and live operation

Generate and persist one prompt without launching the browser:

```powershell
mt5-market-engine web-watch --config config/active.toml --dry-run --once
```

Inspect `data/chatgpt_handoff/dry_run/latest_prompt.md`, then run continuously:

```powershell
mt5-market-engine web-watch --config config/active.toml
```

Stop with `Ctrl+C`.

## Outbox states

```text
pending -> sent
        -> unknown
```

Pre-send failures leave the prompt pending. If the send action occurs but the user message cannot
be verified, the record moves to `unknown` and is not retried automatically. This prevents an
uncertain browser state from duplicating a prompt.

Live outbox records and state are stored under `data/chatgpt_handoff/live/`. Dry-run uses the
separate `data/chatgpt_handoff/dry_run/` tree and can never consume or mark a live prompt as sent.
The records contain market context, not credentials. Browser cookies remain only in the ignored
`.runtime` profile.

## Conversation rotation

The sender reuses a conversation until either the configured time or message limit is reached.
The default is four hours or 30 messages. Every prompt remains self-contained, so rotation does
not remove required context.

## Configuration

```toml
[chatgpt_handoff]
poll_seconds = 60
heartbeat_minutes = 15
minimum_send_interval_seconds = 60
chat_rotation_minutes = 240
max_messages_per_chat = 30
payload_mode = "focused"
include_recent_pivots = 5
include_recent_events = 5
include_raw_candles = false
chatgpt_url = "https://chatgpt.com/"
browser_channel = "chrome"
browser_profile_dir = ".runtime/chatgpt-chrome-profile"
browser_headless = false
send_timeout_seconds = 30
maximum_market_data_age_minutes = 15
maximum_prompt_characters = 60000
```

The browser is intentionally visible by default. Increasing heartbeat frequency may encounter
the usage limits attached to the active ChatGPT subscription; the project does not attempt to
circumvent product limits.
