# Market State Engine

## State taxonomy

```text
BULLISH_CONTINUATION
BULLISH_PULLBACK
TRANSITION_TO_BEARISH
BEARISH_CONTINUATION
BEARISH_PULLBACK
TRANSITION_TO_BULLISH
RANGE
UNCERTAIN
```

H4 provides higher-timeframe context, H1 external structure, M15 internal structure, M5
short-term structure plus actual momentum, and M1 microstructure. A state is context, not an
entry signal.

## Feature groups

- Volatility: Wilder ATR and rolling percentile regime.
- Structure: EA-compatible confirmed pivots, optional ATR prominence, explicit swing labels,
  sequential BOS/CHOCH, retest lifecycle, and protected swing status.
- Momentum: ATR-normalized velocity, acceleration, efficiency ratio, displacement, and ticks.
- Trend health: impulse weakening, pullback deepening, failed continuation/breakout, and opposing
  internal pressure.
- Directional score: bounded contribution from external/internal structure, current momentum,
  trend health, market location, and tick pressure.

All baseline thresholds are configuration values and require historical calibration.

M5 structure and M5 momentum remain independent evidence. Short-term structure contributes at
most one warning reason, has no direct directional-score weight, and cannot confirm a primary
reversal without the required M15 sequential BOS.

## Warning versus confirmation

Early warning can disable new positions following the old trend but never authorizes the
opposite setup. Confirmation requires the sequential BOS after CHOCH, aligned persistent
closed-candle momentum, and the closed-candle directional-score threshold. Tick pressure can
affect warnings but is excluded from confirmation.

`ALLOW_BUY_SETUP` or `ALLOW_SELL_SETUP` only permits a future setup layer to search for a trigger.
It does not place or recommend an immediate order.

## Hysteresis

- Transition entry and exit thresholds differ.
- Candidate persistence counts only new closed M5 bars.
- Repeated polling of one snapshot does not advance persistence.
- Opposite continuation states must pass through a transition state.
- State is persisted per symbol so application restarts do not erase context.

## Replay

Historical replay walks forward on closed M5 bars, rebuilds the available multi-timeframe
windows at each evaluation time, removes live tick imbalance, and passes the prior state into
the next step. This prevents future-candle and current-tick leakage while testing state changes.
