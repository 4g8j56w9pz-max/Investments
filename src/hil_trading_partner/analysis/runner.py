from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.proposals import create_review_tickets
from hil_trading_partner.analysis.report_builder import ReportPaths, build_text_brief, write_reports
from hil_trading_partner.analysis.risk import apply_risk_checks
from hil_trading_partner.analysis.snapshots import build_snapshot_changes
from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.config import load_risk_rules, load_watchlist
from hil_trading_partner.core.models import PortfolioSummary, ReviewTicket, to_jsonable
from hil_trading_partner.core.paths import project_root
from hil_trading_partner.data.repository import Repository


@dataclass
class AnalysisRunResult:
    summary: PortfolioSummary
    open_tickets: list[ReviewTicket]
    created_tickets: list[ReviewTicket]
    inserted_ticket_count: int
    report_paths: ReportPaths
    brief_text: str
    snapshot_changes: list[str]


def run_analysis_cycle(
    root: str | Path | None = None, now: datetime | None = None
) -> AnalysisRunResult:
    base = project_root(root)
    repository = Repository(base)
    audit_logger = AuditLogger(base)
    risk_rules = load_risk_rules(base)
    watchlist = load_watchlist(base)
    holdings = repository.list_holdings()
    prices_by_symbol = repository.latest_prices_by_symbol()
    summary = analyze_portfolio(holdings, prices_by_symbol, risk_rules, now=now)
    summary = apply_risk_checks(summary, risk_rules)
    previous_snapshot = repository.latest_portfolio_snapshot()
    snapshot_changes = build_snapshot_changes(summary, previous_snapshot)
    snapshot_id = repository.save_portfolio_snapshot(summary)
    created_tickets = create_review_tickets(
        summary, prices_by_symbol, watchlist, risk_rules, now=summary.as_of
    )
    inserted_count = repository.save_review_tickets(created_tickets)
    open_tickets = repository.list_open_review_tickets()
    report_paths = write_reports(summary, open_tickets, base, snapshot_changes=snapshot_changes)
    brief_text = build_text_brief(summary, open_tickets)
    audit_logger.log(
        "run_analysis",
        {
            "holdings": len(holdings),
            "prices": len(prices_by_symbol),
            "created_tickets": len(created_tickets),
            "inserted_tickets": inserted_count,
            "snapshot_id": snapshot_id,
            "snapshot_changes": snapshot_changes,
            "summary": to_jsonable(summary),
            "report_paths": {key: str(value) for key, value in report_paths.__dict__.items()},
        },
    )
    return AnalysisRunResult(
        summary=summary,
        open_tickets=open_tickets,
        created_tickets=created_tickets,
        inserted_ticket_count=inserted_count,
        report_paths=report_paths,
        brief_text=brief_text,
        snapshot_changes=snapshot_changes,
    )
