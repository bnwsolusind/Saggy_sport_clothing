"""Validasi produk dan pemeriksaan hak akses CRUD."""

from decimal import Decimal, InvalidOperation
import re

from src.permissions import require_permission
from src.repositories import products as repository
from src.services.common import translate_database_error

CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,39}$")
_UNSET = repository._UNSET


def _optional_price(value: object) -> Decimal | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        raise ValueError("Harga jual harus berupa angka nonnegatif.")
    try:
        numeric = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Harga jual harus berupa angka nonnegatif.") from exc
    if not numeric.is_finite() or numeric < 0:
        raise ValueError("Harga jual harus berupa angka nonnegatif.")
    return numeric.quantize(Decimal("0.0001"))


def _product_fields(code: str, name: str, description: str | None) -> tuple[str, str, str | None]:
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Kode produk wajib diisi.")
    code = code.strip().upper()
    if not CODE_PATTERN.fullmatch(code):
        raise ValueError("Kode produk harus 2–40 karakter: huruf, angka, tanda hubung, atau garis bawah.")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Nama produk wajib diisi.")
    name = name.strip()
    if len(name) > 150:
        raise ValueError("Nama produk maksimal 150 karakter.")
    description = (description or "").strip() or None
    if description and len(description.encode("utf-8")) > 65535:
        raise ValueError("Deskripsi terlalu panjang.")
    return code, name, description


def list_products(role: str, *, search: str = "", active: str = "all") -> list[dict]:
    require_permission(role, "view_products")
    if active not in {"all", "active", "inactive"}:
        raise ValueError("Filter status produk tidak valid.")
    return repository.list_products(search, active)


def get_product(role: str, product_id: int) -> dict | None:
    require_permission(role, "view_products")
    return repository.get_product(product_id)


def create_product(
    role: str, code: str, name: str, description: str | None = None, harga_jual=None,
) -> int:
    require_permission(role, "create_product")
    fields = _product_fields(code, name, description)
    price = _optional_price(harga_jual)
    try:
        return repository.create_product(*fields, harga_jual=price)
    except Exception as exc:
        raise translate_database_error(exc)


def update_product(
    role: str, product_id: int, code: str, name: str,
    description: str | None = None, active: bool = True, harga_jual=_UNSET,
) -> None:
    require_permission(role, "update_product")
    if isinstance(active, str):
        raise ValueError("Status aktif tidak valid.")
    fields = _product_fields(code, name, description)
    price = _UNSET if harga_jual is _UNSET else _optional_price(harga_jual)
    try:
        repository.update_product(product_id, *fields, bool(active), harga_jual=price)
    except Exception as exc:
        raise translate_database_error(exc)


def delete_product(role: str, product_id: int) -> None:
    require_permission(role, "delete_product")
    try:
        repository.delete_product(product_id)
    except Exception as exc:
        raise translate_database_error(exc)
