"""Pengambilan, pemfilteran, dan agregasi data dashboard yang baca-saja."""

from collections import defaultdict
from typing import Any

from src.permissions import require_permission
from src.repositories import products as products_repository
from src.repositories import predictions as predictions_repository
from src.repositories import sales as sales_repository


def _month_key(row: dict[str, Any]) -> tuple[int, int]:
    return int(row["tahun"]), int(row["bulan"])


def build_product_trends(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Hitung ringkasan penjualan dan arah tren bulanan tiap produk secara dinamis."""
    per_product: dict[str, dict[tuple[int, int], int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        sold = row.get("jumlah_terjual")
        if sold is None:
            continue
        per_product[row["nama_produk"]][_month_key(row)] += int(sold)

    trends: list[dict[str, Any]] = []
    for name, monthly_map in per_product.items():
        points = sorted(monthly_map.items())
        if not points:
            continue
        values = [val for _, val in points]
        n = len(values)
        total = sum(values)
        average = total / n
        max_period, max_val = max(points, key=lambda item: (item[1], item[0]))
        min_period, min_val = min(points, key=lambda item: (item[1], item[0]))

        if n >= 2:
            mean_t = (n + 1) / 2.0
            mean_y = average
            numerator = sum(((idx + 1) - mean_t) * (val - mean_y) for idx, val in enumerate(values))
            denominator = sum(((idx + 1) - mean_t) ** 2 for idx in range(n))
            slope = numerator / denominator if denominator else 0.0
            if slope > 0.15:
                direction = "Naik"
            elif slope < -0.15:
                direction = "Menurun"
            else:
                direction = "Fluktuatif"
        else:
            slope = 0.0
            direction = "Data Terbatas"

        trends.append({
            "nama_produk": name,
            "jumlah_bulan": n,
            "total_terjual": total,
            "rata_rata": round(average, 2),
            "bulan_tertinggi": max_period,
            "nilai_tertinggi": max_val,
            "bulan_terendah": min_period,
            "nilai_terendah": min_val,
            "perubahan_per_bulan": round(slope, 2),
            "arah_tren": direction,
        })

    trends.sort(key=lambda item: (-item["total_terjual"], item["nama_produk"].casefold()))
    return trends


def aggregate_observations(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Agregasikan baris produk-bulan sekali, tanpa join/penjumlahan ganda."""
    monthly: dict[tuple[int, int], dict[str, int]] = defaultdict(
        lambda: {"jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0}
    )
    by_product: dict[str, dict[str, int]] = defaultdict(
        lambda: {"jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0}
    )
    by_scope: dict[str, dict[str, int]] = defaultdict(
        lambda: {"jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0}
    )
    scope_observations: dict[str, int] = defaultdict(int)
    totals = {"jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0}
    for row in rows:
        month_values = monthly[_month_key(row)]
        product_values = by_product[row["nama_produk"]]
        scope = row.get("data_scope") or "research"
        scope_values = by_scope[scope]
        scope_observations[scope] += 1
        for field in totals:
            value = row.get(field)
            if value is None:
                continue
            value = int(value)
            month_values[field] += value
            product_values[field] += value
            scope_values[field] += value
            totals[field] += value

    months = [
        {"tahun": year, "bulan": month, **values}
        for (year, month), values in sorted(monthly.items())
    ]
    product_rows = [
        {"nama_produk": name, **values}
        for name, values in sorted(by_product.items(), key=lambda item: item[0].casefold())
    ]
    scope_rows = [
        {"data_scope": scope, "jumlah_observasi": scope_observations[scope], **values}
        for scope, values in sorted(by_scope.items())
    ]
    top = max(product_rows, key=lambda row: (row["jumlah_terjual"], row["nama_produk"].casefold()), default=None)
    bottom = min(product_rows, key=lambda row: (row["jumlah_terjual"], row["nama_produk"].casefold()), default=None)
    return {
        "totals": totals,
        "jumlah_produk": len(product_rows),
        "jumlah_observasi": len(rows),
        "monthly": months,
        "by_product": product_rows,
        "by_scope": scope_rows,
        "product_trends": build_product_trends(rows),
        "top_product": top,
        "bottom_product": bottom,
    }


def dashboard_filter_options(role: str) -> dict[str, list]:
    require_permission(role, "view_dashboard")
    rows = sales_repository.list_sales()
    product_rows = products_repository.list_products()
    return {
        "years": sorted({int(row["tahun"]) for row in rows}, reverse=True),
        "products": product_rows,
    }


def dashboard_prediction_count(role: str) -> int:
    """Return prediction count visible on the dashboard without granting prediction-menu access."""
    require_permission(role, "view_dashboard")
    return len(predictions_repository.list_predictions())


def build_dashboard(
    role: str,
    *,
    year: int | None = None,
    month: int | None = None,
    product_id: int | None = None,
    data_scope: str | None = None,
) -> dict[str, Any]:
    require_permission(role, "view_dashboard")
    rows = sales_repository.list_sales()
    if year is not None:
        rows = [row for row in rows if int(row["tahun"]) == int(year)]
    if month is not None:
        rows = [row for row in rows if int(row["bulan"]) == int(month)]
    if product_id is not None:
        rows = [row for row in rows if int(row["produk_id"]) == int(product_id)]
    if data_scope is not None:
        if data_scope not in {"research", "operasional"}:
            raise ValueError("Filter ruang lingkup tidak valid.")
        rows = [row for row in rows if (row.get("data_scope") or "research") == data_scope]
    snapshot = aggregate_observations(rows)
    snapshot["rows"] = rows
    snapshot["selected_year"] = year
    snapshot["selected_month"] = month
    snapshot["selected_product_id"] = product_id
    return snapshot
