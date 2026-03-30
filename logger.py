"""
Custom logging setup with color-coded console output and file logging.
"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path


try:
    from colorama import init as colorama_init
    colorama_init(autoreset=True)
    COLORAMA_AVAILABLE = True
except ImportError:
    COLORAMA_AVAILABLE = False


LEVEL_COLORS = {
    "DEBUG": "\033[36m",
    "INFO": "\033[32m",
    "WARNING": "\033[33m",
    "ERROR": "\033[31m",
    "CRITICAL": "\033[35m",
}
RESET = "\033[0m"


class ColorFormatter(logging.Formatter):
    """Formatter that adds color codes to log level names."""

    FMT = "[{asctime}] {levelname:<8} | {funcName:<25} | {message}"

    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        if sys.stderr.isatty() or sys.stdout.isatty():
            color = LEVEL_COLORS.get(record.levelname, "")
            msg = f"{color}{msg}{RESET}"
        return msg


def setup_logging(log_level: str = "INFO", log_dir: str = "logs") -> logging.Logger:
    """
    Initialize root logger with both console and file handlers.

    Args:
        log_level: Logging level string (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir:   Directory to write log files into

    Returns:
        Configured root logger instance
    """
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    logger = logging.getLogger("tor_automation")
    logger.setLevel(numeric_level)

    if logger.handlers:
        logger.handlers.clear()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_fmt = ColorFormatter(
        fmt="[%(asctime)s] %(levelname)-8s | %(funcName)-25s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        style="%",
    )
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"automation_{timestamp}.log")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_fmt = logging.Formatter(
        fmt="[%(asctime)s] %(levelname)-8s | %(funcName)-25s | %(message)s | %(pathname)s:%(lineno)d",
        datefmt="%Y-%m-%d %H:%M:%S",
        style="%",
    )
    file_handler.setFormatter(file_fmt)
    logger.addHandler(file_handler)

    logger.info("Logging initialized — file: %s  level: %s", log_file, log_level)
    return logger


def get_logger(name: str = "tor_automation") -> logging.Logger:
    """Return a child logger under the root automation logger."""
    return logging.getLogger(name)
