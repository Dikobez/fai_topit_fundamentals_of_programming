"""Прикладной сервис управления курсом CourseTracker."""

from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass

from ..exceptions import DuplicateError, NotFoundError, ValidationError
from ..models.events import (
    AttendanceEvent,
    CommentEvent,
    DeadlineEvent,
    SubmissionEvent,
)
from ..models.journal import CourseJournal
from ..models.lab import Lab
from ..models.student import Student
from ..models.submission import Submission


@dataclass
class SubmissionRecord:
    """Обёртка над попыткой сдачи с учётом статуса проверки."""

    submission: Submission
    status: str = "pending"  # pending | accepted | rejected


class CourseService:
    """Координирует студентов, лабораторные работы, попытки, отчёты и откат."""

    def __init__(self) -> None:
        self.students: dict[str, Student] = {}
        self.labs: dict[str, Lab] = {}
        self.records: list[SubmissionRecord] = []
        self.journal = CourseJournal()
        self._snapshots: dict[str, dict[str, object]] = {}
        self._undo_stack: list[dict[str, object]] = []

        # --- Снимки и откат при ошибках ---

    def _capture_state(self) -> dict[str, object]:
        return {
            "students": deepcopy(self.students),
            "labs": deepcopy(self.labs),
            "records": deepcopy(self.records),
            "journal": deepcopy(self.journal)
        }

    def _restore_state(self, state: dict[str, object]) -> None:
        self.students = state["students"]
        self.labs = state["labs"]
        self.records = state["records"]
        self.journal = state["journal"]

    def create_snapshot(self, name: str) -> None:
        """Сохраняет именованный снимок состояния."""
        if not name.strip():
            raise ValidationError("Имя снимка не может быть пустым")
        self._snapshots[name.strip()] = self._capture_state()

    def restore_snapshot(self, name: str) -> None:
        """Восстанавливает состояние из именованного снимка."""
        key = name.strip()
        if key not in self._snapshots:
            raise NotFoundError(f"Снимок '{key}' не найден")
        self._restore_state(deepcopy(self._snapshots[key]))

    def undo(self) -> bool:
        """Откатывает последнее мутирующее действие."""
        if not self._undo_stack:
            return False
        self._restore_state(self._undo_stack.pop())
        return True

    def _run_atomic(self, action) -> object:
        """Выполняет действие с сохранением точки отката и откатом при ошибке."""
        backup = self._capture_state()
        try:
            result = action()
        except Exception:
            self._restore_state(backup)
            raise
        self._undo_stack.append(backup)
        return result

    # --- Регистрация и поиск ---

    def add_student(self, student_id: str, full_name: str, group: str = "") -> Student:
        """Регистрирует нового студента."""

        def _op() -> Student:
            if student_id in self.students:
                raise DuplicateError(f"Студент '{student_id}' уже существует")
            student = Student.from_full_name(student_id, full_name)
            if group:
                setattr(student, "group", group.strip())
            self.students[student.student_id] = student
            return student

        return self._run_atomic(_op)

    def add_lab(self,
                lab_id: str,
                title: str,
                max_score: float,
                due_date: str,
                description: str = "",
                tags: Iterable | None = None,
                ) -> Lab:
        """Добавляет лабораторную работу."""

        def _op() -> Lab:
            if lab_id in self.labs:
                raise DuplicateError(f"Работа '{lab_id}' уже существует")
            lab = Lab(
                lab_id=lab_id,
                title=title,
                max_score=max_score,
                due_date=due_date,
                description=description,
                tags=Lab._normalize_tags(tags),
            )
            self.labs[lab.lab_id] = lab
            return lab

        return self._run_atomic(_op)

    def find_students(self, query: str) -> list[Student]:
        """Ищет студентов по ID, имени или группе."""
        needle = query.strip().lower()
        return [
            s for s in self.students.values()
            if needle in s.student_id.lower()
               or needle in s.name.lower()
               or needle in str(getattr(s, "group", "")).lower()
        ]

    def find_labs(self, tag: str | None = None, query: str | None = None) -> list[Lab]:
        """Ищет лабораторные работы по тегу и/или подстроке."""
        result = list(self.labs.values())
        if tag:
            t = tag.strip().lower()
            result = [lab for lab in result if t in lab.tags]
        if query:
            q = query.strip().lower()
            result = [
                lab for lab in result
                if q in lab.lab_id.lower()
                   or q in lab.title.lower()
            ]

        return result

    def submit(
            self,
            student_id: str,
            lab_id: str,
            score: float,
            comment: str = "",
    ) -> Submission:
        """Создаёт попытку сдачи с автоназначением номера и пишет событие в журнал."""

        def _op() -> Submission:
            if student_id not in self.students:
                raise NotFoundError(f"Студент '{student_id}' не найден")
            if lab_id not in self.labs:
                raise NotFoundError(f"Работа '{lab_id}' не найдена")

            lab = self.labs[lab_id]
            if not (0 <= score <= lab.max_score):
                raise ValidationError(f"Балл {score} выходит за пределы [0; {lab.max_score}]")

            student = self.students[student_id]
            existing_attempt = [
                r.submission.attempt
                for r in self.records
                if r.submission.student_id == student_id
                   and r.submission.laboratory_id == lab_id
            ]
            next_attempt = max(existing_attempt, default=0) + 1

            submission = Submission(
                student_id=student_id,
                laboratory_id=lab_id,
                attempt=next_attempt,
                score=score,
                comment=comment,
            )

            student.add_submission(submission)
            self.records.append(SubmissionRecord(submission=submission))
            self.journal.add_event(SubmissionEvent(submission=submission))
            return submission

        return self._run_atomic(_op)

    def set_submission_status(self,
                              student_id: str,
                              lab_id: str,
                              attempt: int,
                              status: str,
                              ) -> SubmissionRecord:
        """Обновляет статус попытки (accepted / rejected / pending)."""
        if status not in {"pending", "accepted", "rejected"}:
            raise ValidationError(f"Недопустимый статус: {status}")

        for record in self.records:
            sub = record.submission
            if (sub.student_id == student_id
                    and sub.laboratory_id == lab_id
                    and sub.attempt == attempt
            ):
                record.status = status
                return record

        raise NotFoundError(f"Попытка №{attempt} для {student_id} по {lab_id} не найдена")

    def record_attendance(self, student_id: str, topic: str, present: bool = True) -> None:
        """Добавление события присутствия на занятии."""
        if student_id not in self.students:
            raise NotFoundError(f"Студент '{student_id}' не найден")
        self.journal.add_event(AttendanceEvent(_student_id=student_id, lesson_topic=topic, present=present))

    def add_comment(self, student_id: str, author: str, text: str) -> None:
        """Добавление события комментария."""
        if student_id not in self.students:
            raise NotFoundError(f"Студент '{student_id}' не найден")
        self.journal.add_event(CommentEvent(_student_id=student_id, author=author, text=text))

    def add_deadline_reminder(self, student_id: str, lab_id: str, due_date: str) -> None:
        """Добавление события дедлайна."""
        if student_id not in self.students:
            raise NotFoundError(f"Студент '{student_id}' не найден")
        self.journal.add_event(DeadlineEvent(_student_id=student_id, laboratory_id=lab_id, due_date=due_date))

    # --- Отчёты и рейтинг ---

    def report_student(self, student_id: str) -> dict[str, object]:
        """Отчет об одном студенте."""
        if student_id not in self.students:
            raise NotFoundError(f"Студент '{student_id}' не найден")
        student = self.students[student_id]
        completed_labs = {sub.laboratory_id for sub in student.submissions}
        best_scores = [student.best_score(lab_id) for lab_id in completed_labs]
        best_overall = max(best_scores, default=0.0)
        return {
            "student_id": student.student_id,
            "name": student.name,
            "attempts": len(student),
            "completed_labs": len(completed_labs),
            "total_labs": len(self.labs),
            "best_score": best_overall,
            "average_score": student.average_score,
        }

    def report_missing(self) -> dict[str, list[str]]:

        all_lab_ids = set(self.labs.keys())
        missing: dict[str, list[str]] = {}
        for sid, student in self.students.items():
            done = {sub.laboratory_id for sub in student.submissions}
            missing[sid] = sorted(all_lab_ids - done)
        return missing

    def top_students(self, limit: int = 5) -> list[tuple[str, float]]:
        """Рейтинг студентов по среднему баллу (с сохранением всех лидеров при равенстве)."""
        if limit <= 0:
            raise ValidationError("Параметр top должен быть положительным")
        ranked = sorted(
            ((s.student_id, s.average_score) for s in self.students.values()),
            key=lambda item: (-item[1], item[0]),
        )
        if len(ranked) <= limit:
            return ranked
        cutoff = ranked[limit - 1][1]
        return [item for item in ranked if item[1] >= cutoff]

    def list_students(self, sort_by: str = "id") -> list[Student]:
        """Возвращает список студентов, отсортированный по id, name или group."""
        students = list(self.students.values())
        key = sort_by.lower()
        if key == "name":
            return sorted(students, key=lambda s: (s.name.lower(), s.student_id))
        if key == "group":
            return sorted(students, key=lambda s: (str(getattr(s, "group", "")).lower(), s.student_id))
        return sorted(students, key=lambda s: s.student_id)

    def get_student(self, student_id: str) -> Student:
        if student_id not in self.students:
            raise NotFoundError(f"Студент '{student_id}' не найден")
        return self.students[student_id]

    def set_student_active(self, student_id: str, active: bool) -> Student:
        """Активирует или деактивирует студента, сохраняя его в истории."""

        def _op() -> Student:
            student = self.get_student(student_id)
            setattr(student, "is_active", active)
            return student

        return self._run_atomic(_op)  # type: ignore[return-value]

    def search_students(self, query: str) -> list[Student]:
        """Регистронезависимый поиск по ID, имени и группе."""
        needle = query.strip().lower()
        return [
            s for s in self.students.values()
            if needle in s.student_id.lower()
               or needle in s.name.lower()
               or needle in str(getattr(s, "group", "")).lower()
        ]

    def list_labs(self) -> list[Lab]:
        return sorted(self.labs.values(), key=lambda lab: lab.lab_id)

    def get_lab(self, lab_id: str) -> Lab:
        if lab_id not in self.labs:
            raise NotFoundError(f"Работа '{lab_id}' не найдена")
        return self.labs[lab_id]

    def search_labs(self, query: str) -> list[Lab]:
        """Поиск по названию, описанию и тегам (без учёта регистра)."""
        needle = query.strip().lower()
        return [
            lab for lab in self.labs.values()
            if needle in lab.title.lower()
               or needle in lab.description.lower()
               or any(needle in tag for tag in lab.tags)
        ]

    def report_group(self, group: str | None = None) -> dict[str, object]:
        """Групповая статистика и гистограмма баллов (0-59, 60-74, 75-89, 90-100)."""
        students = list(self.students.values())
        if group is not None:
            needle = group.strip().lower()
            students = [s for s in students if str(getattr(s, "group", "")).lower() == needle]

        histogram = {
            "0-59": 0,
            "60-74": 0,
            "75-89": 0,
            "90-100": 0,
        }
        scores: list[float] = []
        for student in students:
            avg = student.average_score
            scores.append(avg)
            if avg < 60:
                histogram["0-59"] += 1
            elif avg < 75:
                histogram["60-74"] += 1
            elif avg < 90:
                histogram["75-89"] += 1
            else:
                histogram["90-100"] += 1

        average_score = (sum(scores) / len(scores)) if scores else 0.0
        return {
            "group": group,
            "students_count": len(students),
            "average_score": average_score,
            "histogram": histogram,
        }

    def report_lab(self, lab_id: str) -> dict[str, object]:
        """Статистика по конкретной лабораторной работе."""
        lab = self.get_lab(lab_id)
        lab_scores = [
            rec.submission.score
            for rec in self.records
            if rec.submission.laboratory_id == lab_id
        ]
        attempts_count = len(lab_scores)
        average_score = (sum(lab_scores) / attempts_count) if attempts_count else 0.0
        best_score = max(lab_scores) if lab_scores else 0.0
        return {
            "lab_id": lab.lab_id,
            "attempts_count": attempts_count,
            "average_score": average_score,
            "best_score": best_score,
        }
