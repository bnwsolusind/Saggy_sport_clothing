"""Unit test untuk export, template, dan import Excel/CSV Data Produk & Data Penjualan."""

from decimal import Decimal
from io import BytesIO
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

from src.services import data_io


class DataIOExportImportTests(unittest.TestCase):
    def test_product_export_and_template_have_expected_headers(self):
        rows = [
            {"kode_produk": "PRD-001", "nama_produk": "Kaos Custom", "harga_jual": 65000, "deskripsi": "Katun", "is_active": True},
        ]
        wb = load_workbook(BytesIO(data_io.export_products_excel(rows)))
        ws = wb["Data Produk"]
        self.assertEqual([c.value for c in ws[1]], data_io.PRODUCT_HEADERS)
        self.assertEqual(ws.cell(2, 1).value, "PRD-001")
        self.assertEqual(ws.cell(2, 3).value, 65000)

        tpl = load_workbook(BytesIO(data_io.export_products_template_excel()))
        self.assertEqual([c.value for c in tpl["Data Produk"][1]], data_io.PRODUCT_HEADERS)
        self.assertIn("Petunjuk", tpl.sheetnames)

    def test_sales_export_and_template_match_asd_pdf_tabel_4_26_headers(self):
        rows = [
            {
                "nama_produk": "Jaket Training", "tahun": 2025, "bulan": 1,
                "jumlah_produksi": 8, "nilai_penjualan": Decimal("945000"),
                "jumlah_transaksi": 3, "jumlah_terjual": 7,
            },
        ]
        wb = load_workbook(BytesIO(data_io.export_sales_excel(rows)))
        ws = wb["Data Penjualan"]
        self.assertEqual([c.value for c in ws[1]], [
            "No", "Nama Barang", "Bulan", "Tahun",
            "Jumlah Produksi (X1)", "Nilai Penjualan (X2)",
            "Jumlah Transaksi (X3)", "Jumlah Terjual (Y)",
        ])
        self.assertEqual(ws.cell(2, 2).value, "Jaket Training")
        self.assertEqual(ws.cell(2, 3).value, "Januari")
        self.assertEqual(ws.cell(2, 6).value, 945000)

    def test_import_products_csv_inserts_and_updates(self):
        csv_content = (
            "Kode Produk,Nama Produk,Harga Jual (Rp),Deskripsi,Status\n"
            "PRD-001,Kaos Custom,68.000,Update harga,Aktif\n"
            ",Hoodie Baru,150.000,Produk baru,Aktif\n"
        ).encode("utf-8")
        existing = [{"id": 1, "kode_produk": "PRD-001", "nama_produk": "Kaos Custom", "harga_jual": 65000, "deskripsi": ""}]
        with patch.object(data_io.product_service, "list_products", return_value=existing), \
             patch.object(data_io.product_service, "update_product") as mock_update, \
             patch.object(data_io.product_service, "create_product", return_value=2) as mock_create:
            res = data_io.import_products_file("admin", csv_content, "produk.csv", update_existing=True)

        self.assertEqual(res["updated"], 1)
        self.assertEqual(res["inserted"], 1)
        self.assertEqual(res["errors"], [])
        mock_update.assert_called_once()
        mock_create.assert_called_once()

    def test_import_sales_monthly_tabel_4_26_with_forward_fill_and_indonesian_numbers(self):
        csv_content = (
            "No;Nama Barang;Bulan;Tahun;Jumlah Produksi (X1);Nilai Penjualan (X2);Jumlah Transaksi (X3);Jumlah Terjual (Y)\n"
            "1;Jaket Training;Januari;2026;8;945.000;3;7\n"
            "2;;Februari;2026;5;675.000;1;5\n"
            ";Total;;2026;13;1.620.000;4;12\n"
        ).encode("utf-8")
        products_list = [{"id": 8, "kode_produk": "PRD-008", "nama_produk": "Jaket Training", "harga_jual": 135000}]
        with patch.object(data_io.product_service, "list_products", return_value=products_list), \
             patch.object(data_io.sales_service, "list_sales", return_value=[]), \
             patch.object(data_io.sales_service, "create_sale", side_effect=[101, 102]) as mock_create:
            res = data_io.import_sales_file("admin", csv_content, "tabel426.csv")

        self.assertEqual(res["inserted"], 2)
        self.assertEqual(res["errors"], [])
        self.assertEqual(mock_create.call_count, 2)
        # Second row forward-filled Jaket Training for Februari 2026
        second_call = mock_create.call_args_list[1]
        self.assertEqual(second_call.args[1:4], (8, 2026, 2))
        self.assertEqual(second_call.kwargs["nilai_penjualan"], Decimal("675000"))

    def test_import_sales_daily_tabel_4_2_skips_holidays_and_aggregates_monthly(self):
        csv_content = (
            "No,Tanggal,Nama Produk,X1 Jumlah Produksi,X2 Harga Jual (Rp),X3 Jumlah Transaksi,Y Jumlah Terjual\n"
            "1,01/01/2026,Toko Tutup / Libur,0,0,0,0\n"
            "2,02/01/2026,Kaos Custom,5,65.000,2,3\n"
            "3,04/01/2026,Kaos Custom,5,65.000,2,4\n"
        ).encode("utf-8")
        products_list = [{"id": 1, "kode_produk": "PRD-001", "nama_produk": "Kaos Custom", "harga_jual": 65000}]
        with patch.object(data_io.product_service, "list_products", return_value=products_list), \
             patch.object(data_io.sales_service, "list_sales", return_value=[]), \
             patch.object(data_io.sales_service, "create_sale", return_value=201) as mock_create:
            res = data_io.import_sales_file("admin", csv_content, "harian.csv")

        self.assertEqual(res["inserted"], 1)
        self.assertEqual(res["errors"], [])
        self.assertIn("Harian", res["detected_format"])
        call_args = mock_create.call_args
        # X1 = 5+5=10, X3 = 2+2=4, Y = 3+4=7, nilai_penjualan = (3+4)*65000 = 455000
        self.assertEqual(call_args.args[1:7], (1, 2026, 1, 10, 4, 7))
        self.assertEqual(call_args.kwargs["nilai_penjualan"], Decimal("455000"))


if __name__ == "__main__":
    unittest.main()

