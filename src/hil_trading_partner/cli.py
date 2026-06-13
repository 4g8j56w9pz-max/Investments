from __future__ import annotations

import argparse
import os
from pathlib import Path

from hil_trading_partner.analysis.runner import run_analysis_cycle
from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.config import copy_example_configs_if_missing
from hil_trading_partner.core.paths import ensure_runtime_dirs, project_root
from hil_trading_partner.data.importers import import_holdings_csv, import_prices_csv
from hil_trading_partner.data.repository import Repository
from hil_trading_partner.data.sample_loader import load_sample_data

DEFAULT_TOKEN = "change-me"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def validate_serve_auth(host: str) -> None:
    if host in LOCAL_HOSTS:
        return
    token = os.environ.get("APP_AUTH_TOKEN", "")
    if not token or token == DEFAULT_TOKEN:
        raise RuntimeError(
            "APP_AUTH_TOKEN must be set to a non-default value before binding "
            "to 0.0.0.0 or another LAN address."
        )


def init_project(root: str | Path | None = None) -> Path:
    base = project_root(root)
    ensure_runtime_dirs(base)
    copy_example_configs_if_missing(base)
    Repository(base)
    AuditLogger(base).log("init", {"root": str(base)})
    return base


def cmd_init(_args: argparse.Namespace) -> int:
    base = init_project()
    print(f"Initialized HIL Trading Partner at {base}")
    return 0


def cmd_load_sample(_args: argparse.Namespace) -> int:
    init_project()
    counts = load_sample_data()
    print(f"Loaded sample holdings: {counts['holdings']}")
    print(f"Loaded sample prices: {counts['prices']}")
    return 0


def cmd_import_holdings(args: argparse.Namespace) -> int:
    init_project()
    audit_logger = AuditLogger()
    holdings, result = import_holdings_csv(args.path, audit_logger)
    Repository().save_holdings(holdings)
    print(f"Imported holdings from {args.path}")
    print(f"Accepted rows: {result.accepted_rows}")
    print(f"Rejected rows: {result.rejected_rows}")
    for error in result.errors:
        print(f"Row {error.row_number}: {error.message}")
    return 0 if result.rejected_rows == 0 else 1


def cmd_import_prices(args: argparse.Namespace) -> int:
    init_project()
    audit_logger = AuditLogger()
    prices, result = import_prices_csv(args.path, audit_logger)
    Repository().save_prices(prices)
    print(f"Imported prices from {args.path}")
    print(f"Accepted rows: {result.accepted_rows}")
    print(f"Rejected rows: {result.rejected_rows}")
    for error in result.errors:
        print(f"Row {error.row_number}: {error.message}")
    return 0 if result.rejected_rows == 0 else 1


def cmd_analyze(_args: argparse.Namespace) -> int:
    init_project()
    result = run_analysis_cycle()
    print(f"Latest Markdown report: {result.report_paths.markdown}")
    print(f"Latest HTML report: {result.report_paths.html}")
    print()
    print(result.brief_text)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    init_project()
    validate_serve_auth(args.host)
    import uvicorn

    uvicorn.run(
        "hil_trading_partner.app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hil-trading-partner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create runtime folders and local database.")
    init_parser.set_defaults(func=cmd_init)

    sample_parser = subparsers.add_parser("load-sample", help="Load sample holdings and prices.")
    sample_parser.set_defaults(func=cmd_load_sample)

    holdings_parser = subparsers.add_parser("import-holdings", help="Import holdings CSV.")
    holdings_parser.add_argument("path")
    holdings_parser.set_defaults(func=cmd_import_holdings)

    prices_parser = subparsers.add_parser("import-prices", help="Import market prices CSV.")
    prices_parser.add_argument("path")
    prices_parser.set_defaults(func=cmd_import_prices)

    analyze_parser = subparsers.add_parser("analyze", help="Run deterministic analysis.")
    analyze_parser.set_defaults(func=cmd_analyze)

    serve_parser = subparsers.add_parser("serve", help="Start the FastAPI web app.")
    serve_parser.add_argument("--host", default="0.0.0.0")
    serve_parser.add_argument("--port", default=8787, type=int)
    serve_parser.add_argument("--reload", action="store_true")
    serve_parser.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
