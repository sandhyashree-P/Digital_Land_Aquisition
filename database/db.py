"""MySQL connection and environment configuration helpers."""

import os
from pathlib import Path
import mysql.connector

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"


def load_env_file(env_path=ENV_FILE):
    """Load KEY=VALUE pairs from a local .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    with env_path.open("r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


def get_db_config(use_database=True):
    """Return MySQL connection parameters from environment variables."""
    load_env_file()
    config = {
        "host": os.environ.get("DB_HOST") or os.environ.get("MYSQLHOST") or "localhost",
        "port": int(os.environ.get("DB_PORT") or os.environ.get("MYSQLPORT") or "3306"),
        "user": os.environ.get("DB_USER") or os.environ.get("MYSQLUSER") or "root",
        "password": os.environ.get("DB_PASSWORD") or os.environ.get("MYSQLPASSWORD") or "",
    }
    if use_database:
        config["database"] = (
            os.environ.get("DB_NAME")
            or os.environ.get("MYSQLDATABASE")
            or "digital_land_acquisition"
        )
    return config


def get_db_connection(use_database=True):
    """Create and return a new MySQL connection."""
    return mysql.connector.connect(**get_db_config(use_database=use_database))
