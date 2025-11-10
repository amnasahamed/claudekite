"""
Centralized logging configuration using loguru.
Provides structured logging with rotation and retention.
"""

import sys
from pathlib import Path
from typing import Optional
from loguru import logger
from claudekite.core.config import settings


def setup_logger(
    log_level: Optional[str] = None,
    log_file: Optional[Path] = None,
    rotation: str = "500 MB",
    retention: str = "30 days",
    compression: str = "zip"
) -> None:
    """
    Setup logger with file and console handlers.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file
        rotation: Log rotation size/time
        retention: Log retention period
        compression: Compression format for rotated logs
    """
    # Remove default handler
    logger.remove()

    # Use settings if not provided
    level = log_level or settings.log_level

    # Console handler with color
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        level=level,
        colorize=True,
    )

    # File handler with rotation
    if log_file is None:
        log_file = settings.logs_dir / "claudekite.log"

    logger.add(
        str(log_file),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
               "{name}:{function}:{line} | {message}",
        level=level,
        rotation=rotation,
        retention=retention,
        compression=compression,
        enqueue=True,  # Thread-safe
    )

    # Error-only file handler
    error_log = log_file.parent / "error.log"
    logger.add(
        str(error_log),
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | "
               "{name}:{function}:{line} | {message}\n{exception}",
        level="ERROR",
        rotation=rotation,
        retention=retention,
        compression=compression,
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )

    logger.info(f"Logger initialized with level: {level}")


def get_logger(name: str) -> logger:
    """
    Get a logger instance for a specific module.

    Args:
        name: Module name (usually __name__)

    Returns:
        Logger instance
    """
    return logger.bind(name=name)


# Initialize logger on import
setup_logger()
