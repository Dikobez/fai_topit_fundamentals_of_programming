"""Журнал событий курса, рендеринг шкалы и ленивые представления."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import overload

from ..exceptions import ValidationError
from ..models.events import CourseEvent, SubmissionEvent


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события"""
    return "\n".join(event.describe() for event in events)


class CourseJournal:
    """Журнал событий учебного курса с поддержкой протоколов последовательности"""

    def __init__(self, events: Iterable[CourseEvent] | None = None) -> None:
        """Инициализирует журнал пустым или на основе переданных событий"""
        self._events: list[CourseEvent] = []
        if events is not None:
            for event in events:
                self.add_event(event)

    def add_event(self, event: CourseEvent) -> None:
        """Добавляет событие в журнал с проверкой типа"""
        if not isinstance(event, CourseEvent):
            raise ValidationError(
                f"Ожидался объект CourseEvent, получен: {type(event).__name__}"
            )
        self._events.append(event)

    def __len__(self) -> int:
        """Возвращает общее количество событий в журнале"""
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        """Возвращает итератор по событиям в порядке их добавления"""
        return iter(self._events)

    @overload
    def __getitem__(self, index: int) -> CourseEvent:
        ...

    @overload
    def __getitem__(self, index: slice) -> CourseJournal:
        ...

    def __getitem__(self, index: int | slice) -> CourseEvent | "CourseJournal":
        """Поддерживает получение события по индексу и создание нового журнала по срезу"""
        if isinstance(index, slice):
            return CourseJournal(self._events[index])
        return self._events[index]

    def __str__(self) -> str:
        """Возвращает читаемое краткое описание журнала"""
        return f'Журнал курса (событий: {len(self._events)})'

    def __repr__(self) -> str:
        """Возвращает отладочное представление журнала"""
        return f'CourseJournal(events_count={len(self._events)})'

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Лениво возвращает события, относящиеся к указанному студенту"""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type[CourseEvent]) -> Iterator[CourseEvent]:
        """Лениво возвращает события указанного класса (или его наследников)"""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict[str, int]:
        """Возвращает сводку количества событий по каждому типу без раскрытия списка"""
        counts: dict[str, int] = {}
        for event in self._events:
            name = type(event).__name__
            counts[name] = counts.get(name, 0) + 1
        return counts


class ScoreView:
    """Ленивое представление оценок из событий сдачи работ"""

    def __init__(self, events: Iterable[CourseEvent]) -> None:
        """Сохраняет ссылку на итерируемый источник событий"""
        self._events = events

    def __iter__(self) -> Iterator[float]:
        """Создает новый генератор оценок при каждом запуске итерации"""
        for event in self._events:
            if isinstance(event, SubmissionEvent):
                yield event.submission.score


# Практическое расширение
class FilteredJournalView:
    """Ленивое многоразовое представление журнала, отфильтрованное по предикату"""

    def __init__(self, events: Iterable[CourseEvent], predicate: Callable[[CourseEvent], bool]) -> None:
        """Сохраняет источник событий и функцию-предикат для фильтрации"""
        self._events = events
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        """Возвращает новый генератор подходящих событий при каждом обходе"""
        for event in self._events:
            if self._predicate(event):
                yield event
