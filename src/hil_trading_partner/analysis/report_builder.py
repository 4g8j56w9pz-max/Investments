from __future__ import annotations

import html
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from hil_trading_partner.core.models import (
    READ_ONLY_MODE,
    PortfolioSummary,
    ReviewTicket,
    to_jsonable,
)
from hil_trading_partner.core.paths import ensure_runtime_dirs, project_root, reports_dir
from hil_trading_partner.core.time import isoformat


@dataclass
class ReportPaths:
    markdown: Path
    html: Path
    json: Path
    text: Path
    timestamped_markdown: Path
    timestamped_html: Path
    timestamped_json: Path
    timestamped_text: Path


def format_money(value: Decimal | None) -> str:
    if value is None:
        return "unknown"
    return f"${value:,.2f}"


def format_pct(value: Decimal | None) -> str:
    if value is None:
        return "unknown"
    return f"{value:.2f}%"


def partial_value_note(summary: PortfolioSummary) -> str:
    if not summary.portfolio_value_is_partial:
        return "complete for imported positions with prices"
    excluded = ", ".join(summary.unknown_value_symbols)
    return f"partial; excludes unknown-value symbols: {excluded}"


def build_text_brief(summary: PortfolioSummary, tickets: list[ReviewTicket]) -> str:
    top_risk = "No concentration warnings."
    if summary.concentration_warnings:
        top_risk = summary.concentration_warnings[0]
    elif summary.stale_data_warnings:
        top_risk = summary.stale_data_warnings[0]
    data_warning = summary.stale_data_warnings[0] if summary.stale_data_warnings else "None."
    return "\n".join(
        [
            "HIL Trading Partner - Today's Brief",
            f"Mode: {READ_ONLY_MODE}",
            f"Known portfolio value: {format_money(summary.known_market_value)}",
            f"Portfolio value status: {partial_value_note(summary)}",
            f"Open review tickets: {len(tickets)}",
            f"Top risk: {top_risk}",
            f"Data warning: {data_warning}",
            "Action: Review tickets manually. No trades executed.",
        ]
    )


def _ticket_freshness(ticket: ReviewTicket) -> str:
    freshness = ticket.data_inputs.get("data_freshness")
    if isinstance(freshness, dict):
        return "; ".join(f"{key}: {value}" for key, value in freshness.items())
    return "data freshness unknown"


