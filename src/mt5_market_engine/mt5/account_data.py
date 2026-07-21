from __future__ import annotations

from typing import Any

from ..exceptions import CollectionError
from .market_data import namedtuple_dict


def collect_account(mt5: Any) -> dict[str, Any]:
    account = mt5.account_info()
    if account is None:
        raise CollectionError(f"No account information: {mt5.last_error()}")
    raw = namedtuple_dict(account)
    keys = (
        "login",
        "trade_mode",
        "leverage",
        "limit_orders",
        "margin_so_mode",
        "trade_allowed",
        "trade_expert",
        "margin_mode",
        "currency_digits",
        "balance",
        "credit",
        "profit",
        "equity",
        "margin",
        "margin_free",
        "margin_level",
        "margin_so_call",
        "margin_so_so",
        "margin_initial",
        "margin_maintenance",
        "assets",
        "liabilities",
        "commission_blocked",
        "name",
        "server",
        "currency",
        "company",
    )
    return {key: raw.get(key) for key in keys}
