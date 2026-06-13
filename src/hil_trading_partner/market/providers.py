from __future__ import annotations

from hil_trading_partner.core.models import Holding, MarketPrice


class BrokerDataProvider:
    def get_holdings(self) -> list[Holding]:
        raise NotImplementedError


class MarketDataProvider:
    def get_latest_prices(self, symbols: list[str]) -> list[MarketPrice]:
        raise NotImplementedError
