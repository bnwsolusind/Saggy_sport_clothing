"""Perhitungan dan aturan bisnis prediksi yang terpisah dari data aktual."""

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from src.permissions import require_permission
from src.repositories import predictions as repository
from src.services import sales as sales_service


class NoSavedModelError(ValueError):
    """Belum ada snapshot regresi yang dapat digunakan."""


class DuplicatePredictionError(ValueError):
    def __init__(self, existing: dict):
        self.existing = existing
        super().__init__("Prediksi untuk produk dan periode ini sudah tersimpan.")


def _integer(value: Any, label: str, *, minimum: int = 0, maximum: int | None = None) -> int:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{label} wajib berupa bilangan bulat.")
    if isinstance(value, int):
        result = value
    elif isinstance(value, str) and value.strip() and value.strip().lstrip("+").isdigit():
        result = int(value.strip())
    else:
        raise ValueError(f"{label} wajib berupa bilangan bulat tanpa desimal.")
    if result < minimum or (maximum is not None and result > maximum):
        limit = f"{minimum} dan {maximum}" if maximum is not None else f"minimal {minimum}"
        raise ValueError(f"{label} harus {limit}.")
    return result


def latest_model(role: str) -> dict | None:
    require_permission(role, "view_predictions")
    return repository.latest_model()


def list_models(role: str) -> list[dict]:
    require_permission(role, "view_predictions")
    return repository.list_models()


def get_model(role: str, model_id: Any) -> dict | None:
    require_permission(role, "view_predictions")
    model_id = _integer(model_id, "Snapshot", minimum=1)
    return repository.get_model(model_id)


def list_products(role: str) -> list[dict]:
    require_permission(role, "view_predictions")
    return repository.list_products()


def historical_ranges(role: str, product_id: Any) -> dict | None:
    require_permission(role, "view_predictions")
    product_id = _integer(product_id, "Produk", minimum=1)
    return repository.historical_ranges(product_id)


def get_prediction_for_period(role: str, product_id: Any, year: Any, month: Any) -> dict | None:
    require_permission(role, "view_predictions")
    product_id = _integer(product_id, "Produk", minimum=1)
    year = _integer(year, "Tahun", minimum=2000, maximum=2100)
    month = _integer(month, "Bulan", minimum=1, maximum=12)
    return repository.get_for_period(product_id, year, month)


def list_predictions(role: str, *, product_id: Any | None = None) -> list[dict]:
    require_permission(role, "view_predictions")
    if product_id in (None, 0, "0"):
        product_id = None
    else:
        product_id = _integer(product_id, "Produk", minimum=1)
    return repository.list_predictions(product_id=product_id)


