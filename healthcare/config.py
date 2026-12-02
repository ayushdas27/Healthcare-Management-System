"""Configuration management for Ayush Healthcare Management System."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


def get_app_data_dir() -> Path:
    """Return a writable per-user application data directory."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    app_dir = base / "AyushHealthcare"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


@dataclass
class DatabaseConfig:
    """Database connection settings supporting built-in SQLite or MySQL."""

    backend: str = "sqlite"  # "sqlite" or "mysql"
    sqlite_path: str = ""
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "mysql"
    mysql_database: str = "HEALTHCARE"
    hospital_name: str = "Ayush Healthcare Management System"
    currency_symbol: str = "₹"

    def __post_init__(self) -> None:
        if not self.sqlite_path:
            self.sqlite_path = str(get_app_data_dir() / "healthcare.db")


def get_config_path() -> Path:
    return get_app_data_dir() / "config.json"


def load_config() -> DatabaseConfig:
    """Load persisted configuration or return defaults."""
    cfg_path = get_config_path()
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            defaults = asdict(DatabaseConfig())
            defaults.update({k: v for k, v in data.items() if k in defaults})
            return DatabaseConfig(**defaults)
        except Exception:
            pass
    return DatabaseConfig()


def save_config(cfg: DatabaseConfig) -> None:
    """Persist configuration to disk."""
    cfg_path = get_config_path()
    cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
