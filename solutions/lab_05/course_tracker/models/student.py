"""Модель студента курса."""

from collections.abc import Iterator

from ..exceptions import ValidationError

class Student:
    def __init__(self, student_id: str, name: str, is_active: bool = True, group: str = "") -> None:
        if not isinstance(student_id, str) or not student_id.strip():
            raise ValidationError("Идентификатор студента не может быть пустым")
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("Имя студента не может быть пустым")
        self.student_id = student_id.strip()
        self._submissions = []
        self.name = " ".join(name.split())
        self.is_active = bool(is_active)
        self.group = group.strip() if isinstance(group, str) else ""


    @property
    def submissions(self) -> tuple:
        """Возвращает кортеж работ студента (только для чтения)"""
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        """Вычисляет средний балл по всем работам студента"""
        if not self._submissions:
            return 0.0
        scores = [sub.score for sub in self._submissions]
        return sum(scores) / len(scores)

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> "Student":
        """Альтернативный конструктор, очищающий имя от лишних пробелов"""
        if not cls.is_valid_id(student_id):
            raise ValidationError("Идентификатор студента не может быть пустым")
        cleaned_name = " ".join(full_name.split())
        return cls(student_id=student_id, name=cleaned_name)

    @staticmethod
    def is_valid_id(student_id: str) -> bool:
        """Проверяет корректность идентификатора студента"""
        return isinstance(student_id, str) and bool(student_id.strip())

    def sorted_submissions(self, by_attempt: bool = True) -> list:
        """Возвращает отсортированный список работ без изменения внутреннего порядка"""
        if by_attempt:
            return sorted(self._submissions, key=lambda x: (x.attempt, x.score))
        return sorted(self._submissions, key=lambda x: (x.score, x.attempt))

    def add_submission(self, submission) -> None:
        """Добавляет работу в список студента"""
        if submission.student_id != self.student_id:
            raise ValidationError(
                f'Работа принадлежит студенту {submission.student_id} а не {self.student_id}'
            )
        self._submissions.append(submission)

    def best_score(self, laboratory_id: str) -> float:
        """Возвращает лучший балл по конкретной лабораторной работе"""
        scores = [sub.score for sub in self._submissions if sub.laboratory_id == laboratory_id]
        return max(scores) if scores else 0.0

    def __len__(self) -> int:
        """Количество работ студента"""
        return len(self._submissions)

    def __iter__(self):
        """Итератор по работам студента"""
        return iter(self._submissions)

    def __str__(self) -> str:
        """Строковое представление студента"""
        return (
            f"{self.name} ({self.student_id}) - попыток: {len(self)}, "
            f"средний балл: {self.average_score:.1f}"
                )

    def __repr__(self) -> str:
        """Однозначное отладочное преставление студента"""
        return f"Student(student_id={self.student_id!r}, name={self.name!r})"
