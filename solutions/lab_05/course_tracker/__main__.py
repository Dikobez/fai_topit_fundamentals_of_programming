"""Точка входа для запуска приложения: python -m application."""

from __future__ import annotations

from .cli import run_cli


def main() -> None:
    """Запускает консольный интерфейс CourseTracker."""
    run_cli()


if __name__ == "__main__":
    main()