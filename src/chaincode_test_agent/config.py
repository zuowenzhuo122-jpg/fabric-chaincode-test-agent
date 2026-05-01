"""Configuration management for the test agent."""

import os
from pathlib import Path
from typing import Any
import yaml


# Default configuration
DEFAULT_CONFIG: dict[str, Any] = {
    "ai_backend": "openai",  # openai | claude | local
    "model": None,
    "api_key": None,
    "base_url": None,
    "temperature": 0.2,
    "max_tokens": 8192,
    "docker": {
        "network_name": "fabric_test_net",
        "timeout_seconds": 300,
    },
    "coverage": {
        "output_dir": "./reports",
        "threshold_percent": 80,
    },
    "output": {
        "test_file_suffix": "_generated_test.go",
        "report_format": "markdown",  # markdown | html
    },
}


class Config:
    """Manages configuration from defaults, YAML file, and environment variables."""

    def __init__(self, config_path: str | None = None):
        self._config: dict[str, Any] = dict(DEFAULT_CONFIG)

        if config_path and Path(config_path).exists():
            with open(config_path) as f:
                file_config = yaml.safe_load(f) or {}
            self._deep_update(self._config, file_config)

        # Environment variables override file config
        if os.getenv("FCTA_AI_BACKEND"):
            self._config["ai_backend"] = os.getenv("FCTA_AI_BACKEND", "openai")
        if os.getenv("FCTA_API_KEY"):
            self._config["api_key"] = os.getenv("FCTA_API_KEY")
        if os.getenv("FCTA_MODEL"):
            self._config["model"] = os.getenv("FCTA_MODEL")
        if os.getenv("FCTA_BASE_URL"):
            self._config["base_url"] = os.getenv("FCTA_BASE_URL")

        # Set default models per backend if not specified
        if not self._config["model"]:
            backend = self._config["ai_backend"]
            defaults = {"openai": "gpt-4o", "claude": "claude-sonnet-4-20250514", "local": "llama3"}
            self._config["model"] = defaults.get(backend, "gpt-4o")

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value. Supports dot notation (e.g., 'docker.timeout_seconds')."""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def to_dict(self) -> dict[str, Any]:
        return dict(self._config)

    def _deep_update(self, base: dict[str, Any], update: dict[str, Any]) -> None:
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_update(base[key], value)
            else:
                base[key] = value
