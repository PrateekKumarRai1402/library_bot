"""
modules/database.py
====================
SQLite-backed ledger for Library Bot.

Tables
------
  users        — registered library members (with face-encoding path)
  books        — catalogue with availability flag
  issued_logs  — borrow / return transactions + fine calculation
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Optional

logger = logging.getLogger("LibraryBot.Database")

# Fine rate: ₹ per day overdue
DAILY_FINE_RATE: float = 5.0
# Standard loan period in days
LOAN_DAYS: int = 14
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "library.db")


class DatabaseManager:
    """Central SQLite database manager.  Thread-safe via check_same_thread=False."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    # ------------------------------------------------------------------
    # Connection helpers
    # ------------------------------------------------------------------

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(
                self.db_path, check_same_thread=False, detect_types=sqlite3.PARSE_DECLTYPES
            )
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
        return self._conn

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        return self._get_conn().execute(sql, params)

    def _commit(self) -> None:
        self._get_conn().commit()

    # ------------------------------------------------------------------
    # Schema creation
    # ------------------------------------------------------------------

    def initialise(self) -> None:
        """Create tables if they do not already exist."""
        ddl_statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                name      TEXT NOT NULL UNIQUE,
                face_path TEXT,
                email     TEXT,
                joined_on DATE DEFAULT (date('now'))
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS books (
                book_id   INTEGER PRIMARY KEY AUTOINCREMENT,
                isbn      TEXT UNIQUE NOT NULL,
                title     TEXT NOT NULL,
                author    TEXT,
                genre     TEXT,
                available INTEGER DEFAULT 1  -- 1=yes, 0=checked-out
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS issued_logs (
                log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(user_id),
                book_id     INTEGER NOT NULL REFERENCES books(book_id),
                issue_date  DATE NOT NULL,
                due_date    DATE NOT NULL,
                return_date DATE,
                fine_amount REAL DEFAULT 0.0,
                condition   TEXT DEFAULT 'Good',
                status      TEXT DEFAULT 'Issued'  -- 'Issued' | 'Returned'
            )
            """,
        ]
        for stmt in ddl_statements:
            self._execute(stmt)
        self._commit()
        logger.info("Database initialised at %s", self.db_path)

    # ------------------------------------------------------------------
    # Demo / seed data
    # ------------------------------------------------------------------

    def seed_demo_data(self) -> None:
        """Insert demo books and users if the tables are empty."""
        if self._execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
            demo_books = [
                ("9780743273565", "The Great Gatsby", "F. Scott Fitzgerald", "Fiction"),
                ("9780061965081", "Outliers", "Malcolm Gladwell", "Non-Fiction"),
                ("9780140449136", "Crime and Punishment", "Fyodor Dostoevsky", "Fiction"),
                ("9780062316097", "Sapiens", "Yuval Noah Harari", "History"),
                ("9781491950357", "Fluent Python", "Luciano Ramalho", "Technology"),
                ("9780201633610", "Design Patterns", "GoF", "Technology"),
                ("9780735619678", "Code Complete", "Steve McConnell", "Technology"),
            ]
            self._get_conn().executemany(
                "INSERT OR IGNORE INTO books (isbn, title, author, genre) VALUES (?,?,?,?)",
                demo_books,
            )

        if self._execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            demo_users = [
                ("Rahul", "registered_faces/Rahul.jpg", "rahul@example.com"),
                ("Priya", "registered_faces/Priya.jpg", "priya@example.com"),
                ("Admin", None, "admin@library.bot"),
            ]
            self._get_conn().executemany(
                "INSERT OR IGNORE INTO users (name, face_path, email) VALUES (?,?,?)",
                demo_users,
            )

        self._commit()
        logger.info("Demo seed data applied.")

    # ------------------------------------------------------------------
    # User operations
    # ------------------------------------------------------------------

    def get_user_by_name(self, name: str) -> Optional[sqlite3.Row]:
        return self._execute(
            "SELECT * FROM users WHERE name = ?", (name,)
        ).fetchone()

    def get_all_users(self) -> list[sqlite3.Row]:
        return self._execute("SELECT * FROM users ORDER BY name").fetchall()

    def add_user(self, name: str, face_path: str = "", email: str = "") -> int:
        cur = self._execute(
            "INSERT INTO users (name, face_path, email) VALUES (?,?,?)",
            (name, face_path, email),
        )
        self._commit()
        return cur.lastrowid

    # ------------------------------------------------------------------
    # Book operations
    # ------------------------------------------------------------------

    def search_books(self, query: str) -> list[sqlite3.Row]:
        q = f"%{query}%"
        return self._execute(
            """SELECT * FROM books
               WHERE title LIKE ? OR author LIKE ? OR genre LIKE ? OR isbn LIKE ?
               ORDER BY title""",
            (q, q, q, q),
        ).fetchall()

    def get_book_by_isbn(self, isbn: str) -> Optional[sqlite3.Row]:
        return self._execute("SELECT * FROM books WHERE isbn = ?", (isbn,)).fetchone()

    def get_all_books(self) -> list[sqlite3.Row]:
        return self._execute("SELECT * FROM books ORDER BY title").fetchall()

    def set_book_availability(self, book_id: int, available: bool) -> None:
        self._execute(
            "UPDATE books SET available = ? WHERE book_id = ?",
            (1 if available else 0, book_id),
        )
        self._commit()

    def add_book(self, isbn: str, title: str, author: str, genre: str) -> int:
        cur = self._execute(
            "INSERT INTO books (isbn, title, author, genre) VALUES (?,?,?,?)",
            (isbn, title, author, genre),
        )
        self._commit()
        return cur.lastrowid

    # ------------------------------------------------------------------
    # Transaction operations
    # ------------------------------------------------------------------

    def issue_book(self, user_id: int, book_id: int) -> dict[str, Any]:
        """Issue a book to a user.  Returns transaction details."""
        book = self._execute("SELECT * FROM books WHERE book_id=?", (book_id,)).fetchone()
        if not book:
            raise ValueError("Book not found.")
        if not book["available"]:
            raise ValueError(f"'{book['title']}' is currently checked out.")

        today = date.today()
        due = today + timedelta(days=LOAN_DAYS)

        cur = self._execute(
            """INSERT INTO issued_logs
               (user_id, book_id, issue_date, due_date, status)
               VALUES (?,?,?,?,'Issued')""",
            (user_id, book_id, today.isoformat(), due.isoformat()),
        )
        self.set_book_availability(book_id, available=False)
        self._commit()

        logger.info("Book '%s' issued to user_id=%s, due=%s", book["title"], user_id, due)
        return {
            "log_id": cur.lastrowid,
            "title": book["title"],
            "issue_date": today,
            "due_date": due,
        }

    def return_book(
        self, log_id: int, condition: str = "Good"
    ) -> dict[str, Any]:
        """Record a book return and compute any applicable fine."""
        log = self._execute(
            "SELECT * FROM issued_logs WHERE log_id=?", (log_id,)
        ).fetchone()
        if not log:
            raise ValueError("Issued log not found.")
        if log["status"] == "Returned":
            raise ValueError("This book has already been returned.")

        today = date.today()
        due_date = date.fromisoformat(log["due_date"])
        overdue_days = max(0, (today - due_date).days)
        fine = round(overdue_days * DAILY_FINE_RATE, 2)

        self._execute(
            """UPDATE issued_logs
               SET return_date=?, fine_amount=?, condition=?, status='Returned'
               WHERE log_id=?""",
            (today.isoformat(), fine, condition, log_id),
        )
        self.set_book_availability(log["book_id"], available=True)
        self._commit()

        book = self._execute(
            "SELECT title FROM books WHERE book_id=?", (log["book_id"],)
        ).fetchone()
        logger.info(
            "Book '%s' returned. Overdue=%d days, Fine=₹%.2f, Condition=%s",
            book["title"], overdue_days, fine, condition,
        )
        return {
            "title": book["title"],
            "return_date": today,
            "overdue_days": overdue_days,
            "fine": fine,
            "condition": condition,
        }

    def get_active_loans(self, user_id: Optional[int] = None) -> list[sqlite3.Row]:
        sql = """
            SELECT il.log_id, u.name, b.title, b.isbn,
                   il.issue_date, il.due_date, il.status
            FROM issued_logs il
            JOIN users u ON il.user_id = u.user_id
            JOIN books b ON il.book_id = b.book_id
            WHERE il.status = 'Issued'
        """
        if user_id:
            sql += " AND il.user_id = ?"
            return self._execute(sql, (user_id,)).fetchall()
        return self._execute(sql).fetchall()

    def get_all_transactions(self, limit: int = 100) -> list[sqlite3.Row]:
        return self._execute(
            """SELECT il.log_id, u.name, b.title, b.isbn,
                      il.issue_date, il.due_date, il.return_date,
                      il.fine_amount, il.condition, il.status
               FROM issued_logs il
               JOIN users u ON il.user_id = u.user_id
               JOIN books b ON il.book_id = b.book_id
               ORDER BY il.log_id DESC LIMIT ?""",
            (limit,),
        ).fetchall()

    def get_user_active_loan_by_isbn(self, user_id: int, isbn: str) -> Optional[sqlite3.Row]:
        return self._execute(
            """SELECT il.* FROM issued_logs il
               JOIN books b ON il.book_id = b.book_id
               WHERE il.user_id=? AND b.isbn=? AND il.status='Issued'""",
            (user_id, isbn),
        ).fetchone()

    # ------------------------------------------------------------------
    # Statistics
    # ------------------------------------------------------------------

    def get_stats(self) -> dict[str, int]:
        total_books = self._execute("SELECT COUNT(*) FROM books").fetchone()[0]
        available = self._execute("SELECT COUNT(*) FROM books WHERE available=1").fetchone()[0]
        total_users = self._execute("SELECT COUNT(*) FROM users").fetchone()[0]
        active_loans = self._execute(
            "SELECT COUNT(*) FROM issued_logs WHERE status='Issued'"
        ).fetchone()[0]
        overdue = self._execute(
            "SELECT COUNT(*) FROM issued_logs WHERE status='Issued' AND due_date < date('now')"
        ).fetchone()[0]
        total_fines = self._execute(
            "SELECT COALESCE(SUM(fine_amount),0) FROM issued_logs"
        ).fetchone()[0]
        return {
            "total_books": total_books,
            "available": available,
            "checked_out": total_books - available,
            "total_users": total_users,
            "active_loans": active_loans,
            "overdue": overdue,
            "total_fines_collected": round(total_fines, 2),
        }
