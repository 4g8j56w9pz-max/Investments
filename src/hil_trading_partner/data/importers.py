from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.models import (
    Holding,
    ImportErrorDetail,
    ImportResult,
    MarketPrice,
    parse_decimal,
)
from hil_trading_partner.core.time import parse_datetime

HOLDINGS_REQUIRED_COLUMNS = {
    "symbol",
    "asset_name",
    "asset_class",
    "quantity",
    "cost_basis_total",
    "source",
    "as_of",
}
PRICES_REQUIRED_COLUMNS = {"symbol", "price", "currency", "provider", "as_of"}


def _read_csv_rows(
    path: str | Path, required_columns: set[str]
) -> tuple[list[dict[str, Any]], list[str]]:
    source = Path(path)
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = set(reader.fieldnames or [])
        missing = sorted(required_columns - fieldnames)
        rows = list(reader)
    return rows, missing


def import_holdings_csv(
    path: str | Path, audit_logger: AuditLogger | None = None
) -> tuple[list[Holding], ImportResult]:
    rows, missing = _read_csv_rows(path, HOLDINGS_REQUIRED_COLUMNS)
    errors: list[ImportErrorDetail] = []
    accepted: list[Holding] = []
    if missing:
        message = f"missing required columns: {', '.join(missing)}"
        errors.append(ImportErrorDetail(row_number=0, message=message, raw={}))
    else:
        for index, row in enumerate(rows, start=2):
            try:
                quantity = parse_decimal(row.get("quantity"), field_name="quantity")
                cost_basis_total = parse_decimal(
                    row.get("cost_basis_total"),
                    field_name="cost_basis_total",
                    allow_none=True,
                )
                cost_basis_per_unit = (
                    cost_basis_total / quantity
                    if cost_basis_total is not None and quantity and quantity != 0
                    else None
                )
                accepted.append(
                    Holding(
                        symbol=row.get("symbol", ""),
                        asset_name=row.get("asset_name") or None,
                        asset_class=row.get("asset_class", "other"),
                        quantity=quantity,
                        cost_basis_total=cost_basis_total,
                        cost_basis_per_unit=cost_basis_per_unit,
                        source=row.get("source", "manual"),
                        as_of=parse_datetime(row.get("as_of", "")),
                    )
                )
            except Exception as exc:
                errors.append(ImportErrorDetail(row_number=index, message=str(exc), raw=row))
    result = ImportResult(
        source_path=str(path),
        row_count=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(errors),
        errors=errors,
    )
    if audit_logger:
        audit_logger.log(
            "import_holdings",
            {
                "source_path": str(path),
                "row_count": result.row_count,
                "accepted_rows": result.accepted_rows,
                "rejected_rows": result.rejected_rows,
                "errors": errors,
            },
        )
    return accepted, result


def import_prices_csv(
    path: str | Path, audit_logger: AuditLogger | None = None
) -> tuple[list[MarketPrice], ImportResult]:
    rows, missing = _read_csv_rows(path, PRICES_REQUIRED_COLUMNS)
    errors: list[ImportErrorDetail] = []
    accepted: list[MarketPrice] = []
    if missing:
        message = f"missing required columns: {', '.join(missing)}"
        errors.append(ImportErrorDetail(row_number=0, message=message, raw={}))
    else:
        for index, row in enumerate(rows, start=2):
            try:
                accepted.append(
                    MarketPrice(
                        symbol=row.get("symbol", ""),
                        price=parse_decimal(row.get("price"), field_name="price"),
                        currency=row.get("currency", "USD"),
                        provider=row.get("provider", "manual"),
                        as_of=parse_datetime(row.get("as_of", "")),
                    )
                )
            except Exception as exc:
                errors.append(ImportErrorDetail(row_number=index, message=str(exc), raw=row))
    result = ImportResult(
        source_path=str(path),
        row_count=len(rows),
        accepted_rows=len(accepted),
        rejected_rows=len(errors),
        errors=errors,
    )
    if audit_logger:
        audit_logger.log(
            "import_prices",
            {
                "source_path": str(path),
                "row_count": result.row_count,
                "accepted_rows": result.accepted_rows,
                "rejected_rows": result.rejected_rows,
                "errors": errors,
            },
        )
    return accepted, result
