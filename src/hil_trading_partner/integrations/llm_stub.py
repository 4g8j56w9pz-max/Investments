from __future__ import annotations

from hil_trading_partner.analysis.report_builder import build_text_brief
from hil_trading_partner.core.models import PortfolioSummary, ReviewTicket


class LlmSummaryStub:
    """Optional future LLM summarization interface.

    The LLM may receive only already-calculated analysis objects. It must preserve
    numbers exactly, state uncertainty, and never say to buy or sell.
    """

    def summarize(self, summary: PortfolioSummary, tickets: list[ReviewTicket]) -> str:
        return build_text_brief(summary, tickets)
