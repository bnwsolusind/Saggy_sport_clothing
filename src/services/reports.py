"""Penyusunan dataset laporan baca-saja dan rekap konsisten."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from src.permissions import require_permission
from src.repositories import reports as repository

MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
MEASURES = ("jumlah_produksi", "jumlah_transaksi", "jumlah_terjual")
MEASURE_LABELS = {
    "jumlah_produksi": "Jumlah Produksi (X1)",
    "jumlah_transaksi": "Jumlah Transaksi (X2)",
    "jumlah_terjual": "Jumlah Produk Terjual (Y)",
}


def _period(value: date | None, label: str) -> tuple[int, int] | None:
    if value is None:
        return None
    if not isinstance(value, date):
        raise ValueError(f"{label} laporan tidak valid.")
    return value.year, value.month


def _aggregate(rows: list[dict], key_fields: tuple[str, ...]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        groups.setdefault(key, []).append(row)
    output = []
    for key in sorted(groups):
        group_rows = groups[key]
        item = {field: value for field, value in zip(key_fields, key)}
        for measure in MEASURES:
            present = [int(row[measure]) for row in group_rows if row.get(measure) is not None]
            item[measure] = sum(present) if present else None
            item[f"{measure}_missing"] = len(group_rows) - len(present)
        revenue_values = [Decimal(str(row["nilai_penjualan"])) for row in group_rows
                          if row.get("nilai_penjualan") is not None]
        item["nilai_penjualan"] = sum(revenue_values, Decimal("0")) if revenue_values else None
        item["nilai_penjualan_missing"] = len(group_rows) - len(revenue_values)
        item["jumlah_observasi"] = len(group_rows)
        output.append(item)
    return output


def _interpretation(snapshot: dict | None) -> list[str]:
    if not snapshot:
        return []
    is_3_variable = (snapshot.get("model_type") or "2_variable") == "3_variable"
    if is_3_variable:
        terms = (
            ("koefisien_b1", "produksi (X1)", "variabel independen lain tetap"),
            ("koefisien_b2", "Nilai Penjualan (X2, juta Rupiah)", "variabel independen lain tetap"),
            ("koefisien_b3", "transaksi (X3)", "variabel independen lain tetap"),
        )
    else:
        terms = (
            ("koefisien_b1", "produksi (X1)", "jumlah transaksi tetap"),
            ("koefisien_b2", "transaksi (X2)", "jumlah produksi tetap"),
        )
    sentences = []
    for key, label, fixed in terms:
        raw = snapshot.get(key)
        if raw is None:
            continue
        coefficient = float(raw)
        direction = "positif" if coefficient >= 0 else "negatif"
        sentences.append(
            f"Koefisien {label} bernilai {coefficient:.10f} ({direction}); {fixed}, "
            "kenaikan satu unit prediktor mengubah estimasi Y sebesar nilai koefisien dalam model."
        )
    if snapshot.get("r2_test") is not None:
        sentences.append(f"R2 testing tersimpan: {float(snapshot['r2_test']):.10f}.")
    sentences.append("Hasil observasional ini menunjukkan hubungan model, bukan bukti sebab-akibat.")
    return sentences


def build_report(
    role: str, *, start_date: date | None = None, end_date: date | None = None,
    product_id: int | None = None, snapshot_id: int | None = None, data_scope: str | None = None,
) -> dict[str, Any]:
    require_permission(role, "view_reports")
    start_period, end_period = _period(start_date, "Tanggal awal"), _period(end_date, "Tanggal akhir")
    if start_period and end_period and start_period > end_period:
        raise ValueError("Tanggal awal laporan harus sebelum atau sama dengan tanggal akhir.")
    if product_id is not None:
        if isinstance(product_id, bool) or not isinstance(product_id, int) or product_id <= 0:
            raise ValueError("Filter produk tidak valid.")
    if data_scope is not None and data_scope not in {"research", "operasional"}:
        raise ValueError("Filter ruang lingkup tidak valid.")

    if role == "owner":
        predictions = repository.list_predictions(
            start_period=start_period, end_period=end_period, product_id=product_id,
        )
        products_by_id = {
            int(row["produk_id"]): {
                "id": int(row["produk_id"]),
                "kode_produk": row["kode_produk"],
                "nama_produk": row["nama_produk"],
            }
            for row in predictions
        }
        products = sorted(products_by_id.values(), key=lambda row: row["nama_produk"].casefold())
        selected_product = products_by_id.get(product_id) if product_id is not None else None
        if start_date and end_date:
            period_label = f"{MONTHS[start_date.month - 1]} {start_date.year} - {MONTHS[end_date.month - 1]} {end_date.year} (prediksi)"
        elif start_date:
            period_label = f"Mulai {MONTHS[start_date.month - 1]} {start_date.year} (prediksi)"
        elif end_date:
            period_label = f"Sampai {MONTHS[end_date.month - 1]} {end_date.year} (prediksi)"
        else:
            period_label = "Seluruh periode prediksi tersedia"
        return {
            "report_type": "predictions_only",
            "printed_at": datetime.now(),
            "start_date": start_date,
            "end_date": end_date,
            "period_label": period_label,
            "selected_product": selected_product,
            "products": products,
            "actual_sales": [],
            "actual_totals": {measure: 0 for measure in MEASURES},
            "actual_missing": {measure: 0 for measure in MEASURES},
            "monthly_summary": [],
            "product_summary": [],
            "scope_summary": [],
            "scope_totals": {},
            "prediction_count": len(predictions),
            "regression_snapshots": [],
            "regression_snapshot": None,
            "regression_interpretation": [],
            "predictions": predictions,
        }

    products = repository.list_products()
    actual_rows = repository.list_actual_sales(
        start_period=start_period, end_period=end_period, product_id=product_id, data_scope=data_scope,
    )
    predictions = repository.list_predictions(
        start_period=start_period, end_period=end_period, product_id=product_id,
    )
    snapshots = repository.list_regression_snapshots()
    snapshot = None
    if snapshot_id is not None:
        snapshot = next((row for row in snapshots if int(row["id"]) == int(snapshot_id)), None)
        if snapshot is None:
            raise ValueError("Snapshot regresi yang dipilih tidak tersedia.")
    elif snapshots:
        snapshot = snapshots[0]
    model_type = (snapshot.get("model_type") or "2_variable") if snapshot else "2_variable"

    monthly = _aggregate(actual_rows, ("tahun", "bulan"))
    by_product = _aggregate(actual_rows, ("produk_id", "kode_produk", "nama_produk"))
    scope_summary = _aggregate(
        [{**row, "data_scope": row.get("data_scope") or "research"} for row in actual_rows],
        ("data_scope",),
    )
    scope_totals = {
        scope: {
            measure: sum(
                int(row[measure]) for row in actual_rows
                if (row.get("data_scope") or "research") == scope and row.get(measure) is not None
            )
            for measure in MEASURES
        }
        for scope in ("research", "operasional")
    }
    totals = {measure: sum(int(row[measure]) for row in actual_rows if row.get(measure) is not None)
              for measure in MEASURES}
    revenues = [Decimal(str(row["nilai_penjualan"])) for row in actual_rows
                if row.get("nilai_penjualan") is not None]
    totals["nilai_penjualan"] = sum(revenues, Decimal("0")) if revenues else None
    missing = {measure: sum(row.get(measure) is None for row in actual_rows) for measure in MEASURES}
    missing["nilai_penjualan"] = sum(row.get("nilai_penjualan") is None for row in actual_rows)
    if start_date and end_date:
        period_label = f"{MONTHS[start_date.month - 1]} {start_date.year} - {MONTHS[end_date.month - 1]} {end_date.year} (basis bulanan)"
    elif start_date:
        period_label = f"Mulai {MONTHS[start_date.month - 1]} {start_date.year} (basis bulanan)"
    elif end_date:
        period_label = f"Sampai {MONTHS[end_date.month - 1]} {end_date.year} (basis bulanan)"
    else:
        period_label = "Seluruh periode tersedia"
    selected_product = next((p for p in products if product_id and int(p["id"]) == product_id), None)
    return {
        "printed_at": datetime.now(),
        "start_date": start_date,
        "end_date": end_date,
        "period_label": period_label,
        "model_type": model_type,
        "selected_product": selected_product,
        "products": products,
        "actual_sales": actual_rows,
        "actual_totals": totals,
        "actual_missing": missing,
        "monthly_summary": monthly,
        "product_summary": by_product,
        "scope_summary": scope_summary,
        "scope_totals": scope_totals,
        "prediction_count": len(predictions),
        "regression_snapshots": snapshots,
        "regression_snapshot": snapshot,
        "regression_interpretation": _interpretation(snapshot),
        "predictions": predictions,
    }


def month_name(month: int) -> str:
    return MONTHS[int(month) - 1]


def export_pdf(role: str, bundle: dict) -> bytes:
    require_permission(role, "download_reports")
    if role == "owner" and bundle.get("report_type") != "predictions_only":
        from src.permissions import AuthorizationError
        raise AuthorizationError("Owner hanya dapat mengekspor laporan prediksi penjualan.")
    from src.services.report_exports import build_pdf
    return build_pdf(bundle)


def export_excel(role: str, bundle: dict) -> bytes:
    require_permission(role, "download_reports")
    if role == "owner" and bundle.get("report_type") != "predictions_only":
        from src.permissions import AuthorizationError
        raise AuthorizationError("Owner hanya dapat mengekspor laporan prediksi penjualan.")
    from src.services.report_exports import build_excel
    return build_excel(bundle)
