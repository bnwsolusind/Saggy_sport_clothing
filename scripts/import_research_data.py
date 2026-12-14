"""Muat CSV penelitian Phase 1 secara aman dan idempotent ke MariaDB.

Data hanya ditambahkan jika observasi yang sama belum ada. Nilai yang telah
berbeda dari CSV tidak pernah ditimpa dan menyebabkan seluruh transaksi rollback.
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db import get_db_connection

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "data_penelitian.csv"
HEADERS = [
    "bulan", "nama_produk", "X1 (Jumlah Produksi)",
    "X2 (Jumlah Transaksi)", "Y (Jumlah Produk Terjual)",
]
MONTHS = {
    "Januari": 1, "Februari": 2, "Maret": 3, "April": 4,
    "Mei": 5, "Juni": 6, "Juli": 7, "Agustus": 8,
    "September": 9, "Oktober": 10, "November": 11, "Desember": 12,
}
SOURCE_NOTE = "Sumber: data_penelitian.csv; PDF Tabel 4.14–4.25; X3 sumber dipetakan ke X2."


def read_dataset() -> tuple[list[str], list[dict]]:
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != HEADERS:
            raise ValueError("Header CSV tidak sesuai dengan dataset Phase 1.")
        rows = list(reader)
    if len(rows) != 96:
        raise ValueError(f"Dataset harus memiliki 96 baris; ditemukan {len(rows)}.")
    seen: set[tuple[str, str]] = set()
    for row in rows:
        if any(not (row.get(field) or "").strip() for field in HEADERS):
            raise ValueError("CSV memiliki sel kosong.")
        if row["bulan"] not in {f"{month} 2025" for month in MONTHS}:
            raise ValueError(f"Periode tidak dikenali: {row['bulan']}")
        key = (row["bulan"], row["nama_produk"].strip())
        if key in seen:
            raise ValueError(f"Observasi duplikat pada CSV: {key}")
        seen.add(key)
        for field in HEADERS[2:]:
            value = row[field]
            if not value.isdigit():
                raise ValueError(f"Nilai {field} bukan bilangan bulat nonnegatif: {value!r}")
    products = list(dict.fromkeys(row["nama_produk"].strip() for row in rows))
    if len(products) != 8:
        raise ValueError(f"Dataset harus memiliki 8 produk; ditemukan {len(products)}.")
    return products, rows


def import_rows() -> tuple[int, int]:
    product_names, rows = read_dataset()
    connection = get_db_connection()
    inserted_products = 0
    inserted_sales = 0
    try:
        db_cursor = connection.cursor(dictionary=True)
        try:
            product_ids: dict[str, int] = {}
            for index, name in enumerate(product_names, start=1):
                db_cursor.execute("SELECT id FROM produk WHERE nama_produk = %s", (name,))
                existing = db_cursor.fetchone()
                if existing:
                    product_ids[name] = existing["id"]
                    continue
                code = f"PRD-{index:03d}"
                db_cursor.execute(
                    "INSERT INTO produk (kode_produk, nama_produk, deskripsi) VALUES (%s, %s, %s)",
                    (code, name, "Produk penelitian Saggy Sport Clothing."),
                )
                product_ids[name] = int(db_cursor.lastrowid)
                inserted_products += 1

            for row in rows:
                name = row["nama_produk"].strip()
                month_name, year_text = row["bulan"].rsplit(" ", 1)
                year, month = int(year_text), MONTHS[month_name]
                production = int(row[HEADERS[2]])
                transactions = int(row[HEADERS[3]])
                sold = int(row[HEADERS[4]])
                product_id = product_ids[name]
                db_cursor.execute(
                    "SELECT jumlah_produksi, jumlah_transaksi, jumlah_terjual "
                    "FROM penjualan WHERE produk_id = %s AND tahun = %s AND bulan = %s",
                    (product_id, year, month),
                )
                existing = db_cursor.fetchone()
                expected = (production, transactions, sold)
                if existing:
                    actual = tuple(existing[key] for key in (
                        "jumlah_produksi", "jumlah_transaksi", "jumlah_terjual"
                    ))
                    if actual != expected:
                        raise ValueError(
                            f"Observasi {name}, {month_name} {year} berbeda dari CSV; "
                            "impor dibatalkan tanpa menimpa data."
                        )
                    continue
                db_cursor.execute(
                    "INSERT INTO penjualan (produk_id, tahun, bulan, jumlah_produksi, "
                    "jumlah_transaksi, jumlah_terjual, catatan_sumber, data_scope) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, 'research')",
                    (product_id, year, month, production, transactions, sold, SOURCE_NOTE),
                )
                inserted_sales += 1
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            db_cursor.close()
    finally:
        connection.close()
    return inserted_products, inserted_sales


if __name__ == "__main__":
    product_count, sales_count = import_rows()
    print(f"Produk baru: {product_count}; observasi penjualan baru: {sales_count}.")
