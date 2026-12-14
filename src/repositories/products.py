"""Query produk. Semua nilai pengguna dikirim lewat parameter SQL."""

from src.db import cursor


PRODUCT_COLUMNS = "id, kode_produk, nama_produk, harga_jual, deskripsi, is_active, created_at, updated_at"
_UNSET = object()


def _like_pattern(value: str) -> str:
    escaped = value.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def list_products(search: str = "", active: str = "all") -> list[dict]:
    conditions = []
    params: list[object] = []
    if search.strip():
        like = _like_pattern(search)
        conditions.append(
            "(kode_produk LIKE %s ESCAPE '!' OR nama_produk LIKE %s ESCAPE '!' "
            "OR deskripsi LIKE %s ESCAPE '!')"
        )
        params.extend((like, like, like))
    if active == "active":
        conditions.append("is_active = TRUE")
    elif active == "inactive":
        conditions.append("is_active = FALSE")
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(f"SELECT {PRODUCT_COLUMNS} FROM produk{where} ORDER BY nama_produk", tuple(params))
        return list(db_cursor.fetchall())


def get_product(product_id: int) -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(f"SELECT {PRODUCT_COLUMNS} FROM produk WHERE id = %s", (product_id,))
        return db_cursor.fetchone()


def create_product(code: str, name: str, description: str | None, harga_jual=None) -> int:
    with cursor() as db_cursor:
        db_cursor.execute(
            "INSERT INTO produk (kode_produk, nama_produk, harga_jual, deskripsi) VALUES (%s, %s, %s, %s)",
            (code, name, harga_jual, description),
        )
        return int(db_cursor.lastrowid)


def update_product(
    product_id: int, code: str, name: str, description: str | None, active: bool,
    harga_jual=_UNSET,
) -> None:
    with cursor() as db_cursor:
        if harga_jual is _UNSET:
            db_cursor.execute(
                "UPDATE produk SET kode_produk = %s, nama_produk = %s, deskripsi = %s, is_active = %s "
                "WHERE id = %s",
                (code, name, description, active, product_id),
            )
        else:
            db_cursor.execute(
                "UPDATE produk SET kode_produk = %s, nama_produk = %s, harga_jual = %s, deskripsi = %s, is_active = %s "
                "WHERE id = %s",
                (code, name, harga_jual, description, active, product_id),
            )
        if db_cursor.rowcount == 0:
            # No-op update can report zero; distinguish it from missing ID.
            db_cursor.execute("SELECT id FROM produk WHERE id = %s", (product_id,))
            if db_cursor.fetchone() is None:
                raise LookupError("Produk tidak ditemukan.")


def delete_product(product_id: int) -> None:
    with cursor() as db_cursor:
        db_cursor.execute("DELETE FROM produk WHERE id = %s", (product_id,))
        if db_cursor.rowcount != 1:
            raise LookupError("Produk tidak ditemukan.")
