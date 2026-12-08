"""Shared by the commands"""

import logging
from contextlib import contextmanager

# Shown during 0.2.x
FORMAT_NOTE = (
    "Note: probability and class rasters differ from those of point-eo 0.1.x, "
    "see changelog.md"
)


@contextmanager
def log_to_stderr(verbose: int = 1):
    """Shows the log messages of the library while a command runs"""
    logger = logging.getLogger("point_eo")
    handler = logging.StreamHandler()
    level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO if verbose else logging.WARNING)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
