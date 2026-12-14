"""Tampilkan hasil koneksi dan verifikasi tabel skema Phase 2."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import check_database_connection, get_db_connection

REQUIRED_TABLES = {"users", "produk", "penjualan", "hasil_regresi", "hasil_regresi_produk", "hasil_prediksi"}


def main() -> None:
    connected, message = check_database_connection()
    print(message)
    if not connected:
        raise SystemExit(1)
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SHOW TABLES")
        tables = {row[0] for row in cursor.fetchall()}
        missing = REQUIRED_TABLES - tables
        if missing:
            raise SystemExit("Tabel belum dibuat: " + ", ".join(sorted(missing)))
        print("Tabel tersedia: " + ", ".join(sorted(REQUIRED_TABLES)))
        cursor.close()
    finally:
        connection.close()


if __name__ == "__main__":
    main()
