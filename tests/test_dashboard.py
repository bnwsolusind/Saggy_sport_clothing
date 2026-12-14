import csv
import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from src.auth import create_user
from src.db import get_db_connection
from src.permissions import AuthorizationError
from src.services import dashboard, products
from streamlit.testing.v1 import AppTest

MONTHS = {
    "Januari": 1, "Februari": 2, "Maret": 3, "April": 4,
    "Mei": 5, "Juni": 6, "Juli": 7, "Agustus": 8,
    "September": 9, "Oktober": 10, "November": 11, "Desember": 12,
}
VALUE_FIELDS = {
    "jumlah_produksi": "X1 (Jumlah Produksi)",
    "jumlah_transaksi": "X2 (Jumlah Transaksi)",
    "jumlah_terjual": "Y (Jumlah Produk Terjual)",
}


def expected_from_csv():
    csv_path = Path(__file__).resolve().parents[1] / "data" / "data_penelitian.csv"
    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


class DashboardAggregationTests(unittest.TestCase):
    def test_empty_aggregation_has_zero_kpis_and_no_extremes(self):
        snapshot = dashboard.aggregate_observations([])
        self.assertEqual(snapshot["totals"], {
            "jumlah_produksi": 0, "jumlah_transaksi": 0, "jumlah_terjual": 0,
        })
        self.assertEqual(snapshot["jumlah_produk"], 0)
        self.assertEqual(snapshot["jumlah_observasi"], 0)
        self.assertEqual(snapshot["monthly"], [])
        self.assertIsNone(snapshot["top_product"])
        self.assertIsNone(snapshot["bottom_product"])
        self.assertEqual(snapshot["product_trends"], [])

    def test_product_trends_compute_direction_and_extremes_dynamically(self):
        rows = [
            {"tahun": 2025, "bulan": 1, "nama_produk": "Produk Naik", "jumlah_terjual": 10},
            {"tahun": 2025, "bulan": 2, "nama_produk": "Produk Naik", "jumlah_terjual": 20},
            {"tahun": 2025, "bulan": 3, "nama_produk": "Produk Naik", "jumlah_terjual": 30},
            {"tahun": 2025, "bulan": 1, "nama_produk": "Produk Turun", "jumlah_terjual": 40},
            {"tahun": 2025, "bulan": 2, "nama_produk": "Produk Turun", "jumlah_terjual": 30},
            {"tahun": 2025, "bulan": 3, "nama_produk": "Produk Turun", "jumlah_terjual": 20},
            {"tahun": 2025, "bulan": 1, "nama_produk": "Produk Stabil", "jumlah_terjual": 15},
            {"tahun": 2025, "bulan": 2, "nama_produk": "Produk Stabil", "jumlah_terjual": 15},
            {"tahun": 2025, "bulan": 3, "nama_produk": "Produk Stabil", "jumlah_terjual": 15},
            {"tahun": 2025, "bulan": 1, "nama_produk": "Produk Satu Bulan", "jumlah_terjual": 12},
        ]
        trends = {item["nama_produk"]: item for item in dashboard.build_product_trends(rows)}
        self.assertEqual(trends["Produk Naik"]["arah_tren"], "Naik")
        self.assertEqual(trends["Produk Naik"]["bulan_tertinggi"], (2025, 3))
        self.assertEqual(trends["Produk Naik"]["bulan_terendah"], (2025, 1))
        self.assertEqual(trends["Produk Naik"]["rata_rata"], 20.0)
        self.assertEqual(trends["Produk Turun"]["arah_tren"], "Menurun")
        self.assertEqual(trends["Produk Stabil"]["arah_tren"], "Fluktuatif")
        self.assertEqual(trends["Produk Satu Bulan"]["arah_tren"], "Data Terbatas")

    def test_research_operational_scope_split_and_filter(self):
        research = {
            "tahun": 2025, "bulan": 1, "produk_id": 1, "nama_produk": "Jersey Uji",
            "jumlah_produksi": 10, "jumlah_transaksi": 2, "jumlah_terjual": 9, "data_scope": "research",
        }
        operasional = {
            **research, "tahun": 2026, "produk_id": 2, "nama_produk": "Kaos Uji",
            "jumlah_produksi": 20, "jumlah_transaksi": 4, "jumlah_terjual": 18, "data_scope": "operasional",
        }
        snapshot = dashboard.aggregate_observations([research, operasional])
        self.assertEqual(snapshot["totals"], {"jumlah_produksi": 30, "jumlah_transaksi": 6, "jumlah_terjual": 27})
        by_scope = {row["data_scope"]: row for row in snapshot["by_scope"]}
        self.assertEqual(by_scope["research"]["jumlah_terjual"], 9)
        self.assertEqual(by_scope["operasional"]["jumlah_terjual"], 18)
        with patch("src.services.dashboard.sales_repository.list_sales", return_value=[research, operasional]):
            filtered = dashboard.build_dashboard("owner", data_scope="operasional")
        self.assertEqual(filtered["jumlah_observasi"], 1)
        self.assertEqual(filtered["totals"]["jumlah_terjual"], 18)
        self.assertEqual(filtered["by_scope"][0]["data_scope"], "operasional")

    def test_dashboard_is_restricted_to_admin_and_owner(self):
        with patch("src.services.dashboard.sales_repository.list_sales", return_value=[]):
            with patch("src.services.dashboard.product_service.list_products", return_value=[]):
                self.assertEqual(dashboard.build_dashboard("admin")["jumlah_observasi"], 0)
                self.assertEqual(dashboard.build_dashboard("owner")["jumlah_observasi"], 0)
        with self.assertRaises(AuthorizationError):
            dashboard.build_dashboard("guest")


