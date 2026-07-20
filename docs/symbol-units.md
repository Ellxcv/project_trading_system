# Symbol Units

- `point`: minimum quote-point unit reported by MT5.
- `trade_tick_size`: minimum executable price increment.
- `trade_tick_value`: account-currency value reported for a tick.
- `spread_points`: integer spread reported by MT5 or derived from `(ask-bid)/point`.
- `spread_price`: direct `ask-bid` price distance.

The project does not use the ambiguous term `pip` in persisted data.

