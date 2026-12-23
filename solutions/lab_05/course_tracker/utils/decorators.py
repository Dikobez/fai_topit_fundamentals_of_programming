"""Декораторы для аудита, логирования и замера выполнения операций."""

from __future__ import annotations

import functools
import logging
import time
from collections.abc import Callable
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def audit_operation(
    operation_name: str | None = None,
    logger_name: str = "course_tracker",
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Логирует старт, длительность и ошибки сервисной или CLI-операции."""
    logger = logging.getLogger(logger_name)

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        label = operation_name or func.__qualname__

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            started = time.perf_counter()
            logger.info("START %s", label)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.error("FAIL %s (%.2f ms): %s", label, elapsed_ms, exc)
                raise
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info("OK %s (%.2f ms)", label, elapsed_ms)
            return result

        return wrapper

    return decorator