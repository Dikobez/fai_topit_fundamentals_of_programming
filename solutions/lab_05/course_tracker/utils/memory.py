"""Инструменты анализа памяти и профилирования для команды memory."""

from __future__ import annotations

import sys
import tracemalloc
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..services.course_service import CourseService


@dataclass
class MemorySnapshot:
    """Сводка состояния объектов и памяти процесса."""

    students_count: int
    labs_count: int
    submissions_count: int
    events_count: int
    collections_bytes: dict[str, int]
    current_bytes: int
    peak_bytes: int


@dataclass
class PipelineComparison:
    """Сравнение пиковой памяти спискового и ленивого подходов."""

    sample_size: int
    list_peak_bytes: int
    generator_peak_bytes: int
    list_checksum: float
    generator_checksum: float


def ensure_tracemalloc_started() -> None:
    """Запускает tracemalloc, если он ещё не активен."""
    if not tracemalloc.is_tracing():
        tracemalloc.start()


def collect_memory_snapshot(service: CourseService) -> MemorySnapshot:
    """Собирает счётчики сущностей, размеры коллекций и метрики tracemalloc."""
    ensure_tracemalloc_started()
    current, peak = tracemalloc.get_tracemalloc_memory()

    collections_bytes = {
        "students": sys.getsizeof(service.students),
        "labs": sys.getsizeof(service.labs),
        "records": sys.getsizeof(service.records),
        "journal_events": sys.getsizeof(service.journal._events),
        "undo_stack": sys.getsizeof(service._undo_stack),
        "snapshots": sys.getsizeof(service._snapshots)
    }

    return MemorySnapshot(
        students_count=len(service.students),
        labs_count=len(service.labs),
        submissions_count=len(service.records),
        events_count=len(service.journal),
        collections_bytes=collections_bytes,
        current_bytes=current,
        peak_bytes=peak
    )


def compare_list_vs_generator(sample_size: int = 100_000) -> PipelineComparison:
    """Сравнивает пиковую память спискового конвейера и генератора."""
    ensure_tracemalloc_started()

    tracemalloc.stop()
    tracemalloc.start()
    list_stage_1 = [float(i % 101) for i in range(sample_size)]
    list_stage_2 = [x * 1.0 for x in list_stage_1]
    list_stage_3 = [x for x in list_stage_2 if x >= 50.0]
    list_checksum = sum(list_stage_3)
    _, list_peak = tracemalloc.get_traced_memory()
    del list_stage_1, list_stage_2, list_stage_3

    tracemalloc.stop()
    tracemalloc.start()
    gen_stage_1 = (float(i % 101) for i in range(sample_size))
    gen_stage_2 = (x * 1.0 for x in gen_stage_1)
    gen_stage_3 = (x for x in gen_stage_2 if x >= 50.0)
    gen_checksum = sum(gen_stage_3)
    _, gen_peak = tracemalloc.get_traced_memory()

    return PipelineComparison(
        sample_size=sample_size,
        list_peak_bytes=list_peak,
        generator_peak_bytes=gen_peak,
        list_checksum=list_checksum,
        generator_checksum=gen_checksum
    )


def format_bytes(num_bytes: int) -> str:
    """Форматирует размер в байтах в читаемый вид."""
    if num_bytes < 1024:
        return f"{num_bytes} Б"
    kib = num_bytes / 1024
    if kib < 1024:
        return f"{kib:.1f} КБ"
    return f"{kib / 1024:.2f} МБ"