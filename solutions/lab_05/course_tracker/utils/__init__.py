"""Инженерные утилиты CourseTracker."""

from ..utils.decorators import audit_operation
from ..utils.logging_setup import setup_logging
from ..utils.memory import (
    MemorySnapshot,
    PipelineComparison,
    collect_memory_snapshot,
    compare_list_vs_generator,
    ensure_tracemalloc_started,
    format_bytes,
)

__all__ = [
    "MemorySnapshot",
    "PipelineComparison",
    "audit_operation",
    "collect_memory_snapshot",
    "compare_list_vs_generator",
    "ensure_tracemalloc_started",
    "format_bytes",
    "setup_logging",
]