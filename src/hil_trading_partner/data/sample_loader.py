from __future__ import annotations

import shutil
from pathlib import Path

from hil_trading_partner.audit.audit_log import AuditLogger
from hil_trading_partner.core.config import copy_example_configs_if_missing
from hil_trading_partner.core.paths import ensure_runtime_dirs, project_root, raw_dir, samples_dir
from hil_trading_partner.data.importers import import_holdings_csv, import_prices_csv
from hil_trading_partner.data.repository import Repository


def load_sample_data(root: str | Path | None = None) -> dict[str, int]:
    base = project_root(root)
    ensure_runtime_dirs(base)
    copy_example_configs_if_missing(base)
    sample_base = samples_dir(base)
    raw_base = raw_dir(base)
    holdings_source = sample_base / "sample_holdings.csv"
    prices_source = sample_base / "sample_prices.csv"
    holdings_target = raw_base / "sample_holdings.csv"
    prices_target = raw_base / "sample_prices.csv"
    if holdings_source.exists():
        shutil.copyfile(holdings_source, holdings_target)
    if prices_source.exists():
        shutil.copyfile(prices_source, prices_target)

    audit_logger = AuditLogger(base)
    holdings, holdings_result = import_holdings_csv(holdings_source, audit_logger)
    prices, prices_result = import_prices_csv(prices_source, audit_logger)
    repository = Repository(base)
    repository.save_holdings(holdings)
    repository.save_prices(prices)
    audit_logger.log(
        "load_sample",
        {
            "holdings_accepted": holdings_result.accepted_rows,
            "prices_accepted": prices_result.accepted_rows,
        },
    )
    return {
        "holdings": holdings_result.accepted_rows,
        "prices": prices_result.accepted_rows,
    }
