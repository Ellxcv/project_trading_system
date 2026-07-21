# Sequential Structure Engine

The Python structure engine ports the pivot acceptance and `a,b,c,d,e` label rules from
`decisionDashboard/DecisionDashboardSR.mqh`. It processes only closed candles from oldest to
newest, so every decision uses information available at that time.

## Pivot windows

| Timeframe | Left | Right | Minimum confirmation delay |
|---|---:|---:|---:|
| M1 | 10 | 10 | 10 minutes |
| M5 | 6 | 6 | 30 minutes |
| M15 | 3 | 3 | 45 minutes |
| H1 | 5 | 5 | 5 hours |
| H4 | 3 | 3 | 12 hours |

Every pivot stores both `pivot_time` and `confirmed_at`. Replay cannot observe it before
`confirmed_at`. The EA acceptance filter removes weaker consecutive pivots and geometrically
invalid high/low sequences. ATR prominence remains optional and records its pass/fail result.

## Explicit labels

Accepted pivots are classified as `HH`, `HL`, `LH`, `LL`, `EH`, `EL`, or `UNCLASSIFIED`.
Equal highs/lows use the larger of a configurable ATR tolerance and tick-size tolerance.

## Sequential events

The engine maintains active support, resistance, trend, pending CHOCH direction, and protected
swing while walking forward. A wick through a level with no valid close is a `SWEEP`. A valid
close through continuation structure is `BOS`; a valid close through the opposing protected
level is `CHOCH`.

```text
CHOCH -> pending structural transition
first same-direction BOS after CHOCH -> reversal_confirmation=true
```

Each event records `trend_before`, `trend_after`, broken pivot ID, close, buffer, timestamp, and
retest state.

## Protected swing lifecycle

A bullish BOS selects the lowest confirmed low in its impulse window as protected low. A
bearish BOS selects the highest confirmed high as protected high. The object remains active
until CHOCH breaks it, after which it is archived as `BROKEN`. The new direction does not receive
a protected swing until its BOS is confirmed.

## Retest lifecycle

```text
WAITING_FOR_RETEST
-> RETEST_TOUCHED
-> HELD | FAILED_BREAKOUT | NO_RETEST_CONTINUATION
```

Visual support/resistance line expiry from the EA is intentionally not part of structural
invalidation.
