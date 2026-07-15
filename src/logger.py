"""
AppLogger — centralised rotating file logger for the Hand Tracking App.

Sets up Python's standard RotatingFileHandler so every component can
call ``logging.getLogger(<ComponentName>)`` and have its output written
to a single rotating log file.

Log entry format:
    2024-01-15T14:23:01.123Z [WARNING] [GestureRecognizer] <message>
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

# Default rotation size: 10 MB
_DEFAULT_MAX_BYTES: int = 10 * 1024 * 1024

# Number of backup files to keep alongside the active log
_BACKUP_COUNT: int = 5


def _iso_now() -> str:
    """Return the current UTC time as an ISO 8601 string with milliseconds."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class _ISOFormatter(logging.Formatter):
    """
    Formats every log record as:
        <ISO8601_timestamp> [<LEVEL>] [<ComponentName>] <message>

    ``<ComponentName>`` is taken from ``record.name``, which equals the
    argument passed to ``logging.getLogger(name)``.
    """

    def format(self, record: logging.LogRecord) -> str:
        timestamp = _iso_now()
        return f"{timestamp} [{record.levelname}] [{record.name}] {record.getMessage()}"


class AppLogger:
    """
    Configures the root Python logger with a RotatingFileHandler.

    After ``setup()`` is called, any module in the application that
    obtains a logger via ``logging.getLogger("ComponentName")`` will
    have its output routed to the rotating log file with the canonical
    format required by Requirement 7.5.

    Usage::

        app_logger = AppLogger()
        app_logger.setup("logs/app.log")
    """

    def setup(
        self,
        log_path: str,
        max_size_bytes: int = _DEFAULT_MAX_BYTES,
    ) -> None:
        """
        Configure the root logger with a RotatingFileHandler.

        Parameters
        ----------
        log_path:
            Filesystem path for the log file (e.g. ``"logs/app.log"``).
            Parent directories are created automatically if they do not
            exist.
        max_size_bytes:
            Maximum size of the log file in bytes before rotation occurs.
            Defaults to 10 MB (``10 * 1024 * 1024``).  When the file
            reaches this size the handler renames it to
            ``<log_path>.1`` (keeping up to ``_BACKUP_COUNT`` backups)
            and starts a fresh file at ``log_path``.
        """
        # Ensure the target directory exists
        log_dir = os.path.dirname(log_path)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

        formatter = _ISOFormatter()

        # RotatingFileHandler handles the rename-and-create cycle
        file_handler = RotatingFileHandler(
            filename=log_path,
            maxBytes=max_size_bytes,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)

        # Configure the root logger so every child logger inherits the handler
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)

        # Remove any pre-existing handlers to avoid duplicate output when
        # setup() is called more than once (e.g. during tests)
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()

        root_logger.addHandler(file_handler)
