"""SmartInvest – Stock Portfolio Tracker Flask application."""

from __future__ import annotations

import csv
import io
import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_wtf.csrf import CSRFError, CSRFProtect

from calculations import (
    SAMPLE_STOCK_NAMES,
    STOCK_PRICES,
    ValidationError,
    calculate_portfolio_summary,
    calculate_stock_metrics,
    format_inr,
    format_percentage,
    format_quantity,
    normalize_stock_name,
    normalize_symbol,
    parse_positive_float,
)
from database import (
    DEFAULT_DB_PATH,
    DuplicateStockError,
    add_stock as db_add_stock,
    delete_stock as db_delete_stock,
    get_all_stocks,
    get_recent_transactions,
    get_stock_by_id,
    get_transactions_by_symbol,
    init_db,
    update_stock as db_update_stock,
)

csrf = CSRFProtect()


def _load_or_create_secret_key(instance_path: Path) -> str:
    """Resolve SECRET_KEY from environment or a gitignored instance key file."""
    env_key = os.environ.get("SECRET_KEY", "").strip()
    if env_key:
        return env_key

    instance_path.mkdir(parents=True, exist_ok=True)
    key_file = instance_path / ".secret_key"
    if key_file.exists():
        stored = key_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    return generated


def _sanitize_csv_text(value: Any) -> str:
    """Prevent spreadsheet formula injection on text columns."""
    text = str(value or "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _safe_redirect_target(candidate: str | None, fallback: str) -> str:
    """Allow redirects only to local relative paths within the application."""
    if not candidate:
        return fallback
    parsed = urlparse(candidate)
    if parsed.scheme or parsed.netloc or not candidate.startswith("/"):
        return fallback
    return candidate


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the SmartInvest Flask application."""
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_mapping(
        DATABASE_PATH=str(DEFAULT_DB_PATH),
        WTF_CSRF_TIME_LIMIT=None,
    )

    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _load_or_create_secret_key(Path(app.instance_path))

    csrf.init_app(app)
    init_db(app.config["DATABASE_PATH"])

    # Template filters for consistent financial formatting
    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.filters["inr_signed"] = lambda v: format_inr(v, show_sign=True)
    app.jinja_env.filters["pct"] = format_percentage
    app.jinja_env.filters["qty"] = format_quantity

    @app.context_processor
    def inject_shared_context() -> dict[str, Any]:
        return {
            "sample_prices": STOCK_PRICES,
            "sample_names": SAMPLE_STOCK_NAMES,
            "current_year": datetime.now().year,
        }

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error: CSRFError) -> tuple[str, int]:
        flash(
            "Your session token expired or was invalid. Please submit the form again.",
            "error",
        )
        return render_template(
            "error.html",
            status_code=400,
            error_title="Security Verification Failed",
            error_message=error.description or "CSRF token missing or invalid.",
        ), 400

    @app.errorhandler(404)
    def handle_not_found(_error: Exception) -> tuple[str, int]:
        return render_template(
            "error.html",
            status_code=404,
            error_title="Page or Holding Not Found",
            error_message="The requested stock record or page does not exist.",
        ), 404

    @app.errorhandler(500)
    def handle_server_error(_error: Exception) -> tuple[str, int]:
        return render_template(
            "error.html",
            status_code=500,
            error_title="Unexpected Application Error",
            error_message="An internal error occurred while processing your request.",
        ), 500

    @app.route("/", methods=["GET"])
    def index() -> str:
        """Render the public SmartInvest landing page."""
        return render_template("index.html")

    @app.route("/dashboard", methods=["GET"])
    def dashboard() -> str:
        """Render the financial dashboard driven strictly by SQLite data."""
        db_path = app.config["DATABASE_PATH"]
        stocks = get_all_stocks(db_path)
        summary = calculate_portfolio_summary(stocks)
        recent_transactions = get_recent_transactions(8, db_path)
        return render_template(
            "dashboard.html",
            stocks=stocks,
            summary=summary,
            recent_transactions=recent_transactions,
        )

    @app.route("/portfolio", methods=["GET"])
    def portfolio() -> str:
        """Render the full stock portfolio table with search and management actions."""
        db_path = app.config["DATABASE_PATH"]
        all_stocks = get_all_stocks(db_path)
        summary = calculate_portfolio_summary(all_stocks)

        search_query = request.args.get("q", "").strip()
        sort_by = request.args.get("sort", "newest").strip()

        filtered = list(all_stocks)
        if search_query:
            needle = search_query.lower()
            filtered = [
                row
                for row in filtered
                if needle in row["stock_symbol"].lower()
                or needle in row["stock_name"].lower()
            ]

        sort_map = {
            "symbol": lambda r: r["stock_symbol"],
            "value_desc": lambda r: float(r["current_value"]),
            "pnl_desc": lambda r: float(r["profit_loss"]),
            "pnl_asc": lambda r: float(r["profit_loss"]),
        }
        if sort_by == "symbol":
            filtered.sort(key=sort_map["symbol"])
        elif sort_by == "value_desc":
            filtered.sort(key=sort_map["value_desc"], reverse=True)
        elif sort_by == "pnl_desc":
            filtered.sort(key=sort_map["pnl_desc"], reverse=True)
        elif sort_by == "pnl_asc":
            filtered.sort(key=sort_map["pnl_asc"])

        return render_template(
            "portfolio.html",
            stocks=filtered,
            total_holdings=len(all_stocks),
            summary=summary,
            search_query=search_query,
            sort_by=sort_by,
        )

    @app.route("/add-stock", methods=["GET", "POST"])
    def add_stock() -> str | Response:
        """Display the add-stock form and process new portfolio entries."""
        db_path = app.config["DATABASE_PATH"]
        form_data = {
            "stock_symbol": "",
            "stock_name": "",
            "quantity": "",
            "purchase_price": "",
            "current_price": "",
        }

        if request.method == "POST":
            form_data = {
                "stock_symbol": request.form.get("stock_symbol", "").strip(),
                "stock_name": request.form.get("stock_name", "").strip(),
                "quantity": request.form.get("quantity", "").strip(),
                "purchase_price": request.form.get("purchase_price", "").strip(),
                "current_price": request.form.get("current_price", "").strip(),
            }

            try:
                symbol = normalize_symbol(form_data["stock_symbol"])
                name = normalize_stock_name(form_data["stock_name"], symbol)
                quantity = parse_positive_float(
                    form_data["quantity"], "Quantity", allow_zero=False
                )
                purchase_price = parse_positive_float(
                    form_data["purchase_price"], "Purchase price", allow_zero=False
                )

                raw_current = form_data["current_price"]
                if not raw_current and symbol in STOCK_PRICES:
                    current_price = float(STOCK_PRICES[symbol])
                else:
                    current_price = parse_positive_float(
                        raw_current, "Current price", allow_zero=True
                    )

                metrics = calculate_stock_metrics(
                    quantity, purchase_price, current_price
                )
                db_add_stock(
                    stock_name=name,
                    stock_symbol=symbol,
                    quantity=quantity,
                    purchase_price=purchase_price,
                    current_price=current_price,
                    metrics=metrics,
                    db_path=db_path,
                )
                flash(
                    f"Added {symbol} ({name}) to your portfolio.",
                    "success",
                )
                return redirect(url_for("portfolio"))

            except ValidationError as exc:
                flash(str(exc), "error")
                return render_template("add_stock.html", form_data=form_data), 400
            except DuplicateStockError as exc:
                flash(
                    f"{exc} You can update its current price from the Portfolio page.",
                    "warning",
                )
                return render_template("add_stock.html", form_data=form_data), 409

        return render_template("add_stock.html", form_data=form_data)

    @app.route("/stock/<int:id>", methods=["GET"])
    def stock_details(id: int) -> str:
        """Render detailed financial analytics and history for a single stock."""
        db_path = app.config["DATABASE_PATH"]
        stock = get_stock_by_id(id, db_path)
        if stock is None:
            abort(404)

        all_stocks = get_all_stocks(db_path)
        summary = calculate_portfolio_summary(all_stocks)
        total_val = float(summary["current_portfolio_value"])
        allocation_pct = (
            round((float(stock["current_value"]) / total_val) * 100, 2)
            if total_val > 0
            else 0.0
        )

        transactions = get_transactions_by_symbol(stock["stock_symbol"], 20, db_path)
        sample_price = STOCK_PRICES.get(stock["stock_symbol"])

        return render_template(
            "stock_details.html",
            stock=stock,
            allocation_pct=allocation_pct,
            transactions=transactions,
            sample_price=sample_price,
        )

    @app.route("/update-stock/<int:id>", methods=["POST"])
    def update_stock(id: int) -> Response:
        """Update a holding's current price (and optionally quantity/purchase price)."""
        db_path = app.config["DATABASE_PATH"]
        existing = get_stock_by_id(id, db_path)
        if existing is None:
            abort(404)

        fallback_url = url_for("stock_details", id=id)
        redirect_to = _safe_redirect_target(request.form.get("next"), fallback_url)

        try:
            current_price = parse_positive_float(
                request.form.get("current_price"),
                "Current price",
                allow_zero=True,
            )

            raw_qty = request.form.get("quantity", "").strip()
            quantity = (
                parse_positive_float(raw_qty, "Quantity", allow_zero=False)
                if raw_qty
                else float(existing["quantity"])
            )

            raw_buy = request.form.get("purchase_price", "").strip()
            purchase_price = (
                parse_positive_float(raw_buy, "Purchase price", allow_zero=False)
                if raw_buy
                else float(existing["purchase_price"])
            )

            metrics = calculate_stock_metrics(quantity, purchase_price, current_price)
            db_update_stock(
                stock_id=id,
                quantity=quantity,
                purchase_price=purchase_price,
                current_price=current_price,
                metrics=metrics,
                db_path=db_path,
            )
            flash(
                f"Updated {existing['stock_symbol']} to {format_inr(current_price)}.",
                "success",
            )
        except ValidationError as exc:
            flash(str(exc), "error")

        return redirect(redirect_to)

    @app.route("/delete-stock/<int:id>", methods=["POST"])
    def delete_stock(id: int) -> Response:
        """Delete a stock holding from the portfolio."""
        db_path = app.config["DATABASE_PATH"]
        deleted = db_delete_stock(id, db_path)
        if deleted is None:
            abort(404)

        flash(
            f"Removed {deleted['stock_symbol']} ({deleted['stock_name']}) from your portfolio.",
            "success",
        )
        return redirect(url_for("portfolio"))

    @app.route("/export-csv", methods=["GET"])
    def export_csv() -> Response:
        """Export the saved stock portfolio as a downloadable CSV file."""
        db_path = app.config["DATABASE_PATH"]
        stocks = get_all_stocks(db_path)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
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
        )

        for row in stocks:
            writer.writerow(
                [
                    _sanitize_csv_text(row["stock_name"]),
                    _sanitize_csv_text(row["stock_symbol"]),
                    format_quantity(row["quantity"]).replace(",", ""),
                    f"{float(row['purchase_price']):.2f}",
                    f"{float(row['current_price']):.2f}",
                    f"{float(row['total_investment']):.2f}",
                    f"{float(row['current_value']):.2f}",
                    f"{float(row['profit_loss']):.2f}",
                ]
            )

        csv_payload = output.getvalue()
        return Response(
            csv_payload,
            status=200,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="smartinvest_portfolio.csv"'
            },
        )

    @app.route("/about", methods=["GET"])
    def about() -> str:
        """Render project documentation and methodology page."""
        return render_template("about.html")

    return app


app = create_app()


if __name__ == "__main__":
    debug_enabled = os.environ.get("FLASK_DEBUG", "0") == "1"
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=debug_enabled)
