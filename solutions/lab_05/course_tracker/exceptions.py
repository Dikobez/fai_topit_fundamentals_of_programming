"""Доменные исключения приложения CourseTracker."""


class CourseTrackerError(Exception):
    """Базовое исключение предметной области CourseTracker."""


class ValidationError(CourseTrackerError):
    """Нарушение инварианта или некорректные входные данные."""


class NotFoundError(CourseTrackerError):
    """Запрошенная сущность (студент, работа, попытка, снимок) не найдена."""


class DuplicateError(CourseTrackerError):
    """Попытка создать сущность с уже существующим идентификатором."""