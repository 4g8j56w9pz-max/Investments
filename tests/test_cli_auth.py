from __future__ import annotations

import pytest

from hil_trading_partner.cli import validate_serve_auth


def test_lan_bind_requires_non_default_token(monkeypatch):
    monkeypatch.delenv("APP_AUTH_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="APP_AUTH_TOKEN"):
        validate_serve_auth("0.0.0.0")

    monkeypatch.setenv("APP_AUTH_TOKEN", "change-me")
    with pytest.raises(RuntimeError, match="non-default"):
        validate_serve_auth("0.0.0.0")

    monkeypatch.setenv("APP_AUTH_TOKEN", "real-local-token")
    validate_serve_auth("0.0.0.0")
    monkeypatch.delenv("APP_AUTH_TOKEN", raising=False)
    validate_serve_auth("127.0.0.1")
