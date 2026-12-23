import pytest

from course_tracker.exceptions import DuplicateError, ValidationError
from course_tracker.services.course_service import CourseService


def test_duplicate_student_id_rejected():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова")

    with pytest.raises(DuplicateError):
        service.add_student("s001", "Другой Студент")


def test_multiple_attempts_best_and_average_score():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")

    sub1 = service.submit("s001", "lab_01", 60.0, "Попытка 1")
    sub2 = service.submit("s001", "lab_01", 90.0, "Попытка 2")

    assert sub1.attempt == 1
    assert sub2.attempt == 2
    assert service.students["s001"].best_score("lab_01") == pytest.approx(90.0)
    assert service.students["s001"].average_score == pytest.approx(75.0)


def test_missing_labs_report():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15")
    service.add_lab("lab_02", "Функции", 100, "2026-10-22")

    service.submit("s001", "lab_01", 85.0)

    assert service.report_missing() == {"s001": ["lab_02"]}


def test_submit_rejects_score_above_lab_max():
    service = CourseService()
    service.add_student("s001", "Анна Смирнова")
    service.add_lab("lab_01", "Базовые типы", 50, "2026-10-15")

    with pytest.raises(ValidationError):
        service.submit("s001", "lab_01", 55.0)