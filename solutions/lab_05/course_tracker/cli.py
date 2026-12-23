"""Консольный интерфейс приложения CourseTracker."""

from __future__ import annotations

import shlex
from pathlib import Path

from .exceptions import CourseTrackerError
from .models.journal import FilteredJournalView, render_timeline
from .services.course_service import CourseService
from .storage import (
    export_report_csv,
    export_report_json,
    import_students_csv,
    import_submissions_csv,
    load_state,
    save_state,
)
from .utils import (
    audit_operation,
    collect_memory_snapshot,
    compare_list_vs_generator,
    ensure_tracemalloc_started,
    format_bytes,
    setup_logging,
)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_STATE_PATH = PACKAGE_DIR / "data" / "state.json"

HELP_TEXT = """Доступные команды:
  help                                                  Показать справку и примеры
  exit                                                  Сохранить состояние и выйти

  student add <id> "<ФИО>" [группа]                     Зарегистрировать студента
  student list [--sort id|name|group]                   Список студентов с сортировкой
  student show <id>                                     Подробная карточка студента
  student deactivate <id>                               Деактивировать студента (история сохраняется)
  student activate <id>                                 Активировать студента
  student search <запрос>                               Поиск по ID, ФИО и группе (без регистра)

  lab add <id> "<название>" <max_score> <due_date> [tags] Создать лабораторную работу
  lab list                                              Список лабораторных работ
  lab show <id>                                         Подробная карточка работы
  lab search <запрос>                                   Поиск по названию, описанию и тегам

  submit <student_id> <lab_id> <score> ["комментарий"]  Зарегистрировать попытку сдачи
  submission accept <student_id> <lab_id> <attempt>     Принять попытку
  submission reject <student_id> <lab_id> <attempt> ["причина"] Отклонить попытку
  history [student <id> | type <EventClass> | <id>]     Журнал событий и попыток

  report student <id>                                   Отчёт по студенту
  report group [группа]                                 Групповая статистика и гистограмма
  report lab <lab_id>                                   Статистика по лабораторной работе
  report missing                                        Список несданных работ по студентам
  top [limit]                                           Рейтинг студентов (по умолчанию 5)

  import students <path.csv>                            Импорт студентов из CSV
  import submissions <path.csv>                         Импорт попыток из CSV
  export json <path.json>                               Экспорт отчёта в JSON
  export csv <path.csv>                                 Экспорт отчёта в CSV
  save [path.json]                                      Сохранить состояние

  snapshot create <name>                                Создать снимок состояния
  snapshot restore <name>                               Восстановить состояние из снимка
  undo                                                  Отменить последнее изменение

  memory                                                Метрики объектов и tracemalloc
  memory profile                                        Сравнение памяти: список vs генератор

Примеры:
  student add s001 "Анна Смирнова" P3120
  lab add lab_01 "Базовые типы" 100 2026-10-15 python,types
  submit s001 lab_01 87.5 "Первая попытка"
  submission reject s001 lab_01 1 "Не пройдены проверки"
  report lab lab_01
  top 5
"""


def _print_import_report(title: str, accepted: int, rejected: int, errors: list[str]) -> None:
    print(f"{title}: принято {accepted}, отклонено {rejected}.")
    for err in errors:
        print(f"  - {err}")


