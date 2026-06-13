from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from hil_trading_partner.core.models import RiskRules, WatchlistConfig, WatchlistItem, parse_decimal
from hil_trading_partner.core.paths import config_dir, ensure_runtime_dirs, project_root


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def copy_example_configs_if_missing(root: str | Path | None = None) -> None:
    base = project_root(root)
    ensure_runtime_dirs(base)
    cfg = config_dir(base)
    pairs = (
        ("risk_rules.example.json", "risk_rules.json"),
        ("watchlist.example.json", "watchlist.json"),
        ("app.example.toml", "app.toml"),
    )
    for example, target in pairs:
        source_path = cfg / example
        target_path = cfg / target
        if source_path.exists() and not target_path.exists():
            shutil.copyfile(source_path, target_path)


def load_risk_rules(root: str | Path | None = None, path: str | Path | None = None) -> RiskRules:
    base = project_root(root)
    risk_path = Path(path) if path else config_dir(base) / "risk_rules.json"
    if not risk_path.exists():
        risk_path = config_dir(base) / "risk_rules.example.json"
    raw = _load_json(risk_path)
    allow_execution = bool(raw.get("allow_execution", False))
    if allow_execution:
        raise ValueError("allow_execution must remain false in v1")
    if raw.get("require_human_approval", True) is not True:
        raise ValueError("require_human_approval must remain true in v1")
    for flag in ("no_options", "no_margin", "no_leverage"):
        if raw.get(flag, True) is not True:
            raise ValueError(f"{flag} must remain true in v1")
    return RiskRules(
        max_single_position_pct=parse_decimal(
            raw.get("max_single_position_pct", 35), field_name="max_single_position_pct"
        )
        or parse_decimal(35),
        max_asset_class_pct={
            str(key).lower(): parse_decimal(value, field_name=f"max_asset_class_pct.{key}")
            or parse_decimal(0)
            for key, value in raw.get("max_asset_class_pct", {}).items()
        },
        max_new_trade_pct_of_cash=parse_decimal(
            raw.get("max_new_trade_pct_of_cash", 10), field_name="max_new_trade_pct_of_cash"
        )
        or parse_decimal(10),
        max_daily_loss_pct=parse_decimal(
            raw.get("max_daily_loss_pct", 3), field_name="max_daily_loss_pct"
        )
        or parse_decimal(3),
        require_human_approval=bool(raw.get("require_human_approval", True)),
        no_options=bool(raw.get("no_options", True)),
        no_margin=bool(raw.get("no_margin", True)),
        no_leverage=bool(raw.get("no_leverage", True)),
        min_data_freshness_minutes=int(raw.get("min_data_freshness_minutes", 60)),
        allow_execution=False,
    )


def load_watchlist(
    root: str | Path | None = None, path: str | Path | None = None
) -> WatchlistConfig:
    base = project_root(root)
    watchlist_path = Path(path) if path else config_dir(base) / "watchlist.json"
    if not watchlist_path.exists():
        sample_watchlist = base / "data" / "samples" / "sample_watchlist.json"
        watchlist_path = (
            sample_watchlist
            if sample_watchlist.exists()
            else config_dir(base) / "watchlist.example.json"
        )
    raw = _load_json(watchlist_path)
    return WatchlistConfig(items=[WatchlistItem(**item) for item in raw.get("items", [])])
