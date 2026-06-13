from __future__ import annotations

from pathlib import Path

from hil_trading_partner.core.models import MarketPrice, normalize_symbol
from hil_trading_partner.core.paths import project_root, samples_dir
from hil_trading_partner.data.importers import import_prices_csv
from hil_trading_partner.market.providers import MarketDataProvider


class SampleMarketDataProvider(MarketDataProvider):
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = project_root(root)

    def get_latest_prices(self, symbols: list[str]) -> list[MarketPrice]:
        prices, _ = import_prices_csv(samples_dir(self.root) / "sample_prices.csv")
        wanted = {normalize_symbol(symbol) for symbol in symbols}
        latest: dict[str, MarketPrice] = {}
        for price in prices:
            if price.symbol not in wanted:
                continue
            current = latest.get(price.symbol)
            if current is None or price.as_of > current.as_of:
                latest[price.symbol] = price
        return list(latest.values())