def build_markdown_report(
    summary: PortfolioSummary,
    tickets: list[ReviewTicket],
    snapshot_changes: list[str] | None = None,
) -> str:
    changes = snapshot_changes or ["No prior snapshot exists; changes are unavailable."]
    lines = [
        "# HIL Trading Partner Report",
        "",
        f"- Report date/time: {isoformat(summary.as_of)}",
        f"- Mode: {READ_ONLY_MODE}",
        f"- Portfolio value status: {partial_value_note(summary)}",
        f"- Data freshness warnings: {len(summary.stale_data_warnings)}",
        "",
        "## Portfolio Snapshot",
        "",
        f"- Known market value: {format_money(summary.known_market_value)}",
        f"- Total cost basis: {format_money(summary.total_cost_basis)}",
        f"- Total unrealized P/L: {format_money(summary.total_unrealized_gain_loss)}",
        f"- Total unrealized P/L %: {format_pct(summary.total_unrealized_gain_loss_pct)}",
        f"- Cash: {format_money(summary.cash_value)}",
        "",
        "### Top Positions",
        "",
        "| Symbol | Value | Weight | P/L | Warnings |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for position in summary.top_positions:
        lines.append(
            "| "
            f"{position.symbol} | {format_money(position.market_value)} | "
            f"{format_pct(position.portfolio_weight_pct)} | "
            f"{format_money(position.unrealized_gain_loss)} | "
            f"{'; '.join(position.warnings) or 'None'} |"
        )

    lines.extend(["", "## Changes / Signals", ""])
    signals = summary.concentration_warnings + summary.stale_data_warnings
    if signals:
        lines.extend(f"- {item}" for item in signals)
    else:
        lines.append("- No configured thresholds or data-quality warnings were triggered.")

    lines.extend(["", "## Changes Since Prior Snapshot", ""])
    lines.extend(f"- {item}" for item in changes)

    lines.extend(["", "## Open Review Tickets", ""])
    if tickets:
        for ticket in tickets:
            lines.extend(
                [
                    f"### {ticket.symbol}: {ticket.title}",
                    "",
                    f"- Reason: {ticket.reason}",
                    f"- Data freshness: {_ticket_freshness(ticket)}",
                    f"- Risk: {'; '.join(ticket.risk_notes)}",
                    f"- Human decision needed: {ticket.proposed_action_label}",
                    f"- Invalidation criteria: {ticket.invalidation_criteria}",
                    "",
                ]
            )
    else:
        lines.append("- No open review tickets.")

    lines.extend(
        [
            "",
            "## Risk Notes",
            "",
            (
                "- Allocation, missing data, stale data, and watchlist thresholds "
                "are review signals only."
            ),
            "- Concentration calculations exclude positions with unknown market value.",
            *[f"- {item}" for item in summary.risk_rule_notes],
            "- This report is not financial advice and does not guarantee returns.",
            "",
            "## Action Queue",
            "",
            "- Review only.",
            "- Manual action only.",
            "- No execution available in v1.",
        ]
    )
    return "\n".join(lines) + "\n"


def build_html_report(
    summary: PortfolioSummary,
    tickets: list[ReviewTicket],
    snapshot_changes: list[str] | None = None,
) -> str:
    changes = snapshot_changes or ["No prior snapshot exists; changes are unavailable."]
    total_value = format_money(summary.total_market_value)
    total_gain_loss = format_money(summary.total_unrealized_gain_loss)
    cash_value = format_money(summary.cash_value)
    position_rows = "\n".join(
        "<tr>"
        f"<td>{html.escape(position.symbol)}</td>"
        f"<td>{format_money(position.market_value)}</td>"
        f"<td>{format_pct(position.portfolio_weight_pct)}</td>"
        f"<td>{format_money(position.unrealized_gain_loss)}</td>"
        f"<td>{html.escape('; '.join(position.warnings) or 'None')}</td>"
        "</tr>"
        for position in summary.positions
    )
    ticket_items = (
        "\n".join(
            '<article class="ticket">'
            f"<h3>{html.escape(ticket.symbol)}: {html.escape(ticket.title)}</h3>"
            f"<p><strong>Reason:</strong> {html.escape(ticket.reason)}</p>"
            f"<p><strong>Data freshness:</strong> {html.escape(_ticket_freshness(ticket))}</p>"
            f"<p><strong>Risk:</strong> {html.escape('; '.join(ticket.risk_notes))}</p>"
            f"<p><strong>Invalidation:</strong> {html.escape(ticket.invalidation_criteria)}</p>"
            "</article>"
            for ticket in tickets
        )
        or "<p>No open review tickets.</p>"
    )
    warnings = (
        "\n".join(
            f"<li>{html.escape(item)}</li>"
            for item in summary.concentration_warnings + summary.stale_data_warnings
        )
        or "<li>No configured warnings.</li>"
    )
    change_items = "\n".join(f"<li>{html.escape(item)}</li>" for item in changes)
    risk_rule_items = "\n".join(f"<li>{html.escape(item)}</li>" for item in summary.risk_rule_notes)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HIL Trading Partner Report</title>
  <link rel="stylesheet" href="/static/styles.css">
</head>
<body>
  <main class="page">
    <h1>HIL Trading Partner Report</h1>
    <p class="muted">Generated {html.escape(isoformat(summary.as_of))} | Mode: {READ_ONLY_MODE}</p>
    <p class="warning">Portfolio value status: {html.escape(partial_value_note(summary))}</p>
    <section class="summary-grid">
      <div class="metric"><span>Known Value</span><strong>{total_value}</strong></div>
      <div class="metric"><span>Unrealized P/L</span><strong>{total_gain_loss}</strong></div>
      <div class="metric"><span>Cash</span><strong>{cash_value}</strong></div>
      <div class="metric"><span>Open Tickets</span><strong>{len(tickets)}</strong></div>
    </section>
    <section>
      <h2>Changes / Signals</h2>
      <ul class="warning-list">{warnings}</ul>
    </section>
    <section>
      <h2>Changes Since Prior Snapshot</h2>
      <ul>{change_items}</ul>
    </section>
    <section>
      <h2>Portfolio Snapshot</h2>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Symbol</th><th>Value</th><th>Weight</th><th>P/L</th><th>Warnings</th></tr></thead>
          <tbody>{position_rows}</tbody>
        </table>
      </div>
    </section>
    <section>
      <h2>Open Review Tickets</h2>
      {ticket_items}
    </section>
    <section>
      <h2>Action Queue</h2>
      <p>Review only. Manual action only. No execution available in v1.</p>
    </section>
    <section>
      <h2>Risk Notes</h2>
      <ul>
        <li>Concentration calculations exclude positions with unknown market value.</li>
        {risk_rule_items}
      </ul>
    </section>
  </main>
</body>
</html>
"""


def write_reports(
    summary: PortfolioSummary,
    tickets: list[ReviewTicket],
    root: str | Path | None = None,
    snapshot_changes: list[str] | None = None,
) -> ReportPaths:
    base = project_root(root)
    ensure_runtime_dirs(base)
    output_dir = reports_dir(base)
    timestamp = isoformat(summary.as_of).replace(":", "").replace("+", "Z")
    markdown_path = output_dir / "latest.md"
    html_path = output_dir / "latest.html"
    json_path = output_dir / "latest.json"
    text_path = output_dir / "latest.txt"
    timestamped_markdown_path = output_dir / f"{timestamp}.md"
    timestamped_html_path = output_dir / f"{timestamp}.html"
    timestamped_json_path = output_dir / f"{timestamp}.json"
    timestamped_text_path = output_dir / f"{timestamp}.txt"
    markdown_content = build_markdown_report(summary, tickets, snapshot_changes)
    html_content = build_html_report(summary, tickets, snapshot_changes)
    json_content = json.dumps(
        {
            "mode": READ_ONLY_MODE,
            "summary": to_jsonable(summary),
            "snapshot_changes": snapshot_changes
            or ["No prior snapshot exists; changes are unavailable."],
            "open_review_tickets": to_jsonable(tickets),
        },
        indent=2,
        sort_keys=True,
    )
    text_content = build_text_brief(summary, tickets)
    markdown_path.write_text(markdown_content, encoding="utf-8")
    html_path.write_text(html_content, encoding="utf-8")
    json_path.write_text(json_content, encoding="utf-8")
    text_path.write_text(text_content, encoding="utf-8")
    timestamped_markdown_path.write_text(markdown_content, encoding="utf-8")
    timestamped_html_path.write_text(html_content, encoding="utf-8")
    timestamped_json_path.write_text(json_content, encoding="utf-8")
    timestamped_text_path.write_text(text_content, encoding="utf-8")
    return ReportPaths(
        markdown=markdown_path,
        html=html_path,
        json=json_path,
        text=text_path,
        timestamped_markdown=timestamped_markdown_path,
        timestamped_html=timestamped_html_path,
        timestamped_json=timestamped_json_path,
        timestamped_text=timestamped_text_path,
    )
