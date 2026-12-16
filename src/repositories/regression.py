"""Penyimpanan snapshot analisis regresi dan pengambilan historinya."""

import json
from datetime import date
from typing import Any

from src.db import cursor

RESULT_COLUMNS = (
    "id, created_by, model_name, model_version, waktu_analisis, jumlah_observasi, "
    "train_mulai, train_selesai, test_mulai, test_selesai, jumlah_baris_latih, "
    "jumlah_baris_uji, model_type, konstanta_a, koefisien_b1, koefisien_b2, koefisien_b3, "
    "persamaan_regresi, r2, adjusted_r2, r2_test, mae, mse, rmse, mape, konfigurasi_json, created_at"
)


def save_result(actor_id: int, result: dict[str, Any], model_name: str) -> int:
    details = result["details"]
    details_json = json.dumps(details, ensure_ascii=False, allow_nan=False)
    product_ids = sorted({
        int(row["produk_id"])
        for row in details.get("observasi", [])
        if row.get("produk_id") is not None
    })
    if not product_ids:
        product_ids = sorted({int(row["produk_id"]) for row in details.get("titik_uji", [])})
    if not product_ids:
        raise ValueError("Snapshot regresi tidak memiliki referensi produk.")
    with cursor() as db_cursor:
        db_cursor.execute(
            "INSERT INTO hasil_regresi (created_by, model_name, model_version, jumlah_observasi, "
            "train_mulai, train_selesai, test_mulai, test_selesai, jumlah_baris_latih, "
            "jumlah_baris_uji, model_type, konstanta_a, koefisien_b1, koefisien_b2, koefisien_b3, "
            "persamaan_regresi, r2, adjusted_r2, r2_test, mae, mse, rmse, mape, konfigurasi_json) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
            "%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                actor_id,
                model_name,
                result["model_version"],
                result["jumlah_observasi"],
                result["train_mulai"],
                result["train_selesai"],
                result["test_mulai"],
                result["test_selesai"],
                result["jumlah_baris_latih"],
                result["jumlah_baris_uji"],
                result.get("model_type", "2_variable"),
                result["konstanta_a"],
                result["koefisien_b1"],
                result["koefisien_b2"],
                result.get("koefisien_b3"),
                result["persamaan_regresi"],
                result["r2_train"],
                result["adjusted_r2"],
                result["r2_test"],
                result["mae"],
                result["mse"],
                result["rmse"],
                result["mape"],
                details_json,
            ),
        )
        result_id = int(db_cursor.lastrowid)
        for product_id in product_ids:
            db_cursor.execute(
                "INSERT INTO hasil_regresi_produk (hasil_regresi_id, produk_id) VALUES (%s, %s)",
                (result_id, product_id),
            )
        return result_id


def get_result(result_id: int) -> dict[str, Any] | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(f"SELECT {RESULT_COLUMNS} FROM hasil_regresi WHERE id = %s", (result_id,))
        row = db_cursor.fetchone()
    return _decode(row)


def latest_result() -> dict[str, Any] | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(f"SELECT {RESULT_COLUMNS} FROM hasil_regresi ORDER BY waktu_analisis DESC, id DESC LIMIT 1")
        row = db_cursor.fetchone()
    return _decode(row)


def list_results(limit: int = 50) -> list[dict[str, Any]]:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT h.id, h.created_by, u.username, h.model_name, h.model_version, h.model_type, h.waktu_analisis, "
            "h.jumlah_observasi, h.jumlah_baris_latih, h.jumlah_baris_uji, h.train_mulai, "
            "h.train_selesai, h.test_mulai, h.test_selesai "
            "FROM hasil_regresi h JOIN users u ON u.id = h.created_by "
            "ORDER BY h.waktu_analisis DESC, h.id DESC LIMIT %s",
            (limit,),
        )
        return list(db_cursor.fetchall())


def delete_result_for_test(result_id: int) -> None:
    """Hapus fixture analisis hanya dipakai oleh teardown test."""
    with cursor() as db_cursor:
        db_cursor.execute("DELETE FROM hasil_regresi_produk WHERE hasil_regresi_id = %s", (result_id,))
        db_cursor.execute("DELETE FROM hasil_regresi WHERE id = %s", (result_id,))


def _decode(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    raw = row.get("konfigurasi_json")
    if isinstance(raw, str) and raw:
        row["details"] = json.loads(raw)
    else:
        row["details"] = {}
    return row
