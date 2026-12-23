import pytest

from course_tracker.exceptions import ValidationError
from course_tracker.models.lab import Lab
from course_tracker.models.student import Student
from course_tracker.models.submission import Submission


def test_student_is_created():
    student = Student("s001", "Анна Смирнова")

    assert student.student_id == "s001"
    assert student.name == "Анна Смирнова"
    assert len(student) == 0


@pytest.mark.parametrize(
    ("student_id", "name"),
    [
        ("", "Анна Смирнова"),
        ("   ", "Анна Смирнова"),
        ("s001", ""),
        ("s001", "   "),
    ],
)
def test_student_rejects_empty_id_or_name(student_id: str, name: str):
    with pytest.raises(ValidationError):
        Student(student_id, name)


def test_lab_is_created_and_normalizes_tags():
    lab = Lab(
        lab_id="lab_01",
        title="Базовые типы",
        max_score=100,
        due_date="2026-10-15",
        tags=["Python", " types ", "python"],
    )

    assert lab.lab_id == "lab_01"
    assert lab.max_score == 100
    assert lab.tags == frozenset({"python", "types"})


def test_submission_rejects_out_of_range_score():
    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=101,
        )

    with pytest.raises(ValidationError):
        Submission(
            student_id="s001",
            laboratory_id="lab_01",
            attempt=1,
            score=-0.5,
        )