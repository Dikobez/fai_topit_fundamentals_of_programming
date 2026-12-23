"""Настройка логирования приложения CourseTracker."""

from pathlib import Path
import logging

PACKAGE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_LOG_PATH = PACKAGE_DIR / "logs" / "course_tracker.log"


def setup_logging(
        log_path: str | Path = DEFAULT_LOG_PATH,
        level: int = logging.INFO,
) -> logging.Logger:
    """Настраивает логгер приложения с записью в файл без дублирования хендлеров."""
    logger = logging.getLogger("course_tracker")
    logger.setLevel(level)
    logger.propagate = False

    if logger.handlers:
        return logger

    target = Path(log_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    handler = logging.FileHandler(target, encoding="utf-8")
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger
