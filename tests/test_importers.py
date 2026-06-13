from __future__ import annotations

from hil_trading_partner.data.importers import import_holdings_csv, import_prices_csv


def test_holdings_import_validates_rows_and_normalizes_symbols(tmp_path):
    path = tmp_path / "holdings.csv"
    path.write_text(
        "\n".join(
            [
                "symbol,asset_name,asset_class,quantity,cost_basis_total,source,as_of",
                "ada,Cardano,crypto,10,5.00,test,2026-06-13T09:30:00-04:00",
                "bad,Bad Asset,crypto,not-a-number,1.00,test,2026-06-13T09:30:00-04:00",
            ]
        ),
        encoding="utf-8",
    )
    holdings, result = import_holdings_csv(path)
    assert result.row_count == 2
    assert result.accepted_rows == 1
    assert result.rejected_rows == 1
    assert holdings[0].symbol == "ADA"
    assert "decimal" in result.errors[0].message


def test_prices_import_reports_missing_required_columns(tmp_path):
    path = tmp_path / "prices.csv"
    path.write_text("symbol,price\nADA,1.25\n", encoding="utf-8")
    prices, result = import_prices_csv(path)
    assert prices == []
    assert result.rejected_rows == 1
    assert "missing required columns" in result.errors[0].message


def test_import_rejects_negative_quantity_unknown_asset_class_and_prohibited_classes(tmp_path):
    path = tmp_path / "holdings.csv"
    path.write_text(
        "\n".join(
            [
                "symbol,asset_name,asset_class,quantity,cost_basis_total,source,as_of",
                "NEG,Negative,crypto,-1,5.00,test,2026-06-13T09:30:00-04:00",
                "UNK,Unknown,mystery,1,5.00,test,2026-06-13T09:30:00-04:00",
                "OPT,Option,options,1,5.00,test,2026-06-13T09:30:00-04:00",
            ]
        ),
        encoding="utf-8",
    )
    holdings, result = import_holdings_csv(path)
    assert holdings == []
    assert result.rejected_rows == 3
    messages = " ".join(error.message for error in result.errors)
    assert "quantity must be nonnegative" in messages
    assert "not supported" in messages
    assert "prohibited" in messages


def test_prices_import_rejects_nonpositive_prices(tmp_path):
    path = tmp_path / "prices.csv"
    path.write_text(
        "\n".join(
            [
                "symbol,price,currency,provider,as_of",
                "ZERO,0,USD,test,2026-06-13T09:30:00-04:00",
                "NEG,-1,USD,test,2026-06-13T09:30:00-04:00",
            ]
        ),
        encoding="utf-8",
    )
    prices, result = import_prices_csv(path)
    assert prices == []
    assert result.rejected_rows == 2
    assert all("price must be greater than zero" in error.message for error in result.errors)
