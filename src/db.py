"""Koneksi MySQL dan utilitas pemeriksaan koneksi."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from config import DB_CONFIG


def get_db_connection():
    """Buka koneksi baru; driver diimpor saat fungsi dipanggil."""
    try:
        import mysql.connector
    except ImportError as exc:
        raise RuntimeError(
            "Driver MySQL belum tersedia. Jalankan `pip install -r requirements.txt`."
        ) from exc
    return mysql.connector.connect(**DB_CONFIG)


def check_database_connection() -> tuple[bool, str]:
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE(), VERSION()")
        database, version = cursor.fetchone()
        cursor.close()
        if database != DB_CONFIG["database"]:
            return False, f"Koneksi aktif, tetapi database terpilih adalah {database!r}."
        return True, f"Terhubung ke {database} (MySQL/MariaDB {version})."
    except Exception as exc:
        return False, f"Koneksi database gagal: {exc}"
    finally:
        if connection is not None and connection.is_connected():
            connection.close()


@contextmanager
def cursor(*, dictionary: bool = False) -> Iterator[Any]:
    """Kelola koneksi/cursor dan commit hanya jika blok selesai tanpa error."""
    connection = get_db_connection()
    try:
        db_cursor = connection.cursor(dictionary=dictionary)
        try:
            yield db_cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            db_cursor.close()
    finally:
        connection.close()
