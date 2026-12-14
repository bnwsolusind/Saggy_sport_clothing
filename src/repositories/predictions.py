"""Query persistensi hasil prediksi tanpa menyentuh data penjualan aktual."""

from src.db import cursor

PREDICTION_SELECT = (
    "SELECT hp.id, hp.produk_id, p.kode_produk, p.nama_produk, hp.tahun, hp.bulan, "
    "hp.jumlah_produksi, hp.nilai_penjualan, hp.jumlah_transaksi, hp.prediksi_kontinu, hp.prediksi_pembulatan, "
    "hp.model_id, hr.model_name, hr.model_version, hr.model_type, hr.waktu_analisis, hp.created_by, "
    "hr.persamaan_regresi, u.username AS predicted_by, hp.created_at AS prediksi_pada "
    "FROM hasil_prediksi hp JOIN produk p ON p.id = hp.produk_id "
    "JOIN hasil_regresi hr ON hr.id = hp.model_id JOIN users u ON u.id = hp.created_by"
)


def latest_model() -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, model_name, model_version, waktu_analisis, konstanta_a, koefisien_b1, "
            "koefisien_b2, koefisien_b3, model_type, persamaan_regresi FROM hasil_regresi "
            "ORDER BY waktu_analisis DESC, id DESC LIMIT 1"
        )
        return db_cursor.fetchone()


def get_model(model_id: int) -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, model_name, model_version, waktu_analisis, konstanta_a, koefisien_b1, "
            "koefisien_b2, koefisien_b3, model_type, persamaan_regresi "
            "FROM hasil_regresi WHERE id = %s", (model_id,),
        )
        return db_cursor.fetchone()


def list_models() -> list[dict]:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, model_name, model_version, model_type, waktu_analisis, "
            "konstanta_a, koefisien_b1, koefisien_b2, koefisien_b3, persamaan_regresi, "
            "jumlah_observasi, jumlah_baris_latih, jumlah_baris_uji, r2, adjusted_r2, "
            "r2_test, mae, mse, rmse, mape FROM hasil_regresi ORDER BY waktu_analisis DESC, id DESC"
        )
        return list(db_cursor.fetchall())


def list_products() -> list[dict]:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT id, kode_produk, nama_produk FROM produk WHERE is_active = TRUE "
            "ORDER BY nama_produk"
        )
        return list(db_cursor.fetchall())


def historical_ranges(product_id: int) -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            "SELECT MIN(jumlah_produksi) AS x1_min, MAX(jumlah_produksi) AS x1_max, "
            "MIN(jumlah_transaksi) AS x2_min, MAX(jumlah_transaksi) AS x2_max, "
            "COUNT(*) AS jumlah_observasi FROM penjualan "
            "WHERE produk_id = %s AND jumlah_produksi IS NOT NULL AND jumlah_transaksi IS NOT NULL",
            (product_id,),
        )
        return db_cursor.fetchone()


def get_for_period(product_id: int, year: int, month: int) -> dict | None:
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            PREDICTION_SELECT + " WHERE hp.produk_id = %s AND hp.tahun = %s AND hp.bulan = %s",
            (product_id, year, month),
        )
        return db_cursor.fetchone()


def list_predictions(*, product_id: int | None = None, limit: int = 500) -> list[dict]:
    where = " WHERE hp.produk_id = %s" if product_id is not None else ""
    params = (product_id, limit) if product_id is not None else (limit,)
    with cursor(dictionary=True) as db_cursor:
        db_cursor.execute(
            PREDICTION_SELECT + where + " ORDER BY hp.tahun DESC, hp.bulan DESC, p.nama_produk LIMIT %s",
            params,
        )
        return list(db_cursor.fetchall())


def insert_prediction(values: tuple) -> int:
    with cursor() as db_cursor:
        db_cursor.execute(
            "INSERT INTO hasil_prediksi (produk_id, model_id, created_by, tahun, bulan, "
            "jumlah_produksi, nilai_penjualan, jumlah_transaksi, prediksi_kontinu, prediksi_pembulatan) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                values[0], values[1], values[2], values[3], values[4], values[5],
                values[9] if len(values) > 9 else None,
                values[6], values[7], values[8],
            ),
        )
        return int(db_cursor.lastrowid)


def replace_prediction(values: tuple) -> None:
    with cursor() as db_cursor:
        db_cursor.execute(
            "UPDATE hasil_prediksi SET model_id = %s, created_by = %s, jumlah_produksi = %s, "
            "nilai_penjualan = %s, jumlah_transaksi = %s, prediksi_kontinu = %s, prediksi_pembulatan = %s, "
            "created_at = CURRENT_TIMESTAMP WHERE produk_id = %s AND tahun = %s AND bulan = %s",
            (
                values[1], values[2], values[5], values[9] if len(values) > 9 else None,
                values[6], values[7], values[8], values[0], values[3], values[4],
            ),
        )
        if db_cursor.rowcount == 0:
            db_cursor.execute(
                "SELECT id FROM hasil_prediksi WHERE produk_id = %s AND tahun = %s AND bulan = %s",
                (values[0], values[3], values[4]),
            )
            if db_cursor.fetchone() is None:
                raise LookupError("Prediksi untuk produk dan periode tersebut tidak ditemukan.")


def delete_prediction(prediction_id: int) -> None:
    with cursor() as db_cursor:
        db_cursor.execute("DELETE FROM hasil_prediksi WHERE id = %s", (prediction_id,))
        if db_cursor.rowcount != 1:
            raise LookupError("Data prediksi tidak ditemukan.")


def delete_for_test(prediction_id: int) -> None:
    """Helper cleanup khusus uji integrasi."""
    with cursor() as db_cursor:
        db_cursor.execute("DELETE FROM hasil_prediksi WHERE id = %s", (prediction_id,))
