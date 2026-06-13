from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal

from hil_trading_partner.core.models import (
    REVIEW_LABEL,
    MarketPrice,
    PortfolioSummary,
    ReviewTicket,
    RiskRules,
    TicketStatus,
    TicketType,
    WatchlistConfig,
)
from hil_trading_partner.core.time import age_minutes, isoformat, utc_now


def _ticket_id(kind: str, symbol: str, condition_key: str, now: datetime) -> str:
    day = isoformat(now)[:10]
    digest = hashlib.sha256(f"{day}|{kind}|{symbol}|{condition_key}".encode()).hexdigest()[:16]
    return f"{day}-{kind}-{symbol}-{digest}"


def _freshness_unknown(reason: str = "not applicable") -> dict[str, str | None]:
    return {
        "status": reason,
        "price_as_of": None,
        "provider": None,
        "age_minutes": "unknown",
    }


def _price_freshness(price: MarketPrice, now: datetime) -> dict[str, str | int]:
    return {
        "status": "known",
        "price_as_of": isoformat(price.as_of),
        "provider": price.provider,
        "age_minutes": age_minutes(price.as_of, now),
    }


def _ticket(
    *,
    kind: TicketType,
    symbol: str,
    condition_key: str,
    title: str,
    reason: str,
    data_inputs: dict,
    risk_notes: list[str],
    invalidation_criteria: str,
    now: datetime,
    suggested_max_notional: Decimal | None = None,
) -> ReviewTicket:
    if "data_freshness" not in data_inputs:
        data_inputs = {**data_inputs, "data_freshness": _freshness_unknown()}
    return ReviewTicket(
        id=_ticket_id(kind.value, symbol, condition_key, now),
        created_at=now,
        symbol=symbol,
        title=f"{REVIEW_LABEL}: {title}",
        ticket_type=kind.value,
        status=TicketStatus.OPEN.value,
        reason=reason,
        data_inputs=data_inputs,
        risk_notes=risk_notes,
        invalidation_criteria=invalidation_criteria,
        human_approval_required=True,
        proposed_action_label="Review only - manual action required",
        suggested_max_notional=suggested_max_notional,
        created_by="system",
    )


