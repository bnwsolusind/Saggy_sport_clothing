"""Validasi observasi bulanan dan pemeriksaan hak akses CRUD."""

from decimal import Decimal, InvalidOperation

from src.permissions import require_permission
from src.repositories import products as product_repository
from src.repositories import sales as repository
from src.services.common import nonnegative_int, positive_id, translate_database_error

DATA_SCOPES = {"research", "operasional"}
_UNSET = repository._UNSET


def _optional_revenue(value: object) -> Decimal | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise ValueError("Nilai penjualan harus berupa angka nonnegatif.")
    try:
        numeric = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Nilai penjualan harus berupa angka nonnegatif.") from exc
    if not numeric.is_finite() or numeric < 0:
        raise ValueError("Nilai penjualan harus berupa angka nonnegatif.")
    return numeric.quantize(Decimal("0.0001"))


def _data_scope(value: object) -> str:
    if value not in DATA_SCOPES:
        raise ValueError("Ruang lingkup data harus research atau operasional.")
    return str(value)


def _sale_fields(
    product_id, year, month, production, transactions, sold, source_note,
) -> tuple[int, int, int, int, int, int, str | None]:
    product_id = positive_id(product_id, "Produk")
    year = nonnegative_int(year, "Tahun")
    month = nonnegative_int(month, "Bulan")
    production = nonnegative_int(production, "Jumlah produksi (X1)")
    transactions = nonnegative_int(transactions, "Jumlah transaksi (X2)")
    sold = nonnegative_int(sold, "Jumlah produk terjual (Y)")
    if not 2000 <= year <= 2100:
        raise ValueError("Tahun harus berada antara 2000 dan 2100.")
    if not 1 <= month <= 12:
        raise ValueError("Bulan harus berada antara 1 dan 12.")
    source_note = (source_note or "").strip() or None
    if source_note and len(source_note) > 500:
        raise ValueError("Catatan sumber maksimal 500 karakter.")
    return product_id, year, month, production, transactions, sold, source_note


def list_sales(
    role: str, *, search: str = "", year: int | None = None,
    month: int | None = None, product_id: int | None = None, data_scope: str | None = None,
) -> list[dict]:
    require_permission(role, "view_sales")
    if year is not None:
        year = nonnegative_int(year, "Tahun")
        if not 2000 <= year <= 2100:
            raise ValueError("Tahun filter tidak valid.")
    if month is not None:
        month = nonnegative_int(month, "Bulan")
        if not 1 <= month <= 12:
            raise ValueError("Bulan filter tidak valid.")
    if product_id is not None:
        product_id = positive_id(product_id, "Produk")
    if data_scope is not None:
        data_scope = _data_scope(data_scope)
    return repository.list_sales(
        search=search, year=year, month=month, product_id=product_id, data_scope=data_scope,
    )


def get_sale(role: str, sale_id: int) -> dict | None:
    require_permission(role, "view_sales")
    return repository.get_sale(positive_id(sale_id, "ID penjualan"))


def create_sale(
    role: str, product_id, year, month, production, transactions, sold, source_note=None,
    data_scope="operasional", nilai_penjualan=None,
) -> int:
    require_permission(role, "create_sale")
    prod_id, yr, mo, prod, trx, sld, note = _sale_fields(
        product_id, year, month, production, transactions, sold, source_note,
    )
    scope = _data_scope(data_scope)
    revenue = _optional_revenue(nilai_penjualan)
    product = product_repository.get_product(prod_id)
    if not product:
        raise ValueError("Produk yang dipilih tidak ditemukan.")
    if not product["is_active"]:
        raise ValueError("Produk nonaktif tidak dapat menerima data penjualan baru.")
    if revenue is None and product.get("harga_jual") is not None:
        revenue = (Decimal(str(product["harga_jual"])) * Decimal(sld)).quantize(Decimal("0.0001"))
    try:
        return repository.create_sale(
            prod_id, yr, mo, prod, trx, sld, note,
            data_scope=scope, nilai_penjualan=revenue,
        )
    except Exception as exc:
        raise translate_database_error(exc)


def update_sale(
    role: str, sale_id, product_id, year, month, production,
    transactions, sold, source_note=None, nilai_penjualan=_UNSET,
) -> None:
    require_permission(role, "update_sale")
    sale_id = positive_id(sale_id, "ID penjualan")
    prod_id, yr, mo, prod, trx, sld, note = _sale_fields(
        product_id, year, month, production, transactions, sold, source_note,
    )
    revenue = _UNSET if nilai_penjualan is _UNSET else _optional_revenue(nilai_penjualan)
    product = product_repository.get_product(prod_id)
    if not product:
        raise ValueError("Produk yang dipilih tidak ditemukan.")
    current_sale = repository.get_sale(sale_id)
    if current_sale is None:
        raise LookupError("Data penjualan tidak ditemukan.")
    if not product["is_active"]:
        current_product_id = int(current_sale["produk_id"])
        if current_product_id != prod_id:
            raise ValueError("Produk nonaktif tidak dapat menerima data penjualan baru.")
    if revenue is None and product.get("harga_jual") is not None:
        revenue = (Decimal(str(product["harga_jual"])) * Decimal(sld)).quantize(Decimal("0.0001"))
    try:
        repository.update_sale(
            sale_id, prod_id, yr, mo, prod, trx, sld, note,
            nilai_penjualan=revenue,
        )
    except Exception as exc:
        raise translate_database_error(exc)


def delete_sale(role: str, sale_id: int) -> None:
    require_permission(role, "delete_sale")
    try:
        repository.delete_sale(positive_id(sale_id, "ID penjualan"))
    except Exception as exc:
        raise translate_database_error(exc)
