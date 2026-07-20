TIMEFRAME_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
}

MT5_TIMEFRAME_ATTRIBUTES = {
    "M1": "TIMEFRAME_M1",
    "M5": "TIMEFRAME_M5",
    "M15": "TIMEFRAME_M15",
    "H1": "TIMEFRAME_H1",
    "H4": "TIMEFRAME_H4",
    "D1": "TIMEFRAME_D1",
}


def resolve_timeframe(mt5: object, name: str) -> int:
    normalized = name.upper()
    attribute = MT5_TIMEFRAME_ATTRIBUTES.get(normalized)
    if attribute is None:
        raise ValueError(f"Unsupported timeframe: {name}")
    return int(getattr(mt5, attribute))

