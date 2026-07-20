# Validation Rules

A snapshot is rejected when any of these conditions occurs:

- Required identity, collection time, current tick, or timeframe data is missing.
- UTC timestamps are naive or candle timestamps are unordered/duplicated.
- Closed candles contain an OHLC contradiction or negative volume/spread.
- A forming candle is already closed according to its timeframe boundary.
- Ask is below bid, spread is negative, or snapshot symbol mismatches configuration.

Warnings may later be added for market closures and sparse tick windows; warnings must not be
silently promoted to trading evidence.

