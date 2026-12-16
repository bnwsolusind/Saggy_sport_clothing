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


def _required(name: str, *, allow_empty: bool = False) -> str:
    if name not in os.environ:
        raise ValueError(f"Variabel {name} wajib diatur di file .env.")
    value = os.environ[name]
    if not allow_empty and not value.strip():
        raise ValueError(f"Variabel {name} tidak boleh kosong di file .env.")
    return value


def _positive_int(name: str) -> int:
    value = _required(name)
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} harus berupa bilangan bulat.") from exc
    if parsed <= 0:
        raise ValueError(f"{name} harus lebih besar dari nol.")
    return parsed


DB_CONFIG = {
    "host": _required("DB_HOST"),
    "port": _positive_int("DB_PORT"),
    "database": _required("DB_NAME"),
    "user": _required("DB_USER"),
    "password": _required("DB_PASSWORD", allow_empty=True),
    "connection_timeout": _positive_int("DB_CONNECT_TIMEOUT"),
    "charset": "utf8mb4",
    "use_unicode": True,
}
