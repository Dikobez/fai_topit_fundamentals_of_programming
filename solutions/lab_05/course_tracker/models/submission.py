"""Модель попытки сдачи лабораторной работы"""

from dataclasses import dataclass

from ..exceptions import ValidationError


@dataclass()
class Submission:
    """Одна сданная лабораторная работа"""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.student_id, str) or not self.student_id.strip():
            raise ValidationError("Идентификатор студента не может быть пустым")
        if not isinstance(self.laboratory_id, str) or not self.laboratory_id.strip():
            raise ValidationError("Идентификатор работы не может быть пустым")
        if self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть положительным")
        if not (0 <= self.score <= 100):
            raise ValidationError("Результат должен находиться в диапазоне от 0 до 100")
