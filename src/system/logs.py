import logging
import sys
from datetime import datetime
from pathlib import Path

from colorama import Fore, Style

from system.config import settings


class ColoredFormatter(logging.Formatter):
    """Formatter with support for colors for console output"""

    # ANSI color codes
    COLORS = {
        "DEBUG": Fore.CYAN,  # Cyan
        "INFO": Fore.GREEN,  # Green
        "WARNING": Fore.YELLOW,  # Yellow
        "ERROR": Fore.RED,  # Red
        "CRITICAL": Fore.MAGENTA,  # Magenta
    }

    RESET = Style.RESET_ALL
    BOLD = Style.DIM

    def format(self, record):
        colored_levelname = f"{self.COLORS.get(record.levelname, '')}{self.BOLD}{record.levelname}{self.RESET}"
        colored_name = (
            f"{self.COLORS.get(record.levelname, '')}{record.name}{self.RESET}"
        )

        time_str = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")

        formatted_msg = (
            f"{self.BOLD}[{time_str}]{self.RESET} "
            f"{colored_levelname} | "
            f"{colored_name} ~ {record.filename}:{record.lineno} ({record.funcName}) - {record.getMessage()}"
        )

        return formatted_msg


def setup_logger(
    name: str,
    log_file: str,
    level: int = logging.INFO,
    max_file_size: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
) -> logging.Logger:
    """
    Настройка красивого логгера с поддержкой файла и консоли

    Args:
        name: Имя логгера
        log_file: Путь к файлу логов
        level: Уровень логирования
        max_file_size: Максимальный размер файла в байтах
        backup_count: Количество резервных файлов
    """

    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Clear existing handlers
    logger.handlers.clear()

    # === CONSOLE HANDLER ===
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)

    # Colored formatter for console
    console_formatter = ColoredFormatter()
    console_handler.setFormatter(console_formatter)

    # === FILE HANDLER ===
    from logging.handlers import RotatingFileHandler

    # Create directory for logs
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=max_file_size,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(level)

    # Formatter for file (without colors)
    file_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_formatter)

    # Add handlers to logger
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    # Prevent duplication in parent loggers
    logger.propagate = False

    return logger


# === LOG LEVEL ==

log_level = logging.DEBUG if settings.debug else logging.INFO

# === LOGGERS ===

system_logger = setup_logger(
    name="system", log_file=settings.paths.log_dir / "system.log", level=log_level
)

core_logger = setup_logger(
    name="core", log_file=settings.paths.log_dir / "core.log", level=log_level
)

systroy_logger = setup_logger(
    name="systroy", log_file=settings.paths.log_dir / "systroy.log", level=log_level
)
