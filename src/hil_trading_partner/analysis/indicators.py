from __future__ import annotations

from decimal import Decimal


def price_change(start_price: Decimal, end_price: Decimal) -> dict[str, Decimal | str]:
    if start_price == 0:
        return {"status": "insufficient data"}
    change = end_price - start_price
    return {"change": change, "change_pct": (change / start_price) * Decimal("100")}


def simple_moving_average(values: list[Decimal], window: int) -> dict[str, Decimal | str]:
    if window <= 0 or len(values) < window:
        return {"status": "insufficient data"}
    return {"sma": sum(values[-window:]) / Decimal(window)}


def drawdown_from_recent_high(values: list[Decimal]) -> dict[str, Decimal | str]:
    if len(values) < 2:
        return {"status": "insufficient data"}
    recent_high = max(values)
    if recent_high == 0:
        return {"status": "insufficient data"}
    drawdown = (values[-1] - recent_high) / recent_high * Decimal("100")
    return {"drawdown_pct": drawdown}


def volatility_estimate(values: list[Decimal]) -> dict[str, Decimal | str]:
    if len(values) < 3:
        return {"status": "insufficient data"}
    returns: list[Decimal] = []
    for previous, current in zip(values, values[1:], strict=True):
        if previous == 0:
            return {"status": "insufficient data"}
        returns.append((current - previous) / previous)
    mean = sum(returns) / Decimal(len(returns))
    variance = sum((item - mean) ** 2 for item in returns) / Decimal(len(returns))
    return {"volatility": variance.sqrt()}
