"""Konfigurasi aplikasi yang dimuat dari file .env."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # Pesan dependensi yang jelas saat lingkungan belum disiapkan.
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parent
if load_dotenv:
    load_dotenv(PROJECT_ROOT / ".env")


def _positive_int(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} harus berupa bilangan bulat.") from exc
    if parsed <= 0:
        raise ValueError(f"{name} harus lebih besar dari nol.")
    return parsed


DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": _positive_int("DB_PORT", 3306),
    "database": os.getenv("DB_NAME", "saggy_sport_clothing"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "connection_timeout": _positive_int("DB_CONNECT_TIMEOUT", 5),
    "charset": "utf8mb4",
    "use_unicode": True,
}
