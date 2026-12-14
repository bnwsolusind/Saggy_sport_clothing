"""Query data penjualan bulanan dengan relasi ke produk."""

from src.db import cursor


SALE_SELECT = (
    "SELECT s.id, s.produk_id, p.kode_produk, p.nama_produk, s.tahun, s.bulan, "
    "s.jumlah_produksi, s.nilai_penjualan, s.jumlah_transaksi, s.jumlah_terjual, s.catatan_sumber, s.data_scope, "
    "s.created_at, s.updated_at FROM penjualan s JOIN produk p ON p.id = s.produk_id"
)


def _like_pattern(value: str) -> str:
    escaped = value.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def list_sales(
    *, search: str = "", year: int | None = None, month: int | None = None,
    product_id: int | None = None, data_scope: str | None = None,
) -> list[dict]:
    conditions = []
    params: list[object] = []
    if search.strip():
        like = _like_pattern(search)
        conditions.append(
            "(p.nama_produk LIKE %s ESCAPE '!' OR p.kode_produk LIKE %s ESCAPE '!' "
            "OR s.catatan_sumber LIKE %s ESCAPE '!')"
        )
        params.extend((like, like, like))
    if year is not None:
        conditions.append("s.tahun = %s")
        params.append(year)
    if month is not None:
        conditions.append("s.bulan = %s")
        params.append(month)
    if product_id is not None:
        conditions.append("s.produk_id = %s")
        params.append(product_id)
    if data_scope is not None:
        conditions.append("s.data_scope = %s")
        params.append(data_scope)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(SALE_SELECT + where + " ORDER BY s.tahun DESC, s.bulan DESC, p.nama_produk", tuple(params))
        return list(db_cursor.fetchall())


def get_sale(sale_id: int) -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(SALE_SELECT + " WHERE s.id = %s", (sale_id,))
        return db_cursor.fetchone()


_UNSET = object()


def create_sale(
    product_id: int, year: int, month: int, production: int, transactions: int,
    sold: int, source_note: str | None, data_scope: str = "operasional",
    nilai_penjualan=None,
) -> int:
    with cursor() as db_cursor:
        db_cursor.execute(
            "INSERT INTO penjualan (produk_id, tahun, bulan, jumlah_produksi, nilai_penjualan, "
            "jumlah_transaksi, jumlah_terjual, catatan_sumber, data_scope) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (product_id, year, month, production, nilai_penjualan, transactions, sold, source_note, data_scope),
        )
        return int(db_cursor.lastrowid)


def count_data_scope(data_scope: str) -> int:
    with cursor() as db_cursor:
        db_cursor.execute("SELECT COUNT(*) FROM penjualan WHERE data_scope = %s", (data_scope,))
        row = db_cursor.fetchone()
        return int(row[0]) if row else 0


def update_sale(
    sale_id: int, product_id: int, year: int, month: int, production: int,
    transactions: int, sold: int, source_note: str | None,
    nilai_penjualan=_UNSET,
) -> None:
    with cursor() as db_cursor:
        if nilai_penjualan is _UNSET:
            db_cursor.execute(
                "UPDATE penjualan SET produk_id = %s, tahun = %s, bulan = %s, jumlah_produksi = %s, "
                "jumlah_transaksi = %s, jumlah_terjual = %s, catatan_sumber = %s WHERE id = %s",
                (product_id, year, month, production, transactions, sold, source_note, sale_id),
            )
        else:
            db_cursor.execute(
                "UPDATE penjualan SET produk_id = %s, tahun = %s, bulan = %s, jumlah_produksi = %s, "
                "nilai_penjualan = %s, jumlah_transaksi = %s, jumlah_terjual = %s, catatan_sumber = %s WHERE id = %s",
                (product_id, year, month, production, nilai_penjualan, transactions, sold, source_note, sale_id),
            )
        if db_cursor.rowcount == 0:
            db_cursor.execute("SELECT id FROM penjualan WHERE id = %s", (sale_id,))
            if db_cursor.fetchone() is None:
                raise LookupError("Data penjualan tidak ditemukan.")


def delete_sale(sale_id: int) -> None:
    with cursor() as db_cursor:
        db_cursor.execute("DELETE FROM penjualan WHERE id = %s", (sale_id,))
        if db_cursor.rowcount != 1:
            raise LookupError("Data penjualan tidak ditemukan.")
