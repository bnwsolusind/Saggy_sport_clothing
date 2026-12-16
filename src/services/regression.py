"""Analisis regresi pada seluruh kumpulan observasi yang dipilih Admin."""

from calendar import monthrange
from datetime import date
from decimal import Decimal
import json
import math
from typing import Any

import numpy as np
import statsmodels.api as sm
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.permissions import require_permission
from src.repositories import regression as repository
from src.services import sales as sales_service

MODEL_2_VARIABLE = "2_variable"
MODEL_3_VARIABLE = "3_variable"
MODEL_TYPES = {MODEL_2_VARIABLE, MODEL_3_VARIABLE}
PREDICTOR_FIELDS = ("jumlah_produksi", "jumlah_transaksi")
PREDICTOR_FIELDS_2 = PREDICTOR_FIELDS
PREDICTOR_FIELDS_3 = ("jumlah_produksi", "nilai_penjualan_juta_rupiah", "jumlah_transaksi")
TARGET_FIELD = "jumlah_terjual"
X2_SCALE = 1_000_000
X2_UNIT = "Juta Rupiah"


class RegressionDataError(ValueError):
    """Data historis belum memenuhi syarat untuk menjalankan model."""


def _model_type(value: Any) -> str:
    if value not in MODEL_TYPES:
        raise ValueError("model_type harus 2_variable atau 3_variable.")
    return str(value)


def _nonnegative_number(value: Any, label: str) -> float:
    if value is None or isinstance(value, bool):
        raise ValueError(f"{label} kosong atau bukan numerik")
    if not isinstance(value, (int, float, Decimal, np.number, str)):
        raise ValueError(f"{label} bukan bertipe numerik")
    try:
        numeric = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} bukan angka numerik") from exc
    if not math.isfinite(numeric):
        raise ValueError(f"{label} bukan angka finite")
    if numeric < 0:
        raise ValueError(f"{label} tidak boleh negatif")
    return numeric


def _number(value: Any, label: str) -> int:
    if value is None or isinstance(value, bool):
        raise ValueError(f"{label} kosong atau bukan numerik")
    if not isinstance(value, (int, float, Decimal, np.number)):
        raise ValueError(f"{label} bukan bertipe numerik")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{label} bukan angka finite")
    if numeric < 0:
        raise ValueError(f"{label} tidak boleh negatif")
    if not numeric.is_integer():
        raise ValueError(f"{label} harus bilangan bulat")
    return int(numeric)


def validate_historical_rows(
    rows: list[dict[str, Any]], model_type: str = MODEL_2_VARIABLE,
) -> list[dict[str, Any]]:
    """Validasi dinamis seluruh data penjualan tanpa batasan jumlah produk/tahun tetap."""
    model_type = _model_type(model_type)
    if not rows:
        raise RegressionDataError("Belum ada data penjualan yang tersedia untuk dianalisis.")

    seen: set[tuple[int, int, int]] = set()
    duplicate_keys = []
    for row in rows:
        key = (int(row["produk_id"]), int(row["tahun"]), int(row["bulan"]))
        if key in seen:
            duplicate_keys.append(key)
        seen.add(key)
    if duplicate_keys:
        raise RegressionDataError(f"Ditemukan {len(duplicate_keys)} observasi produk-periode duplikat.")

    issues: list[str] = []
    valid_rows: list[dict[str, Any]] = []
    invalid_rows = 0
    for index, row in enumerate(rows, start=1):
        row_issues: list[str] = []
        year, month = row.get("tahun"), row.get("bulan")
        if (
            not isinstance(year, (int, np.integer))
            or isinstance(year, bool)
            or not 2000 <= int(year) <= 2100
            or not isinstance(month, (int, np.integer))
            or isinstance(month, bool)
            or not 1 <= int(month) <= 12
        ):
            row_issues.append("periode tahun/bulan tidak valid")
        values = {}
        for field, label in (
            ("jumlah_produksi", "X1"),
            ("jumlah_transaksi", "X2 transaksi"),
            ("jumlah_terjual", "Y"),
        ):
            try:
                values[field] = _number(row.get(field), label)
            except (TypeError, ValueError, OverflowError) as exc:
                row_issues.append(str(exc))
        if model_type == MODEL_3_VARIABLE:
            try:
                values["nilai_penjualan"] = _nonnegative_number(row.get("nilai_penjualan"), "X2 Nilai Penjualan")
            except (TypeError, ValueError, OverflowError) as exc:
                row_issues.append(str(exc))
        if row_issues:
            invalid_rows += 1
            issues.append(f"Baris {index}: {', '.join(row_issues)}")
            continue
        valid_rows.append({**row, **values, "tahun": int(year), "bulan": int(month)})

    if invalid_rows:
        issues.insert(0, f"{invalid_rows} observasi memiliki nilai/tipe/periode tidak valid dan tidak digunakan.")
    min_required_rows = 5 if model_type == MODEL_3_VARIABLE else 4
    if len(valid_rows) < min_required_rows:
        issues.append(f"Data belum cukup; minimal diperlukan {min_required_rows} catatan penjualan valid.")
    if issues:
        summary = "\n".join(f"• {issue}" for issue in issues[:8])
        raise RegressionDataError(summary)
    return sorted(valid_rows, key=lambda row: (row["tahun"], row["bulan"], row["nama_produk"].casefold()))


