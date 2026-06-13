from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from hil_trading_partner.core.models import MarketPrice


@dataclass
class PriceChange:
    symbol: str
    start_price: Decimal
    end_price: Decimal
    change: Decimal
    change_pct: Decimal


def calculate_price_change(prices: list[MarketPrice]) -> PriceChange | None:
    ordered = sorted(prices, key=lambda item: item.as_of)
    if len(ordered) < 2:
        return None
    start = ordered[0]
    end = ordered[-1]
    if start.price == 0:
        return None
    change = end.price - start.price
    return PriceChange(
        symbol=end.symbol,
        start_price=start.price,
        end_price=end.price,
        change=change,
        change_pct=(change / start.price) * Decimal("100"),
    )
