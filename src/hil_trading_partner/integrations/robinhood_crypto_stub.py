from __future__ import annotations

from hil_trading_partner.core.models import Holding, MarketPrice
from hil_trading_partner.market.providers import BrokerDataProvider, MarketDataProvider


class RobinhoodCryptoReadOnlyStub(BrokerDataProvider, MarketDataProvider):
    """Placeholder for a future official Robinhood Crypto read-only integration.

    This class intentionally does not authenticate, scrape browser sessions, call
    unofficial endpoints, or place orders. A future implementation may use official
    read-only APIs where supported, after the local CSV workflow is complete and tested.
    """

    def get_holdings(self) -> list[Holding]:
        raise NotImplementedError("Official read-only broker integration is not implemented in v1.")

    def get_latest_prices(self, symbols: list[str]) -> list[MarketPrice]:
        raise NotImplementedError("Official read-only market integration is not implemented in v1.")

    def place_order(self, *_args: object, **_kwargs: object) -> None:
        """Disabled by design. v1 never places trades."""
        raise RuntimeError("Live trade execution is disabled in v1.")
