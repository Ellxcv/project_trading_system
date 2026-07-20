# Timestamp Policy

MT5 timestamps are interpreted as Unix timestamps and converted to timezone-aware UTC.
The snapshot stores UTC collection time plus terminal/server metadata. Broker wall-clock time
cannot be inferred reliably from Python alone, so a future broker-offset setting must be
validated against observed terminal candles before session classification is implemented.