def create_review_tickets(
    summary: PortfolioSummary,
    prices_by_symbol: dict[str, MarketPrice],
    watchlist: WatchlistConfig,
    risk_rules: RiskRules,
    now: datetime | None = None,
) -> list[ReviewTicket]:
    current = now or utc_now()
    tickets: list[ReviewTicket] = []
    positions_by_symbol = {position.symbol: position for position in summary.positions}

    for warning in summary.concentration_warnings:
        if warning.startswith("Concentration calculations use only"):
            continue
        symbol = warning.split(" ", maxsplit=1)[0]
        position = positions_by_symbol.get(symbol)
        price = prices_by_symbol.get(symbol)
        tickets.append(
            _ticket(
                kind=TicketType.CONCENTRATION_WARNING,
                symbol=symbol,
                condition_key="concentration",
                title="Concentration review",
                reason=warning,
                data_inputs={
                    "portfolio_weight_pct": position.portfolio_weight_pct if position else None,
                    "max_single_position_pct": risk_rules.max_single_position_pct,
                    "data_freshness": _price_freshness(price, current)
                    if price
                    else _freshness_unknown("derived warning or unknown price"),
                },
                risk_notes=[
                    "Position size may dominate portfolio outcomes.",
                    (
                        "Human should review allocation, tax context, liquidity, "
                        "and external constraints."
                    ),
                    (
                        "Uncertainty: analysis uses imported holdings and latest "
                        "available prices only."
                    ),
                ],
                invalidation_criteria=(
                    "Ticket can be closed if allocation falls below configured limits "
                    "or the rule changes."
                ),
                now=current,
            )
        )

    for position in summary.positions:
        for warning in position.warnings:
            if "Missing price data" in warning or "price data is" in warning:
                price = prices_by_symbol.get(position.symbol)
                data_quality_subtype = "missing_price" if price is None else "stale_price"
                tickets.append(
                    _ticket(
                        kind=TicketType.DATA_QUALITY_WARNING,
                        symbol=position.symbol,
                        condition_key=f"data_quality:{data_quality_subtype}",
                        title="Data quality review",
                        reason=warning,
                        data_inputs={
                            "price_data_age_minutes": position.price_data_age_minutes,
                            "price": position.price,
                            "data_freshness": _price_freshness(price, current)
                            if price
                            else _freshness_unknown("missing price"),
                        },
                        risk_notes=[
                            "Data freshness is not sufficient for confident decision support.",
                            "Do not infer a price from old or missing data.",
                            (
                                "Human should refresh imports before making any "
                                "manual brokerage decision."
                            ),
                        ],
                        invalidation_criteria=(
                            "Ticket can be closed after fresh price data is imported."
                        ),
                        now=current,
                    )
                )

    for item in watchlist.items:
        price = prices_by_symbol.get(item.symbol)
        position = positions_by_symbol.get(item.symbol)
        if price is None:
            tickets.append(
                _ticket(
                    kind=TicketType.DATA_QUALITY_WARNING,
                    symbol=item.symbol,
                    condition_key="watchlist:missing_price",
                    title="Watchlist data missing",
                    reason=f"{item.symbol} is on the watchlist but has no imported price.",
                    data_inputs={
                        "watchlist_item": item,
                        "price": None,
                        "data_freshness": _freshness_unknown("missing price"),
                    },
                    risk_notes=[
                        "Watchlist threshold cannot be evaluated without a price.",
                        "No action should be inferred from missing data.",
                    ],
                    invalidation_criteria="Ticket can be closed after a current price is imported.",
                    now=current,
                )
            )
            continue
        if item.target_review_above is not None and price.price >= item.target_review_above:
            tickets.append(
                _ticket(
                    kind=TicketType.WATCHLIST_TRIGGER,
                    symbol=item.symbol,
                    condition_key="watchlist:target_review_above",
                    title="Watchlist threshold crossed",
                    reason=(
                        f"{item.symbol} price {price.price} is at or above "
                        f"review threshold {item.target_review_above}."
                    ),
                    data_inputs={
                        "price": price.price,
                        "threshold": item.target_review_above,
                        "portfolio_weight_pct": position.portfolio_weight_pct if position else None,
                        "notes": item.notes,
                        "data_freshness": _price_freshness(price, current),
                    },
                    risk_notes=[
                        "Threshold crossing is a review signal, not a trade command.",
                        "Review volatility, allocation, tax impact, and data freshness.",
                        "Uncertainty: imported price may be stale or incomplete.",
                    ],
                    invalidation_criteria=(
                        "Ticket can be closed if price returns below threshold "
                        "or the thesis changes."
                    ),
                    now=current,
                )
            )
        if item.target_review_below is not None and price.price <= item.target_review_below:
            tickets.append(
                _ticket(
                    kind=TicketType.WATCHLIST_TRIGGER,
                    symbol=item.symbol,
                    condition_key="watchlist:target_review_below",
                    title="Watchlist threshold crossed",
                    reason=(
                        f"{item.symbol} price {price.price} is at or below "
                        f"review threshold {item.target_review_below}."
                    ),
                    data_inputs={
                        "price": price.price,
                        "threshold": item.target_review_below,
                        "portfolio_weight_pct": position.portfolio_weight_pct if position else None,
                        "notes": item.notes,
                        "data_freshness": _price_freshness(price, current),
                    },
                    risk_notes=[
                        "Threshold crossing is a review signal, not a trade command.",
                        "Review volatility, allocation, liquidity, and data freshness.",
                        "Uncertainty: imported price may be stale or incomplete.",
                    ],
                    invalidation_criteria=(
                        "Ticket can be closed if price returns above threshold "
                        "or the thesis changes."
                    ),
                    now=current,
                )
            )
        if (
            item.max_allocation_pct is not None
            and position is not None
            and position.portfolio_weight_pct is not None
            and position.portfolio_weight_pct > item.max_allocation_pct
        ):
            tickets.append(
                _ticket(
                    kind=TicketType.REBALANCE_REVIEW,
                    symbol=item.symbol,
                    condition_key="watchlist:max_allocation",
                    title="Watchlist allocation review",
                    reason=(
                        f"{item.symbol} allocation {position.portfolio_weight_pct}% exceeds "
                        f"watchlist max {item.max_allocation_pct}%."
                    ),
                    data_inputs={
                        "portfolio_weight_pct": position.portfolio_weight_pct,
                        "max_allocation_pct": item.max_allocation_pct,
                        "data_freshness": _price_freshness(price, current),
                    },
                    risk_notes=[
                        "Allocation exceeds user watchlist preference.",
                        "Manual review should consider whether the preference still applies.",
                    ],
                    invalidation_criteria=(
                        "Ticket can be closed if allocation falls below the watchlist maximum."
                    ),
                    now=current,
                )
            )

    unique: dict[str, ReviewTicket] = {}
    for ticket in tickets:
        unique[ticket.id] = ticket
    return list(unique.values())
