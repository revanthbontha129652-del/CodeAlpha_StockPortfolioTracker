"""Financial calculation utilities and sample stock price catalog for SmartInvest."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

# Predefined sample stock prices for demonstration only (not real-time market data).
STOCK_PRICES: dict[str, float] = {
    "AAPL": 180,
    "TSLA": 250,
    "GOOGL": 140,
    "MSFT": 420,
    "AMZN": 190,
    "NVDA": 130,
    "META": 500,
}

SAMPLE_STOCK_NAMES: dict[str, str] = {
    "AAPL": "Apple Inc.",
    "TSLA": "Tesla, Inc.",
    "GOOGL": "Alphabet Inc.",
    "MSFT": "Microsoft Corporation",
    "AMZN": "Amazon.com, Inc.",
    "NVDA": "NVIDIA Corporation",
    "META": "Meta Platforms, Inc.",
}


class ValidationError(ValueError):
    """Raised when user-submitted stock or price inputs fail validation."""


def parse_positive_float(
    raw_value: Any,
    field_label: str,
    *,
    allow_zero: bool = False,
) -> float:
    """Validate and convert a numeric input into a finite non-negative/positive float."""
    if raw_value is None or isinstance(raw_value, bool):
        raise ValidationError(f"{field_label} is required.")

    text = str(raw_value).strip().replace(",", "")
    if not text:
        raise ValidationError(f"{field_label} is required.")

    try:
        number = float(text)
    except ValueError as exc:
        raise ValidationError(f"{field_label} must be a valid number.") from exc

    if not math.isfinite(number):
        raise ValidationError(f"{field_label} must be a finite number.")

    if allow_zero:
        if number < 0:
            raise ValidationError(f"{field_label} cannot be negative.")
    else:
        if number <= 0:
            raise ValidationError(f"{field_label} must be greater than zero.")

    if number > 1_000_000_000:
        raise ValidationError(f"{field_label} exceeds the maximum allowed limit.")

    return round(number, 4)


def normalize_symbol(raw_symbol: Any) -> str:
    """Normalize and validate a stock ticker symbol."""
    if raw_symbol is None:
        raise ValidationError("Stock symbol is required.")

    symbol = str(raw_symbol).strip().upper()
    if not symbol:
        raise ValidationError("Stock symbol is required.")
    if len(symbol) > 12:
        raise ValidationError("Stock symbol must be 12 characters or fewer.")
    if not all(ch.isalnum() or ch in ".-" for ch in symbol):
        raise ValidationError(
            "Stock symbol may only contain letters, numbers, dots, or hyphens."
        )
    return symbol


def normalize_stock_name(raw_name: Any, fallback_symbol: str) -> str:
    """Normalize and validate a company/stock display name."""
    name = str(raw_name or "").strip()
    if not name:
        name = SAMPLE_STOCK_NAMES.get(fallback_symbol, fallback_symbol)
    if len(name) > 80:
        raise ValidationError("Stock name must be 80 characters or fewer.")
    return name


def calculate_stock_metrics(
    quantity: float,
    purchase_price: float,
    current_price: float,
) -> dict[str, float]:
    """Compute investment cost, current valuation, and profit/loss metrics in Python."""
    qty = max(0.0, float(quantity))
    buy_price = max(0.0, float(purchase_price))
    now_price = max(0.0, float(current_price))

    total_investment = round(buy_price * qty, 2)
    current_value = round(now_price * qty, 2)
    profit_loss = round(current_value - total_investment, 2)

    if total_investment > 0:
        profit_loss_percentage = round((profit_loss / total_investment) * 100, 2)
    else:
        profit_loss_percentage = 0.0

    return {
        "total_investment": total_investment,
        "current_value": current_value,
        "profit_loss": profit_loss,
        "profit_loss_percentage": profit_loss_percentage,
    }


def calculate_portfolio_summary(stocks: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate portfolio-wide KPIs and Chart.js series strictly from database records."""
    total_investment = 0.0
    current_portfolio_value = 0.0
    total_shares = 0.0

    labels: list[str] = []
    distribution_values: list[float] = []
    investment_values: list[float] = []
    current_values: list[float] = []
    profit_loss_values: list[float] = []

    best_performer: Mapping[str, Any] | None = None
    worst_performer: Mapping[str, Any] | None = None

    for stock in stocks:
        inv = float(stock["total_investment"] or 0.0)
        cur = float(stock["current_value"] or 0.0)
        pnl = float(stock["profit_loss"] or 0.0)
        qty = float(stock["quantity"] or 0.0)

        total_investment += inv
        current_portfolio_value += cur
        total_shares += qty

        labels.append(str(stock["stock_symbol"]))
        distribution_values.append(round(cur, 2))
        investment_values.append(round(inv, 2))
        current_values.append(round(cur, 2))
        profit_loss_values.append(round(pnl, 2))

        if best_performer is None or float(stock["profit_loss_percentage"]) > float(
            best_performer["profit_loss_percentage"]
        ):
            best_performer = stock

        if worst_performer is None or float(stock["profit_loss_percentage"]) < float(
            worst_performer["profit_loss_percentage"]
        ):
            worst_performer = stock

    total_investment = round(total_investment, 2)
    current_portfolio_value = round(current_portfolio_value, 2)
    total_profit_loss = round(current_portfolio_value - total_investment, 2)

    if total_investment > 0:
        total_profit_loss_percentage = round(
            (total_profit_loss / total_investment) * 100, 2
        )
    else:
        total_profit_loss_percentage = 0.0

    return {
        "total_investment": total_investment,
        "current_portfolio_value": current_portfolio_value,
        "total_profit_loss": total_profit_loss,
        "total_profit_loss_percentage": total_profit_loss_percentage,
        "stock_count": len(stocks),
        "total_shares": round(total_shares, 4),
        "best_performer": best_performer,
        "worst_performer": worst_performer,
        "charts": {
            "labels": labels,
            "distribution_values": distribution_values,
            "investment_values": investment_values,
            "current_values": current_values,
            "profit_loss_values": profit_loss_values,
        },
    }


def format_inr(value: Any, *, show_sign: bool = False) -> str:
    """Format a numeric amount using Indian Rupee (₹) notation."""
    try:
        amount = float(value or 0.0)
    except (TypeError, ValueError):
        amount = 0.0

    if not math.isfinite(amount):
        amount = 0.0

    if abs(amount) < 0.005:
        amount = 0.0

    formatted = f"₹{abs(amount):,.2f}"
    if amount < 0:
        return f"-{formatted}"
    if show_sign and amount > 0:
        return f"+{formatted}"
    return formatted


def format_percentage(value: Any, *, show_sign: bool = True) -> str:
    """Format a percentage return value cleanly."""
    try:
        pct = float(value or 0.0)
    except (TypeError, ValueError):
        pct = 0.0

    if not math.isfinite(pct):
        pct = 0.0

    if abs(pct) < 0.005:
        pct = 0.0

    if pct < 0:
        return f"-{abs(pct):.2f}%"
    if show_sign and pct > 0:
        return f"+{pct:.2f}%"
    return f"{pct:.2f}%"


def format_quantity(value: Any) -> str:
    """Format share quantity without trailing zeroes for whole shares."""
    try:
        qty = float(value or 0.0)
    except (TypeError, ValueError):
        qty = 0.0

    if qty.is_integer():
        return f"{int(qty):,}"
    return f"{qty:,.4f}".rstrip("0").rstrip(".")
