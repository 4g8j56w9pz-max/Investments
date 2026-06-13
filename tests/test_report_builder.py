from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.proposals import create_review_tickets
from hil_trading_partner.analysis.report_builder import build_text_brief, write_reports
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
        max_asset_class_pct={"crypto": Decimal("80")},
        max_new_trade_pct_of_cash=Decimal("10"),
        max_daily_loss_pct=Decimal("3"),
        require_human_approval=True,
        no_options=True,
        no_margin=True,
        no_leverage=True,
        min_data_freshness_minutes=60,
        allow_execution=False,
    )


def test_report_generation_outputs_all_formats(tmp_path):
    now = datetime.fromisoformat("2026-06-13T14:00:00+00:00")
    holdings = [
        Holding("ADA", "Cardano", "crypto", Decimal("10000"), Decimal("3500"), None, "test", now)
    ]
    prices = {"ADA": MarketPrice("ADA", Decimal("1.25"), "USD", now, "test")}
    summary = apply_risk_checks(analyze_portfolio(holdings, prices, _rules(), now=now), _rules())
    tickets = create_review_tickets(
        summary,
        prices,
        WatchlistConfig([WatchlistItem("ADA", "crypto", target_review_above=Decimal("1.20"))]),
        _rules(),
        now=now,
    )
    paths = write_reports(summary, tickets, tmp_path, snapshot_changes=["Known value changed."])
    assert paths.markdown.exists()
    assert paths.html.exists()
    assert paths.json.exists()
    assert paths.text.exists()
    assert paths.timestamped_markdown.exists()
    assert paths.timestamped_html.exists()
    assert paths.timestamped_json.exists()
    assert paths.timestamped_text.exists()
    brief = build_text_brief(summary, tickets)
    assert "No trades executed" in brief
    markdown = paths.markdown.read_text(encoding="utf-8")
    assert "Open Review Tickets" in markdown
    assert "Known value changed." in markdown
    assert "Data freshness:" in markdown
