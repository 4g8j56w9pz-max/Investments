from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.risk import apply_risk_checks
from hil_trading_partner.core.models import Holding, MarketPrice, RiskRules


def _rules() -> RiskRules:
    return RiskRules(
        max_single_position_pct=Decimal("35"),
        max_asset_class_pct={"crypto": Decimal("80"), "cash": Decimal("100")},
        max_new_trade_pct_of_cash=Decimal("10"),
        max_daily_loss_pct=Decimal("3"),
        require_human_approval=True,
        no_options=True,
        no_margin=True,
        no_leverage=True,
        min_data_freshness_minutes=60,
        allow_execution=False,
    )


def test_decimal_portfolio_value_and_unrealized_gain_loss():
    now = datetime.fromisoformat("2026-06-13T10:00:00+00:00")
    holding = Holding(
        symbol="ADA",
        asset_name="Cardano",
        asset_class="crypto",
        quantity=Decimal("10"),
        cost_basis_total=Decimal("5.00"),
        cost_basis_per_unit=Decimal("0.50"),
        source="test",
        as_of=now,
    )
    price = MarketPrice(
        symbol="ADA",
        price=Decimal("1.25"),
        currency="USD",
        provider="test",
        as_of=now,
    )
    summary = analyze_portfolio([holding], {"ADA": price}, _rules(), now=now)
    position = summary.positions[0]
    assert summary.total_market_value == Decimal("12.50")
    assert position.unrealized_gain_loss == Decimal("7.50")
    assert position.unrealized_gain_loss_pct == Decimal("150.0000")
    assert position.portfolio_weight_pct == Decimal("100.0000")


def test_missing_price_makes_portfolio_value_partial_and_excludes_weight():
    now = datetime.fromisoformat("2026-06-13T10:00:00+00:00")
    holdings = [
        Holding("ADA", "Cardano", "crypto", Decimal("10"), Decimal("5"), None, "test", now),
        Holding("ETH", "Ethereum", "crypto", Decimal("1"), Decimal("3000"), None, "test", now),
    ]
    prices = {
        "ADA": MarketPrice("ADA", Decimal("1.25"), "USD", now, "test"),
    }
    summary = apply_risk_checks(analyze_portfolio(holdings, prices, _rules(), now=now), _rules())
    positions = {position.symbol: position for position in summary.positions}
    assert summary.known_market_value == Decimal("12.50")
    assert summary.total_market_value == Decimal("12.50")
    assert summary.portfolio_value_is_partial is True
    assert summary.unknown_value_symbols == ["ETH"]
    assert positions["ETH"].market_value is None
    assert positions["ETH"].portfolio_weight_pct is None
    assert positions["ADA"].portfolio_weight_pct == Decimal("100.0000")
    assert any(
        "excluded unknown-value symbols: ETH" in item for item in summary.concentration_warnings
    )
