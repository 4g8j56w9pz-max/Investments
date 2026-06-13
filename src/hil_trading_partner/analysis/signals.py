from __future__ import annotations

from hil_trading_partner.core.models import MarketPrice, SignalLabel, WatchlistItem


def watchlist_signal(item: WatchlistItem, price: MarketPrice | None) -> str:
    if price is None:
        return SignalLabel.DATA_MISSING.value
    if item.target_review_above is not None and price.price >= item.target_review_above:
        return SignalLabel.THRESHOLD_CROSSED.value
    if item.target_review_below is not None and price.price <= item.target_review_below:
        return SignalLabel.THRESHOLD_CROSSED.value
    return SignalLabel.MONITOR.value
