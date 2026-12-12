"""Automated test suite for SmartInvest – Stock Portfolio Tracker."""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

import pytest

from app import create_app
from calculations import STOCK_PRICES, calculate_stock_metrics, format_inr


def _extract_csrf_token(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert match is not None, "Expected CSRF token input in rendered HTML"
    return match.group(1)


@pytest.fixture()
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "test_smartinvest.db"


@pytest.fixture()
def client(db_file: Path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SECRET_KEY": "test-only-ephemeral-key",
        }
    )
    with app.test_client() as test_client:
        yield test_client


def _get_csrf(client, path: str = "/add-stock") -> str:
    resp = client.get(path)
    assert resp.status_code == 200
    return _extract_csrf_token(resp.get_data(as_text=True))


def test_public_pages_and_empty_portfolio(client) -> None:
    assert client.get("/").status_code == 200
    assert b"Take Control of Your Investments" in client.get("/").data

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"Your portfolio has no holdings yet" in dash.data

    port = client.get("/portfolio")
    assert port.status_code == 200
    assert b"No stocks in your portfolio yet" in port.data

    about = client.get("/about")
    assert about.status_code == 200

    csv_resp = client.get("/export-csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    rows = list(csv.reader(io.StringIO(csv_resp.get_data(as_text=True))))
    assert rows == [
        [
            "Stock Name",
            "Symbol",
            "Quantity",
            "Purchase Price",
            "Current Price",
            "Total Investment",
            "Current Value",
            "Profit/Loss",
        ]
    ]


def test_financial_calculations_and_formatting() -> None:
    gain = calculate_stock_metrics(10, 150, 180)
    assert gain == {
        "total_investment": 1500.0,
        "current_value": 1800.0,
        "profit_loss": 300.0,
        "profit_loss_percentage": 20.0,
    }

    zero_cur = calculate_stock_metrics(5, 200, 0)
    assert zero_cur["current_value"] == 0.0
    assert zero_cur["profit_loss"] == -1000.0
    assert zero_cur["profit_loss_percentage"] == -100.0

    zero_inv = calculate_stock_metrics(0, 0, 100)
    assert zero_inv["profit_loss_percentage"] == 0.0

    assert format_inr(1800) == "₹1,800.00"
    assert format_inr(-300) == "-₹300.00"
    assert format_inr(300, show_sign=True) == "+₹300.00"


def test_add_multiple_stocks_update_delete_and_csv(client) -> None:
    csrf = _get_csrf(client, "/add-stock")

    # Add AAPL using sample price fallback (current_price omitted -> STOCK_PRICES['AAPL'] = 180)
    resp1 = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "aapl",
            "stock_name": "",
            "quantity": "10",
            "purchase_price": "150",
            "current_price": "",
        },
        follow_redirects=True,
    )
    assert resp1.status_code == 200
    html1 = resp1.get_data(as_text=True)
    assert "AAPL" in html1
    assert "Apple Inc." in html1
    assert "₹1,500.00" in html1
    assert "₹1,800.00" in html1

    # Add TSLA with a loss
    resp2 = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "TSLA",
            "stock_name": "Tesla, Inc.",
            "quantity": "4",
            "purchase_price": "300",
            "current_price": str(STOCK_PRICES["TSLA"]),
        },
        follow_redirects=True,
    )
    assert resp2.status_code == 200

    # Dashboard aggregates: AAPL (inv 1500, cur 1800) + TSLA (inv 1200, cur 1000)
    # Total inv = 2700, Cur = 2800, PnL = +100 (+3.70%)
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    dash_html = dash.get_data(as_text=True)
    assert "₹2,700.00" in dash_html
    assert "₹2,800.00" in dash_html
    assert "+₹100.00" in dash_html
    assert "+3.70%" in dash_html

    # Duplicate symbol should be rejected with 409
    dup = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "AAPL",
            "stock_name": "Apple Inc.",
            "quantity": "5",
            "purchase_price": "170",
            "current_price": "180",
        },
    )
    assert dup.status_code == 409
    assert b"already in your portfolio" in dup.data

    # View stock details for ID 1 (AAPL)
    details = client.get("/stock/1")
    assert details.status_code == 200
    details_html = details.get_data(as_text=True)
    assert "Apple Inc." in details_html
    assert "BUY" in details_html

    # Update AAPL current price to 200 -> cur_val = 2000, pnl = +500 (+33.33%)
    upd = client.post(
        "/update-stock/1",
        data={
            "csrf_token": csrf,
            "current_price": "200",
            "next": "/stock/1",
        },
        follow_redirects=True,
    )
    assert upd.status_code == 200
    upd_html = upd.get_data(as_text=True)
    assert "₹2,000.00" in upd_html
    assert "+₹500.00" in upd_html
    assert "PRICE UPDATE" in upd_html

    # Export CSV reflects updated numbers
    csv_resp = client.get("/export-csv")
    assert csv_resp.status_code == 200
    rows = list(csv.reader(io.StringIO(csv_resp.get_data(as_text=True))))
    assert len(rows) == 3
    symbols = {row[1]: row for row in rows[1:]}
    assert symbols["AAPL"][5] == "1500.00"
    assert symbols["AAPL"][6] == "2000.00"
    assert symbols["AAPL"][7] == "500.00"
    assert symbols["TSLA"][7] == "-200.00"

    # Delete TSLA (id=2)
    dele = client.post(
        "/delete-stock/2",
        data={"csrf_token": csrf},
        follow_redirects=True,
    )
    assert dele.status_code == 200
    assert b"Removed TSLA" in dele.data

    # Confirm TSLA is gone from portfolio
    port_after = client.get("/portfolio").get_data(as_text=True)
    assert "TSLA" not in port_after
    assert "AAPL" in port_after


