"""Renderer PDF dan Excel dari bundle laporan yang sudah dibaca dari database."""

from datetime import date, datetime
from decimal import Decimal
from html import escape
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable, Paragraph, SimpleDocTemplate, Spacer,
    TableStyle,
)
from reportlab.graphics.shapes import Circle, Drawing, Line, String

from src.services.reports import MEASURE_LABELS, month_name

NAVY = "16324F"
BLUE = "2563EB"
PALE_BLUE = "EAF1F8"
LIGHT = "F3F6FA"
WHITE = "FFFFFF"
GRAY = "5B6573"
GREEN = "059669"
ORANGE = "F59E0B"


def _period(year: int, month: int) -> str:
    return f"{month_name(int(month))} {int(year)}"


def _number(value, decimals: int = 2) -> str:
    if value is None:
        return "-"
    value = Decimal(str(value))
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _revenue_millions(value):
    if value is None:
        return None
    return Decimal(str(value)) / Decimal("1000000")


def _excel_number(value):
    return value


def _excel_sheet(workbook, title: str, headers: list[str], rows: list[list]):
    sheet = workbook.create_sheet(title)
    sheet.append(headers)
    for row in rows:
        sheet.append([_excel_number(value) for value in row])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 32
    for column in sheet.columns:
        max_length = max((len(str(cell.value)) if cell.value is not None else 0 for cell in column), default=8)
        sheet.column_dimensions[get_column_letter(column[0].column)].width = min(max(max_length + 2, 12), 48)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cell.value, Decimal):
                cell.number_format = "#,##0.0000000000"
            elif isinstance(cell.value, (float, int)) and not isinstance(cell.value, bool):
                cell.number_format = "#,##0.00" if isinstance(cell.value, float) else "#,##0"
    return sheet


