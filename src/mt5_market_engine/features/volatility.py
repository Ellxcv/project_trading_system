from __future__ import annotations

from typing import Any

from ..config import FeatureSettings


def true_ranges(candles: list[dict[str, Any]]) -> list[float]:
    if not candles:
        return []
    result: list[float] = []
    previous_close: float | None = None
    for candle in candles:
        high = float(candle["high"])
        low = float(candle["low"])
        if previous_close is None:
            result.append(high - low)
        else:
            result.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
        previous_close = float(candle["close"])
    return result


def calculate_atr_series(candles: list[dict[str, Any]], period: int) -> list[float | None]:
    ranges = true_ranges(candles)
    values: list[float | None] = [None] * len(ranges)
    if len(ranges) < period:
        return values
    atr = sum(ranges[:period]) / period
    values[period - 1] = atr
    for index in range(period, len(ranges)):
        atr = ((atr * (period - 1)) + ranges[index]) / period
        values[index] = atr
    return values


def percentile_rank(values: list[float], current: float) -> float:
    if not values:
        return 0.5
    below_or_equal = sum(value <= current for value in values)
    return below_or_equal / len(values)


def classify_volatility(candles: list[dict[str, Any]], settings: FeatureSettings) -> dict[str, Any]:
    atr_series = calculate_atr_series(candles, settings.atr_period)
    valid = [value for value in atr_series if value is not None]
    if not valid:
        return {
            "atr": None,
            "atr_period": settings.atr_period,
            "percentile_rank": None,
            "regime": "UNKNOWN",
        }
    current = valid[-1]
    window = valid[-settings.volatility_lookback :]
    rank = percentile_rank(window, current)
    if rank >= settings.volatility_extreme_percentile:
        regime = "EXTREME"
    elif rank >= settings.volatility_high_percentile:
        regime = "HIGH"
    elif rank <= settings.volatility_low_percentile:
        regime = "LOW"
    else:
        regime = "NORMAL"
    return {
        "atr": current,
        "atr_period": settings.atr_period,
        "percentile_rank": rank,
        "lookback": len(window),
        "regime": regime,
    }
