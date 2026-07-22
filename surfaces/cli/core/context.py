import logging
import pathlib
from dataclasses import dataclass
from surfaces.cli.core.console import ConsoleUI
from surfaces.cli.core.interfaces import ConfigurationProvider

@dataclass
class ApplicationContext:
    console: ConsoleUI
    logger: logging.Logger
    config_provider: ConfigurationProvider
    config_path: pathlib.Path
    log_dir: pathlib.Path
    cache_dir: pathlib.Path
    workspace_dir: pathlib.Path
    version: str = "0.1.0"