@unittest.skipUnless(os.getenv("RUN_MYSQL_INTEGRATION") == "1", "uji MariaDB opsional")
class DashboardMariaDBTests(unittest.TestCase):
    def test_kpi_month_product_and_filter_totals_match_csv(self):
        source = expected_from_csv()
        full = dashboard.build_dashboard("owner")
        self.assertEqual(full["jumlah_observasi"], 96)
        self.assertEqual(full["jumlah_produk"], 8)
        self.assertEqual(full["totals"], {
            "jumlah_produksi": 7561, "jumlah_transaksi": 1296, "jumlah_terjual": 7323,
        })

        expected_month = {}
        expected_product = {}
        expected_product_month = {}
        for row in source:
            month_name, year_text = row["bulan"].rsplit(" ", 1)
            month_key = (int(year_text), MONTHS[month_name])
            expected_month.setdefault(month_key, {field: 0 for field in VALUE_FIELDS})
            expected_product.setdefault(row["nama_produk"], {field: 0 for field in VALUE_FIELDS})
            expected_product_month.setdefault((row["nama_produk"], month_key), {field: 0 for field in VALUE_FIELDS})
            for field, csv_field in VALUE_FIELDS.items():
                amount = int(row[csv_field])
                expected_month[month_key][field] += amount
                expected_product[row["nama_produk"]][field] += amount
                expected_product_month[(row["nama_produk"], month_key)][field] += amount

        self.assertEqual(
            {(row["tahun"], row["bulan"]): {field: row[field] for field in VALUE_FIELDS}
             for row in full["monthly"]},
            expected_month,
        )
        self.assertEqual(
            {row["nama_produk"]: {field: row[field] for field in VALUE_FIELDS}
             for row in full["by_product"]},
            expected_product,
        )

        december = dashboard.build_dashboard("owner", year=2025, month=12)
        self.assertEqual(december["jumlah_observasi"], 8)
        self.assertEqual(december["totals"], expected_month[(2025, 12)])
        product_id = next(
            item["id"] for item in dashboard.dashboard_filter_options("owner")["products"]
            if item["nama_produk"] == "Kaos Custom"
        )
        filtered = dashboard.build_dashboard("admin", year=2025, month=1, product_id=product_id)
        self.assertEqual(filtered["jumlah_observasi"], 1)
        self.assertEqual(filtered["totals"], expected_product_month[("Kaos Custom", (2025, 1))])

        empty = dashboard.build_dashboard("owner", year=2099, product_id=product_id)
        self.assertEqual(empty["jumlah_observasi"], 0)
        self.assertEqual(empty["totals"]["jumlah_terjual"], 0)
        self.assertIsNone(empty["top_product"])

    def test_no_data_product_displays_empty_state_and_is_read_only(self):
        suffix = uuid.uuid4().hex[:8].upper()
        username = "dashboard_owner_" + suffix.lower()
        code = "EMP-" + suffix
        user_id = create_user(username, "Temp-dash-password-2026!", "owner")
        product_id = products.create_product("admin", code, "Produk Tanpa Observasi " + suffix)
        try:
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
            ).run()
            app.text_input[0].set_value(username)
            app.text_input[1].set_value("Temp-dash-password-2026!")
            app.button[0].click().run(timeout=30)
            product_filter = app.selectbox[2]
            empty_option = next(option for option in product_filter.options if code in option)
            product_filter.set_value(empty_option).run(timeout=30)
            self.assertTrue(any("Tidak ada data" in item.value for item in app.info))
            self.assertEqual(len(app.get("plotly_chart")), 0)
            self.assertEqual(app.metric[0].value, "0")
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("DELETE FROM produk WHERE id = %s", (product_id,))
                cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
                connection.commit()
                cursor.close()
            finally:
                connection.close()

    def test_owner_dashboard_renders_read_only_kpis_and_charts(self):
        username = "dashboard_viewer_" + uuid.uuid4().hex[:8]
        user_id = create_user(username, "Temp-dash-password-2026!", "owner")
        try:
            app = AppTest.from_file(
                str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
            ).run()
            app.text_input[0].set_value(username)
            app.text_input[1].set_value("Temp-dash-password-2026!")
            app.button[0].click().run(timeout=30)
            self.assertTrue(any(item.value == "Dashboard Penjualan" for item in app.title))
            self.assertEqual(len(app.metric), 8)
            self.assertEqual([metric.value for metric in app.metric[:5]],
                             ["7.561", "1.296", "7.323", "8", "96"])
            self.assertEqual(len(app.get("plotly_chart")), 4)
            self.assertFalse(any("Tambah" in button.label or "Hapus" in button.label
                                 for button in app.button))
        finally:
            connection = get_db_connection()
            try:
                cursor = connection.cursor()
                cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
                connection.commit()
                cursor.close()
            finally:
                connection.close()


if __name__ == "__main__":
    unittest.main()
