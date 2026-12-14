"""Export, template, dan import Excel/CSV untuk Data Produk & Data Penjualan sesuai format asd.pdf."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO, StringIO
import re
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.permissions import require_permission
from src.services import products as product_service
from src.services import sales as sales_service

NAVY = "1E293B"
WHITE = "FFFFFF"

MONTH_NAMES = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
MONTH_LOOKUP: dict[str, int] = {}
for _idx, _name in enumerate(MONTH_NAMES, start=1):
    MONTH_LOOKUP[_name.lower()] = _idx
    MONTH_LOOKUP[_name[:3].lower()] = _idx
MONTH_LOOKUP.update({"agu": 8, "agt": 8, "okt": 10, "des": 12, "may": 5, "aug": 8, "oct": 10, "dec": 12})

PRODUCT_HEADERS = [
    "Kode Produk",
    "Nama Produk",
    "Harga Jual (Rp)",
    "Deskripsi",
    "Status",
]

SALES_HEADERS = [
    "No",
    "Nama Barang",
    "Bulan",
    "Tahun",
    "Jumlah Produksi (X1)",
    "Nilai Penjualan (X2)",
    "Jumlah Transaksi (X3)",
    "Jumlah Terjual (Y)",
]


def _style_sheet(sheet, headers: list[str], rows: list[list[Any]]) -> None:
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 28
    for col in sheet.columns:
        max_len = max((len(str(c.value)) if c.value is not None else 0 for c in col), default=10)
        sheet.column_dimensions[get_column_letter(col[0].column)].width = min(max(max_len + 3, 12), 42)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="center")
            if isinstance(cell.value, (int, Decimal)) and not isinstance(cell.value, bool):
                cell.number_format = "#,##0"


def export_products_excel(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Produk"
    data = [
        [
            row["kode_produk"],
            row["nama_produk"],
            int(Decimal(str(row.get("harga_jual") or 0))),
            row.get("deskripsi") or "",
            "Aktif" if row.get("is_active", True) else "Nonaktif",
        ]
        for row in rows
    ]
    _style_sheet(ws, PRODUCT_HEADERS, data)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_products_template_excel() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Produk"
    sample = [
        ["PRD-009", "Contoh Jersey Custom", 85000, "Jersey sablon custom bahan dryfit", "Aktif"],
    ]
    _style_sheet(ws, PRODUCT_HEADERS, sample)
    guide = wb.create_sheet("Petunjuk")
    _style_sheet(
        guide,
        ["Kolom", "Wajib?", "Keterangan"],
        [
            ["Kode Produk", "Opsional", "Jika dikosongkan akan dibuat otomatis (PRD-XXX)."],
            ["Nama Produk", "Wajib", "Nama jenis produk (juga menerima header 'Nama Barang')."],
            ["Harga Jual (Rp)", "Opsional", "Harga jual per unit dalam Rupiah (angka bulat, misal 65000)."],
            ["Deskripsi", "Opsional", "Keterangan singkat produk."],
            ["Status", "Opsional", "Isi 'Aktif' atau 'Nonaktif' (default: Aktif)."],
        ],
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_sales_excel(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Penjualan"
    ordered = sorted(rows, key=lambda r: (r["nama_produk"].casefold(), int(r["tahun"]), int(r["bulan"])))
    data = [
        [
            idx,
            row["nama_produk"],
            MONTH_NAMES[int(row["bulan"]) - 1],
            int(row["tahun"]),
            int(row["jumlah_produksi"]) if row.get("jumlah_produksi") is not None else 0,
            int(Decimal(str(row["nilai_penjualan"]))) if row.get("nilai_penjualan") is not None else "",
            int(row["jumlah_transaksi"]) if row.get("jumlah_transaksi") is not None else 0,
            int(row["jumlah_terjual"]) if row.get("jumlah_terjual") is not None else 0,
        ]
        for idx, row in enumerate(ordered, start=1)
    ]
    _style_sheet(ws, SALES_HEADERS, data)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_sales_template_excel(default_year: int | None = None) -> bytes:
    year = default_year or date.today().year
    wb = Workbook()
    ws = wb.active
    ws.title = "Data Penjualan"
    sample = [
        [1, "Jaket Training", "Januari", year, 8, 945000, 3, 7],
        [2, "Kaos Custom", "Januari", year, 106, 6435000, 76, 99],
    ]
    _style_sheet(ws, SALES_HEADERS, sample)
    guide = wb.create_sheet("Petunjuk")
    _style_sheet(
        guide,
        ["Kolom", "Wajib?", "Keterangan"],
        [
            ["No", "Opsional", "Nomor urut baris (sesuai Tabel 4.26)."],
            ["Nama Barang", "Wajib", "Nama produk sesuai Data Produk (mendukung header 'Nama Produk')."],
            ["Bulan", "Wajib", "Nama bulan (Januari–Desember) atau angka 1–12. Boleh juga 'Januari 2026'."],
            ["Tahun", "Opsional", "Tahun 4 digit (misal 2026). Jika kosong, otomatis memakai tahun pada pilihan import."],
            ["Jumlah Produksi (X1)", "Wajib", "Jumlah unit yang diproduksi (angka bulat >= 0)."],
            ["Nilai Penjualan (X2)", "Opsional", "Total omzet dalam Rupiah (misal 945000). Jika kosong, otomatis dihitung dari Harga Jual × Terjual."],
            ["Jumlah Transaksi (X3)", "Wajib", "Jumlah transaksi penjualan (angka bulat >= 0)."],
            ["Jumlah Terjual (Y)", "Wajib", "Jumlah unit produk terjual (angka bulat >= 0)."],
            ["Format Harian (Tabel 4.2)", "Didukung", "Anda juga dapat mengunggah tabel harian (kolom Tanggal, Nama Produk, X1, X2 Harga Jual, X3, Y); sistem otomatis merekap per bulan."],
        ],
    )
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _normalize_header(text: Any) -> str:
    cleaned = re.sub(r"\s+", " ", str(text or "").strip().lower())
    return cleaned


def _read_tabular_file(file_bytes: bytes, filename: str) -> tuple[list[str], list[list[Any]]]:
    lower = (filename or "").lower()
    if lower.endswith(".csv"):
        text = file_bytes.decode("utf-8-sig", errors="replace")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = list(csv.reader(StringIO(text), delimiter=delimiter))
        non_empty = [row for row in reader if any(str(c or "").strip() for c in row)]
        if not non_empty:
            raise ValueError("File CSV kosong.")
        return [str(c or "").strip() for c in non_empty[0]], non_empty[1:]

    if lower.endswith((".xlsx", ".xlsm")):
        wb = load_workbook(BytesIO(file_bytes), data_only=True)
        ws = wb.active
        all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
        non_empty = [row for row in all_rows if any(c is not None and str(c).strip() != "" for c in row)]
        if not non_empty:
            raise ValueError("File Excel kosong.")
        return [str(c or "").strip() for c in non_empty[0]], non_empty[1:]

    raise ValueError("Format file tidak didukung. Gunakan file Excel (.xlsx) atau CSV (.csv).")


def _parse_number(value: Any, *, allow_blank: bool = False) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None if allow_blank else Decimal(0)
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return Decimal(str(value))
    text = str(value).strip()
    text = re.sub(r"^(rp\.?\s*)", "", text, flags=re.IGNORECASE)
    text = text.replace(" ", "")
    # Indonesian thousands separator e.g. 2.295.000 or 65.000
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", text):
        text = text.replace(".", "").replace(",", ".")
    elif "," in text and "." not in text:
        text = text.replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return Decimal(text)
    except Exception as exc:
        raise ValueError(f"Nilai '{value}' bukan angka yang valid.") from exc


def _parse_int(value: Any, label: str) -> int:
    num = _parse_number(value, allow_blank=False)
    if num is None or num < 0 or num != int(num):
        raise ValueError(f"{label} harus bilangan bulat nonnegatif (ditemukan: {value!r}).")
    return int(num)


def _find_col(norm_headers: list[str], *candidates: str) -> int | None:
    for cand in candidates:
        for idx, header in enumerate(norm_headers):
            if header == cand:
                return idx
    for cand in candidates:
        for idx, header in enumerate(norm_headers):
            if cand in header:
                return idx
    return None


def _next_product_code(existing_codes: set[str]) -> str:
    n = 1
    while f"PRD-{n:03d}" in existing_codes:
        n += 1
    code = f"PRD-{n:03d}"
    existing_codes.add(code)
    return code


def import_products_file(
    role: str,
    file_bytes: bytes,
    filename: str,
    *,
    update_existing: bool = True,
) -> dict[str, Any]:
    require_permission(role, "create_product")
    if update_existing:
        require_permission(role, "update_product")

    headers, data_rows = _read_tabular_file(file_bytes, filename)
    norm = [_normalize_header(h) for h in headers]

    col_code = _find_col(norm, "kode produk", "kode_produk", "kode")
    col_name = _find_col(norm, "nama produk", "nama barang", "nama_produk", "produk")
    col_price = _find_col(norm, "harga jual (rp)", "harga jual (x2)", "harga jual", "harga_jual", "harga")
    col_desc = _find_col(norm, "deskripsi", "keterangan", "informasi produk", "informasi")
    col_status = _find_col(norm, "status", "aktif", "is_active")

    if col_name is None:
        raise ValueError("Kolom 'Nama Produk' atau 'Nama Barang' tidak ditemukan pada header file.")

    existing_list = product_service.list_products(role)
    by_code = {row["kode_produk"].upper(): row for row in existing_list}
    by_name = {row["nama_produk"].strip().lower(): row for row in existing_list}
    used_codes = set(by_code.keys())

    inserted = 0
    updated = 0
    skipped = 0
    errors: list[str] = []

    for row_idx, row in enumerate(data_rows, start=2):
        def cell(idx: int | None) -> Any:
            if idx is None or idx >= len(row):
                return None
            return row[idx]

        raw_name = str(cell(col_name) or "").strip()
        if not raw_name or raw_name.lower() in {"total", "jumlah"}:
            continue

        raw_code = str(cell(col_code) or "").strip().upper()
        raw_desc = str(cell(col_desc) or "").strip() or None
        raw_status = str(cell(col_status) or "").strip().lower()
        is_active = raw_status not in {"nonaktif", "tidak aktif", "inactive", "0", "false", "no"}

        try:
            price_dec = _parse_number(cell(col_price), allow_blank=True)
            harga_jual = int(price_dec) if price_dec is not None else 0
            if harga_jual < 0:
                raise ValueError("Harga jual tidak boleh negatif.")

            existing = (by_code.get(raw_code) if raw_code else None) or by_name.get(raw_name.lower())
            if existing:
                if not update_existing:
                    skipped += 1
                    continue
                target_code = raw_code or existing["kode_produk"]
                product_service.update_product(
                    role,
                    int(existing["id"]),
                    target_code,
                    raw_name,
                    raw_desc if raw_desc is not None else existing.get("deskripsi"),
                    is_active,
                    harga_jual=harga_jual if cell(col_price) not in (None, "") else existing.get("harga_jual", 0),
                )
                updated += 1
            else:
                target_code = raw_code or _next_product_code(used_codes)
                used_codes.add(target_code)
                new_id = product_service.create_product(
                    role, target_code, raw_name, raw_desc, is_active, harga_jual=harga_jual,
                )
                created = {"id": new_id, "kode_produk": target_code, "nama_produk": raw_name, "harga_jual": harga_jual}
                by_code[target_code] = created
                by_name[raw_name.lower()] = created
                inserted += 1
        except Exception as exc:
            errors.append(f"Baris {row_idx} ({raw_name}): {exc}")

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
        "total_processed": inserted + updated + skipped,
    }


def _parse_month_year(raw_month: Any, raw_year: Any, default_year: int) -> tuple[int, int]:
    year: int | None = None
    if raw_year is not None and str(raw_year).strip() != "":
        year = _parse_int(raw_year, "Tahun")

    if isinstance(raw_month, (date, datetime)):
        return raw_month.month, year or raw_month.year

    text = str(raw_month or "").strip()
    if not text:
        raise ValueError("Bulan wajib diisi.")

    # Format "Januari 2025" or "2025-01"
    iso_match = re.fullmatch(r"(\d{4})[-/](\d{1,2})", text)
    if iso_match:
        return int(iso_match.group(2)), year or int(iso_match.group(1))

    parts = text.split()
    month_token = parts[0].lower()
    if len(parts) >= 2 and parts[-1].isdigit() and len(parts[-1]) == 4:
        year = year or int(parts[-1])

    if month_token.isdigit():
        month = int(month_token)
    elif month_token in MONTH_LOOKUP:
        month = MONTH_LOOKUP[month_token]
    else:
        raise ValueError(f"Bulan '{raw_month}' tidak dikenali.")

    if not 1 <= month <= 12:
        raise ValueError(f"Bulan '{raw_month}' harus antara 1 dan 12.")

    return month, year or default_year


def _parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Tanggal '{value}' tidak valid (gunakan format DD/MM/YYYY atau YYYY-MM-DD).")


def import_sales_file(
    role: str,
    file_bytes: bytes,
    filename: str,
    *,
    update_existing: bool = True,
    auto_create_products: bool = False,
    default_year: int | None = None,
) -> dict[str, Any]:
    require_permission(role, "create_sale")
    if update_existing:
        require_permission(role, "update_sale")
    if auto_create_products:
        require_permission(role, "create_product")

    headers, data_rows = _read_tabular_file(file_bytes, filename)
    norm = [_normalize_header(h) for h in headers]

    col_date = _find_col(norm, "tanggal", "tgl", "date")
    col_month = _find_col(norm, "bulan", "periode", "month")
    col_year = _find_col(norm, "tahun", "year")
    col_name = _find_col(norm, "nama barang", "nama produk", "nama_produk", "produk")
    col_code = _find_col(norm, "kode produk", "kode_produk", "kode")
    col_x1 = _find_col(norm, "jumlah produksi (x1)", "x1 jumlah produksi", "jumlah produksi", "produksi", "x1")
    col_x2_rev = _find_col(norm, "nilai penjualan (x2)", "nilai penjualan", "omzet", "pendapatan")
    col_x2_price = _find_col(norm, "x2 harga jual (rp)", "harga jual (x2)", "harga jual (rp)", "harga jual")
    col_x3 = _find_col(norm, "jumlah transaksi (x3)", "x3 jumlah transaksi", "jumlah transaksi", "transaksi", "x3")
    col_y = _find_col(norm, "jumlah terjual (y)", "y jumlah terjual", "jumlah produk terjual", "jumlah terjual", "terjual", "y")

    if col_name is None and col_code is None:
        raise ValueError("Kolom 'Nama Barang' atau 'Nama Produk' tidak ditemukan pada header file.")
    if col_x1 is None or col_x3 is None or col_y is None:
        raise ValueError(
            "Header wajib memuat kolom Jumlah Produksi (X1), Jumlah Transaksi (X3), dan Jumlah Terjual (Y)."
        )

    fallback_year = default_year or date.today().year
    is_daily = col_date is not None and col_month is None
    detected_format = "Harian (Tabel 4.2 — direkap otomatis per bulan)" if is_daily else "Bulanan (Tabel 4.26)"

    existing_products = product_service.list_products(role)
    prod_by_name = {row["nama_produk"].strip().lower(): row for row in existing_products}
    prod_by_code = {row["kode_produk"].upper(): row for row in existing_products}
    used_codes = set(prod_by_code.keys())

    existing_sales = sales_service.list_sales(role)
    sales_by_key = {
        (int(row["produk_id"]), int(row["tahun"]), int(row["bulan"])): row
        for row in existing_sales
    }

    errors: list[str] = []
    # Aggregate records into monthly buckets: (name_key, year, month) -> dict
    buckets: dict[tuple[str, int, int], dict[str, Any]] = {}
    last_product_name = ""
    last_product_code = ""

    for row_idx, row in enumerate(data_rows, start=2):
        def cell(idx: int | None) -> Any:
            if idx is None or idx >= len(row):
                return None
            return row[idx]

        raw_name = str(cell(col_name) or "").strip()
        raw_code = str(cell(col_code) or "").strip().upper()
        if raw_name.lower() in {"total", "jumlah", "grand total"}:
            continue
        if "toko tutup" in raw_name.lower() or "libur" in raw_name.lower():
            continue

        # Support merged/blank Nama Barang cells (like Tabel 4.26 in asd.pdf)
        if not raw_name and not raw_code:
            if not is_daily and last_product_name:
                raw_name = last_product_name
                raw_code = last_product_code
            else:
                continue
        else:
            last_product_name = raw_name
            last_product_code = raw_code

        try:
            if is_daily:
                dt = _parse_date(cell(col_date))
                month, year = dt.month, dt.year
            else:
                month, year = _parse_month_year(cell(col_month), cell(col_year), fallback_year)

            x1 = _parse_int(cell(col_x1), "Jumlah Produksi (X1)")
            x3 = _parse_int(cell(col_x3), "Jumlah Transaksi (X3)")
            y = _parse_int(cell(col_y), "Jumlah Terjual (Y)")

            rev_val: Decimal | None = None
            unit_price: Decimal | None = None
            if col_x2_rev is not None and cell(col_x2_rev) not in (None, ""):
                rev_val = _parse_number(cell(col_x2_rev), allow_blank=True)
            elif col_x2_price is not None and cell(col_x2_price) not in (None, ""):
                unit_price = _parse_number(cell(col_x2_price), allow_blank=True)
                if unit_price is not None:
                    rev_val = unit_price * Decimal(y)

            key_id = (raw_code or raw_name.lower(), year, month)
            if key_id not in buckets:
                buckets[key_id] = {
                    "row_idx": row_idx,
                    "raw_name": raw_name,
                    "raw_code": raw_code,
                    "year": year,
                    "month": month,
                    "x1": 0,
                    "x3": 0,
                    "y": 0,
                    "rev": Decimal(0),
                    "has_rev": False,
                    "unit_price": unit_price,
                }
            b = buckets[key_id]
            b["x1"] += x1
            b["x3"] += x3
            b["y"] += y
            if rev_val is not None:
                b["rev"] += rev_val
                b["has_rev"] = True
            if unit_price is not None and not b["unit_price"]:
                b["unit_price"] = unit_price
        except Exception as exc:
            errors.append(f"Baris {row_idx} ({raw_name or raw_code}): {exc}")

    inserted = 0
    updated = 0
    skipped = 0
    created_products = 0

    for bucket in buckets.values():
        raw_name = bucket["raw_name"]
        raw_code = bucket["raw_code"]
        prod = (prod_by_code.get(raw_code) if raw_code else None) or prod_by_name.get(raw_name.lower())
        if prod is None:
            if auto_create_products and raw_name:
                try:
                    new_code = raw_code or _next_product_code(used_codes)
                    used_codes.add(new_code)
                    inferred_price = int(bucket["unit_price"]) if bucket["unit_price"] is not None else 0
                    new_id = product_service.create_product(
                        role, new_code, raw_name, None, True, harga_jual=inferred_price,
                    )
                    prod = {"id": new_id, "kode_produk": new_code, "nama_produk": raw_name, "harga_jual": inferred_price}
                    prod_by_code[new_code] = prod
                    prod_by_name[raw_name.lower()] = prod
                    created_products += 1
                except Exception as exc:
                    errors.append(f"Baris {bucket['row_idx']} ({raw_name}): Gagal membuat produk otomatis: {exc}")
                    continue
            else:
                errors.append(
                    f"Baris {bucket['row_idx']}: Produk '{raw_name or raw_code}' belum terdaftar di Data Produk."
                )
                continue

        produk_id = int(prod["id"])
        year = bucket["year"]
        month = bucket["month"]
        nilai_penjualan = bucket["rev"] if bucket["has_rev"] else None
        note = f"Import {filename}"

        try:
            existing = sales_by_key.get((produk_id, year, month))
            if existing:
                if not update_existing:
                    skipped += 1
                    continue
                sales_service.update_sale(
                    role,
                    int(existing["id"]),
                    produk_id,
                    year,
                    month,
                    bucket["x1"],
                    bucket["x3"],
                    bucket["y"],
                    note,
                    nilai_penjualan=nilai_penjualan,
                )
                updated += 1
            else:
                new_sale_id = sales_service.create_sale(
                    role,
                    produk_id,
                    year,
                    month,
                    bucket["x1"],
                    bucket["x3"],
                    bucket["y"],
                    note,
                    nilai_penjualan=nilai_penjualan,
                )
                sales_by_key[(produk_id, year, month)] = {"id": new_sale_id}
                inserted += 1
        except Exception as exc:
            errors.append(f"Baris {bucket['row_idx']} ({raw_name} {MONTH_NAMES[month - 1]} {year}): {exc}")

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "created_products": created_products,
        "errors": errors,
        "total_processed": inserted + updated + skipped,
        "detected_format": detected_format,
    }

