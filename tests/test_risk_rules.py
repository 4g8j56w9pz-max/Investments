from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from decimal import Decimal

import pytest

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.proposals import create_review_tickets
from hil_trading_partner.analysis.risk import apply_risk_checks
from hil_trading_partner.core.models import (
    Holding,
    MarketPrice,
    RiskRules,
    WatchlistConfig,
    WatchlistItem,
)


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


def test_risk_warnings_and_watchlist_review_tickets():
    now = datetime.fromisoformat("2026-06-13T14:00:00+00:00")
    stale = datetime.fromisoformat("2026-06-13T11:00:00+00:00")
    holdings = [
        Holding("ADA", "Cardano", "crypto", Decimal("10000"), Decimal("3500"), None, "test", now),
        Holding(
            "PENGU",
            "Pudgy Penguins",
            "crypto",
            Decimal("100000"),
            Decimal("2000"),
            None,
            "test",
            now,
        ),
        Holding("ETH", "Ethereum", "crypto", Decimal("1"), Decimal("4000"), None, "test", now),
    ]
    prices = {
        "ADA": MarketPrice("ADA", Decimal("1.25"), "USD", now, "test"),
        "PENGU": MarketPrice("PENGU", Decimal("0.009"), "USD", stale, "test"),
    }
    summary = apply_risk_checks(analyze_portfolio(holdings, prices, _rules(), now=now), _rules())
    assert any("ADA concentration" in warning for warning in summary.concentration_warnings)
    assert any("PENGU price data" in warning for warning in summary.stale_data_warnings)
    assert any("ETH is missing price data" in warning for warning in summary.stale_data_warnings)
    assert any(
        "max_new_trade_pct_of_cash is not applicable" in note for note in summary.risk_rule_notes
    )
    assert any("max_daily_loss_pct is not enforced" in note for note in summary.risk_rule_notes)

    watchlist = WatchlistConfig(
        [
            WatchlistItem(
                "ADA",
                "crypto",
                target_review_above=Decimal("1.20"),
                target_review_below=Decimal("1.30"),
            ),
            WatchlistItem("PENGU", "crypto", target_review_below=Decimal("0.010")),
            WatchlistItem("ETH", "crypto", target_review_below=Decimal("2500")),
        ]
    )
    tickets = create_review_tickets(summary, prices, watchlist, _rules(), now=now)
    reasons = [ticket.reason for ticket in tickets]
    assert any("at or above" in reason for reason in reasons)
    assert any("at or below" in reason for reason in reasons)
    assert any("no imported price" in reason for reason in reasons)
    assert all(ticket.human_approval_required for ticket in tickets)
    assert all("data_freshness" in ticket.data_inputs for ticket in tickets)
    ada_watchlist_tickets = [
        ticket
        for ticket in tickets
        if ticket.symbol == "ADA" and ticket.ticket_type == "watchlist_trigger"
    ]
    assert len(ada_watchlist_tickets) == 2
    assert len({ticket.id for ticket in ada_watchlist_tickets}) == 2


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("require_human_approval", False, "require_human_approval"),
        ("allow_execution", True, "allow_execution"),
        ("no_options", False, "no_options"),
        ("no_margin", False, "no_margin"),
        ("no_leverage", False, "no_leverage"),
    ],
)
def test_risk_rules_fail_closed(field, value, message):
    now = datetime.fromisoformat("2026-06-13T14:00:00+00:00")
    holding = Holding("ADA", "Cardano", "crypto", Decimal("1"), Decimal("1"), None, "test", now)
    price = MarketPrice("ADA", Decimal("1"), "USD", now, "test")
    rules = replace(_rules(), **{field: value})
    summary = analyze_portfolio([holding], {"ADA": price}, _rules(), now=now)
    with pytest.raises(ValueError, match=message):
        apply_risk_checks(summary, rules)
