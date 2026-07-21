from __future__ import annotations

from typing import Any

from ..config import StructureSettings


def detect_confirmed_swings(
    candles: list[dict[str, Any]],
    atr_series: list[float | None],
    settings: StructureSettings,
) -> list[dict[str, Any]]:
    left = settings.pivot_left_bars
    right = settings.pivot_right_bars
    candidates: list[dict[str, Any]] = []
    if len(candles) < left + right + 1:
        return candidates

    for index in range(left, len(candles) - right):
        atr = atr_series[index]
        if atr is None or atr <= 0:
            continue
        candle = candles[index]
        high = float(candle["high"])
        low = float(candle["low"])
        left_slice = candles[index - left : index]
        right_slice = candles[index + 1 : index + right + 1]

        is_high = high > max(float(item["high"]) for item in left_slice) and high >= max(
            float(item["high"]) for item in right_slice
        )
        is_low = low < min(float(item["low"]) for item in left_slice) and low <= min(
            float(item["low"]) for item in right_slice
        )
        high_prominence = high - max(
            min(float(item["low"]) for item in left_slice),
            min(float(item["low"]) for item in right_slice),
        )
        low_prominence = (
            min(
                max(float(item["high"]) for item in left_slice),
                max(float(item["high"]) for item in right_slice),
            )
            - low
        )

        high_ratio = high_prominence / atr
        low_ratio = low_prominence / atr
        if is_high and high_ratio >= settings.min_prominence_atr:
            candidates.append(
                {
                    "kind": "HIGH",
                    "index": index,
                    "timestamp_utc": candle["timestamp_utc"],
                    "price": high,
                    "prominence_atr": high_ratio,
                    "confirmed_at_index": index + right,
                }
            )
        if is_low and low_ratio >= settings.min_prominence_atr:
            candidates.append(
                {
                    "kind": "LOW",
                    "index": index,
                    "timestamp_utc": candle["timestamp_utc"],
                    "price": low,
                    "prominence_atr": low_ratio,
                    "confirmed_at_index": index + right,
                }
            )

    candidates.sort(key=lambda item: (item["index"], item["kind"]))
    alternating: list[dict[str, Any]] = []
    for candidate in candidates:
        if not alternating or candidate["kind"] != alternating[-1]["kind"]:
            alternating.append(candidate)
            continue
        previous = alternating[-1]
        more_extreme = (
            candidate["price"] > previous["price"]
            if candidate["kind"] == "HIGH"
            else candidate["price"] < previous["price"]
        )
        if more_extreme:
            alternating[-1] = candidate
    return alternating
