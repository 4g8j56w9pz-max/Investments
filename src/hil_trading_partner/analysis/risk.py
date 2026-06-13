from __future__ import annotations

from decimal import Decimal

from hil_trading_partner.core.models import PortfolioSummary, ReviewTicket, RiskRules


def validate_risk_rules_fail_closed(risk_rules: RiskRules) -> None:
    if not risk_rules.require_human_approval:
        raise ValueError("require_human_approval must remain true in v1")
    if risk_rules.allow_execution:
        raise ValueError("allow_execution must remain false in v1")
    if not risk_rules.no_options:
        raise ValueError("no_options must remain true in v1")
    if not risk_rules.no_margin:
        raise ValueError("no_margin must remain true in v1")
    if not risk_rules.no_leverage:
        raise ValueError("no_leverage must remain true in v1")


def apply_risk_checks(summary: PortfolioSummary, risk_rules: RiskRules) -> PortfolioSummary:
    validate_risk_rules_fail_closed(risk_rules)
    warnings: list[str] = []
    if summary.portfolio_value_is_partial:
        excluded = ", ".join(summary.unknown_value_symbols)
        warnings.append(
            "Concentration calculations use only positions with known prices; "
            f"excluded unknown-value symbols: {excluded}."
        )
    for position in summary.positions:
        if position.portfolio_weight_pct is None:
            continue
        if position.portfolio_weight_pct > risk_rules.max_single_position_pct:
            warnings.append(
                f"{position.symbol} concentration {position.portfolio_weight_pct}% "
                f"exceeds {risk_rules.max_single_position_pct}% single-position rule."
            )

    asset_class_weights: dict[str, Decimal] = {}
    for position in summary.positions:
        if position.portfolio_weight_pct is None:
            continue
        asset_class_weights[position.asset_class] = (
            asset_class_weights.get(position.asset_class, Decimal("0"))
            + position.portfolio_weight_pct
        )
    for asset_class, weight in asset_class_weights.items():
        max_weight = risk_rules.max_asset_class_pct.get(asset_class)
        if max_weight is not None and weight > max_weight:
            warnings.append(
                f"{asset_class} exposure {weight}% exceeds {max_weight}% asset-class rule."
            )

    summary.concentration_warnings = warnings
    summary.risk_rule_notes = [
        (
            "max_new_trade_pct_of_cash is not applicable in READ_ONLY mode because "
            "this system cannot place new trades."
        ),
        (
            "max_daily_loss_pct is not enforced as an execution stop in READ_ONLY mode; "
            "daily loss review requires snapshot history."
        ),
    ]
    return summary


def check_proposal_risk(ticket: ReviewTicket, risk_rules: RiskRules) -> list[str]:
    validate_risk_rules_fail_closed(risk_rules)
    notes = list(ticket.risk_notes)
    notes.append("No live execution is available; this is review-only.")
    return notes
