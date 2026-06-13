from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from hil_trading_partner.analysis.runner import run_analysis_cycle
from hil_trading_partner.core.models import Holding, MarketPrice
from hil_trading_partner.core.paths import ensure_runtime_dirs
from hil_trading_partner.data.repository import Repository


def _write_config(root):
    ensure_runtime_dirs(root)
    (root / "config" / "risk_rules.json").write_text(
        json.dumps(
            {
                "max_single_position_pct": 35,
                "max_asset_class_pct": {"crypto": 80, "cash": 100},
                "max_new_trade_pct_of_cash": 10,
                "max_daily_loss_pct": 3,
                "require_human_approval": True,
                "no_options": True,
                "no_margin": True,
                "no_leverage": True,
                "min_data_freshness_minutes": 60,
                "allow_execution": False,
            }
        ),
        encoding="utf-8",
    )
    (root / "config" / "watchlist.json").write_text(
        json.dumps(
            {
                "items": [
                    {
                        "symbol": "ADA",
                        "asset_class": "crypto",
                        "target_review_above": "1.20",
                        "max_allocation_pct": "35",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def test_api_summary_brief_and_decision_logging(tmp_path, monkeypatch):
    monkeypatch.setenv("HIL_TRADING_PARTNER_HOME", str(tmp_path))
    monkeypatch.setenv("APP_AUTH_TOKEN", "test-token")
    _write_config(tmp_path)
    now = datetime.fromisoformat("2026-06-13T14:00:00+00:00")
    repository = Repository(tmp_path)
    repository.save_holdings(
        [Holding("ADA", "Cardano", "crypto", Decimal("10000"), Decimal("3500"), None, "test", now)]
    )
    repository.save_prices([MarketPrice("ADA", Decimal("1.25"), "USD", now, "test")])
    run_analysis_cycle(tmp_path, now=now)

    from hil_trading_partner.app.main import app

    client = TestClient(app)
    headers = {"Authorization": "Bearer test-token"}
    dashboard_response = client.get("/?token=test-token")
    assert dashboard_response.status_code == 200
    assert "HIL Trading Partner" in dashboard_response.text

    query_token_api_response = client.get("/api/brief/latest?format=text&token=test-token")
    assert query_token_api_response.status_code == 401

    summary_response = client.get("/api/portfolio/summary", headers=headers)
    assert summary_response.status_code == 200
    assert summary_response.json()["total_market_value"] == "12500.00"

    brief_response = client.get("/api/brief/latest?format=text", headers=headers)
    assert brief_response.status_code == 200
    assert "READ_ONLY" in brief_response.text

    json_brief_response = client.get("/api/brief/latest?format=json", headers=headers)
    assert json_brief_response.status_code == 200
    json_brief = json_brief_response.json()
    assert json_brief["mode"] == "READ_ONLY"
    assert "open_ticket_count" in json_brief
    assert "summary" not in json_brief
    assert "open_review_tickets" not in json_brief
    assert "positions" not in json.dumps(json_brief)

    proposals_response = client.get("/api/proposals/open", headers=headers)
    assert proposals_response.status_code == 200
    ticket = proposals_response.json()[0]
    decision_response = client.post(
        f"/api/proposals/{ticket['id']}/decision",
        headers=headers,
        json={"status": "watching", "notes": "monitoring"},
    )
    assert decision_response.status_code == 200
    assert (tmp_path / "logs" / "audit.jsonl").exists()


def test_snapshot_history_reports_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("HIL_TRADING_PARTNER_HOME", str(tmp_path))
    _write_config(tmp_path)
    now = datetime.fromisoformat("2026-06-13T14:00:00+00:00")
    repository = Repository(tmp_path)
    repository.save_holdings(
        [Holding("ADA", "Cardano", "crypto", Decimal("10"), Decimal("5"), None, "test", now)]
    )
    repository.save_prices([MarketPrice("ADA", Decimal("1.00"), "USD", now, "test")])
    first = run_analysis_cycle(tmp_path, now=now)
    assert first.snapshot_changes == ["No prior snapshot exists; changes are unavailable."]

    later = now + timedelta(minutes=5)
    repository.save_prices([MarketPrice("ADA", Decimal("2.00"), "USD", later, "test")])
    second = run_analysis_cycle(tmp_path, now=later)
    assert any("Known portfolio value changed" in item for item in second.snapshot_changes)
    assert any("ADA price changed" in item for item in second.snapshot_changes)
