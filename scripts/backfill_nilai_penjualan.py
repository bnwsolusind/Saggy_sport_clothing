"""Sinkronisasi dinamis penjualan.nilai_penjualan dari produk.harga_jual * penjualan.jumlah_terjual.

Tidak ada daftar harga, jumlah baris, maupun total yang di-hardcode:
seluruh harga diambil langsung dari kolom `produk.harga_jual` di database.
"""

import argparse
from decimal import Decimal
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.db import cursor


def backfill(*, data_scope: str | None = None, overwrite: bool = False) -> dict[str, object]:
    """Hitung dan simpan nilai_penjualan secara dinamis dari produk.harga_jual di database."""
    conditions = ["p.harga_jual IS NOT NULL", "s.jumlah_terjual IS NOT NULL"]
    params: list[object] = []
    if data_scope in {"research", "operasional"}:
        conditions.append("s.data_scope = %s")
        params.append(data_scope)
    where = " WHERE " + " AND ".join(conditions)

    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT s.id, p.nama_produk, p.harga_jual, s.jumlah_terjual, s.nilai_penjualan "
            "FROM penjualan s JOIN produk p ON p.id = s.produk_id"
            f"{where} ORDER BY s.tahun, s.bulan, p.nama_produk",
            tuple(params),
        )
        rows = list(db_cursor.fetchall())

        updated = 0
        skipped = 0
        total = Decimal("0")
        for row in rows:
            price = Decimal(str(row["harga_jual"]))
            sold = Decimal(int(row["jumlah_terjual"]))
            revenue = (price * sold).quantize(Decimal("0.0001"))
            current = row.get("nilai_penjualan")
            if current is None or (overwrite and Decimal(str(current)).quantize(Decimal("0.0001")) != revenue):
                db_cursor.execute(
                    "UPDATE penjualan SET nilai_penjualan = %s WHERE id = %s",
                    (revenue, int(row["id"])),
                )
                updated += 1
                total += revenue
            else:
                skipped += 1
                total += Decimal(str(current))

        return {
            "rows": len(rows),
            "updated": updated,
            "skipped": skipped,
            "total_nilai_penjualan": total,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Hitung nilai_penjualan dinamis dari produk.harga_jual.")
    parser.add_argument(
        "--scope",
        choices=["all", "research", "operasional"],
        default="all",
        help="Ruang lingkup data yang diproses (default: all).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Perbarui juga baris yang sudah memiliki nilai_penjualan.",
    )
    args = parser.parse_args()
    scope = None if args.scope == "all" else args.scope
    result = backfill(data_scope=scope, overwrite=args.overwrite)
    print(
        f"Sinkronisasi selesai: {result['rows']} baris diproses, "
        f"{result['updated']} diperbarui, {result['skipped']} dilewati, "
        f"total Nilai Penjualan = Rp{result['total_nilai_penjualan']:,.0f}."
    )


if __name__ == "__main__":
    main()