def test_validation_csrf_and_404_guards(client) -> None:
    csrf = _get_csrf(client, "/add-stock")

    # Negative quantity rejected
    bad_qty = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "NVDA",
            "stock_name": "NVIDIA",
            "quantity": "-5",
            "purchase_price": "100",
            "current_price": "130",
        },
    )
    assert bad_qty.status_code == 400
    assert b"greater than zero" in bad_qty.data

    # Negative price rejected
    bad_price = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "NVDA",
            "stock_name": "NVIDIA",
            "quantity": "5",
            "purchase_price": "-10",
            "current_price": "130",
        },
    )
    assert bad_price.status_code == 400

    # Non-numeric input rejected
    bad_num = client.post(
        "/add-stock",
        data={
            "csrf_token": csrf,
            "stock_symbol": "NVDA",
            "stock_name": "NVIDIA",
            "quantity": "abc",
            "purchase_price": "100",
            "current_price": "130",
        },
    )
    assert bad_num.status_code == 400
    assert b"valid number" in bad_num.data

    # Missing CSRF token rejected
    no_csrf = client.post(
        "/add-stock",
        data={
            "stock_symbol": "NVDA",
            "quantity": "5",
            "purchase_price": "100",
            "current_price": "130",
        },
    )
    assert no_csrf.status_code == 400

    # Non-existent stock ID returns 404
    assert client.get("/stock/999").status_code == 404
    assert (
        client.post("/delete-stock/999", data={"csrf_token": csrf}).status_code == 404
    )


def test_sqlite_persistence_across_app_restarts(db_file: Path) -> None:
    app1 = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SECRET_KEY": "test-restart-key",
        }
    )
    with app1.test_client() as c1:
        csrf = _get_csrf(c1, "/add-stock")
        c1.post(
            "/add-stock",
            data={
                "csrf_token": csrf,
                "stock_symbol": "MSFT",
                "stock_name": "Microsoft Corporation",
                "quantity": "3",
                "purchase_price": "400",
                "current_price": "420",
            },
            follow_redirects=True,
        )

    # Simulate Flask restart with a fresh app instance pointing to same SQLite file
    app2 = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_file),
            "SECRET_KEY": "test-restart-key",
        }
    )
    with app2.test_client() as c2:
        dash_html = c2.get("/dashboard").get_data(as_text=True)
        assert "MSFT" in dash_html
        assert "₹1,200.00" in dash_html
        assert "₹1,260.00" in dash_html
