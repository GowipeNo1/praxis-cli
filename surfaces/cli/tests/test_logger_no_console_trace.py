"""Unexpected-error tracebacks must NOT print to the terminal (they go to the
log file). Regression: an ERROR-level StreamHandler dumped every logger.exception
stack trace to the user's console."""
import logging
from surfaces.cli.core.logger import logger, setup_logger


def _has_stream_handler():
    return any(type(h) is logging.StreamHandler for h in logger.handlers)


def test_no_console_handler_by_default(monkeypatch):
    monkeypatch.delenv("PRAXIS_DEBUG", raising=False)
    logger.handlers.clear()
    setup_logger()
    assert not _has_stream_handler()


def test_console_handler_under_debug(monkeypatch):
    monkeypatch.setenv("PRAXIS_DEBUG", "1")
    logger.handlers.clear()
    setup_logger()
    assert _has_stream_handler()
    logger.handlers.clear()
