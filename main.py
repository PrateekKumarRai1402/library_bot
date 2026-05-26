"""
Library Bot (P07) - Main Entry Point
=====================================
Launches the administrative dashboard and initializes all subsystems.
"""

import sys
import os
import logging

# Ensure project root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from modules.database import DatabaseManager
from modules.dashboard import LibraryBotDashboard


def setup_logging() -> None:
    """Configure root logger for the application."""
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("library_bot.log", encoding="utf-8"),
        ],
    )


def main() -> None:
    """Bootstrap the Library Bot application."""
    setup_logging()
    logger = logging.getLogger("LibraryBot.Main")
    logger.info("=" * 60)
    logger.info("  Library Bot (P07) — Starting up")
    logger.info("=" * 60)

    # Initialise the database (creates tables if not present)
    db = DatabaseManager()
    db.initialise()
    db.seed_demo_data()

    # Launch the Tkinter dashboard
    app = LibraryBotDashboard(db)
    app.run()

    logger.info("Library Bot — Shutdown complete.")


if __name__ == "__main__":
    main()
