import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(filename)s:%(lineno)d | %(message)s"
MAX_BYTES = 10 * 1024 * 1024
BACKUP_COUNT = 5

logger = logging.getLogger("app")


def setup_logging(log_path: str | Path, level: str | int = logging.INFO) -> logging.Logger:
    """Console + rotating app.log + error.log. Safe to call more than once."""
    log_dir = Path(log_path).expanduser()
    log_dir.mkdir(parents=True, exist_ok=True)
    resolved = logging.getLevelNamesMapping().get(level.upper(), logging.INFO) if isinstance(level, str) else level

    formatter = logging.Formatter(LOG_FORMAT, datefmt="%Y-%m-%d %H:%M:%S")
    logger.setLevel(resolved)
    logger.propagate = False
    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)

    console = logging.StreamHandler()
    app_file = RotatingFileHandler(log_dir / "app.log", maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8", delay=True)
    error_file = RotatingFileHandler(log_dir / "error.log", maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8", delay=True)
    error_file.setLevel(logging.ERROR)
    for handler in (console, app_file, error_file):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger
