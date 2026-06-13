from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from hil_trading_partner.core.models import (
    Holding,
    MarketPrice,
    PortfolioSummary,
    PositionAnalysis,
    RiskRules,
)
from hil_trading_partner.core.time import age_minutes, utc_now

TWOPLACES = Decimal("0.01")
FOURPLACES = Decimal("0.0001")


def quantize_money(value: Decimal) -> Decimal:
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def quantize_pct(value: Decimal) -> Decimal:
    return value.quantize(FOURPLACES, rounding=ROUND_HALF_UP)


def calculate_position_cost_basis(holding: Holding) -> Decimal | None:
    if holding.cost_basis_total is not None:
        return holding.cost_basis_total
    if holding.cost_basis_per_unit is not None:
        return holding.cost_basis_per_unit * holding.quantity
    return None


def analyze_portfolio(
    holdings: list[Holding],
    prices_by_symbol: dict[str, MarketPrice],
    risk_rules: RiskRules,
    now: datetime | None = None,
) -> PortfolioSummary:
    current = now or utc_now()
    preliminary: list[PositionAnalysis] = []
    known_market_value = Decimal("0")
    total_cost_basis = Decimal("0")
    any_missing_cost_basis = False
    portfolio_value_is_partial = False
    unknown_value_symbols: list[str] = []
    cash_value = Decimal("0")
    stale_data_warnings: list[str] = []

    for holding in holdings:
        warnings: list[str] = []
        price = prices_by_symbol.get(holding.symbol)
        cost_basis = calculate_position_cost_basis(holding)
        if cost_basis is None:
            any_missing_cost_basis = True
        else:
            total_cost_basis += cost_basis

        price_age: int | None = None
        if price is None:
            market_value = None
            price_value = None
            warnings.append(f"Missing price data for {holding.symbol}.")
            warnings.append(
                "Position value is unknown and excluded from portfolio totals and concentration."
            )
            stale_data_warnings.append(f"{holding.symbol} is missing price data.")
            unknown_value_symbols.append(holding.symbol)
            portfolio_value_is_partial = True
        else:
            price_value = price.price
            market_value = holding.quantity * price.price
            price_age = age_minutes(price.as_of, current)
            if price_age > risk_rules.min_data_freshness_minutes:
                message = (
                    f"{holding.symbol} price data is {price_age} minutes old; "
                    f"limit is {risk_rules.min_data_freshness_minutes} minutes."
                )
                warnings.append(message)
                stale_data_warnings.append(message)

        if holding.asset_class == "cash" and market_value is not None:
            cash_value += market_value
        if market_value is not None:
            known_market_value += market_value
        gain_loss = (
            market_value - cost_basis
            if market_value is not None and cost_basis is not None
            else None
        )
        gain_loss_pct = (
            gain_loss / cost_basis * Decimal("100")
            if gain_loss is not None and cost_basis
            else None
        )
        preliminary.append(
            PositionAnalysis(
                symbol=holding.symbol,
                asset_class=holding.asset_class,
                quantity=holding.quantity,
                price=price_value,
                market_value=quantize_money(market_value) if market_value is not None else None,
                cost_basis_total=quantize_money(cost_basis) if cost_basis is not None else None,
                unrealized_gain_loss=quantize_money(gain_loss) if gain_loss is not None else None,
                unrealized_gain_loss_pct=quantize_pct(gain_loss_pct)
                if gain_loss_pct is not None
                else None,
                portfolio_weight_pct=None,
                price_data_age_minutes=price_age,
                warnings=warnings,
            )
        )

    positions: list[PositionAnalysis] = []
    for item in preliminary:
        weight = (
            item.market_value / known_market_value * Decimal("100")
            if item.market_value is not None and known_market_value != 0
            else None
        )
        item.portfolio_weight_pct = quantize_pct(weight) if weight is not None else None
        positions.append(item)

    total_gain_loss = (
        None
        if any_missing_cost_basis or portfolio_value_is_partial
        else known_market_value - total_cost_basis
    )
    total_gain_loss_pct = (
        total_gain_loss / total_cost_basis * Decimal("100")
        if total_gain_loss is not None and total_cost_basis
        else None
    )
    top_positions = sorted(
        positions,
        key=lambda item: item.market_value if item.market_value is not None else Decimal("-1"),
        reverse=True,
    )[:5]
    return PortfolioSummary(
        as_of=current,
        total_market_value=quantize_money(known_market_value),
        known_market_value=quantize_money(known_market_value),
        portfolio_value_is_partial=portfolio_value_is_partial,
        unknown_value_symbols=unknown_value_symbols,
        total_cost_basis=quantize_money(total_cost_basis) if not any_missing_cost_basis else None,
        total_unrealized_gain_loss=quantize_money(total_gain_loss)
        if total_gain_loss is not None
        else None,
        total_unrealized_gain_loss_pct=quantize_pct(total_gain_loss_pct)
        if total_gain_loss_pct is not None
        else None,
        cash_value=quantize_money(cash_value),
        top_positions=top_positions,
        concentration_warnings=[],
        stale_data_warnings=stale_data_warnings,
        risk_rule_notes=[],
        positions=positions,
    )