def calculate_mape(actual: list[float] | np.ndarray, predicted: list[float] | np.ndarray) -> float | None:
    """MAPE tidak didefinisikan jika ada Y aktual nol."""
    y_true = np.asarray(actual, dtype=float)
    y_pred = np.asarray(predicted, dtype=float)
    if y_true.size == 0 or y_true.shape != y_pred.shape or np.any(y_true == 0):
        return None
    if not np.all(np.isfinite(y_true)) or not np.all(np.isfinite(y_pred)):
        return None
    return float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100)


def _safe_float(value: Any) -> float | None:
    number = float(value)
    return number if math.isfinite(number) else None


def _equation(intercept: float, b1: float, b2: float) -> str:
    def term(value: float, variable: str) -> str:
        operator = "+" if value >= 0 else "−"
        return f" {operator} {abs(value):.6f}{variable}"
    return f"Y = {intercept:.6f}{term(b1, 'X1')}{term(b2, 'X2')}"


def _equation_multi(intercept: float, coefficients: list[float], variables: list[str]) -> str:
    def term(value: float, variable: str) -> str:
        operator = "+" if value >= 0 else "−"
        return f" {operator} {abs(value):.6f}{variable}"
    return f"Y = {intercept:.6f}" + "".join(term(value, variable) for value, variable in zip(coefficients, variables))


