from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from hil_trading_partner.core.models import (
    Holding,
    MarketPrice,
    ReviewTicket,
    TicketStatus,
    to_jsonable,
)
from hil_trading_partner.core.paths import db_path, ensure_runtime_dirs, project_root
from hil_trading_partner.core.time import isoformat, parse_datetime, utc_now


class Repository:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = project_root(root)
        ensure_runtime_dirs(self.root)
        self.path = db_path(self.root)
        self.create_schema()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def create_schema(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS holdings (
                    symbol TEXT NOT NULL,
                    asset_name TEXT,
                    asset_class TEXT NOT NULL,
                    quantity TEXT NOT NULL,
                    cost_basis_total TEXT,
                    cost_basis_per_unit TEXT,
                    source TEXT NOT NULL,
                    as_of TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS prices (
                    symbol TEXT NOT NULL,
                    price TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    as_of TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS review_tickets (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    title TEXT NOT NULL,
                    ticket_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    data_inputs TEXT NOT NULL,
                    risk_notes TEXT NOT NULL,
                    invalidation_criteria TEXT NOT NULL,
                    human_approval_required INTEGER NOT NULL,
                    proposed_action_label TEXT,
                    suggested_max_notional TEXT,
                    created_by TEXT NOT NULL,
                    reviewed_at TEXT,
                    human_decision_notes TEXT
                );
                CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                    snapshot_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    known_market_value TEXT NOT NULL,
                    portfolio_value_is_partial INTEGER NOT NULL,
                    unknown_value_symbols TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS snapshot_positions (
                    snapshot_id TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    asset_class TEXT NOT NULL,
                    quantity TEXT NOT NULL,
                    price TEXT,
                    market_value TEXT,
                    portfolio_weight_pct TEXT,
                    PRIMARY KEY (snapshot_id, symbol),
                    FOREIGN KEY (snapshot_id) REFERENCES portfolio_snapshots(snapshot_id)
                );
                """
            )

    def save_holdings(self, holdings: list[Holding]) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM holdings")
            connection.executemany(
                """
                INSERT INTO holdings (
                    symbol, asset_name, asset_class, quantity, cost_basis_total,
                    cost_basis_per_unit, source, as_of
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item.symbol,
                        item.asset_name,
                        item.asset_class,
                        str(item.quantity),
                        str(item.cost_basis_total) if item.cost_basis_total is not None else None,
                        str(item.cost_basis_per_unit)
                        if item.cost_basis_per_unit is not None
                        else None,
                        item.source,
                        isoformat(item.as_of),
                    )
                    for item in holdings
                ],
            )

    def list_holdings(self) -> list[Holding]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM holdings ORDER BY symbol").fetchall()
        return [
            Holding(
                symbol=row["symbol"],
                asset_name=row["asset_name"],
                asset_class=row["asset_class"],
                quantity=row["quantity"],
                cost_basis_total=row["cost_basis_total"],
                cost_basis_per_unit=row["cost_basis_per_unit"],
                source=row["source"],
                as_of=parse_datetime(row["as_of"]),
            )
            for row in rows
        ]

    def save_prices(self, prices: list[MarketPrice]) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM prices")
            connection.executemany(
                """
                INSERT INTO prices (symbol, price, currency, provider, as_of)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        item.symbol,
                        str(item.price),
                        item.currency,
                        item.provider,
                        isoformat(item.as_of),
                    )
                    for item in prices
                ],
            )

    def list_prices(self) -> list[MarketPrice]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM prices ORDER BY symbol").fetchall()
        return [
            MarketPrice(
                symbol=row["symbol"],
                price=row["price"],
                currency=row["currency"],
                provider=row["provider"],
                as_of=parse_datetime(row["as_of"]),
            )
            for row in rows
        ]

    def latest_prices_by_symbol(self) -> dict[str, MarketPrice]:
        prices: dict[str, MarketPrice] = {}
        for price in self.list_prices():
            current = prices.get(price.symbol)
            if current is None or price.as_of > current.as_of:
                prices[price.symbol] = price
        return prices

    def save_review_tickets(self, tickets: list[ReviewTicket]) -> int:
        inserted = 0
        with self.connect() as connection:
            for ticket in tickets:
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO review_tickets (
                        id, created_at, symbol, title, ticket_type, status, reason,
                        data_inputs, risk_notes, invalidation_criteria,
                        human_approval_required, proposed_action_label, suggested_max_notional,
                        created_by, reviewed_at, human_decision_notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    self._ticket_to_row(ticket),
                )
                inserted += cursor.rowcount
        return inserted

    def list_review_tickets(self, status: str | None = None) -> list[ReviewTicket]:
        query = "SELECT * FROM review_tickets"
        params: tuple[Any, ...] = ()
        if status is not None:
            query += " WHERE status = ?"
            params = (status,)
        query += " ORDER BY created_at DESC, symbol"
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [self._row_to_ticket(row) for row in rows]

    def list_open_review_tickets(self) -> list[ReviewTicket]:
        return self.list_review_tickets(TicketStatus.OPEN.value)

    def update_ticket_decision(self, ticket_id: str, status: str, notes: str | None = None) -> None:
        allowed = {item.value for item in TicketStatus}
        if status not in allowed:
            raise ValueError(f"Unsupported ticket status: {status}")
        with self.connect() as connection:
            cursor = connection.execute(
                """
                UPDATE review_tickets
                SET status = ?, reviewed_at = ?, human_decision_notes = ?
                WHERE id = ?
                """,
                (status, isoformat(utc_now()), notes, ticket_id),
            )
        if cursor.rowcount == 0:
            raise KeyError(f"Review ticket not found: {ticket_id}")

    def latest_portfolio_snapshot(self) -> dict[str, Any] | None:
        with self.connect() as connection:
            snapshot = connection.execute(
                "SELECT * FROM portfolio_snapshots ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            if snapshot is None:
                return None
            positions = connection.execute(
                "SELECT * FROM snapshot_positions WHERE snapshot_id = ? ORDER BY symbol",
                (snapshot["snapshot_id"],),
            ).fetchall()
        return {
            "snapshot_id": snapshot["snapshot_id"],
            "created_at": snapshot["created_at"],
            "known_market_value": snapshot["known_market_value"],
            "portfolio_value_is_partial": bool(snapshot["portfolio_value_is_partial"]),
            "unknown_value_symbols": json.loads(snapshot["unknown_value_symbols"]),
            "positions": [
                {
                    "symbol": row["symbol"],
                    "asset_class": row["asset_class"],
                    "quantity": row["quantity"],
                    "price": row["price"],
                    "market_value": row["market_value"],
                    "portfolio_weight_pct": row["portfolio_weight_pct"],
                }
                for row in positions
            ],
        }

    def save_portfolio_snapshot(self, summary: Any) -> str:
        snapshot_id = isoformat(summary.as_of)
        with self.connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO portfolio_snapshots (
                    snapshot_id, created_at, known_market_value,
                    portfolio_value_is_partial, unknown_value_symbols
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    snapshot_id,
                    isoformat(summary.as_of),
                    str(summary.known_market_value),
                    1 if summary.portfolio_value_is_partial else 0,
                    json.dumps(summary.unknown_value_symbols, sort_keys=True),
                ),
            )
            connection.execute(
                "DELETE FROM snapshot_positions WHERE snapshot_id = ?", (snapshot_id,)
            )
            connection.executemany(
                """
                INSERT INTO snapshot_positions (
                    snapshot_id, symbol, asset_class, quantity, price,
                    market_value, portfolio_weight_pct
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        position.symbol,
                        position.asset_class,
                        str(position.quantity),
                        str(position.price) if position.price is not None else None,
                        str(position.market_value) if position.market_value is not None else None,
                        str(position.portfolio_weight_pct)
                        if position.portfolio_weight_pct is not None
                        else None,
                    )
                    for position in summary.positions
                ],
            )
        return snapshot_id

    def _ticket_to_row(self, ticket: ReviewTicket) -> tuple[Any, ...]:
        return (
            ticket.id,
            isoformat(ticket.created_at),
            ticket.symbol,
            ticket.title,
            ticket.ticket_type,
            ticket.status,
            ticket.reason,
            json.dumps(to_jsonable(ticket.data_inputs), sort_keys=True),
            json.dumps(to_jsonable(ticket.risk_notes), sort_keys=True),
            ticket.invalidation_criteria,
            1 if ticket.human_approval_required else 0,
            ticket.proposed_action_label,
            str(ticket.suggested_max_notional)
            if ticket.suggested_max_notional is not None
            else None,
            ticket.created_by,
            isoformat(ticket.reviewed_at) if ticket.reviewed_at else None,
            ticket.human_decision_notes,
        )

    def _row_to_ticket(self, row: sqlite3.Row) -> ReviewTicket:
        return ReviewTicket(
            id=row["id"],
            created_at=parse_datetime(row["created_at"]),
            symbol=row["symbol"],
            title=row["title"],
            ticket_type=row["ticket_type"],
            status=row["status"],
            reason=row["reason"],
            data_inputs=json.loads(row["data_inputs"]),
            risk_notes=json.loads(row["risk_notes"]),
            invalidation_criteria=row["invalidation_criteria"],
            human_approval_required=bool(row["human_approval_required"]),
            proposed_action_label=row["proposed_action_label"],
            suggested_max_notional=row["suggested_max_notional"],
            created_by=row["created_by"],
            reviewed_at=parse_datetime(row["reviewed_at"]) if row["reviewed_at"] else None,
            human_decision_notes=row["human_decision_notes"],
        )
