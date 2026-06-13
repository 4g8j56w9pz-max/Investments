from __future__ import annotations

from decimal import Decimal
from typing import Any

from hil_trading_partner.core.models import PortfolioSummary, PositionAnalysis


def _decimal_or_none(value: str | None) -> Decimal | None:
    return Decimal(value) if value is not None else None


def _position_by_symbol(positions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["symbol"]: item for item in positions}


def build_snapshot_changes(
    summary: PortfolioSummary, previous_snapshot: dict[str, Any] | None
) -> list[str]:
    if previous_snapshot is None:
        return ["No prior snapshot exists; changes are unavailable."]

    changes: list[str] = []
    previous_known_value = Decimal(previous_snapshot["known_market_value"])
    value_change = summary.known_market_value - previous_known_value
    if value_change != 0:
        changes.append(
            f"Known portfolio value changed by ${value_change:,.2f} "
            f"from ${previous_known_value:,.2f} to ${summary.known_market_value:,.2f}."
        )
    else:
        changes.append("Known portfolio value is unchanged from the prior snapshot.")

    previous_unknown = set(previous_snapshot["unknown_value_symbols"])
    current_unknown = set(summary.unknown_value_symbols)
    newly_unknown = sorted(current_unknown - previous_unknown)
    newly_known = sorted(previous_unknown - current_unknown)
    if newly_unknown:
        changes.append(f"New unknown-value symbols: {', '.join(newly_unknown)}.")
    if newly_known:
        changes.append(f"Symbols with restored prices: {', '.join(newly_known)}.")

    previous_positions = _position_by_symbol(previous_snapshot["positions"])
    current_positions = {position.symbol: position for position in summary.positions}
    added = sorted(set(current_positions) - set(previous_positions))
    removed = sorted(set(previous_positions) - set(current_positions))
    if added:
        changes.append(f"New symbols since prior snapshot: {', '.join(added)}.")
    if removed:
        changes.append(f"Removed symbols since prior snapshot: {', '.join(removed)}.")

    for symbol in sorted(set(current_positions) & set(previous_positions)):
        current = current_positions[symbol]
        previous = previous_positions[symbol]
        changes.extend(_position_changes(symbol, current, previous))

    return changes


def _position_changes(
    symbol: str, current: PositionAnalysis, previous: dict[str, Any]
) -> list[str]:
    changes: list[str] = []
    previous_quantity = Decimal(previous["quantity"])
    if current.quantity != previous_quantity:
        changes.append(f"{symbol} quantity changed from {previous_quantity} to {current.quantity}.")

    previous_price = _decimal_or_none(previous["price"])
    if current.price is not None and previous_price is not None and current.price != previous_price:
        changes.append(f"{symbol} price changed from {previous_price} to {current.price}.")

    previous_value = _decimal_or_none(previous["market_value"])
    if (
        current.market_value is not None
        and previous_value is not None
        and current.market_value != previous_value
    ):
        delta = current.market_value - previous_value
        changes.append(f"{symbol} known value changed by ${delta:,.2f}.")
    return changes
