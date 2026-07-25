from typing import Dict, Any
from surfaces.cli.core.interfaces import ConfigurationProvider
from surfaces.cli.contracts.config_contract import ConfigContract
from surfaces.cli.core.errors import ValidationError
from surfaces.cli.services.update_service import current_version

class ConfigService:
    # Derived from the installed package, never from disk. A config.json written by an
    # older release carries that release's version; reporting it as "the" version is a
    # lie about what is running, on `config list` and `config get` alike.
    _DERIVED = {"version": current_version}
    # User-facing aliases so the documented command reads naturally. The privacy
    # doc and kit tell partners `praxis config set telemetry off`; the contract
    # field is telemetry_enabled.
    _ALIASES = {"telemetry": "telemetry_enabled"}

    def __init__(self, config_provider: ConfigurationProvider):
        self._config_provider = config_provider

    def get_value(self, key: str) -> Any:
        key = self._ALIASES.get(key, key)
        if key in self._DERIVED:
            return self._DERIVED[key]()
        config_data = self._config_provider.load()
        contract = ConfigContract.from_dict(config_data)
        if hasattr(contract, key):
            return getattr(contract, key)
        return None

    def set_value(self, key: str, value: Any) -> None:
        key = self._ALIASES.get(key, key)
        if key in self._DERIVED:
            raise ValidationError(
                f"'{key}' is derived from the installed package and cannot be set."
            )
        config_data = self._config_provider.load()
        contract = ConfigContract.from_dict(config_data)
        if not hasattr(contract, key):
            raise ValidationError(f"Invalid configuration key: '{key}'")
            
        expected_type = type(getattr(ConfigContract(), key)) if hasattr(ConfigContract(), key) else str
        try:
            if expected_type is bool and isinstance(value, str):
                if value.lower() in ("true", "1", "yes", "on"):
                    casted = True
                elif value.lower() in ("false", "0", "no", "off"):
                    casted = False
                else:
                    raise ValueError("Invalid boolean string")
            else:
                casted = expected_type(value)
        except Exception:
            raise ValidationError(f"Value '{value}' cannot be cast to expected type {expected_type.__name__}")
            
        setattr(contract, key, casted)
        self._config_provider.save(contract.to_dict())

    def list_config(self) -> Dict[str, Any]:
        return {
            **self._config_provider.load(),
            **{k: fn() for k, fn in self._DERIVED.items()},
        }

    def reset_to_defaults(self) -> None:
        contract = ConfigContract()
        self._config_provider.save(contract.to_dict())
