"""Импорт студентов и попыток из CSV и экспорт отчёта в CSV."""

from __future__ import annotations

import csv
from pathlib import Path

from ..exceptions import ValidationError
from ..services.course_service import CourseService
from ..storage.json_store import ImportReport


def import_students_csv(service: CourseService, path: str | Path) -> ImportReport:
    """Импортирует студентов из CSV, пропуская некорректные строки."""
    target = Path(path)
    report = ImportReport()
    if not target.exists():
        raise ValidationError(f"CSV-файл не найден: {target}")

    with target.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames or "student_id" not in reader.fieldnames or "name" not in reader.fieldnames:
            raise ValidationError("CSV студентов должен содержать колонки student_id и name")

        for line_no, row in enumerate(reader, start=2):
            student_id = (row.get("student_id") or "").strip()
            name = (row.get("name") or "").strip()
            group = (row.get("group") or "").strip()
            try:
                service.add_student(student_id=student_id, full_name=name, group=group)
                report.accepted += 1
            except Exception as exc:
                report.add_error(line_no, str(exc))

        return report


def import_submissions_csv(service: CourseService, path: str | Path) -> ImportReport:
    """Импортирует попытки сдачи из CSV, пропуская некорректные строки."""
    target = Path(path)
    report = ImportReport()
    if not target.exists():
        raise ValidationError(f"CSV-файл не найден: {target}")

    with target.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"student_id", "lab_id", "score"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValidationError(
                "CSV попыток должен содержать колонки student_id, lab_id, score"
            )

        for line_no, row in enumerate(reader, start=2):
            student_id = (row.get("student_id") or "").strip()
            lab_id = (row.get("lab_id") or "").strip()
            raw_score = (row.get("score") or "").strip()
            comment = (row.get("comment") or "").strip()
            try:
                score = float(raw_score)
                service.submit(
                    student_id=student_id,
                    lab_id=lab_id,
                    score=score,
                    comment=comment
                )
                report.accepted += 1
            except Exception as exc:
                report.add_error(line_no, str(exc))

    return report


def export_report_csv(service: CourseService, path: str | Path) -> Path:
    """Экспортирует сводный отчёт по студентам в CSV."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "student_id",
        "name",
        "attempts",
        "completed_labs",
        "total_labs",
        "best_score",
        "average_score",
        "missing_labs"
    ]
    missing = service.report_missing()

    with target.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for sid in sorted(service.students):
            rep = service.report_student(sid)
            writer.writerow(
                {
                    "student_id": rep["student_id"],
                    "name": rep["name"],
                    "attempts": rep["attempts"],
                    "completed_labs": rep["completed_labs"],
                    "total_labs": rep["total_labs"],
                    "best_score": f"{float(rep['best_score']):.2f}",
                    "average_score": f"{float(rep['average_score']):.2f}",
                    "missing_labs": ";".join(missing.get(sid, []))
                }
            )
    return target


