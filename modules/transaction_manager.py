"""
modules/transaction_manager.py
================================
Business-logic layer that bridges the voice/UI layer with the
DatabaseManager for all lending transactions.

Responsibilities
----------------
* Orchestrate issue / return workflows.
* Compose human-readable response strings for TTS and UI logs.
* Provide fine calculation summaries.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from modules.database import DatabaseManager, DAILY_FINE_RATE, LOAN_DAYS

logger = logging.getLogger("LibraryBot.TransactionManager")


class TransactionManager:
    """High-level controller for borrow/return operations."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search_books(self, query: str) -> str:
        """Return a human-readable string summarising search results."""
        results = self.db.search_books(query)
        if not results:
            return f"Sorry, I couldn't find any books matching '{query}'."

        lines = [f"Found {len(results)} result(s) for '{query}':"]
        for book in results[:5]:  # cap at 5 for TTS brevity
            status = "Available" if book["available"] else "Checked out"
            lines.append(
                f"  • {book['title']} by {book['author']} — {status}"
            )
        if len(results) > 5:
            lines.append(f"  … and {len(results) - 5} more.")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Issue
    # ------------------------------------------------------------------

    def issue_book_by_isbn(self, user_name: str, isbn: str) -> str:
        """Issue a book (identified by ISBN) to a named user."""
        user = self.db.get_user_by_name(user_name)
        if not user:
            msg = f"User '{user_name}' is not registered in the system."
            logger.warning(msg)
            return msg

        book = self.db.get_book_by_isbn(isbn)
        if not book:
            msg = f"No book with ISBN {isbn} found in the catalogue."
            logger.warning(msg)
            return msg

        try:
            tx = self.db.issue_book(user["user_id"], book["book_id"])
            msg = (
                f"Book '{tx['title']}' has been issued to {user_name}. "
                f"Due date: {tx['due_date'].strftime('%d %b %Y')}. "
                f"Please return within {LOAN_DAYS} days to avoid fines."
            )
            logger.info(msg)
            return msg
        except ValueError as exc:
            return str(exc)

    # ------------------------------------------------------------------
    # Return
    # ------------------------------------------------------------------

    def return_book_by_isbn(self, user_name: str, isbn: str) -> str:
        """Return a book (identified by ISBN) for a named user."""
        user = self.db.get_user_by_name(user_name)
        if not user:
            return f"User '{user_name}' is not registered."

        loan = self.db.get_user_active_loan_by_isbn(user["user_id"], isbn)
        if not loan:
            book = self.db.get_book_by_isbn(isbn)
            title = book["title"] if book else isbn
            return f"No active loan found for '{title}' under {user_name}."

        # Visual condition check
        try:
            from modules.barcode_scanner import BarcodeScanner
            condition = BarcodeScanner.assess_book_condition()
        except Exception:
            condition = "Good"

        try:
            result = self.db.return_book(loan["log_id"], condition=condition)
            lines = [
                f"Book '{result['title']}' returned by {user_name}.",
                f"Condition assessed as: {condition}.",
            ]
            if result["overdue_days"] > 0:
                lines.append(
                    f"Overdue by {result['overdue_days']} day(s). "
                    f"Fine: ₹{result['fine']:.2f} "
                    f"(₹{DAILY_FINE_RATE}/day)."
                )
            else:
                lines.append("Returned on time. No fine applicable.")
            msg = " ".join(lines)
            logger.info(msg)
            return msg
        except ValueError as exc:
            return str(exc)

    # ------------------------------------------------------------------
    # User status
    # ------------------------------------------------------------------

    def get_user_status(self, user_name: str) -> str:
        """Return a summary of a user's current loans."""
        user = self.db.get_user_by_name(user_name)
        if not user:
            return f"User '{user_name}' not found."

        loans = self.db.get_active_loans(user["user_id"])
        if not loans:
            return f"{user_name} has no active loans."

        today = date.today()
        lines = [f"{user_name} currently has {len(loans)} active loan(s):"]
        for loan in loans:
            due = date.fromisoformat(loan["due_date"])
            overdue_days = max(0, (today - due).days)
            status_str = (
                f"OVERDUE by {overdue_days}d (fine ₹{overdue_days * DAILY_FINE_RATE:.2f})"
                if overdue_days > 0
                else f"due {due.strftime('%d %b %Y')}"
            )
            lines.append(f"  • {loan['title']} — {status_str}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Fine summary
    # ------------------------------------------------------------------

    def get_fine_summary(self) -> str:
        """Return a textual summary of library-wide fine statistics."""
        stats = self.db.get_stats()
        return (
            f"Library Summary:\n"
            f"  Total books     : {stats['total_books']}\n"
            f"  Available       : {stats['available']}\n"
            f"  Checked out     : {stats['checked_out']}\n"
            f"  Active loans    : {stats['active_loans']}\n"
            f"  Overdue         : {stats['overdue']}\n"
            f"  Total fines (₹) : {stats['total_fines_collected']:.2f}"
        )
