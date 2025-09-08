__all__ = ["settings", "core_logger"]

from .config import settings
from .logs import system_logger
from .logs import core_logger

system_logger.info("System module initialized")
system_logger.debug(settings.model_dump_json())
