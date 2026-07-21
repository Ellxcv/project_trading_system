from __future__ import annotations

from typing import Any

from ..config import PivotSettings, StructureSettings


STRUCTURE_CODES = {"HH": 2, "HL": 1, "LH": -1, "LL": -2, "EH": 3, "EL": -3}


def detect_raw_pivots(
    candles: list[dict[str, Any]],
    atr_series: list[float | None],
    pivot_settings: PivotSettings,
    structure_settings: StructureSettings,
    timeframe: str,
) -> list[dict[str, Any]]:
    left = pivot_settings.left_bars
    right = pivot_settings.right_bars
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
        older = candles[index - left : index]
        newer = candles[index + 1 : index + right + 1]

        pivot_high = high > max(float(item["high"]) for item in older) and high >= max(
            float(item["high"]) for item in newer
        )
        pivot_low = low < min(float(item["low"]) for item in older) and low <= min(
            float(item["low"]) for item in newer
        )
        if pivot_high:
            prominence = high - max(
                min(float(item["low"]) for item in older),
                min(float(item["low"]) for item in newer),
            )
            direction = 1
            kind = "HIGH"
            price = high
        elif pivot_low:  # Matches the EA's pivot-high precedence on dual pivots.
            prominence = (
                min(
                    max(float(item["high"]) for item in older),
                    max(float(item["high"]) for item in newer),
                )
                - low
            )
            direction = -1
            kind = "LOW"
            price = low
        else:
            continue

        prominence_atr = prominence / atr
        candidates.append(
            {
                "id": f"{timeframe}-{kind}-{candles[index]['timestamp_utc']}",
                "direction": direction,
                "kind": kind,
                "index": index,
                "pivot_time": candles[index]["timestamp_utc"],
                "confirmed_at_index": index + right,
                "confirmed_at": candles[index + right]["timestamp_utc"],
                "price": price,
                "prominence_atr": prominence_atr,
                "passed_prominence_filter": (
                    not structure_settings.prominence_enabled
                    or prominence_atr >= structure_settings.min_prominence_atr
                ),
            }
        )
    return candidates


def accept_pivot(
    candidate: dict[str, Any], accepted: list[dict[str, Any]]
) -> tuple[bool, str | None]:
    if not candidate["passed_prominence_filter"]:
        return False, "PROMINENCE_FILTER"
    if not accepted:
        return True, None
    direction = int(candidate["direction"])
    price = float(candidate["price"])
    last = accepted[-1]
    last_direction = int(last["direction"])
    last_price = float(last["price"])
    if direction == -1 and last_direction == -1 and price > last_price:
        return False, "WEAKER_CONSECUTIVE_LOW"
    if direction == 1 and last_direction == 1 and price < last_price:
        return False, "WEAKER_CONSECUTIVE_HIGH"
    if direction == -1 and last_direction == 1 and price > last_price:
        return False, "LOW_ABOVE_PREVIOUS_HIGH"
    if direction == 1 and last_direction == -1 and price < last_price:
        return False, "HIGH_BELOW_PREVIOUS_LOW"
    return True, None


def find_previous(
    current_direction: int, accepted: list[dict[str, Any]]
) -> tuple[float, float, float, float] | None:
    expected = [-current_direction, current_direction, -current_direction, current_direction]
    found: list[float] = []
    wanted = 0
    for point in reversed(accepted):
        if int(point["direction"]) == expected[wanted]:
            found.append(float(point["price"]))
            wanted += 1
            if wanted == 4:
                return found[0], found[1], found[2], found[3]
    return None


def classify_pivot(
    candidate: dict[str, Any],
    accepted: list[dict[str, Any]],
    equality_tolerance: float,
) -> tuple[str | None, int]:
    direction = int(candidate["direction"])
    price = float(candidate["price"])
    previous_same = next(
        (point for point in reversed(accepted) if int(point["direction"]) == direction), None
    )
    if (
        previous_same is not None
        and abs(price - float(previous_same["price"])) <= equality_tolerance
    ):
        label = "EH" if direction == 1 else "EL"
        return label, STRUCTURE_CODES[label]

    previous = find_previous(direction, accepted)
    if previous is None:
        return None, 0
    b, c, d, e = previous
    if price > b and price > c and c > b and c > d:
        return "HH", STRUCTURE_CODES["HH"]
    if price < b and price < c and c < b and c < d:
        return "LL", STRUCTURE_CODES["LL"]
    if (price >= c and b > c and b > d and d > c and d > e) or (price < b and price > c and b < d):
        return "HL", STRUCTURE_CODES["HL"]
    if (price <= c and b < c and b < d and d < c and d < e) or (price > b and price < c and b > d):
        return "LH", STRUCTURE_CODES["LH"]
    return None, 0
