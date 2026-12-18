"""Query baca-saja untuk bahan laporan; data aktual/prediksi terpisah."""

import json

from src.db import cursor


def list_products() -> list[dict]:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, kode_produk, nama_produk, deskripsi, is_active, created_at, updated_at "
            "FROM produk ORDER BY nama_produk"
        )
        return list(db_cursor.fetchall())


def list_actual_sales(*, start_period=None, end_period=None, product_id=None, data_scope=None) -> list[dict]:
    conditions, params = [], []
    if start_period:
        year, month = start_period
        conditions.append("(s.tahun > %s OR (s.tahun = %s AND s.bulan >= %s))")
        params.extend((year, year, month))
    if end_period:
        year, month = end_period
        conditions.append("(s.tahun < %s OR (s.tahun = %s AND s.bulan <= %s))")
        params.extend((year, year, month))
    if product_id is not None:
        conditions.append("s.produk_id = %s")
        params.append(product_id)
    if data_scope is not None:
        conditions.append("s.data_scope = %s")
        params.append(data_scope)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT s.id, s.produk_id, p.kode_produk, p.nama_produk, s.tahun, s.bulan, "
            "s.jumlah_produksi, s.nilai_penjualan, s.jumlah_transaksi, s.jumlah_terjual, "
            "s.data_scope, s.catatan_sumber "
            "FROM penjualan s JOIN produk p ON p.id = s.produk_id" + where +
            " ORDER BY s.tahun, s.bulan, p.nama_produk",
            tuple(params),
        )
        return list(db_cursor.fetchall())


def list_regression_snapshots(limit: int = 100) -> list[dict]:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT h.id, h.created_by, u.username AS analyzed_by, h.model_name, h.model_version, "
            "h.model_type, h.waktu_analisis, h.jumlah_observasi, h.train_mulai, h.train_selesai, h.test_mulai, "
            "h.test_selesai, h.jumlah_baris_latih, h.jumlah_baris_uji, h.konstanta_a, "
            "h.koefisien_b1, h.koefisien_b2, h.koefisien_b3, h.persamaan_regresi, h.r2, h.adjusted_r2, "
            "h.r2_test, h.mae, h.mse, h.rmse, h.mape, h.konfigurasi_json "
            "FROM hasil_regresi h JOIN users u ON u.id = h.created_by "
            "ORDER BY h.waktu_analisis DESC, h.id DESC LIMIT %s", (limit,),
        )
        rows = list(db_cursor.fetchall())
    for row in rows:
        raw = row.get("konfigurasi_json")
        row["details"] = json.loads(raw) if isinstance(raw, str) and raw else {}
    return rows


def list_predictions(*, start_period=None, end_period=None, product_id=None) -> list[dict]:
    conditions, params = [], []
    if start_period:
        year, month = start_period
        conditions.append("(hp.tahun > %s OR (hp.tahun = %s AND hp.bulan >= %s))")
        params.extend((year, year, month))
    if end_period:
        year, month = end_period
        conditions.append("(hp.tahun < %s OR (hp.tahun = %s AND hp.bulan <= %s))")
        params.extend((year, year, month))
    if product_id is not None:
        conditions.append("hp.produk_id = %s")
        params.append(product_id)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT hp.id, hp.produk_id, p.kode_produk, p.nama_produk, hp.tahun, hp.bulan, "
            "hp.jumlah_produksi, hp.nilai_penjualan, hp.jumlah_transaksi, hp.prediksi_kontinu, hp.prediksi_pembulatan, "
            "hp.model_id, h.model_name, h.model_version, h.model_type, h.waktu_analisis, h.persamaan_regresi, "
            "hp.created_by, u.username AS predicted_by, hp.created_at AS prediksi_pada "
            "FROM hasil_prediksi hp JOIN produk p ON p.id = hp.produk_id "
            "JOIN hasil_regresi h ON h.id = hp.model_id JOIN users u ON u.id = hp.created_by" + where +
            " ORDER BY hp.tahun, hp.bulan, p.nama_produk",
            tuple(params),
        )
        return list(db_cursor.fetchall())