@audit_operation("cli.execute")
def execute_command(service: CourseService, line: str, state_path: Path = DEFAULT_STATE_PATH) -> bool:
    """Выполняет одну строку команды. Возвращает False для выхода из цикла."""
    tokens = shlex.split(line)
    if not tokens:
        return True

    cmd = tokens[0].lower()

    if cmd == "exit":
        save_state(service, state_path)
        print("Данные сохранены.")
        print("Работа завершена.")
        return False

    if cmd == "top":
        limit = int(tokens[1]) if len(tokens) > 1 else 5
        top = service.top_students(limit=limit)
        for idx, (sid, avg) in enumerate(top, start=1):
            print(f"{idx}. {sid} — {avg:.2f}")
        return True

    if cmd == "help":
        print(HELP_TEXT.strip())
        return True

    if cmd == "save":
        target = Path(tokens[1]) if len(tokens) > 1 else state_path
        save_state(service, target)
        print("Данные сохранены.")
        return True

    if cmd == "undo":
        if service.undo():
            print("Последнее изменение отменено.")
        else:
            print("Нечего отменять.")
        return True

    if cmd == "memory":
        if len(tokens) > 1 and tokens[1].lower() == "profile":
            comp = compare_list_vs_generator()
            print(
                f"Выборка: {comp.sample_size} | "
                f"Пик (список): {format_bytes(comp.list_peak_bytes)} | "
                f"Пик (генератор): {format_bytes(comp.generator_peak_bytes)}"
            )
            return True

        snap = collect_memory_snapshot(service)
        print(f"Студенты: {snap.students_count}")
        print(f"Работы: {snap.labs_count}")
        print(f"Попытки: {snap.submissions_count}")
        print(f"События: {snap.events_count}")
        print(f"Текущая память: {format_bytes(snap.current_bytes)}")
        print(f"Пиковая память: {format_bytes(snap.peak_bytes)}")
        return True

    if cmd == "student" and len(tokens) >= 2:
        sub = tokens[1].lower()
        if sub == "add" and len(tokens) >= 4:
            sid, name = tokens[2], tokens[3]
            group = tokens[4] if len(tokens) > 4 else ""
            service.add_student(sid, name, group=group)
            print(f"Студент {sid} добавлен.")
            return True
        if sub == "list":
            sort_by = "id"
            if len(tokens) >= 4 and tokens[2] == "--sort":
                sort_by = tokens[3]
            for s in service.list_students(sort_by=sort_by):
                status = "active" if getattr(s, "is_active", True) else "inactive"
                group = getattr(s, "group", "")
                print(f"{s.student_id} | {s.name} | {group} | {status}")
            return True
        if sub == "show" and len(tokens) >= 3:
            s = service.get_student(tokens[2])
            status = "active" if getattr(s, "is_active", True) else "inactive"
            group = getattr(s, "group", "")
            submissions_count = len(s) if hasattr(s, "__len__") else "-"
            print(
                f"ID: {s.student_id}\nИмя: {s.name}\nГруппа: {group}\n"
                f"Статус: {status}\nПопыток: {submissions_count}"
            )
            return True
        if sub == "deactivate" and len(tokens) >= 3:
            service.set_student_active(tokens[2], False)
            print(f"Студент {tokens[2]} деактивирован.")
            return True
        if sub == "activate" and len(tokens) >= 3:
            service.set_student_active(tokens[2], True)
            print(f"Студент {tokens[2]} активирован.")
            return True
        if sub in {"search", "find"} and len(tokens) >= 3:
            found = service.search_students(" ".join(tokens[2:]))
            if not found:
                print("Студенты не найдены.")
            for s in found:
                print(f"{s.student_id}: {s.name} ({getattr(s, 'group', '')})")
            return True

    if cmd == "lab" and len(tokens) >= 2:
        sub = tokens[1].lower()
        if sub == "add" and len(tokens) >= 6:
            lab_id, title = tokens[2], tokens[3]
            max_score = float(tokens[4])
            due_date = tokens[5]
            tags = tokens[6].split(",") if len(tokens) > 6 and tokens[6] else []
            service.add_lab(lab_id, title, max_score=max_score, due_date=due_date, tags=tags)
            print(f"Лабораторная работа {lab_id} добавлена.")
            return True
        if sub == "list":
            for lab in service.list_labs():
                tags = ", ".join(sorted(lab.tags))
                print(f"{lab.lab_id} | {lab.title} | {lab.max_score} | {lab.due_date} | [{tags}]")
            return True
        if sub == "show" and len(tokens) >= 3:
            lab = service.get_lab(tokens[2])
            tags = ", ".join(sorted(lab.tags))
            print(
                f"ID: {lab.lab_id}\nНазвание: {lab.title}\nМакс. балл: {lab.max_score}\n"
                f"Дедлайн: {lab.due_date}\nТеги: {tags}\nОписание: {lab.description}"
            )
            return True
        if sub in {"search", "find"} and len(tokens) >= 3:
            labs = service.search_labs(" ".join(tokens[2:]))
            if not labs:
                print("Работы не найдены.")
            for lab in labs:
                print(f"{lab.lab_id}: {lab.title} (max {lab.max_score}, до {lab.due_date})")
            return True

    if cmd == "submit" and len(tokens) >= 4:
        sid, lab_id = tokens[1], tokens[2]
        score = float(tokens[3])
        comment = tokens[4] if len(tokens) > 4 else ""
        sub_obj = service.submit(sid, lab_id, score=score, comment=comment)
        print(f"Сохранена попытка № {sub_obj.attempt}.")
        return True

    if cmd == "submission" and len(tokens) >= 5:
        action = tokens[1].lower()
        if action in {"accept", "reject"}:
            sid, lab_id = tokens[2], tokens[3]
            attempt = int(tokens[4])
            reason = tokens[5] if len(tokens) > 5 else ""
            status = "accepted" if action == "accept" else "rejected"
            service.set_submission_status(sid, lab_id, attempt=attempt, status=status)
            if action == "reject" and reason:
                service.add_comment(sid, author="reviewer", text=f"{lab_id} #{attempt}: {reason}")
            print("Попытка принята." if action == "accept" else "Попытка отклонена.")
            return True

    if cmd == "history":
        if len(tokens) == 1:
            text = render_timeline(service.journal)
            print(text or "Журнал пуст.")
            return True
        if len(tokens) >= 3 and tokens[1].lower() == "student":
            sid = tokens[2]
            view = FilteredJournalView(service.journal, lambda ev: ev.student_id == sid)
            text = render_timeline(view)
            print(text or "Событий не найдено.")
            return True
        if len(tokens) >= 3 and tokens[1].lower() == "type":
            type_name = tokens[2]
            matched = [ev for ev in service.journal if type(ev).__name__ == type_name]
            text = render_timeline(matched)
            print(text or "Событий не найдено.")
            return True
        sid = tokens[1]
        view = FilteredJournalView(service.journal, lambda ev: ev.student_id == sid)
        text = render_timeline(view)
        print(text or "Событий не найдено.")
        return True

    if cmd == "import" and len(tokens) >= 3:
        kind, path = tokens[1].lower(), tokens[2]
        if kind == "students":
            rep = import_students_csv(service, path)
            _print_import_report("Импорт студентов", rep.accepted, rep.rejected, rep.errors)
            return True
        if kind == "submissions":
            rep = import_submissions_csv(service, path)
            _print_import_report("Импорт попыток", rep.accepted, rep.rejected, rep.errors)
            return True

    if cmd == "export" and len(tokens) >= 3:
        fmt, path = tokens[1].lower(), tokens[2]
        if fmt == "json":
            export_report_json(service, path)
            print(f"Отчёт сохранён в {path}.")
            return True
        if fmt == "csv":
            export_report_csv(service, path)
            print(f"Отчёт сохранён в {path}.")
            return True

    if cmd == "snapshot" and len(tokens) >= 3:
        action, name = tokens[1].lower(), tokens[2]
        if action == "create":
            service.create_snapshot(name)
            print(f"Снимок '{name}' создан.")
            return True
        if action == "restore":
            service.restore_snapshot(name)
            print(f"Состояние восстановлено из снимка '{name}'.")
            return True

    if cmd == "report" and len(tokens) >= 2:
        kind = tokens[1].lower()
        if kind == "group":
            group = tokens[2] if len(tokens) > 2 else None
            rep = service.report_group(group=group)
            print(f"Студентов: {rep['students_count']}, средний балл: {rep['average_score']:.2f}")
            for bucket, count in rep["histogram"].items():
                print(f"  {bucket}: {count}")
            return True
        if kind == "lab" and len(tokens) >= 3:
            rep = service.report_lab(tokens[2])
            print(
                f"{rep['lab_id']}: попыток {rep['attempts_count']}, "
                f"средний {rep['average_score']:.2f}, лучший {rep['best_score']:.2f}"
            )
            return True
        if kind == "student" and len(tokens) >= 3:
            rep = service.report_student(tokens[2])
            print(str(rep["name"]))
            print(f"Выполнено работ: {rep['completed_labs']}/{rep['total_labs']}")
            print(f"Лучший результат: {float(rep['best_score']):.2f}/100")
            return True
        if kind == "missing":
            missing = service.report_missing()
            for sid, labs in sorted(missing.items()):
                print(f"{sid}: {', '.join(labs) if labs else 'долгов нет'}")
            return True
        if kind == "top":
            limit = int(tokens[2]) if len(tokens) > 2 else 5
            top = service.top_students(limit=limit)
            for idx, (sid, avg) in enumerate(top, start=1):
                print(f"{idx}. {sid} — {avg:.2f}")
            return True

    print("Неизвестная команда. Введите help для просмотра команд.")
    return True


def run_cli(state_path: Path = DEFAULT_STATE_PATH) -> None:
    """Запускает интерактивный цикл CLI CourseTracker."""
    setup_logging()
    ensure_tracemalloc_started()
    service = CourseService()

    if state_path.exists():
        try:
            load_state(service, state_path)
        except CourseTrackerError as exc:
            print(f"Предупреждение при загрузке состояния: {exc}")

    print("CourseTracker 1.0")
    print("Введите help для просмотра команд.\n")

    while True:
        try:
            line = input("course-tracker> ")
        except (EOFError, KeyboardInterrupt):
            print("\nРабота завершена.")
            break

        try:
            should_continue = execute_command(service, line, state_path=state_path)
        except ValueError as exc:
            print(f"Ошибка ввода: {exc}")
            continue
        except CourseTrackerError as exc:
            print(f"Ошибка: {exc}")
            continue

        if not should_continue:
            break