def fit_regression(
    rows: list[dict[str, Any]], model_type: str = MODEL_2_VARIABLE,
) -> dict[str, Any]:
    """Fit OLS pada satu kumpulan observasi terpilih tanpa membuat data latih/uji."""
    model_type = _model_type(model_type)
    valid_rows = validate_historical_rows(rows, model_type)
    periods = sorted({(row["tahun"], row["bulan"]) for row in valid_rows})
    selected_data = list(valid_rows)
    analysis_periods = periods

    is_3_variable = model_type == MODEL_3_VARIABLE
    minimum_rows = 4 if is_3_variable else 3
    if len(selected_data) < minimum_rows:
        raise RegressionDataError(
            f"Data terpilih terlalu sedikit ({len(selected_data)} baris); minimal diperlukan {minimum_rows} observasi."
        )
    predictor_fields = PREDICTOR_FIELDS_3 if is_3_variable else PREDICTOR_FIELDS_2
    variables = ["X1", "X2", "X3"] if is_3_variable else ["X1", "X2"]

    def predictor_values(row: dict[str, Any]) -> list[float]:
        if is_3_variable:
            return [
                float(row["jumlah_produksi"]),
                float(row["nilai_penjualan"]) / X2_SCALE,
                float(row["jumlah_transaksi"]),
            ]
        return [float(row["jumlah_produksi"]), float(row["jumlah_transaksi"])]

    x_data = np.asarray([predictor_values(row) for row in selected_data], dtype=float)
    y_data = np.asarray([row[TARGET_FIELD] for row in selected_data], dtype=float)
    sklearn_model = LinearRegression(fit_intercept=True)
    sklearn_model.fit(x_data, y_data)
    y_data_pred = sklearn_model.predict(x_data)

    ols_x_data = sm.add_constant(x_data, has_constant="add")
    ols_model = sm.OLS(y_data, ols_x_data).fit()
    params = np.asarray(ols_model.params, dtype=float)
    coefficients = [float(value) for value in sklearn_model.coef_]
    intercept = float(sklearn_model.intercept_)
    if not np.allclose(params, [intercept, *coefficients], rtol=1e-7, atol=1e-7):
        raise RuntimeError("Koefisien scikit-learn dan statsmodels tidak konsisten.")

    selected_r2 = float(r2_score(y_data, y_data_pred))
    test_r2 = None
    predictors = x_data.shape[1]
    adjusted_r2 = (
        1 - (1 - selected_r2) * (len(y_data) - 1) / (len(y_data) - predictors - 1)
        if len(y_data) > predictors + 1 else None
    )
    mae = float(mean_absolute_error(y_data, y_data_pred))
    mse = float(mean_squared_error(y_data, y_data_pred))
    rmse = float(np.sqrt(mse))
    mape = calculate_mape(y_data, y_data_pred)

    coefficient_names = ["Konstanta (a)", "X1 — Jumlah Produksi"]
    if is_3_variable:
        coefficient_names.extend(["X2 — Nilai Penjualan (juta Rupiah)", "X3 — Jumlah Transaksi"])
    else:
        coefficient_names.append("X2 — Jumlah Transaksi")
    confidence = np.asarray(ols_model.conf_int(), dtype=float)
    inference = {}
    for index, name in enumerate(coefficient_names):
        inference[name] = {
            "koefisien": _safe_float(ols_model.params[index]),
            "standard_error": _safe_float(ols_model.bse[index]),
            "t": _safe_float(ols_model.tvalues[index]),
            "p_value": _safe_float(ols_model.pvalues[index]),
            "ci_95_bawah": _safe_float(confidence[index, 0]),
            "ci_95_atas": _safe_float(confidence[index, 1]),
        }

    points = []
    monthly: dict[tuple[int, int], dict[str, float]] = {}
    for row, actual, predicted in zip(selected_data, y_data, y_data_pred):
        year, month = int(row["tahun"]), int(row["bulan"])
        actual_value, predicted_value = float(actual), float(predicted)
        point = {
            "produk_id": int(row["produk_id"]),
            "nama_produk": row["nama_produk"],
            "tahun": year,
            "bulan": month,
            "jumlah_produksi": int(row["jumlah_produksi"]),
            "jumlah_transaksi": int(row["jumlah_transaksi"]),
            "aktual": actual_value,
            "prediksi": predicted_value,
            "residual": actual_value - predicted_value,
        }
        if is_3_variable:
            point["nilai_penjualan"] = float(row["nilai_penjualan"])
        points.append(point)
        aggregate = monthly.setdefault((year, month), {"aktual": 0.0, "prediksi": 0.0})
        aggregate["aktual"] += actual_value
        aggregate["prediksi"] += predicted_value
    monthly_points = [
        {"tahun": year, "bulan": month, **values}
        for (year, month), values in sorted(monthly.items())
    ]
    observations = [
        {
            "produk_id": int(row["produk_id"]),
            "nama_produk": row["nama_produk"], "tahun": int(row["tahun"]), "bulan": int(row["bulan"]),
            "jumlah_produksi": int(row["jumlah_produksi"]),
            "jumlah_transaksi": int(row["jumlah_transaksi"]),
            "jumlah_terjual": int(row["jumlah_terjual"]),
            **({"nilai_penjualan": float(row["nilai_penjualan"])} if is_3_variable else {}),
        }
        for row in valid_rows
    ]

    selected_data_start = date(analysis_periods[0][0], analysis_periods[0][1], 1)
    selected_data_end_period = analysis_periods[-1]
    selected_data_end = date(selected_data_end_period[0], selected_data_end_period[1], monthrange(*selected_data_end_period)[1])
    equation = _equation_multi(intercept, coefficients, variables)
    evaluation_desc = "Satu kumpulan data terpilih; koefisien dan metrik dihitung pada kumpulan observasi yang sama (in-sample)."
    details = {
        "model_type": model_type,
        "variabel": (
            ["X1 Jumlah Produksi", "X2 Nilai Penjualan (juta Rupiah)", "X3 Jumlah Transaksi", "Y Jumlah Produk Terjual"]
            if is_3_variable else ["X1 Jumlah Produksi", "X2 Jumlah Transaksi", "Y Jumlah Produk Terjual"]
        ),
        "x2_scale": X2_SCALE if is_3_variable else 1,
        "x2_unit": X2_UNIT if is_3_variable else "Jumlah Transaksi",
        "predictor_fields": list(predictor_fields),
        "evaluation_mode": "selected_data_in_sample",
        "evaluation_description": evaluation_desc,
        "analysis_months": [f"{year:04d}-{month:02d}" for year, month in analysis_periods],
        "jumlah_data_dikeluarkan": 0,
        "mape_valid_count": len(y_data) if mape is not None else 0,
        "mape_status": "MAPE dihitung pada data terpilih; seluruh Y aktual bukan nol." if mape is not None
            else "MAPE tidak dihitung karena terdapat Y aktual nol atau data metrik tidak valid.",
        "inferensi_data_terpilih": inference,
        "titik_analisis": points,
        "agregasi_analisis_bulanan": monthly_points,
        "observasi": observations,
        "catatan": (
            "Koefisien dihitung dengan rumus kuadrat terkecil (OLS) pada data terpilih; "
            f"hasil mencakup {len(periods)} periode bulanan ({len(valid_rows)} catatan penjualan) "
            "dan menunjukkan hubungan statistik, bukan bukti sebab-akibat."
        ),
    }
    return {
        "model_version": "linear-regression-selected-data-v2",
        "model_type": model_type,
        "jumlah_observasi": len(valid_rows),
        "jumlah_data_analisis": len(valid_rows),
        "jumlah_baris_latih": 0,
        "jumlah_baris_uji": 0,
        "train_mulai": selected_data_start,
        "train_selesai": selected_data_end,
        "test_mulai": None,
        "test_selesai": None,
        "konstanta_a": intercept,
        "koefisien_b1": coefficients[0] if len(coefficients) > 0 else None,
        "koefisien_b2": coefficients[1] if len(coefficients) > 1 else None,
        "koefisien_b3": coefficients[2] if is_3_variable and len(coefficients) > 2 else None,
        "persamaan_regresi": equation,
        "r2_train": selected_r2,
        "adjusted_r2": adjusted_r2,
        "r2_test": test_r2,
        "mae": mae,
        "mse": mse,
        "rmse": rmse,
        "mape": mape,
        "details": details,
    }


