import json
import pathlib
from typing import Any, Dict, Optional
from surfaces.cli.core.paths import get_config_path
from surfaces.cli.core.errors import ConfigurationError
from surfaces.cli.contracts.config_contract import ConfigContract
from surfaces.cli.core.interfaces import ConfigurationProvider

class ConfigRepository(ConfigurationProvider):
    def __init__(self, config_path: Optional[pathlib.Path] = None):
        self.config_path = config_path or get_config_path()

    def load(self) -> Dict[str, Any]:
        """Load configuration from file or initialize with defaults."""
        if not self.config_path.exists():
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            defaults = ConfigContract().to_dict()
            self.save(defaults)
            return defaults

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigurationError(f"Corrupted config.json: {e}")
        except Exception as e:
            raise ConfigurationError(f"Failed to read config.json: {e}")

    def save(self, data: Dict[str, Any]) -> None:
        """Save configuration data to file."""
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            raise ConfigurationError(f"Failed to write config.json: {e}")