def build_excel(bundle: dict) -> bytes:
    workbook = Workbook()
    workbook.remove(workbook.active)

    if bundle.get("report_type") == "predictions_only":
        prediction_rows = [[
            row["prediksi_pada"], row["tahun"], row["bulan"], row["kode_produk"], row["nama_produk"],
            row["jumlah_produksi"], row.get("nilai_penjualan"), row["jumlah_transaksi"],
            row["prediksi_kontinu"], row["prediksi_pembulatan"], row.get("model_name"),
            row["model_id"], row["model_version"], row["waktu_analisis"], row["persamaan_regresi"],
            row["predicted_by"], "PREDIKSI - BUKAN PENJUALAN AKTUAL",
        ] for row in bundle["predictions"]]
        sheet = _excel_sheet(
            workbook, "Prediksi Penjualan",
            ["Tanggal Prediksi", "Tahun", "Bulan", "Kode Produk", "Nama Produk", "X1 Produksi (unit)",
             "X2 Nilai Penjualan (juta Rp, model 3 variabel)",
             "Jumlah Transaksi (X2 model 2 / X3 model 3)", "Estimasi Y (desimal)",
             "Perkiraan Y (unit)", "Nama Analisis", "ID Snapshot Model", "Versi Model",
             "Tanggal Analisis Model", "Persamaan Regresi", "Dibuat Oleh", "Status"],
            prediction_rows,
        )
        for row_idx in range(2, sheet.max_row + 1):
            sheet.cell(row_idx, 9).number_format = "0.00000000000000000000"
        output = BytesIO()
        workbook.save(output)
        return output.getvalue()

    product_rows = [[
        row["kode_produk"], row["nama_produk"], row.get("deskripsi"),
        "Aktif" if row["is_active"] else "Nonaktif", row.get("created_at"),
    ] for row in bundle["products"]]
    _excel_sheet(workbook, "Data Produk", ["Kode Produk", "Nama Produk", "Informasi Produk", "Status", "Dibuat"], product_rows)

    is_3_variable = bundle.get("model_type") == "3_variable"
    actual_rows = []
    for row in bundle["actual_sales"]:
        values = [row["tahun"], row["bulan"], row["kode_produk"], row["nama_produk"], row.get("jumlah_produksi")]
        if is_3_variable:
            values.extend([_revenue_millions(row.get("nilai_penjualan")), row.get("jumlah_transaksi"), row.get("jumlah_terjual")])
        else:
            values.extend([row.get("jumlah_transaksi"), row.get("jumlah_terjual")])
        values.append(row.get("catatan_sumber"))
        actual_rows.append(values)
    actual_headers = ["Tahun", "Bulan", "Kode Produk", "Nama Produk", "X1 Produksi (unit)"]
    if is_3_variable:
        actual_headers.extend(["X2 Nilai Penjualan (juta Rupiah)", "X3 Jumlah Transaksi", "Y Produk Terjual (unit)"])
    else:
        actual_headers.extend(["X2 Jumlah Transaksi", "Y Produk Terjual (unit)"])
    actual_headers.append("Catatan sumber")
    actual_sheet = _excel_sheet(
        workbook, "Penjualan Aktual", actual_headers, actual_rows,
    )
    for row_idx in range(2, actual_sheet.max_row + 1):
        actual_sheet.cell(row_idx, 2).number_format = "00"

    monthly_rows = []
    for row in bundle["monthly_summary"]:
        values = [row["tahun"], row["bulan"], row["jumlah_observasi"], row["jumlah_produksi"], row["jumlah_produksi_missing"]]
        if is_3_variable:
            values.extend([_revenue_millions(row["nilai_penjualan"]), row["nilai_penjualan_missing"],
                           row["jumlah_transaksi"], row["jumlah_transaksi_missing"]])
        else:
            values.extend([row["jumlah_transaksi"], row["jumlah_transaksi_missing"]])
        values.extend([row["jumlah_terjual"], row["jumlah_terjual_missing"]])
        monthly_rows.append(values)
    monthly_headers = ["Tahun", "Bulan", "Observasi", "Total X1 Produksi", "X1 Kosong"]
    if is_3_variable:
        monthly_headers.extend(["Total X2 Nilai Penjualan (juta Rp)", "X2 Kosong", "Total X3 Transaksi", "X3 Kosong"])
    else:
        monthly_headers.extend(["Total X2 Transaksi", "X2 Kosong"])
    monthly_headers.extend(["Total Y Terjual", "Y Kosong"])
    monthly_sheet = _excel_sheet(
        workbook, "Rekap Bulanan", monthly_headers, monthly_rows,
    )
    for row_idx in range(2, monthly_sheet.max_row + 1):
        monthly_sheet.cell(row_idx, 2).number_format = "00"

    product_summary_rows = []
    for row in bundle["product_summary"]:
        values = [row["produk_id"], row["kode_produk"], row["nama_produk"], row["jumlah_observasi"],
                  row["jumlah_produksi"], row["jumlah_produksi_missing"]]
        if is_3_variable:
            values.extend([_revenue_millions(row["nilai_penjualan"]), row["nilai_penjualan_missing"],
                           row["jumlah_transaksi"], row["jumlah_transaksi_missing"]])
        else:
            values.extend([row["jumlah_transaksi"], row["jumlah_transaksi_missing"]])
        values.extend([row["jumlah_terjual"], row["jumlah_terjual_missing"]])
        product_summary_rows.append(values)
    product_summary_headers = ["ID Produk", "Kode Produk", "Nama Produk", "Observasi", "Total X1 Produksi", "X1 Kosong"]
    if is_3_variable:
        product_summary_headers.extend(["Total X2 Nilai Penjualan (juta Rp)", "X2 Kosong", "Total X3 Transaksi", "X3 Kosong"])
    else:
        product_summary_headers.extend(["Total X2 Transaksi", "X2 Kosong"])
    product_summary_headers.extend(["Total Y Terjual", "Y Kosong"])
    _excel_sheet(
        workbook, "Rekap Produk", product_summary_headers, product_summary_rows,
    )

    snapshot = bundle.get("regression_snapshot")
    regression_rows = []
    if snapshot:
        model_type = snapshot.get("model_type") or "2_variable"
        is_3_variable = model_type == "3_variable"
        info = [
            ("ID Snapshot", snapshot["id"]), ("Model", snapshot["model_name"]),
            ("Tipe Model", "Regresi Linear Berganda 3 Variabel" if is_3_variable else "Regresi Linear Berganda 2 Variabel"),
            ("Versi Model", snapshot["model_version"]), ("Tanggal Analisis", snapshot["waktu_analisis"]),
            ("Jumlah Observasi", snapshot["jumlah_observasi"]),
            ("Mode Evaluasi", "Satu kumpulan data (in-sample)" if snapshot.get("details", {}).get("evaluation_mode") == "selected_data_in_sample" else "Snapshot historis"),
            ("Cakupan Data", snapshot.get("details", {}).get("data_scope")),
            ("Produk Terpilih", ", ".join(snapshot.get("details", {}).get("produk_terpilih", [])) or None),
            ("Periode Data", f"{snapshot['train_mulai']} - {snapshot['train_selesai']}"),
            ("Jumlah Data Terpilih", snapshot["jumlah_observasi"]),
            ("Variabel X1", "Jumlah Produksi"),
            ("Variabel X2", "Nilai Penjualan per Bulan (juta Rupiah)" if is_3_variable else "Jumlah Transaksi"),
            ("Variabel X3", "Jumlah Transaksi" if is_3_variable else None),
            ("Variabel Y", "Jumlah Produk Terjual"), ("Persamaan", snapshot["persamaan_regresi"]),
            ("Konstanta a", snapshot["konstanta_a"]), ("Koefisien b1 / X1", snapshot["koefisien_b1"]),
            ("Koefisien b2 / X2", snapshot["koefisien_b2"]),
            ("Koefisien b3 / X3", snapshot.get("koefisien_b3") if is_3_variable else None),
            ("R2 pada Data Terpilih", snapshot["r2"]),
            ("Adjusted R2 pada Data Terpilih", snapshot["adjusted_r2"]),
            ("R2 Testing", snapshot["r2_test"] if snapshot.get("details", {}).get("evaluation_mode") != "selected_data_in_sample" else None),
            ("MAE pada Data Terpilih", snapshot["mae"]), ("MSE pada Data Terpilih", snapshot["mse"]),
            ("RMSE pada Data Terpilih", snapshot["rmse"]), ("MAPE pada Data Terpilih (%)", snapshot["mape"]),
        ]
        info = [(label, value) for label, value in info if value is not None]
        regression_rows.extend([[label, value] for label, value in info])
        inference = snapshot.get("details", {}).get("inferensi_data_terpilih", snapshot.get("details", {}).get("inferensi_training", {}))
        regression_rows.append(["", ""])
        regression_rows.append(["Parameter OLS (Data Terpilih)", "Koefisien", "Standard Error", "t", "P-value", "CI 95% bawah", "CI 95% atas"])
        for name, stats in inference.items():
            regression_rows.append([
                name, stats.get("koefisien"), stats.get("standard_error"), stats.get("t"),
                stats.get("p_value"), stats.get("ci_95_bawah"), stats.get("ci_95_atas"),
            ])
        for line in bundle["regression_interpretation"]:
            regression_rows.append(["Interpretasi", line])
        points = snapshot.get("details", {}).get("titik_analisis", snapshot.get("details", {}).get("titik_uji", []))
        if points:
            regression_rows.append(["", ""])
            regression_rows.append([
                "Data analisis", "Produk", "X1 Produksi", "X2 Nilai Penjualan (juta Rp)" if is_3_variable else "X2 Transaksi",
                "X3 Transaksi" if is_3_variable else "", "Y Aktual", "Y Estimasi",
            ])
            for point in points:
                regression_rows.append([
                    f"{point['tahun']:04d}-{point['bulan']:02d}", point["nama_produk"],
                    point.get("jumlah_produksi"),
                    _revenue_millions(point.get("nilai_penjualan")) if is_3_variable else point.get("jumlah_transaksi"),
                    point.get("jumlah_transaksi") if is_3_variable else None,
                    point.get("aktual"), point.get("prediksi"),
                ])
    else:
        regression_rows.append(["Status", "Belum ada snapshot regresi tersimpan."])
    regression_sheet = _excel_sheet(workbook, "Analisis Regresi", ["Parameter", "Nilai", "Standard Error", "t", "P-value", "CI 95% bawah", "CI 95% atas"], regression_rows)
    regression_sheet.column_dimensions["A"].width = 34
    regression_sheet.column_dimensions["B"].width = 32

    prediction_rows = [[
        row["prediksi_pada"], row["kode_produk"], row["nama_produk"], row["tahun"], row["bulan"],
        row["jumlah_produksi"], row["jumlah_transaksi"], row["persamaan_regresi"],
        row["prediksi_kontinu"], row["prediksi_pembulatan"], row["model_id"],
        row["model_version"], row["waktu_analisis"], row["predicted_by"],
        "PREDIKSI - BUKAN PENJUALAN AKTUAL",
        row.get("nilai_penjualan"),
        "Regresi Linear Berganda 3 Variabel" if (row.get("model_type") or "2_variable") == "3_variable" else "Regresi Linear Berganda 2 Variabel",
    ] for row in bundle["predictions"]]
    prediction_sheet = _excel_sheet(
        workbook, "Prediksi Penjualan",
        [
            "Tanggal Prediksi", "Kode Produk", "Nama Produk", "Tahun", "Bulan", "X1 Produksi (unit)",
            "Jumlah Transaksi (X2 model 2 / X3 model 3)", "Persamaan Model", "Estimasi Y (unit, desimal)",
            "Y Pembulatan (unit)", "ID Snapshot", "Versi Model", "Tanggal Analisis Model", "Dibuat Oleh", "Status Data",
            "X2 Nilai Penjualan model3 (juta Rupiah)", "Tipe Model",
        ],
        prediction_rows,
    )
    for row_idx in range(2, prediction_sheet.max_row + 1):
        prediction_sheet.cell(row_idx, 9).number_format = "#,##0.00000000000000000000"
        prediction_sheet.cell(row_idx, 16).number_format = "#,##0.0000000000000000"

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _paragraph(value, style):
    text = "-" if value is None else str(value)
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _pdf_table(rows: list[list], widths: list[float], *, font_size: float = 7.4):
    styles = getSampleStyleSheet()
    cell = ParagraphStyle("TableCell", parent=styles["BodyText"], fontName="Helvetica", fontSize=font_size,
                          leading=font_size + 2, textColor=colors.HexColor("#263445"), alignment=TA_LEFT)
    header = ParagraphStyle("TableHeader", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
    cells = [[_paragraph(value, header if i == 0 else cell) for value in row] for i, row in enumerate(rows)]
    table = LongTable(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(f"#{NAVY}")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(f"#{LIGHT}")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E0E8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def _actual_prediction_chart(snapshot: dict, width: float = 470, height: float = 230):
    details = snapshot.get("details", {})
    points = details.get("titik_analisis", details.get("titik_uji", []))
    if not points:
        return None
    drawing = Drawing(width, height)
    left, bottom, chart_w, chart_h = 55, 35, width - 80, height - 65
    values = [float(p[key]) for p in points for key in ("aktual", "prediksi")]
    low, high = min(values), max(values)
    if low == high:
        low, high = low - 1, high + 1
    padding = (high - low) * .08
    low, high = low - padding, high + padding
    def sx(value): return left + (value - low) / (high - low) * chart_w
    def sy(value): return bottom + (value - low) / (high - low) * chart_h
    drawing.add(Line(left, bottom, left, bottom + chart_h, strokeColor=colors.HexColor("#8191A3")))
    drawing.add(Line(left, bottom, left + chart_w, bottom, strokeColor=colors.HexColor("#8191A3")))
    drawing.add(Line(sx(low), sy(low), sx(high), sy(high), strokeColor=colors.HexColor("#94A3B8"), strokeDashArray=[4, 3]))
    for index, point in enumerate(points):
        color = colors.HexColor(f"#{GREEN}" if index % 2 == 0 else f"#{BLUE}")
        drawing.add(Circle(sx(float(point["aktual"])), sy(float(point["prediksi"])), 3.1, fillColor=color, strokeColor=color))
    drawing.add(String(left + chart_w / 2 - 40, 8, "Aktual Y (unit)", fontSize=8, fillColor=colors.HexColor("#263445")))
    drawing.add(String(5, bottom + chart_h / 2, "Prediksi Y", fontSize=8, fillColor=colors.HexColor("#263445"), angle=90))
    chart_title = "Aktual dan Estimasi Data Terpilih" if details.get("evaluation_mode") == "selected_data_in_sample" else "Aktual dan Prediksi pada Snapshot"
    drawing.add(String(left, height - 16, chart_title, fontSize=10, fillColor=colors.HexColor(f"#{NAVY}")))
    return drawing


def build_pdf(bundle: dict) -> bytes:
    if bundle.get("report_type") == "predictions_only":
        return _build_predictions_pdf(bundle)

    output = BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(output, pagesize=page_size, leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=22 * mm, bottomMargin=19 * mm, title="Laporan Saggy Sport Clothing",
                            author="Saggy Sport Clothing")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("ReportTitle", parent=styles["Title"], textColor=colors.HexColor(f"#{NAVY}"),
                              fontSize=19, leading=23, alignment=TA_LEFT, spaceAfter=6))
    styles.add(ParagraphStyle("Section", parent=styles["Heading2"], textColor=colors.HexColor(f"#{NAVY}"),
                              fontSize=12, leading=15, spaceBefore=10, spaceAfter=6, keepWithNext=True))
    styles.add(ParagraphStyle("Small", parent=styles["BodyText"], fontSize=8, leading=11, textColor=colors.HexColor(f"#{GRAY}")))
    story = [
        Paragraph("Laporan Saggy Sport Clothing", styles["ReportTitle"]),
        Paragraph("Toko Sablon Saggy Sport Clothing", styles["Heading3"]),
        Paragraph(f"Dicetak: {bundle['printed_at']:%d/%m/%Y %H:%M} · Periode filter: {escape(bundle['period_label'])}", styles["Small"]),
    ]
    if bundle.get("selected_product"):
        story.append(Paragraph(f"Produk filter: {escape(bundle['selected_product']['nama_produk'])}", styles["Small"]))

    story.append(Paragraph("Data Produk", styles["Section"]))
    products = [["Kode", "Nama Produk", "Informasi", "Status"]]
    products.extend([[r["kode_produk"], r["nama_produk"], r.get("deskripsi") or "-", "Aktif" if r["is_active"] else "Nonaktif"]
                     for r in bundle["products"]])
    story.append(_pdf_table(products, [65, 130, 500, 60]))

    is_3_variable = bundle.get("model_type") == "3_variable"
    story.append(Paragraph("Penjualan Aktual", styles["Section"]))
    sales_header = ["Periode", "Kode", "Nama Produk", "X1 Produksi (unit)"]
    if is_3_variable:
        sales_header.extend(["X2 Nilai Penjualan (juta Rp)", "X3 Transaksi"])
    else:
        sales_header.append("X2 Transaksi")
    sales_header.append("Y Terjual (unit)")
    sales_table = [sales_header]
    for row in bundle["actual_sales"]:
        values = [
            _period(row["tahun"], row["bulan"]), row["kode_produk"], row["nama_produk"],
            _number(row.get("jumlah_produksi"), 0),
        ]
        if is_3_variable:
            values.extend([_number(_revenue_millions(row.get("nilai_penjualan")), 6),
                           _number(row.get("jumlah_transaksi"), 0)])
        else:
            values.append(_number(row.get("jumlah_transaksi"), 0))
        values.append(_number(row.get("jumlah_terjual"), 0))
        sales_table.append(values)
    total_values = ["TOTAL", "", "", _number(bundle["actual_totals"]["jumlah_produksi"], 0)]
    if is_3_variable:
        total_values.extend([_number(_revenue_millions(bundle["actual_totals"]["nilai_penjualan"]), 6),
                             _number(bundle["actual_totals"]["jumlah_transaksi"], 0)])
    else:
        total_values.append(_number(bundle["actual_totals"]["jumlah_transaksi"], 0))
    total_values.append(_number(bundle["actual_totals"]["jumlah_terjual"], 0))
    sales_table.append(total_values)
    story.append(_pdf_table(sales_table, [95, 55, 165] + ([100, 130, 75, 90] if is_3_variable else [110, 100, 95])))
    missing = bundle["actual_missing"]
    if any(missing.values()):
        story.append(Paragraph(
            "Nilai kosong aktual: " + ", ".join(f"{MEASURE_LABELS[k]} {v}" for k, v in missing.items()), styles["Small"]
        ))
    story.append(Paragraph("Catatan: Data prediksi ditampilkan terpisah pada bagian Prediksi Penjualan (bukan bagian dari total penjualan aktual).", styles["Small"]))

    story.append(Paragraph("Rekapitulasi per Bulan", styles["Section"]))
    monthly_header = ["Tahun", "Bulan", "Observasi", "Total X1 Produksi"]
    if is_3_variable:
        monthly_header.extend(["Total X2 Nilai Penjualan (juta Rp)", "Total X3 Transaksi"])
    else:
        monthly_header.append("Total X2 Transaksi")
    monthly_header.append("Total Y Terjual")
    monthly = [monthly_header]
    for row in bundle["monthly_summary"]:
        values = [row["tahun"], month_name(row["bulan"]), row["jumlah_observasi"],
                  _number(row["jumlah_produksi"], 0)]
        if is_3_variable:
            values.extend([_number(_revenue_millions(row["nilai_penjualan"]), 6),
                           _number(row["jumlah_transaksi"], 0)])
        else:
            values.append(_number(row["jumlah_transaksi"], 0))
        values.append(_number(row["jumlah_terjual"], 0))
        monthly.append(values)
    story.append(_pdf_table(monthly, [65, 90, 75, 130] + ([160, 115, 110] if is_3_variable else [150, 130])))

    story.append(Paragraph("Rekapitulasi per Produk", styles["Section"]))
    product_header = ["Kode", "Nama Produk", "Observasi", "Total X1 Produksi"]
    if is_3_variable:
        product_header.extend(["Total X2 Nilai Penjualan (juta Rp)", "Total X3 Transaksi"])
    else:
        product_header.append("Total X2 Transaksi")
    product_header.append("Total Y Terjual")
    by_product = [product_header]
    for row in bundle["product_summary"]:
        values = [row["kode_produk"], row["nama_produk"], row["jumlah_observasi"],
                  _number(row["jumlah_produksi"], 0)]
        if is_3_variable:
            values.extend([_number(_revenue_millions(row["nilai_penjualan"]), 6),
                           _number(row["jumlah_transaksi"], 0)])
        else:
            values.append(_number(row["jumlah_transaksi"], 0))
        values.append(_number(row["jumlah_terjual"], 0))
        by_product.append(values)
    story.append(_pdf_table(by_product, [55, 145, 70, 110] + ([155, 100, 100] if is_3_variable else [130, 130])))

    story.append(Paragraph("Analisis Regresi - Snapshot Tersimpan", styles["Section"]))
    snapshot = bundle.get("regression_snapshot")
    if snapshot:
        model_type = snapshot.get("model_type") or "2_variable"
        is_3_variable = model_type == "3_variable"
        variables = "X1 Produksi · X2 Nilai Penjualan (juta Rupiah) · X3 Jumlah Transaksi · Y Produk Terjual" if is_3_variable \
            else "X1 Produksi · X2 Transaksi · Y Produk Terjual"
        model_title = "Regresi Linear Berganda 3 Variabel" if is_3_variable else "Regresi Linear Berganda 2 Variabel"
        one_dataset = snapshot.get("details", {}).get("evaluation_mode") == "selected_data_in_sample"
        regression = [
            ["Item", "Nilai", "Item", "Nilai"],
            ["Tipe model", model_title, "ID Snapshot", snapshot["id"]],
            ["Tanggal analisis", snapshot["waktu_analisis"], "Jumlah observasi", snapshot["jumlah_observasi"]],
            ["Metode evaluasi", "Satu kumpulan data (in-sample)" if one_dataset else "Snapshot historis",
             "Periode", f"{snapshot['train_mulai']} - {snapshot['train_selesai']}"],
            ["Variabel", variables, "Persamaan", snapshot["persamaan_regresi"]],
            ["Konstanta a", _number(snapshot["konstanta_a"], 10), "Koefisien X1", _number(snapshot["koefisien_b1"], 10)],
        ]
        if is_3_variable:
            regression.extend([
                ["Koefisien X2", _number(snapshot["koefisien_b2"], 10), "Koefisien X3", _number(snapshot.get("koefisien_b3"), 10)],
                ["R2 Data Terpilih", _number(snapshot["r2"], 10), "Adjusted R2", _number(snapshot["adjusted_r2"], 10)],
            ])
        else:
            regression.extend([
                ["Koefisien X2", _number(snapshot["koefisien_b2"], 10), "R2 Data Terpilih", _number(snapshot["r2"], 10)],
                ["Adjusted R2", _number(snapshot["adjusted_r2"], 10), "Cakupan", str(snapshot.get("details", {}).get("data_scope") or "Tidak tercatat")],
            ])
        if is_3_variable and not one_dataset:
            regression.append(["R2 Testing", _number(snapshot["r2_test"], 10), "MAE", _number(snapshot["mae"], 6)])
            regression.append(["MSE", _number(snapshot["mse"], 6), "RMSE", _number(snapshot["rmse"], 6)])
            regression.append(["MAPE (%)", _number(snapshot["mape"], 6), "", ""])
        else:
            regression.append(["MAE pada data terpilih", _number(snapshot["mae"], 6), "MSE", _number(snapshot["mse"], 6)])
            regression.append(["RMSE pada data terpilih", _number(snapshot["rmse"], 6), "MAPE (%)", _number(snapshot["mape"], 6)])
        story.append(_pdf_table(regression, [100, 260, 100, 260]))
        for line in bundle["regression_interpretation"]:
            story.append(Paragraph(escape(line), styles["Small"]))
        points = snapshot.get("details", {}).get("titik_analisis", snapshot.get("details", {}).get("titik_uji", []))
        if points:
            story.append(Paragraph("Data pengamatan dan variabel model", styles["Section"]))
            observation_table = [[
                "Periode", "Produk", "X1 Produksi", "X2 Nilai Penjualan (juta Rp)" if is_3_variable else "X2 Transaksi",
                "X3 Transaksi" if is_3_variable else "", "Y Aktual", "Y Estimasi",
            ]]
            for point in points:
                observation_table.append([
                    f"{point['tahun']:04d}-{point['bulan']:02d}", point["nama_produk"],
                    _number(point.get("jumlah_produksi"), 0),
                    _number(_revenue_millions(point.get("nilai_penjualan")), 6) if is_3_variable
                    else _number(point.get("jumlah_transaksi"), 0),
                    _number(point.get("jumlah_transaksi"), 0) if is_3_variable else "",
                    _number(point.get("aktual"), 6), _number(point.get("prediksi"), 6),
                ])
            story.append(_pdf_table(observation_table, [65, 135, 85, 135, 85, 95, 95], font_size=6.8))
        chart = _actual_prediction_chart(snapshot)
        if chart:
            story.extend([Spacer(1, 5 * mm), chart])
    else:
        story.append(Paragraph("Belum ada snapshot regresi tersimpan.", styles["BodyText"]))

    story.append(Paragraph("Prediksi Penjualan - Bukan Penjualan Aktual", styles["Section"]))
    prediction_table = [[
        "Tanggal", "Periode", "Produk", "X1", "Jumlah Transaksi (X2 model 2 / X3 model 3)", "Estimasi Y desimal", "Pembulatan", "Snapshot", "Model",
        "X2 Nilai Penjualan (juta Rupiah)", "Tipe Model",
    ]]
    prediction_table.extend([[
        row["prediksi_pada"], _period(row["tahun"], row["bulan"]), row["nama_produk"],
        _number(row["jumlah_produksi"], 0), _number(row["jumlah_transaksi"], 0),
        _number(row["prediksi_kontinu"], 10), _number(row["prediksi_pembulatan"], 0),
        row["model_id"], row["model_version"], _number(row.get("nilai_penjualan"), 4),
        "Regresi Linear Berganda 3 Variabel" if (row.get("model_type") or "2_variable") == "3_variable"
        else "Regresi Linear Berganda 2 Variabel",
    ] for row in bundle["predictions"]])
    if len(prediction_table) == 1:
        prediction_table.append(["-", "-", "Belum ada riwayat prediksi", "-", "-", "-", "-", "-", "-", "-", "-"])
    story.append(_pdf_table(
        prediction_table, [62, 66, 115, 42, 42, 78, 60, 45, 95, 82, 100], font_size=6.4,
    ))
    story.append(Paragraph("Seluruh baris pada bagian ini adalah hasil prediksi dan tidak masuk ke total penjualan aktual.", styles["Small"]))

    def decorate(canvas, doc_obj):
        canvas.saveState()
        width, height = page_size
        canvas.setFillColor(colors.HexColor(f"#{NAVY}"))
        canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(14 * mm, height - 9.5 * mm, "SAGGY SPORT CLOTHING")
        canvas.setStrokeColor(colors.HexColor("#CFD8E3"))
        canvas.line(14 * mm, 13 * mm, width - 14 * mm, 13 * mm)
        canvas.setFillColor(colors.HexColor(f"#{GRAY}"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(14 * mm, 8 * mm, "Laporan baca-saja · Data aktual, snapshot, dan prediksi disajikan terpisah")
        canvas.drawRightString(width - 14 * mm, 8 * mm, f"Halaman {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return output.getvalue()


def _build_predictions_pdf(bundle: dict) -> bytes:
    output = BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        output, pagesize=page_size, leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=22 * mm, bottomMargin=19 * mm, title="Laporan Prediksi Saggy Sport Clothing",
        author="Saggy Sport Clothing",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        "PredictionReportTitle", parent=styles["Title"], textColor=colors.HexColor(f"#{NAVY}"),
        fontSize=19, leading=23, alignment=TA_LEFT, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "PredictionReportSmall", parent=styles["BodyText"], fontSize=8, leading=11,
        textColor=colors.HexColor(f"#{GRAY}"),
    ))
    story = [
        Paragraph("Laporan Prediksi Penjualan", styles["PredictionReportTitle"]),
        Paragraph("Toko Sablon Saggy Sport Clothing", styles["Heading3"]),
        Paragraph(
            f"Dicetak: {bundle['printed_at']:%d/%m/%Y %H:%M} · Periode: {escape(bundle['period_label'])}",
            styles["PredictionReportSmall"],
        ),
    ]
    if bundle.get("selected_product"):
        story.append(Paragraph(
            f"Produk: {escape(bundle['selected_product']['nama_produk'])}", styles["PredictionReportSmall"],
        ))
    story.extend([
        Spacer(1, 5 * mm),
        Paragraph("Seluruh baris di bawah adalah prediksi, bukan penjualan aktual.", styles["PredictionReportSmall"]),
    ])
    table = [["Tanggal", "Periode", "Produk", "Input Model", "Estimasi Y", "Unit", "Model", "Persamaan"]]
    for row in bundle["predictions"]:
        is_3_variable = (row.get("model_type") or "2_variable") == "3_variable"
        if is_3_variable:
            input_label = (
                f"X1={_number(row['jumlah_produksi'], 0)}; "
                f"X2={_number(row.get('nilai_penjualan'), 4)} jt; "
                f"X3={_number(row['jumlah_transaksi'], 0)}"
            )
        else:
            input_label = (
                f"X1={_number(row['jumlah_produksi'], 0)}; "
                f"X2={_number(row['jumlah_transaksi'], 0)}"
            )
        table.append([
            row["prediksi_pada"], _period(row["tahun"], row["bulan"]), row["nama_produk"],
            input_label, _number(row["prediksi_kontinu"], 10), _number(row["prediksi_pembulatan"], 0),
            row.get("model_name") or f"#{row['model_id']}", row["persamaan_regresi"],
        ])
    if len(table) == 1:
        table.append(["-", "-", "Belum ada riwayat prediksi", "-", "-", "-", "-", "-"])
    story.append(_pdf_table(table, [50, 55, 95, 90, 70, 38, 90, 180], font_size=5.8))

    def decorate(canvas, doc_obj):
        canvas.saveState()
        width, height = page_size
        canvas.setFillColor(colors.HexColor(f"#{NAVY}"))
        canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(12 * mm, height - 9.5 * mm, "SAGGY SPORT CLOTHING · LAPORAN PREDIKSI")
        canvas.setStrokeColor(colors.HexColor("#CFD8E3"))
        canvas.line(12 * mm, 13 * mm, width - 12 * mm, 13 * mm)
        canvas.setFillColor(colors.HexColor(f"#{GRAY}"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(12 * mm, 8 * mm, "Laporan baca-saja · Prediksi bukan penjualan aktual")
        canvas.drawRightString(width - 12 * mm, 8 * mm, f"Halaman {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return output.getvalue()