def compute_current_analysis(
    role: str, model_type: str = MODEL_2_VARIABLE, *,
    period_start: tuple[int, int] | None = None, period_end: tuple[int, int] | None = None,
    product_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Hitung model terbaru secara dinamis dari data di database; memerlukan izin Admin."""
    require_permission(role, "run_regression")
    model_type = _model_type(model_type)
    rows = sales_service.list_sales(role)
    if period_start is not None and period_end is not None and period_start > period_end:
        raise ValueError("Periode awal tidak boleh melewati periode akhir.")
    if period_start is not None:
        rows = [row for row in rows if (int(row["tahun"]), int(row["bulan"])) >= period_start]
    if period_end is not None:
        rows = [row for row in rows if (int(row["tahun"]), int(row["bulan"])) <= period_end]
    if product_ids is not None:
        selected_ids = {int(product_id) for product_id in product_ids}
        rows = [row for row in rows if int(row["produk_id"]) in selected_ids]
    result = fit_regression(rows, model_type)
    result["details"]["data_scope"] = "all"
    result["details"]["period_start"] = list(period_start) if period_start else None
    result["details"]["period_end"] = list(period_end) if period_end else None
    result["details"]["product_ids"] = sorted({int(row["produk_id"]) for row in rows})
    result["details"]["produk_terpilih"] = sorted({row["nama_produk"] for row in rows})
    return result


def run_and_save(
    role: str, actor_id: int, model_type: str = MODEL_2_VARIABLE, *,
    analysis_name: str,
    period_start: tuple[int, int] | None = None, period_end: tuple[int, int] | None = None,
    product_ids: list[int] | None = None,
) -> dict[str, Any]:
    require_permission(role, "run_regression")
    model_type = _model_type(model_type)
    result = compute_current_analysis(
        role, model_type, period_start=period_start,
        period_end=period_end, product_ids=product_ids,
    )
    return save_analysis_result(role, actor_id, result, analysis_name=analysis_name)


def save_analysis_result(
    role: str, actor_id: int, result: dict[str, Any], *, analysis_name: str = "",
) -> dict[str, Any]:
    """Simpan hasil analisis yang sudah dihitung Admin tanpa menghitung ulang."""
    require_permission(role, "run_regression")
    if isinstance(actor_id, bool) or not isinstance(actor_id, int) or actor_id <= 0:
        raise ValueError("ID Admin tidak valid.")
    if not isinstance(analysis_name, str) or not analysis_name.strip():
        raise ValueError("Nama analisis wajib diisi.")
    analysis_name = analysis_name.strip()
    if len(analysis_name) > 120:
        raise ValueError("Nama analisis maksimal 120 karakter.")
    if not isinstance(result, dict) or not result.get("details", {}).get("observasi"):
        raise ValueError("Hasil analisis tidak valid atau tidak memiliki observasi.")
    _model_type(result.get("model_type"))
    result_id = repository.save_result(actor_id, result, analysis_name)
    return get_result(role, result_id)


def list_saved_results(role: str) -> list[dict[str, Any]]:
    require_permission(role, "view_regression")
    return repository.list_results()


def get_result(role: str, result_id: int) -> dict[str, Any] | None:
    require_permission(role, "view_regression")
    if isinstance(result_id, bool) or not isinstance(result_id, int) or result_id <= 0:
        raise ValueError("ID hasil analisis tidak valid.")
    return repository.get_result(result_id)


def latest_saved_result(role: str) -> dict[str, Any] | None:
    require_permission(role, "view_regression")
    return repository.latest_result()
