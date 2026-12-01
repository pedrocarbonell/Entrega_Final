"""Libro contable en SQLite: presupuestos y transacciones."""

import sqlite3
from datetime import date, datetime
from pathlib import Path

from app.config import db_path


def _connect() -> sqlite3.Connection:
    """Abre la conexión a SQLite y crea las tablas si faltan."""
    path = Path(db_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'CLP',
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            budget_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            reason TEXT NOT NULL,
            category TEXT,
            transcript TEXT,
            job_id TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (budget_id) REFERENCES budgets(id)
        )
        """
    )
    conn.commit()
    return conn


def _new_id(cur: sqlite3.Cursor) -> int:
    """Id de la fila recién insertada."""
    row_id = cur.lastrowid
    if row_id is None:
        raise RuntimeError("SQLite no devolvió id")
    return row_id


def create_budget(amount: float, start: date, end: date, currency: str = "CLP") -> int:
    """Crea un presupuesto personal y devuelve su id."""
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO budgets (amount, currency, start_date, end_date) VALUES (?, ?, ?, ?)",
            (amount, currency, start.isoformat(), end.isoformat()),
        )
        conn.commit()
        return _new_id(cur)


def get_active_budget(today: date | None = None) -> dict | None:
    """Devuelve el presupuesto vigente para la fecha, o None."""
    today = today or date.today()
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM budgets
            WHERE start_date <= ? AND end_date >= ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (today.isoformat(), today.isoformat()),
        ).fetchone()
    return dict(row) if row else None


def sum_debits(budget_id: int) -> float:
    """Suma los débitos registrados para un presupuesto."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM transactions WHERE budget_id = ?",
            (budget_id,),
        ).fetchone()
    return float(row["total"])


def remaining_balance(today: date | None = None) -> float | None:
    """Calcula el saldo restante del presupuesto vigente, o None si no hay."""
    budget = get_active_budget(today)
    if budget is None:
        return None
    return float(budget["amount"]) - sum_debits(int(budget["id"]))


def add_transaction(
    amount: float,
    reason: str,
    category: str | None,
    transcript: str | None,
    job_id: str | None,
    today: date | None = None,
) -> int:
    """Registra un débito contra el presupuesto vigente y devuelve el id."""
    budget = get_active_budget(today)
    if budget is None:
        raise RuntimeError("No hay presupuesto vigente")
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO transactions
            (budget_id, amount, reason, category, transcript, job_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                budget["id"],
                amount,
                reason,
                category,
                transcript,
                job_id,
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
        return _new_id(cur)


def sum_category_debits(budget_id: int, category: str) -> float:
    """Suma los débitos de una categoría dentro del presupuesto."""
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM transactions
            WHERE budget_id = ? AND category = ?
            """,
            (budget_id, category),
        ).fetchone()
    return float(row["total"])
