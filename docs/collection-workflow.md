# Collection Workflow

1. Load non-secret settings from TOML and credentials from environment variables.
2. Initialize the MT5 terminal and select the configured symbol.
3. Collect terminal/account metadata, symbol specification, candles, ticks, positions,
   pending orders, and recent deals.
4. Serialize the collected snapshot to `data/raw/`.
5. Validate the complete snapshot.
6. Store valid data as `latest.json`, an optional timestamped archive, and JSONL history.
7. Store invalid data under `data/rejected/` together with validation errors.

Collection failure must not overwrite the last known valid snapshot.

