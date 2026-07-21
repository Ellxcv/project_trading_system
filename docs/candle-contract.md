# Candle Contract

- Timestamps use ISO 8601 UTC with an explicit `+00:00` offset.
- Broker wall-clock timestamps are retained separately with their explicit offset.
- `closed_candles` are ordered oldest to newest.
- Duplicate timestamps are invalid.
- A bar belongs in `forming_candle` only when its expected close time is after collection time.
- OHLC must satisfy `high >= max(open, close)` and `low <= min(open, close)`.
- Volume and spread fields are non-negative.
- Closed bars that end after collection time are invalid.
- A forming bar that starts in the future indicates a wrong broker offset and is invalid.
