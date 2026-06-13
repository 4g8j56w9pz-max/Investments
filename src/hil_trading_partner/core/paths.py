from __future__ import annotations

import os
from pathlib import Path


def project_root(root: str | Path | None = None) -> Path:
    if root is not None:
        return Path(root).expanduser().resolve()
    env_root = os.environ.get("HIL_TRADING_PARTNER_HOME")
    if env_root:
        return Path(env_root).expanduser().resolve()
    return Path.cwd().resolve()


def data_dir(root: str | Path | None = None) -> Path:
    return project_root(root) / "data"


def processed_dir(root: str | Path | None = None) -> Path:
    return data_dir(root) / "processed"


def raw_dir(root: str | Path | None = None) -> Path:
    return data_dir(root) / "raw"


def samples_dir(root: str | Path | None = None) -> Path:
    return data_dir(root) / "samples"


def config_dir(root: str | Path | None = None) -> Path:
    return project_root(root) / "config"


def reports_dir(root: str | Path | None = None) -> Path:
    return project_root(root) / "reports"


def logs_dir(root: str | Path | None = None) -> Path:
    return project_root(root) / "logs"


def db_path(root: str | Path | None = None) -> Path:
    return processed_dir(root) / "hil_trading_partner.sqlite3"


def audit_log_path(root: str | Path | None = None) -> Path:
    return logs_dir(root) / "audit.jsonl"


def ensure_runtime_dirs(root: str | Path | None = None) -> None:
    for folder in (
        raw_dir(root),
        processed_dir(root),
        samples_dir(root),
        config_dir(root),
        reports_dir(root),
        logs_dir(root),
    ):
        folder.mkdir(parents=True, exist_ok=True)
