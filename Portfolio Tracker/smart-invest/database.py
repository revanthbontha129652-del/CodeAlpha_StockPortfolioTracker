"""SQLite persistence layer for SmartInvest Stock Portfolio Tracker."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "smartinvest.db"


class DuplicateStockError(Exception):
    """Raised when attempting to insert a stock symbol that already exists."""


@contextmanager
def get_connection(db_path: str | Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with automatic commit/rollback."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    """Create required SQLite tables if they do not already exist."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS stocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stock_name TEXT NOT NULL,
                stock_symbol TEXT NOT NULL UNIQUE,
                quantity REAL NOT NULL CHECK(quantity > 0),
                purchase_price REAL NOT NULL CHECK(purchase_price > 0),
                current_price REAL NOT NULL CHECK(current_price >= 0),
                total_investment REAL NOT NULL,
                current_value REAL NOT NULL,
                profit_loss REAL NOT NULL,
                profit_loss_percentage REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                stock_symbol TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                quantity REAL NOT NULL,
                price REAL NOT NULL,
                transaction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def get_all_stocks(db_path: str | Path = DEFAULT_DB_PATH) -> list[sqlite3.Row]:
    """Return all stocks ordered from newest to oldest."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                id,
                stock_name,
                stock_symbol,
                quantity,
                purchase_price,
                current_price,
                total_investment,
                current_value,
                profit_loss,
                profit_loss_percentage,
                created_at
            FROM stocks
            ORDER BY created_at DESC, id DESC;
            """
        )
        return list(cursor.fetchall())


def get_stock_by_id(
    stock_id: int, db_path: str | Path = DEFAULT_DB_PATH
) -> sqlite3.Row | None:
    """Fetch a single stock record by primary key ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                id,
                stock_name,
                stock_symbol,
                quantity,
                purchase_price,
                current_price,
                total_investment,
                current_value,
                profit_loss,
                profit_loss_percentage,
                created_at
            FROM stocks
            WHERE id = ?;
            """,
            (stock_id,),
        )
        return cursor.fetchone()


def get_stock_by_symbol(
    stock_symbol: str, db_path: str | Path = DEFAULT_DB_PATH
) -> sqlite3.Row | None:
    """Fetch a single stock record by ticker symbol."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                id,
                stock_name,
                stock_symbol,
                quantity,
                purchase_price,
                current_price,
                total_investment,
                current_value,
                profit_loss,
                profit_loss_percentage,
                created_at
            FROM stocks
            WHERE stock_symbol = ?;
            """,
            (stock_symbol.upper(),),
        )
        return cursor.fetchone()


def add_stock(
    *,
    stock_name: str,
    stock_symbol: str,
    quantity: float,
    purchase_price: float,
    current_price: float,
    metrics: dict[str, float],
    db_path: str | Path = DEFAULT_DB_PATH,
) -> int:
    """Insert a new stock holding and log the initial BUY transaction."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM stocks WHERE stock_symbol = ?;",
            (stock_symbol,),
        ).fetchone()
        if existing is not None:
            raise DuplicateStockError(
                f"{stock_symbol} is already in your portfolio."
            )

        try:
            cursor = conn.execute(
                """
                INSERT INTO stocks (
                    stock_name,
                    stock_symbol,
                    quantity,
                    purchase_price,
                    current_price,
                    total_investment,
                    current_value,
                    profit_loss,
                    profit_loss_percentage
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    stock_name,
                    stock_symbol,
                    quantity,
                    purchase_price,
                    current_price,
                    metrics["total_investment"],
                    metrics["current_value"],
                    metrics["profit_loss"],
                    metrics["profit_loss_percentage"],
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateStockError(
                f"{stock_symbol} is already in your portfolio."
            ) from exc

        stock_id = int(cursor.lastrowid)

        conn.execute(
            """
            INSERT INTO transactions (
                stock_symbol,
                transaction_type,
                quantity,
                price
            ) VALUES (?, ?, ?, ?);
            """,
            (stock_symbol, "BUY", quantity, purchase_price),
        )
        return stock_id


def update_stock(
    *,
    stock_id: int,
    quantity: float,
    purchase_price: float,
    current_price: float,
    metrics: dict[str, float],
    db_path: str | Path = DEFAULT_DB_PATH,
) -> sqlite3.Row | None:
    """Update a stock's price/position metrics and record a transaction entry."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM stocks WHERE id = ?;",
            (stock_id,),
        ).fetchone()
        if existing is None:
            return None

        conn.execute(
            """
            UPDATE stocks
            SET
                quantity = ?,
                purchase_price = ?,
                current_price = ?,
                total_investment = ?,
                current_value = ?,
                profit_loss = ?,
                profit_loss_percentage = ?
            WHERE id = ?;
            """,
            (
                quantity,
                purchase_price,
                current_price,
                metrics["total_investment"],
                metrics["current_value"],
                metrics["profit_loss"],
                metrics["profit_loss_percentage"],
                stock_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO transactions (
                stock_symbol,
                transaction_type,
                quantity,
                price
            ) VALUES (?, ?, ?, ?);
            """,
            (existing["stock_symbol"], "PRICE_UPDATE", quantity, current_price),
        )

        return conn.execute(
            "SELECT * FROM stocks WHERE id = ?;",
            (stock_id,),
        ).fetchone()


def delete_stock(
    stock_id: int, db_path: str | Path = DEFAULT_DB_PATH
) -> sqlite3.Row | None:
    """Delete a stock holding and log a SELL/REMOVE transaction."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM stocks WHERE id = ?;",
            (stock_id,),
        ).fetchone()
        if existing is None:
            return None

        conn.execute("DELETE FROM stocks WHERE id = ?;", (stock_id,))
        conn.execute(
            """
            INSERT INTO transactions (
                stock_symbol,
                transaction_type,
                quantity,
                price
            ) VALUES (?, ?, ?, ?);
            """,
            (
                existing["stock_symbol"],
                "DELETE",
                existing["quantity"],
                existing["current_price"],
            ),
        )
        return existing


def get_recent_transactions(
    limit: int = 8, db_path: str | Path = DEFAULT_DB_PATH
) -> list[sqlite3.Row]:
    """Return the most recent stock transactions."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                id,
                stock_symbol,
                transaction_type,
                quantity,
                price,
                transaction_date
            FROM transactions
            ORDER BY transaction_date DESC, id DESC
            LIMIT ?;
            """,
            (limit,),
        )
        return list(cursor.fetchall())


def get_transactions_by_symbol(
    stock_symbol: str,
    limit: int = 20,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[sqlite3.Row]:
    """Return transactions for a specific stock symbol."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            SELECT
                id,
                stock_symbol,
                transaction_type,
                quantity,
                price,
                transaction_date
            FROM transactions
            WHERE stock_symbol = ?
            ORDER BY transaction_date DESC, id DESC
            LIMIT ?;
            """,
            (stock_symbol.upper(), limit),
        )
        return list(cursor.fetchall())
