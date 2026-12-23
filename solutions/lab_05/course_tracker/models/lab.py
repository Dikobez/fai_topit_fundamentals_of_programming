"""Модель лабораторной работы."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from ..exceptions import ValidationError


@dataclass
class Lab:
    """Лабораторная работа учебного курса"""

    lab_id: str
    title: str
    max_score: float
    due_date: str
    description: str = ""
    tags: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        """Проверяет и нормализует инварианты лабораторной работы"""
        if not isinstance(self.lab_id, str) or not self.lab_id.strip():
            raise ValidationError("Идентификатор лабораторной работы не может быть пустым")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValidationError("Название лабораторной работы не может быть пустым")
        if self.max_score <= 0:
            raise ValidationError("Максимальный результат должен быть положительным")
        if not isinstance(self.due_date, str) or not self.due_date.strip():
            raise ValidationError("Дата окончания приёма не может быть пустой")

        self.lab_id = self.lab_id.strip()
        self.title = self.title.strip()
        self.due_date = self.due_date.strip()
        self.description = self.description.strip()
        self.tags = self._normalize_tags(self.tags)

    @staticmethod
    def _normalize_tags(tags: Iterable[str] | None) -> frozenset[str]:
        """Очищает теги от пробелов, отбрасывает пустые строки и убирает дубли."""
        if tags is None:
            return frozenset()
        normalized = {
            tag.strip().lower()
            for tag in tags
            if isinstance(tag, str) and tag.strip()
        }
        return frozenset(normalized)