def calculate_prediction(
    role: str, product_id: Any, year: Any, month: Any, production: Any, transactions: Any,
    model_id: Any | None = None, nilai_penjualan: Any | None = None,
) -> dict:
    require_permission(role, "create_prediction")
    product_id = _integer(product_id, "Produk", minimum=1)
    year = _integer(year, "Tahun", minimum=2000, maximum=2100)
    month = _integer(month, "Bulan", minimum=1, maximum=12)
    production = _integer(production, "Jumlah produksi (X1)", maximum=4_294_967_295)
    transactions = _integer(transactions, "Jumlah transaksi", maximum=4_294_967_295)

    product = next((row for row in repository.list_products() if int(row["id"]) == product_id), None)
    if product is None:
        raise ValueError("Produk wajib dipilih dan harus berstatus aktif.")
    if model_id in (None, "", 0, "0"):
        raise ValueError("Pilih snapshot regresi secara eksplisit.")
    model_id = _integer(model_id, "Snapshot", minimum=1)
    model = repository.get_model(int(model_id))
    if model is None:
        raise NoSavedModelError("Snapshot regresi yang dipilih tidak tersedia.")

    model_type = model.get("model_type") or "2_variable"
    if model_type not in {"2_variable", "3_variable"}:
        raise ValueError("Tipe model snapshot tidak valid.")

    intercept = Decimal(str(model["konstanta_a"]))
    coefficient_x1 = Decimal(str(model["koefisien_b1"]))
    coefficient_x2 = Decimal(str(model["koefisien_b2"]))
    estimate = intercept + coefficient_x1 * Decimal(production)
    revenue_million = None
    if model_type == "3_variable":
        if nilai_penjualan is None or str(nilai_penjualan).strip() == "":
            raise ValueError("Nilai Penjualan X2 dalam juta Rupiah wajib diisi.")
        try:
            revenue_million = Decimal(str(nilai_penjualan))
        except Exception as exc:
            raise ValueError("Nilai Penjualan X2 harus berupa angka.") from exc
        if not revenue_million.is_finite() or revenue_million < 0:
            raise ValueError("Nilai Penjualan X2 harus angka nonnegatif.")
        raw_coefficient_x3 = model.get("koefisien_b3")
        if raw_coefficient_x3 is None or str(raw_coefficient_x3).strip() == "":
            raise ValueError("Koefisien b3 pada snapshot model 3 variabel wajib tersedia.")
        try:
            coefficient_x3 = Decimal(str(raw_coefficient_x3))
        except Exception as exc:
            raise ValueError("Koefisien b3 pada snapshot model 3 variabel tidak valid.") from exc
        if not coefficient_x3.is_finite():
            raise ValueError("Koefisien b3 pada snapshot model 3 variabel tidak valid.")
        estimate += coefficient_x2 * revenue_million
        estimate += coefficient_x3 * Decimal(transactions)
    else:
        estimate += coefficient_x2 * Decimal(transactions)

    rounded = int(estimate.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    def term(coefficient: Decimal, variable: str) -> str:
        sign = "+" if coefficient >= 0 else "−"
        return f" {sign} {abs(coefficient):.10f}{variable}"

    if model_type == "3_variable":
        variables = [term(coefficient_x1, "X1"), term(coefficient_x2, "X2"), term(coefficient_x3, "X3")]
    else:
        variables = [term(coefficient_x1, "X1"), term(coefficient_x2, "X2")]
    equation = f"Y = {intercept:.10f}" + "".join(variables)

    ranges = repository.historical_ranges(product_id) or {}
    warnings = []
    if model_type == "3_variable":
        checks = (
            ("x1", production, "X1 (produksi)"),
            ("x3", transactions, "X3 (transaksi)"),
        )
    else:
        checks = (
            ("x1", production, "X1 (produksi)"),
            ("x2", transactions, "X2 (transaksi)"),
        )
    for field, value, label in checks:
        lower, upper = ranges.get(f"{field}_min"), ranges.get(f"{field}_max")
        if lower is not None and upper is not None and not int(lower) <= value <= int(upper):
            warnings.append(f"{label}={value} di luar rentang historis produk ini ({lower}–{upper}).")
    if estimate < 0:
        warnings.append("Hasil model negatif dan tidak realistis sebagai jumlah unit; nilai matematis tetap dipertahankan.")
    if estimate > production:
        warnings.append("Estimasi melebihi jumlah produksi yang direncanakan; nilai model tidak dibatasi otomatis.")

    return {
        "produk_id": product_id,
        "nama_produk": product["nama_produk"],
        "kode_produk": product["kode_produk"],
        "tahun": year,
        "bulan": month,
        "jumlah_produksi": production,
        "jumlah_transaksi": transactions,
        "nilai_penjualan": revenue_million,
        "model_type": model_type,
        "prediksi_kontinu": estimate,
        "prediksi_pembulatan": rounded,
        "model_id": int(model["id"]),
        "model_name": model["model_name"],
        "model_version": model["model_version"],
        "waktu_analisis": model["waktu_analisis"],
        "persamaan_regresi": equation,
        "prediksi_pada": datetime.now(),
        "historical_ranges": ranges,
        "warnings": warnings,
    }


def save_prediction(
    role: str, actor_id: Any, *, product_id: Any, year: Any, month: Any,
    production: Any, transactions: Any, replace_existing: bool = False,
    model_id: Any | None = None, nilai_penjualan: Any | None = None,
) -> dict:
    require_permission(role, "update_prediction" if replace_existing else "create_prediction")
    actor_id = _integer(actor_id, "ID pengguna", minimum=1)
    if isinstance(replace_existing, str):
        raise ValueError("Pilihan memperbarui prediksi tidak valid.")
    result = calculate_prediction(
        role, product_id, year, month, production, transactions,
        model_id=model_id, nilai_penjualan=nilai_penjualan,
    )
    existing = repository.get_for_period(result["produk_id"], result["tahun"], result["bulan"])
    if existing and not replace_existing:
        raise DuplicatePredictionError(existing)
    if not existing and replace_existing:
        raise ValueError("Prediksi lama sudah tidak tersedia. Simpan sebagai prediksi baru.")
    values = (
        result["produk_id"], result["model_id"], actor_id, result["tahun"], result["bulan"],
        result["jumlah_produksi"], result["jumlah_transaksi"], result["prediksi_kontinu"],
        result["prediksi_pembulatan"], result.get("nilai_penjualan"),
    )
    if existing:
        repository.replace_prediction(values)
    else:
        try:
            repository.insert_prediction(values)
        except Exception as exc:
            if getattr(exc, "errno", None) == 1062:
                current = repository.get_for_period(result["produk_id"], result["tahun"], result["bulan"])
                if current:
                    raise DuplicatePredictionError(current) from exc
            raise
    saved = repository.get_for_period(result["produk_id"], result["tahun"], result["bulan"])
    return saved


def delete_prediction(role: str, prediction_id: Any) -> None:
    require_permission(role, "delete_prediction")
    prediction_id = _integer(prediction_id, "ID prediksi", minimum=1)
    repository.delete_prediction(prediction_id)


def generate_batch_predictions(
    role: str,
    model_id: Any,
    target_year: Any,
    *,
    source_year: Any | None = None,
) -> dict:
    """Hitung prediksi otomatis 12 bulan untuk seluruh produk aktif berdasarkan data bulan sebelumnya."""
    require_permission(role, "create_prediction")
    target_year = _integer(target_year, "Tahun prediksi", minimum=2000, maximum=2100)
    if model_id in (None, "", 0, "0"):
        raise ValueError("Pilih hasil analisis regresi terlebih dahulu.")
    model_id = _integer(model_id, "Snapshot", minimum=1)
    model = repository.get_model(int(model_id))
    if model is None:
        raise NoSavedModelError("Snapshot regresi yang dipilih tidak tersedia.")

    products = repository.list_products()
    if not products:
        raise ValueError("Tidak ada produk aktif untuk diprediksi.")

    sales_rows = sales_service.list_sales(role)
    available_years = sorted({int(row["tahun"]) for row in sales_rows})
    if not available_years:
        raise ValueError("Belum ada data penjualan historis untuk dijadikan acuan prediksi otomatis.")

    if source_year is None:
        resolved_source_year = (target_year - 1) if (target_year - 1) in available_years else available_years[-1]
    else:
        resolved_source_year = _integer(source_year, "Tahun data acuan", minimum=2000, maximum=2100)

    source_map: dict[tuple[int, int], dict] = {}
    for row in sales_rows:
        if int(row["tahun"]) == resolved_source_year:
            source_map[(int(row["produk_id"]), int(row["bulan"]))] = row

    model_type = model.get("model_type") or "2_variable"
    items: list[dict] = []
    skipped: list[dict] = []
    matrix: list[dict] = []
    monthly_totals = {month: 0 for month in range(1, 13)}

    for product in sorted(products, key=lambda row: row["nama_produk"].casefold()):
        produk_id = int(product["id"])
        row_months: dict[int, int | None] = {}
        row_total = 0
        for target_month in range(1, 13):
            source_month = 12 if target_month == 1 else target_month - 1
            src = source_map.get((produk_id, source_month))
            if src is None:
                row_months[target_month] = None
                skipped.append({
                    "nama_produk": product["nama_produk"],
                    "target_bulan": target_month,
                    "source_bulan": source_month,
                    "alasan": f"Data historis bulan {source_month}/{resolved_source_year} tidak ditemukan.",
                })
                continue
            if src.get("jumlah_produksi") is None or src.get("jumlah_transaksi") is None:
                row_months[target_month] = None
                skipped.append({
                    "nama_produk": product["nama_produk"],
                    "target_bulan": target_month,
                    "source_bulan": source_month,
                    "alasan": f"Produksi atau transaksi bulan {source_month}/{resolved_source_year} kosong.",
                })
                continue
            revenue_million = None
            if model_type == "3_variable":
                raw_rev = src.get("nilai_penjualan")
                if raw_rev is None:
                    row_months[target_month] = None
                    skipped.append({
                        "nama_produk": product["nama_produk"],
                        "target_bulan": target_month,
                        "source_bulan": source_month,
                        "alasan": f"Nilai Penjualan bulan {source_month}/{resolved_source_year} kosong.",
                    })
                    continue
                revenue_million = Decimal(str(raw_rev)) / Decimal("1000000")

            calc = calculate_prediction(
                role,
                produk_id,
                target_year,
                target_month,
                int(src["jumlah_produksi"]),
                int(src["jumlah_transaksi"]),
                model_id=model_id,
                nilai_penjualan=revenue_million,
            )
            calc["source_year"] = resolved_source_year
            calc["source_month"] = source_month
            items.append(calc)
            rounded = int(calc["prediksi_pembulatan"])
            row_months[target_month] = rounded
            row_total += rounded
            monthly_totals[target_month] += rounded

        matrix.append({
            "produk_id": produk_id,
            "kode_produk": product["kode_produk"],
            "nama_produk": product["nama_produk"],
            "months": row_months,
            "total": row_total,
        })

    if not items:
        raise ValueError(
            f"Tidak ada data acuan yang lengkap pada tahun {resolved_source_year} untuk model ini."
        )

    return {
        "model": model,
        "model_type": model_type,
        "target_year": target_year,
        "source_year": resolved_source_year,
        "items": items,
        "skipped": skipped,
        "matrix": matrix,
        "monthly_totals": monthly_totals,
        "grand_total": sum(monthly_totals.values()),
    }


def save_batch_predictions(
    role: str,
    actor_id: Any,
    items: list[dict],
    *,
    replace_existing: bool = True,
) -> dict:
    """Simpan seluruh hasil prediksi batch ke tabel prediksi_penjualan."""
    require_permission(role, "create_prediction")
    if replace_existing:
        require_permission(role, "update_prediction")
    actor_id = _integer(actor_id, "ID pengguna", minimum=1)
    if not items:
        raise ValueError("Tidak ada item prediksi untuk disimpan.")

    inserted = 0
    updated = 0
    skipped_existing = 0
    for item in items:
        existing = repository.get_for_period(int(item["produk_id"]), int(item["tahun"]), int(item["bulan"]))
        if existing and not replace_existing:
            skipped_existing += 1
            continue
        save_prediction(
            role,
            actor_id,
            product_id=item["produk_id"],
            year=item["tahun"],
            month=item["bulan"],
            production=item["jumlah_produksi"],
            transactions=item["jumlah_transaksi"],
            replace_existing=bool(existing),
            model_id=item["model_id"],
            nilai_penjualan=item.get("nilai_penjualan"),
        )
        if existing:
            updated += 1
        else:
            inserted += 1

    return {
        "inserted": inserted,
        "updated": updated,
        "skipped_existing": skipped_existing,
        "total_saved": inserted + updated,
    }
