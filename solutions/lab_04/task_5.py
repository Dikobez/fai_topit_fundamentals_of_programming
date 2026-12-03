from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Callable
from dataclasses import dataclass, field
from datetime import datetime

from task_4 import Course, Student, Submission


@dataclass(kw_only=True)
class CourseEvent(ABC):
    """Абстрактное базовое событие учебного курса"""
    created_at: datetime = field(default_factory=datetime.now)

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Возвращает идентификатор студента, связанного с событием"""

    @abstractmethod
    def describe(self) -> str:
        """Возвращает описание события"""


@dataclass
class SubmissionEvent(CourseEvent):
    """Событие сдачи лабораторной работы"""
    submission: Submission

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента из объекта сдачи"""
        return self.submission.student_id

    def describe(self) -> str:
        """Формирует описание попытки сдачи работы"""
        return (f'[{self.created_at:%Y-%m-%d %H:%M}]'
                f' Студент {self.submission.student_id} сдал {self.submission.laboratory_id}'
                f' (попытка {self.submission.attempt}): {self.submission.score} баллов')


@dataclass
class AttendanceEvent(CourseEvent):
    """Событие посещения занятия"""
    _student_id: str
    lesson_topic: str
    present: bool = True

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента"""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание присутствия или отсутствия на занятии"""
        status = "присутствовал на занятии" if self.present else "пропустил занятие"
        return (f"[{self.created_at:%Y-%m-%d %H:%M}] Студент {self._student_id}"
                f" {status} «{self.lesson_topic}»")


@dataclass
class CommentEvent(CourseEvent):
    """Событие текстовой обратной связи"""

    _student_id: str
    author: str
    text: str

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента"""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание комментария преподавателя или ассистента"""
        return (f'[{self.created_at:%Y-%m-%d %H:%M}]'
                f'Комментарий для {self._student_id} '
                f'{self.author}: «{self.text}»')


# Практическое расширение
@dataclass
class DeadlineEvent(CourseEvent):
    """Событие приближения дедлайна по работе"""

    _student_id: str
    laboratory_id: str
    due_date: str

    @property
    def student_id(self) -> str:
        """Возвращает идентификатор студента"""
        return self._student_id

    def describe(self) -> str:
        """Формирует описание уведомления о дедлайне"""
        return (f"[{self.created_at:%Y-%m-%d %H:%M}] "
                f"Напоминание для {self._student_id}: дедлайн по {self.laboratory_id} - {self.due_date}")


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
            raise TypeError("В журнал можно добавлять только объекты CourseEvent")
        self._events.append(event)

    def __len__(self) -> int:
        """Возвращает общее количество событий в журнале"""
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        """Возвращает итератор по событиям в порядке их добавления"""
        return iter(self._events)

    def __getitem__(self, index: int | slice) -> CourseEvent | "CourseJournal":
        """Поддерживает получение события по индексу и создание нового журнала по срезу"""
        if isinstance(index, slice):
            return CourseJournal(self._events[index])
        return self._events[index]

    def __str__(self) -> str:
        """Возвращает краткое описание журнала"""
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
        counts = {}
        for e in self._events:
            name = type(e).__name__
            counts[name] = counts.get(name, 0) + 1
        return counts


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события"""
    return "\n".join(event.describe() for event in events)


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
        self._journal = events
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        """Возвращает новый генератор подходящих событий при каждом обходе"""
        for event in self._journal:
            if self._predicate(event):
                yield event


if __name__ == "__main__":
    # Инициализация курса, студентов
    course = Course()
    s1 = Student("S001", "Иван Иванов")
    s2 = Student.from_full_name("S002", "Петр Петров")
    s3 = Student.from_full_name("S003", "Анна Смирнова")

    for student in (s1, s2, s3):
        course.add_student(student)

    # Две попытки по одной работе lab_01 для S001 + работы других студентов
    sub1 = Submission("S001", "lab_01", 1, 68.0, "Доработать")
    sub2 = Submission("S001", "lab_01", 2, 92.5, "Исправлено")
    sub3 = Submission("S002", "lab_01", 1, 85.0)
    sub4 = Submission("S003", "lab_02", 1, 96.0)

    for sub in (sub1, sub2, sub3, sub4):
        course.submit(sub)

    # Создание журнала и добавление событий разных типов
    journal = CourseJournal()
    events_to_add = [
        AttendanceEvent("S001", "Протокол итерации", present=True),
        AttendanceEvent("S002", "Протокол итерации", present=False),
        AttendanceEvent("S003", "Протокол итерации", present=True),
        DeadlineEvent("S001", "lab_01", "2026-10-15"),
        SubmissionEvent(sub1),
        CommentEvent("S001", "Преподаватель", "Обратите внимание на StopIteration"),
        SubmissionEvent(sub2),
        SubmissionEvent(sub3),
        AttendanceEvent("S002", "Генераторы и конвейеры", present=True),
        SubmissionEvent(sub4),
        CommentEvent("S003", "Ассистент", "Хорошая реализация ленивого фильтра")
    ]
    for ev in events_to_add:
        journal.add_event(ev)

    # Проверка протоколов контейнера, срезов и сводки
    print("--- Общая информация о журнале ---")
    print("str:", str(journal))
    print("repr:", repr(journal))
    print("Всего событий (len):", len(journal))
    print("Сводка по типам (summary):", journal.summary())

    sliced_journal = journal[1:4]
    print("\n--- Срез журнала journal[1:4] ---")
    print(f"Тип среза: {type(sliced_journal).__name__}, длина: {len(sliced_journal)}")
    print(render_timeline(sliced_journal))

    # Полная временная шкала и фильтрация генераторами
    print("\n--- Полная временная шкала ---")
    print(render_timeline(journal))

    print("\n--- События студента S001 ---")
    print(render_timeline(journal.events_for_student("S001")))

    print("\n--- Только события посещаемости ---")
    attendance_events = list(journal.events_by_type(AttendanceEvent))
    print(f"Найдено записей о посещаемости: {len(attendance_events)}")

    # Работа с ScoreView и проверка повторного обхода
    print("\n--- Статистика оценок через ScoreView ---")
    scores = ScoreView(journal)
    scores_list = list(scores)  # Первый проход
    print("Все оценки:", scores_list)
    # Второй и третий проходы по тому же объекту scores
    avg_score = sum(scores) / len(scores_list) if scores_list else 0.0
    print(f"Средний балл: {avg_score:.2f}, Максимальный балл: {max(scores)}")

    # Практическое расширение: FilteredJournalView (именованная функция + lambda)
    print("\n--- Фильтрация пропусков занятий (именованная функция) ---")


    def is_absence(event: CourseEvent) -> bool:
        return isinstance(event, AttendanceEvent) and not event.present


    absences_view = FilteredJournalView(journal, is_absence)
    print("Проход 1:", [e.student_id for e in absences_view])
    print("Проход 2 (повторный):", render_timeline(absences_view))

    print("\n--- Фильтрация событий S003 (lambda) ---")
    s003_view = FilteredJournalView(journal, lambda e: e.student_id == "S003")
    print(render_timeline(s003_view))
