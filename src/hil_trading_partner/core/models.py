from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any

from hil_trading_partner.core.time import isoformat, parse_datetime, utc_now

READ_ONLY_MODE = "READ_ONLY"
REVIEW_LABEL = "Review Ticket - Human Approval Required"


class AssetClass(StrEnum):
    CRYPTO = "crypto"
    EQUITY = "equity"
    ETF = "etf"
    CASH = "cash"
    OTHER = "other"


PROHIBITED_ASSET_CLASSES = {
    "option",
    "options",
    "margin",
    "leveraged",
    "leverage",
    "short",
    "shorting",
    "future",
    "futures",
    "derivative",
    "derivatives",
}


class TicketStatus(StrEnum):
    OPEN = "open"
    APPROVED_FOR_MANUAL_EXECUTION = "approved_for_manual_execution"
    REJECTED = "rejected"
    WATCHING = "watching"
    NEEDS_MORE_DATA = "needs_more_data"
    CLOSED = "closed"


class TicketType(StrEnum):
    REBALANCE_REVIEW = "rebalance_review"
    CONCENTRATION_WARNING = "concentration_warning"
    WATCHLIST_TRIGGER = "watchlist_trigger"
    DATA_QUALITY_WARNING = "data_quality_warning"
    MANUAL_NOTE = "manual_note"


class SignalLabel(StrEnum):
    NO_ACTION = "no_action"
    MONITOR = "monitor"
    REVIEW_REQUIRED = "review_required"
    RISK_WARNING = "risk_warning"
    DATA_MISSING = "data_missing"
    THRESHOLD_CROSSED = "threshold_crossed"


def parse_decimal(
    value: Any, *, field_name: str = "value", allow_none: bool = False
) -> Decimal | None:
    if value is None or value == "":
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required")
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError(f"{field_name} must be a decimal number") from exc


def normalize_symbol(symbol: str) -> str:
    value = symbol.strip().upper()
    if not value:
        raise ValueError("symbol is required")
    return value


def normalize_asset_class(asset_class: str | AssetClass) -> str:
    value = str(asset_class).strip().lower()
    allowed = {item.value for item in AssetClass}
    if value in PROHIBITED_ASSET_CLASSES:
        raise ValueError(f"asset_class {value!r} is prohibited in v1")
    if value not in allowed:
        raise ValueError(f"asset_class {value!r} is not supported")
    return value


@dataclass
class Holding:
    symbol: str
    asset_name: str | None
    asset_class: str
    quantity: Decimal
    cost_basis_total: Decimal | None
    cost_basis_per_unit: Decimal | None
    source: str
    as_of: datetime

    def __post_init__(self) -> None:
        self.symbol = normalize_symbol(self.symbol)
        self.asset_class = normalize_asset_class(self.asset_class)
        self.quantity = parse_decimal(self.quantity, field_name="quantity") or Decimal("0")
        if self.quantity < 0:
            raise ValueError("quantity must be nonnegative")
        self.cost_basis_total = parse_decimal(
            self.cost_basis_total, field_name="cost_basis_total", allow_none=True
        )
        self.cost_basis_per_unit = parse_decimal(
            self.cost_basis_per_unit, field_name="cost_basis_per_unit", allow_none=True
        )
        self.as_of = parse_datetime(self.as_of)
        self.source = self.source or "manual"


@dataclass
class MarketPrice:
    symbol: str
    price: Decimal
    currency: str
    as_of: datetime
    provider: str

    def __post_init__(self) -> None:
        self.symbol = normalize_symbol(self.symbol)
        self.price = parse_decimal(self.price, field_name="price") or Decimal("0")
        if self.price <= 0:
            raise ValueError("price must be greater than zero")
        self.currency = (self.currency or "USD").strip().upper()
        self.as_of = parse_datetime(self.as_of)
        self.provider = self.provider or "manual"


@dataclass
class PositionAnalysis:
    symbol: str
    asset_class: str
    quantity: Decimal
    price: Decimal | None
    market_value: Decimal | None
    cost_basis_total: Decimal | None
    unrealized_gain_loss: Decimal | None
    unrealized_gain_loss_pct: Decimal | None
    portfolio_weight_pct: Decimal | None
    price_data_age_minutes: int | None
    warnings: list[str]


