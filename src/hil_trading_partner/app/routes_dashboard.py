from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from hil_trading_partner.analysis.portfolio import analyze_portfolio
from hil_trading_partner.analysis.report_builder import build_text_brief, format_money, format_pct
from hil_trading_partner.analysis.risk import apply_risk_checks
from hil_trading_partner.analysis.runner import run_analysis_cycle
from hil_trading_partner.app.auth import (
    auth_status,
    configured_token,
    require_browser_auth,
    set_cookie_if_query_token_valid,
)
from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.config import load_risk_rules
from hil_trading_partner.core.models import TicketStatus, to_jsonable
from hil_trading_partner.core.paths import project_root, raw_dir, reports_dir
from hil_trading_partner.data.importers import import_holdings_csv, import_prices_csv
from hil_trading_partner.data.repository import Repository

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=APP_DIR / "templates")
templates.env.filters["money"] = format_money
templates.env.filters["pct"] = format_pct

router = APIRouter()


def _current_context(request: Request, message: str | None = None) -> dict:
    base = project_root()
    repository = Repository(base)
    risk_rules = load_risk_rules(base)
    summary = analyze_portfolio(
        repository.list_holdings(),
        repository.latest_prices_by_symbol(),
        risk_rules,
    )
    summary = apply_risk_checks(summary, risk_rules)
    open_tickets = repository.list_open_review_tickets()
    return {
        "request": request,
        "summary": summary,
        "positions": summary.positions,
        "open_tickets": open_tickets,
        "brief": build_text_brief(summary, open_tickets),
        "message": message or request.query_params.get("message"),
        "auth": auth_status(request),
        "read_only_mode": "READ_ONLY",
        "ticket_statuses": [item.value for item in TicketStatus],
    }


def _template_response(request: Request, template_name: str, context: dict) -> HTMLResponse:
    response = templates.TemplateResponse(request, template_name, context)
    set_cookie_if_query_token_valid(request, response)
    return response


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request) -> HTMLResponse:
    return _template_response(
        request,
        "base.html",
        {
            "request": request,
            "login_only": True,
            "message": None,
            "auth": auth_status(request),
            "read_only_mode": "READ_ONLY",
        },
    )


@router.post("/login")
def login_submit(token: str = Form("")) -> RedirectResponse:
    expected = configured_token()
    if expected is None or token == expected:
        response = RedirectResponse("/", status_code=303)
        if expected is not None:
            response.set_cookie("hil_auth_token", token, httponly=True, samesite="lax")
        return response
    return RedirectResponse("/login?message=Invalid token", status_code=303)


@router.get("/", response_class=HTMLResponse, dependencies=[Depends(require_browser_auth)])
def dashboard(request: Request) -> HTMLResponse:
    return _template_response(request, "dashboard.html", _current_context(request))


@router.get("/portfolio", response_class=HTMLResponse, dependencies=[Depends(require_browser_auth)])
def portfolio(request: Request) -> HTMLResponse:
    context = _current_context(request)
    context["portfolio_view"] = True
    return _template_response(request, "dashboard.html", context)


@router.get("/proposals", response_class=HTMLResponse, dependencies=[Depends(require_browser_auth)])
def proposals(request: Request) -> HTMLResponse:
    return _template_response(request, "proposals.html", _current_context(request))


@router.post("/proposals/{ticket_id}/decision", dependencies=[Depends(require_browser_auth)])
def proposal_decision(
    ticket_id: str,
    status: str = Form(...),
    notes: str = Form(""),
) -> RedirectResponse:
    repository = Repository()
    repository.update_ticket_decision(ticket_id, status, notes or None)
    AuditLogger().log(
        "proposal_decision",
        {"ticket_id": ticket_id, "status": status, "notes": notes},
        actor="human",
    )
    return RedirectResponse("/proposals?message=Decision recorded", status_code=303)


@router.post("/import/holdings", dependencies=[Depends(require_browser_auth)])
async def import_holdings(file: Annotated[UploadFile, File(...)]) -> RedirectResponse:
    target = raw_dir() / "uploaded_holdings.csv"
    target.write_bytes(await file.read())
    audit_logger = AuditLogger()
    holdings, result = import_holdings_csv(target, audit_logger)
    Repository().save_holdings(holdings)
    message = f"Holdings import accepted {result.accepted_rows}, rejected {result.rejected_rows}"
    return RedirectResponse(f"/?message={message}", status_code=303)


@router.post("/import/prices", dependencies=[Depends(require_browser_auth)])
async def import_prices(file: Annotated[UploadFile, File(...)]) -> RedirectResponse:
    target = raw_dir() / "uploaded_prices.csv"
    target.write_bytes(await file.read())
    audit_logger = AuditLogger()
    prices, result = import_prices_csv(target, audit_logger)
    Repository().save_prices(prices)
    message = f"Prices import accepted {result.accepted_rows}, rejected {result.rejected_rows}"
    return RedirectResponse(f"/?message={message}", status_code=303)


@router.post("/run-analysis", dependencies=[Depends(require_browser_auth)])
def run_analysis() -> RedirectResponse:
    result = run_analysis_cycle()
    message = f"Analysis complete. Open tickets: {len(result.open_tickets)}"
    return RedirectResponse(f"/?message={message}", status_code=303)


@router.get(
    "/reports/latest", response_class=HTMLResponse, dependencies=[Depends(require_browser_auth)]
)
def latest_report(request: Request):
    report_path = reports_dir() / "latest.html"
    if report_path.exists():
        return FileResponse(report_path, media_type="text/html")
    context = _current_context(request, "No report has been generated yet.")
    context["json_summary"] = to_jsonable(context["summary"])
    return _template_response(request, "report.html", context)
