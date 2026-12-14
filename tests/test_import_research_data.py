import hashlib
import os
import unittest
import uuid
from unittest.mock import patch

import src.db as db
from scripts import import_research_data as importer


def csv_checksum() -> str:
    return hashlib.sha256(importer.CSV_PATH.read_bytes()).hexdigest()


class ResearchDatasetTests(unittest.TestCase):
    def test_read_dataset_preserves_96_observations_and_research_totals(self):
        checksum_before = csv_checksum()
        products, rows = importer.read_dataset()
        checksum_after = csv_checksum()

        self.assertEqual(len(rows), 96)
        self.assertEqual(len(products), 8)
        self.assertEqual(checksum_after, checksum_before)

        periods = {row["bulan"] for row in rows}
        expected_periods = {
            f"{month} 2025"
            for month in importer.MONTHS
        }
        self.assertEqual(periods, expected_periods)
        self.assertTrue(all(row["bulan"].rsplit(" ", 1)[1] == "2025" for row in rows))

        keys = {(row["bulan"], row["nama_produk"].strip()) for row in rows}
        self.assertEqual(len(keys), 96)
        for product in products:
            product_rows = [row for row in rows if row["nama_produk"].strip() == product]
            self.assertEqual(len(product_rows), 12)
            self.assertEqual(
                {row["bulan"].rsplit(" ", 1)[0] for row in product_rows},
                set(importer.MONTHS),
            )

        self.assertEqual(sum(int(row[importer.HEADERS[2]]) for row in rows), 7561)
        self.assertEqual(sum(int(row[importer.HEADERS[3]]) for row in rows), 1296)
        self.assertEqual(sum(int(row[importer.HEADERS[4]]) for row in rows), 7323)


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MySQL opsional")
class ResearchImportScratchTests(unittest.TestCase):
    def setUp(self):
        self.checksum_before = csv_checksum()
        self.scratch = "saggy_phase8_" + uuid.uuid4().hex[:12]
        connection = db.get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(
                f"CREATE DATABASE `{self.scratch}` CHARACTER SET utf8mb4 "
                "COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{self.scratch}`")
            cursor.execute(
                """
                CREATE TABLE produk (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    kode_produk VARCHAR(40) NOT NULL,
                    nama_produk VARCHAR(150) NOT NULL,
                    deskripsi TEXT NULL,
                    UNIQUE KEY uq_produk_kode (kode_produk),
                    UNIQUE KEY uq_produk_nama (nama_produk)
                ) ENGINE=InnoDB
                """
            )
            cursor.execute(
                """
                CREATE TABLE penjualan (
                    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    produk_id BIGINT UNSIGNED NOT NULL,
                    tahun SMALLINT UNSIGNED NOT NULL,
                    bulan TINYINT UNSIGNED NOT NULL,
                    jumlah_produksi INT UNSIGNED NULL,
                    jumlah_transaksi INT UNSIGNED NULL,
                    jumlah_terjual INT UNSIGNED NULL,
                    data_scope ENUM('research', 'operasional') NOT NULL DEFAULT 'operasional',
                    catatan_sumber VARCHAR(500) NULL,
                    UNIQUE KEY uq_penjualan_produk_periode (produk_id, tahun, bulan)
                ) ENGINE=InnoDB
                """
            )
            connection.commit()
            cursor.close()
        finally:
            connection.close()

    def tearDown(self):
        connection = db.get_db_connection()
        try:
            cursor = connection.cursor()
            cursor.execute(f"DROP DATABASE IF EXISTS `{self.scratch}`")
            connection.commit()
            cursor.close()
        finally:
            connection.close()
        self.assertEqual(csv_checksum(), self.checksum_before)

    def _scratch_connection(self):
        connection = db.get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(f"USE `{self.scratch}`")
        return connection, cursor

    def test_empty_import_idempotence_totals_and_mismatch_rollback(self):
        scratch_config = {**db.DB_CONFIG, "database": self.scratch}
        with patch.object(db, "DB_CONFIG", scratch_config):
            inserted = importer.import_rows()
            inserted_again = importer.import_rows()

            self.assertEqual(inserted, (8, 96))
            self.assertEqual(inserted_again, (0, 0))

            connection, cursor = self._scratch_connection()
            try:
                cursor.execute("SELECT COUNT(*) AS jumlah FROM produk")
                self.assertEqual(cursor.fetchone()["jumlah"], 8)
                cursor.execute("SELECT COUNT(*) AS jumlah FROM penjualan")
                self.assertEqual(cursor.fetchone()["jumlah"], 96)
                cursor.execute(
                    "SELECT SUM(jumlah_produksi) AS x1, SUM(jumlah_transaksi) AS x2, "
                    "SUM(jumlah_terjual) AS y FROM penjualan"
                )
                totals = cursor.fetchone()
                self.assertEqual((totals["x1"], totals["x2"], totals["y"]), (7561, 1296, 7323))

                cursor.execute(
                    "SELECT COUNT(*) - COUNT(DISTINCT CONCAT(produk_id, '-', tahun, '-', bulan)) "
                    "AS duplikat FROM penjualan"
                )
                self.assertEqual(cursor.fetchone()["duplikat"], 0)
            finally:
                cursor.close()
                connection.close()

        with patch.object(db, "DB_CONFIG", scratch_config):
            connection, cursor = self._scratch_connection()
            try:
                cursor.execute("SELECT id, jumlah_terjual FROM penjualan ORDER BY id LIMIT 1")
                changed = cursor.fetchone()
                changed_id = changed["id"]
                original_value = int(changed["jumlah_terjual"])
                cursor.execute(
                    "UPDATE penjualan SET jumlah_terjual = %s WHERE id = %s",
                    (original_value + 1, changed_id),
                )
                connection.commit()
            finally:
                cursor.close()
                connection.close()

            with self.assertRaisesRegex(ValueError, "berbeda dari CSV"):
                importer.import_rows()

            connection, cursor = self._scratch_connection()
            try:
                cursor.execute("SELECT COUNT(*) AS jumlah FROM penjualan")
                self.assertEqual(cursor.fetchone()["jumlah"], 96)
                cursor.execute("SELECT jumlah_terjual FROM penjualan WHERE id = %s", (changed_id,))
                self.assertEqual(int(cursor.fetchone()["jumlah_terjual"]), original_value + 1)
            finally:
                cursor.close()
                connection.close()


if __name__ == "__main__":
    unittest.main()