@dataclass
class PortfolioSummary:
    as_of: datetime
    total_market_value: Decimal
    known_market_value: Decimal
    portfolio_value_is_partial: bool
    unknown_value_symbols: list[str]
    total_cost_basis: Decimal | None
    total_unrealized_gain_loss: Decimal | None
    total_unrealized_gain_loss_pct: Decimal | None
    cash_value: Decimal
    top_positions: list[PositionAnalysis]
    concentration_warnings: list[str]
    stale_data_warnings: list[str]
    risk_rule_notes: list[str]
    positions: list[PositionAnalysis]


@dataclass
class RiskRules:
    max_single_position_pct: Decimal
    max_asset_class_pct: dict[str, Decimal]
    max_new_trade_pct_of_cash: Decimal
    max_daily_loss_pct: Decimal
    require_human_approval: bool
    no_options: bool
    no_margin: bool
    no_leverage: bool
    min_data_freshness_minutes: int
    allow_execution: bool = False


@dataclass
class WatchlistItem:
    symbol: str
    asset_class: str
    target_buy_below: Decimal | None = None
    target_review_above: Decimal | None = None
    target_review_below: Decimal | None = None
    max_allocation_pct: Decimal | None = None
    notes: str | None = None

    def __post_init__(self) -> None:
        self.symbol = normalize_symbol(self.symbol)
        self.asset_class = normalize_asset_class(self.asset_class)
        self.target_buy_below = parse_decimal(
            self.target_buy_below, field_name="target_buy_below", allow_none=True
        )
        self.target_review_above = parse_decimal(
            self.target_review_above, field_name="target_review_above", allow_none=True
        )
        self.target_review_below = parse_decimal(
            self.target_review_below, field_name="target_review_below", allow_none=True
        )
        self.max_allocation_pct = parse_decimal(
            self.max_allocation_pct, field_name="max_allocation_pct", allow_none=True
        )


@dataclass
class WatchlistConfig:
    items: list[WatchlistItem]


@dataclass
class ReviewTicket:
    id: str
    created_at: datetime
    symbol: str
    title: str
    ticket_type: str
    status: str
    reason: str
    data_inputs: dict[str, Any]
    risk_notes: list[str]
    invalidation_criteria: str
    human_approval_required: bool
    proposed_action_label: str | None
    suggested_max_notional: Decimal | None
    created_by: str
    reviewed_at: datetime | None = None
    human_decision_notes: str | None = None

    def __post_init__(self) -> None:
        self.symbol = normalize_symbol(self.symbol)
        self.created_at = parse_datetime(self.created_at)
        if self.reviewed_at is not None:
            self.reviewed_at = parse_datetime(self.reviewed_at)
        self.suggested_max_notional = parse_decimal(
            self.suggested_max_notional, field_name="suggested_max_notional", allow_none=True
        )
        self.human_approval_required = True
        if REVIEW_LABEL not in self.title:
            self.title = f"{REVIEW_LABEL}: {self.title}"


@dataclass
class AuditEvent:
    timestamp: datetime
    event_type: str
    actor: str
    payload: dict[str, Any]
    hash_previous: str | None = None


@dataclass
class ImportErrorDetail:
    row_number: int
    message: str
    raw: dict[str, Any]


@dataclass
class ImportResult:
    source_path: str
    row_count: int
    accepted_rows: int
    rejected_rows: int
    errors: list[ImportErrorDetail]


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {item.name: to_jsonable(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return isoformat(value)
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, list | tuple):
        return [to_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    return value


def empty_portfolio_summary() -> PortfolioSummary:
    return PortfolioSummary(
        as_of=utc_now(),
        total_market_value=Decimal("0"),
        known_market_value=Decimal("0"),
        portfolio_value_is_partial=False,
        unknown_value_symbols=[],
        total_cost_basis=Decimal("0"),
        total_unrealized_gain_loss=Decimal("0"),
        total_unrealized_gain_loss_pct=Decimal("0"),
        cash_value=Decimal("0"),
        top_positions=[],
        concentration_warnings=[],
        stale_data_warnings=[],
        risk_rule_notes=[],
        positions=[],
    )
