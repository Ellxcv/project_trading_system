# Timestamp Policy

Some brokers encode server wall-clock time into MT5 timestamps. The collector therefore uses
the configured `market.broker_utc_offset_minutes` to preserve two explicit values:

- `timestamp_server`: broker wall clock with its configured offset.
- `timestamp_utc`: normalized instant used by validation, sessions, replay, and hysteresis.

For XM during the current DST period, `05:54 +03:00` normalizes to `02:54 +00:00`. The validator
rejects normalized ticks in the future and closed candles whose close boundary exceeds the UTC
collection time. Broker DST changes require reviewing the configured offset.
