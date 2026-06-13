from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.report_builder import build_text_brief
from hil_trading_partner.analysis.risk import apply_risk_checks
from hil_trading_partner.app.auth import require_api_auth
from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.config import load_risk_rules
from hil_trading_partner.core.models import READ_ONLY_MODE, to_jsonable
from hil_trading_partner.core.paths import project_root
from hil_trading_partner.data.repository import Repository

router = APIRouter(prefix="/api", dependencies=[Depends(require_api_auth)])


class DecisionPayload(BaseModel):
    status: Literal[
        "open",
        "approved_for_manual_execution",
        "rejected",
        "watching",
        "needs_more_data",
        "closed",
    ]
    notes: str | None = None


def _summary_and_tickets():
    base = project_root()
    repository = Repository(base)
    risk_rules = load_risk_rules(base)
    summary = analyze_portfolio(
        repository.list_holdings(),
        repository.latest_prices_by_symbol(),
        risk_rules,
    )
    summary = apply_risk_checks(summary, risk_rules)
    tickets = repository.list_open_review_tickets()
    return summary, tickets


@router.get("/brief/latest")
def latest_brief(format: str = "text"):
    summary, tickets = _summary_and_tickets()
    if format == "json":
        return JSONResponse(
            {
                "mode": READ_ONLY_MODE,
                "timestamp": to_jsonable(summary.as_of),
                "known_market_value": to_jsonable(summary.known_market_value),
                "portfolio_value_is_partial": summary.portfolio_value_is_partial,
                "warnings": summary.concentration_warnings + summary.stale_data_warnings,
                "open_ticket_count": len(tickets),
                "top_risks": (summary.concentration_warnings + summary.stale_data_warnings)[:3],
                "human_review_actions": [
                    "Review open tickets manually.",
                    "No trades are executed by this system.",
                ],
            }
        )
    return PlainTextResponse(build_text_brief(summary, tickets))


@router.get("/portfolio/summary")
def portfolio_summary():
    summary, _tickets = _summary_and_tickets()
    return JSONResponse(to_jsonable(summary))


@router.get("/proposals/open")
def open_proposals():
    tickets = Repository().list_open_review_tickets()
    return JSONResponse(to_jsonable(tickets))


@router.post("/proposals/{ticket_id}/decision")
def proposal_decision(ticket_id: str, payload: DecisionPayload, _request: Request):
    Repository().update_ticket_decision(ticket_id, payload.status, payload.notes)
    AuditLogger().log(
        "api_proposal_decision",
        {"ticket_id": ticket_id, "status": payload.status, "notes": payload.notes},
        actor="human",
    )
    return JSONResponse({"ok": True, "ticket_id": ticket_id, "status": payload.status})
