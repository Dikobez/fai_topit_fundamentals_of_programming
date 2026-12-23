"""Модели событий учебного курса."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models.submission import Submission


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
        return (f'[{self.created_at:%Y-%m-%d %H:%M}] '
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
