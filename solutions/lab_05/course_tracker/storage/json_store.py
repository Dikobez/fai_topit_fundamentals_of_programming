"""Сохранение состояния и экспорт отчётов в JSON."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..exceptions import ValidationError
from ..models.lab import Lab
from ..models.student import Student
from ..models.submission import Submission
from ..services.course_service import CourseService, SubmissionRecord

from ..models.events import (
    AttendanceEvent,
    CommentEvent,
    DeadlineEvent,
    SubmissionEvent,
)


@dataclass
class ImportReport:
    accepted: int = 0
    rejected: int = 0
    errors: list[str] = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = []

    def add_error(self, line_no: int, reason: str) -> None:
        self.rejected += 1
        self.errors.append(f"Строка {line_no}: {reason}")


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Атомарно записывает состояние сервиса в JSON-файл"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f"{path.suffix}.tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def _serialize_event(ev: object) -> dict[str, Any] | None:
    if isinstance(ev, SubmissionEvent):
        sub = ev.submission
        return {
            "type": "SubmissionEvent",
            "student_id": sub.student_id,
            "laboratory_id": sub.laboratory_id,
            "attempt": sub.attempt,
            "score": sub.score,
            "comment": sub.comment,
        }
    if isinstance(ev, AttendanceEvent):
        return {
            "type": "AttendanceEvent",
            "student_id": ev.student_id,
            "lesson_topic": ev.lesson_topic,
            "present": ev.present,
        }
    if isinstance(ev, CommentEvent):
        return {
            "type": "CommentEvent",
            "student_id": ev.student_id,
            "author": ev.author,
            "text": ev.text,
        }
    if isinstance(ev, DeadlineEvent):
        return {
            "type": "DeadlineEvent",
            "student_id": ev.student_id,
            "laboratory_id": ev.laboratory_id,
            "due_date": ev.due_date,
        }
    return None


def save_state(service: CourseService, path: str | Path) -> Path:
    """Сохраняет полное состояние сервиса в JSON-файл."""
    target = Path(path)
    payload: dict[str, Any] = {
        "students": [
            {
                "student_id": s.student_id,
                "name": s.name,
                "group": getattr(s, "group", ""),
                "is_active": getattr(s, "is_active", True)
            }
            for s in service.students.values()
        ],
        "labs": [
            {
                "lab_id": lab.lab_id,
                "title": lab.title,
                "max_score": lab.max_score,
                "due_date": lab.due_date,
                "description": lab.description,
                "tags": sorted(lab.tags)
            }
            for lab in service.labs.values()
        ],
        "records": [
            {
                "student_id": rec.submission.student_id,
                "laboratory_id": rec.submission.laboratory_id,
                "attempt": rec.submission.attempt,
                "score": rec.submission.score,
                "comment": rec.submission.comment,
                "status": rec.status
            }
            for rec in service.records
        ],
        "journal": [
            serialized
            for ev in service.journal
            if (serialized := _serialize_event(ev)) is not None
        ]
    }
    _write_json_atomic(target, payload)
    return target


def load_state(service: CourseService, path: str | Path) -> ImportReport:
    """Загружает состояние из JSON, не падая на отдельных битых записях."""
    target = Path(path)
    report = ImportReport()
    if not target.exists():
        raise ValidationError(f"Файл состояния не найден: {target}")

    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecoderError as exc:
        raise ValidationError(f"Некорректный JSON в {target}: {exc}") from exc

    service.students.clear()
    service.labs.clear()
    service.records.clear()
    service.journal._events.clear()

    for idx, item in enumerate(data.get("students", []), start=1):
        try:
            student = Student.from_full_name(
                str(item.get("student_id", "")),
                str(item.get("name", ""))
            )
            group = str(item.get("group", "")).strip()
            if group:
                setattr(student, "group", group)
            setattr(student, "is_active", bool(item.get("is_active", True)))
            service.students[student.student_id] = student
            report.accepted += 1
        except Exception as exc:
            report.add_error(idx, f"студент: {exc}")

    for idx, item in enumerate(data.get("labs", []), start=1):
        try:
            lab = Lab(
                lab_id=str(item.get("lab_id", "")),
                title=str(item.get("title", "")),
                max_score=float(item.get("max_score", 0)),
                due_date=str(item.get("due_date", "")),
                description=str(item.get("description", "")),
                tags=Lab._normalize_tags(item.get("tags", [])),
            )
            service.labs[lab.lab_id] = lab
            report.accepted += 1
        except Exception as exc:
            report.add_error(idx, f"работа: {exc}")

    for idx, item in enumerate(data.get("records", []), start=1):
        try:
            sid = str(item.get("student_id", ""))
            if sid not in service.students:
                raise ValidationError(f"неизвестный студент '{sid}'")
            sub = Submission(
                student_id=sid,
                laboratory_id=str(item.get("laboratory_id", "")),
                attempt=int(item.get("attempt", 0)),
                score=float(item.get("score", -1)),
                comment=str(item.get("comment", "")),
            )
            status = str(item.get("status", "pending"))
            if status not in {"pending", "accepted", "rejected"}:
                raise ValidationError(f"недопустимый статус '{status}'")
            service.students[sid].add_submission(sub)
            service.records.append(SubmissionRecord(submission=sub, status=status))
            report.accepted += 1
        except Exception as exp:
            report.add_error(idx, f"попытка: {exp}")

    for idx, item in enumerate(data.get("journal", []), start=1):
        try:
            ev_type = item.get("type")
            if ev_type == "SubmissionEvent":
                sub = Submission(
                    student_id=str(item["student_id"]),
                    laboratory_id=str(item["laboratory_id"]),
                    attempt=int(item["attempt"]),
                    score=float(item["score"]),
                    comment=str(item.get("comment", "")),
                )
                service.journal.add_event(SubmissionEvent(submission=sub))
            elif ev_type == "AttendanceEvent":
                service.journal.add_event(
                    AttendanceEvent(
                        _student_id=str(item["student_id"]),
                        lesson_topic=str(item["lesson_topic"]),
                        present=bool(item.get("present", True)),
                    )
                )
            elif ev_type == "CommentEvent":
                service.journal.add_event(
                    CommentEvent(
                        _student_id=str(item["student_id"]),
                        author=str(item["author"]),
                        text=str(item["text"]),
                    )
                )
            elif ev_type == "DeadlineEvent":
                service.journal.add_event(
                    DeadlineEvent(
                        _student_id=str(item["student_id"]),
                        laboratory_id=str(item["laboratory_id"]),
                        due_date=str(item["due_date"]),
                    )
                )
            else:
                raise ValidationError(f"неизвестный тип события '{ev_type}'")
            report.accepted += 1
        except Exception as exc:
            report.add_error(idx, f"событие: {exc}")

    return report


def export_report_json(service: CourseService, path: str | Path) -> Path:
    """Экспортирует сводный отчёт по студентам, долгам и рейтингу в JSON."""
    target = Path(path)
    missing = service.report_missing()
    payload = {
        "students": [service.report_student(sid) for sid in sorted(service.students)],
        "missing_labs": missing,
        "top_students": [
            {"student_id": sid, "average_score": avg}
            for sid, avg in service.top_students(limit=max(1, len(service.students) or 1))
        ]
    }
    _write_json_atomic(target, payload)
    return target
