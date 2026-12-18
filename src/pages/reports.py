"""Pratinjau dan ekspor PDF/Excel untuk laporan baca-saja."""

from datetime import date
from decimal import Decimal

import streamlit as st

from src.permissions import require_permission
from src.services import report_exports, reports

MONTHS = reports.MONTHS


def _number(value, decimals: int = 0) -> str:
    if value is None:
        return "-"
    return report_exports._number(value, decimals)


def _revenue_millions(value):
    if value is None:
        return None
    return Decimal(str(value)) / Decimal("1000000")


def _selected_snapshot_label(row: dict) -> str:
    model_label = "3 Variabel" if (row.get("model_type") or "2_variable") == "3_variable" else "2 Variabel"
    return f"{row.get('model_name') or 'Analisis'} · {model_label} · {row['waktu_analisis']} · {row['jumlah_observasi']} data"


def _preview(bundle: dict) -> None:
    if bundle.get("report_type") == "predictions_only":
        st.subheader("Laporan Prediksi Penjualan")
        st.caption("Data berikut adalah hasil prediksi, bukan penjualan aktual.")
        if not bundle["predictions"]:
            st.info("Belum ada riwayat prediksi pada periode dan produk yang dipilih.")
            return
        st.dataframe([{
            "Tanggal Prediksi": row["prediksi_pada"],
            "Periode Target": f"{MONTHS[int(row['bulan']) - 1]} {row['tahun']}",
            "Produk": row["nama_produk"],
            "X1 Produksi": row["jumlah_produksi"],
            "X3 Transaksi" if (row.get("model_type") or "2_variable") == "3_variable" else "X2 Transaksi": row["jumlah_transaksi"],
            **({"X2 Nilai Penjualan (juta Rp)": row.get("nilai_penjualan")}
               if (row.get("model_type") or "2_variable") == "3_variable" else {}),
            "Estimasi Y (desimal)": row["prediksi_kontinu"],
            "Perkiraan (unit)": row["prediksi_pembulatan"],
            "Model": row.get("model_name") or f"#{row['model_id']}",
            "Persamaan": row["persamaan_regresi"],
            "Status": "PREDIKSI — BUKAN AKTUAL",
        } for row in bundle["predictions"]], hide_index=True, width="stretch")
        return

    tabs = st.tabs(["Data Produk", "Penjualan Aktual", "Analisis Regresi", "Prediksi Penjualan"])
    with tabs[0]:
        st.caption(f"{len(bundle['products'])} produk; daftar mencakup status aktif dan nonaktif.")
        st.dataframe([{
            "Kode": row["kode_produk"], "Nama Produk": row["nama_produk"],
            "Informasi": row.get("deskripsi") or "-", "Status": "Aktif" if row["is_active"] else "Nonaktif",
        } for row in bundle["products"]], hide_index=True, width="stretch")
    with tabs[1]:
        is_3_variable = bundle.get("model_type") == "3_variable"
        total = bundle["actual_totals"]
        missing = bundle["actual_missing"]
        metrics = st.columns(5 if is_3_variable else 4)
        metrics[0].metric("Total X1 Produksi", _number(total["jumlah_produksi"]))
        if is_3_variable:
            metrics[1].metric("Total X2 Nilai Penjualan (juta Rp)", _number(_revenue_millions(total["nilai_penjualan"]), 6))
            metrics[2].metric("Total X3 Transaksi", _number(total["jumlah_transaksi"]))
            metrics[3].metric("Total Y Terjual", _number(total["jumlah_terjual"]))
            metrics[4].metric("Jumlah Catatan", len(bundle["actual_sales"]))
        else:
            metrics[1].metric("Total X2 Transaksi", _number(total["jumlah_transaksi"]))
            metrics[2].metric("Total Y Terjual", _number(total["jumlah_terjual"]))
            metrics[3].metric("Jumlah Catatan", len(bundle["actual_sales"]))
        if is_3_variable:
            st.caption("Model 3 variabel: X1 = Produksi · X2 = Nilai Penjualan (juta Rupiah) · X3 = Transaksi · Y = Produk Terjual.")
        else:
            st.caption("Model 2 variabel: X1 = Produksi · X2 = Transaksi · Y = Produk Terjual.")
        if any(missing.values()):
            st.warning("Nilai kosong tercatat terpisah dari total: " + ", ".join(
                f"{key}: {value}" for key, value in missing.items() if value
            ))
        if not bundle["actual_sales"]:
            st.info("Tidak ada data penjualan pada filter yang dipilih.")
        st.markdown("**Detail penjualan**")
        st.dataframe([{
            "Tahun": row["tahun"], "Bulan": MONTHS[int(row["bulan"]) - 1],
            "Kode": row["kode_produk"], "Nama Produk": row["nama_produk"],
            "X1 Produksi": row["jumlah_produksi"],
            **({
                "X2 Nilai Penjualan (juta Rp)": _revenue_millions(row.get("nilai_penjualan")),
                "X3 Transaksi": row["jumlah_transaksi"],
            } if is_3_variable else {"X2 Transaksi": row["jumlah_transaksi"]}),
            "Y Terjual": row["jumlah_terjual"],
        } for row in bundle["actual_sales"]], hide_index=True, width="stretch")
        st.metric("Data Prediksi (Terpisah)", bundle.get("prediction_count", len(bundle["predictions"])))
        st.caption("Hasil prediksi dicatat terpisah dan tidak digabungkan ke total penjualan asli.")
        st.markdown("**Rekapitulasi per bulan**")
        st.dataframe([{
            "Tahun": row["tahun"], "Bulan": MONTHS[int(row["bulan"]) - 1],
            "Jumlah Catatan": row["jumlah_observasi"], "Total X1 Produksi": row["jumlah_produksi"],
            **({
                "Total X2 Nilai Penjualan (juta Rp)": _revenue_millions(row["nilai_penjualan"]),
                "Total X3 Transaksi": row["jumlah_transaksi"],
            } if is_3_variable else {"Total X2 Transaksi": row["jumlah_transaksi"]}),
            "Total Y Terjual": row["jumlah_terjual"],
        } for row in bundle["monthly_summary"]], hide_index=True, width="stretch")
        st.markdown("**Rekapitulasi per produk**")
        st.dataframe([{
            "Kode": row["kode_produk"], "Nama Produk": row["nama_produk"],
            "Jumlah Catatan": row["jumlah_observasi"], "Total X1 Produksi": row["jumlah_produksi"],
            **({
                "Total X2 Nilai Penjualan (juta Rp)": _revenue_millions(row["nilai_penjualan"]),
                "Total X3 Transaksi": row["jumlah_transaksi"],
            } if is_3_variable else {"Total X2 Transaksi": row["jumlah_transaksi"]}),
            "Total Y Terjual": row["jumlah_terjual"],
        } for row in bundle["product_summary"]], hide_index=True, width="stretch")
    with tabs[2]:
        snapshot = bundle.get("regression_snapshot")
        if snapshot is None:
            st.info("Belum ada hasil analisis regresi tersimpan. Jalankan analisis di menu Analisis Regresi terlebih dahulu.")
        else:
            is_3_variable = (snapshot.get("model_type") or "2_variable") == "3_variable"
            st.caption(
                f"{snapshot.get('model_name') or 'Analisis'} · {'Regresi 3 Variabel' if is_3_variable else 'Regresi 2 Variabel'} · "
                f"{snapshot['waktu_analisis']} · {snapshot['jumlah_observasi']} data"
            )
            one_dataset = snapshot.get("details", {}).get("evaluation_mode") == "selected_data_in_sample"
            if one_dataset:
                st.write(f"Data terpilih: {snapshot['train_mulai']} s.d. {snapshot['train_selesai']} · {snapshot['jumlah_observasi']} observasi · tanpa pemisahan latih/uji")
                details = snapshot.get("details", {})
                st.caption(f"Cakupan: {details.get('data_scope', '—')} · Produk: {', '.join(details.get('produk_terpilih', [])) or '—'}")
            elif snapshot["train_mulai"] == snapshot["test_mulai"] and snapshot["train_selesai"] == snapshot["test_selesai"]:
                st.write(f"Periode data: {snapshot['train_mulai']} s.d. {snapshot['train_selesai']} · {snapshot['jumlah_observasi']} catatan")
            else:
                st.write(f"Periode data: {snapshot['train_mulai']} s.d. {snapshot['test_selesai']} · {snapshot['jumlah_observasi']} catatan")
            st.code(snapshot["persamaan_regresi"], language=None)
            cols = st.columns(4)
            for col, label, value in zip(cols, ("R² data terpilih" if one_dataset else "R² data latih", "Adjusted R²", "RMSE", "MAPE"),
                                         (snapshot["r2"], snapshot["adjusted_r2"], snapshot["rmse"], snapshot["mape"])):
                suffix = "%" if label == "MAPE" and value is not None else ""
                col.metric(label, _number(value, 4) + suffix)
            st.dataframe([{
                "Parameter": name, "Koefisien": stats.get("koefisien"),
                "Standard error": stats.get("standard_error"), "t": stats.get("t"),
                "P-value": stats.get("p_value"), "CI 95% bawah": stats.get("ci_95_bawah"),
                "CI 95% atas": stats.get("ci_95_atas"),
            } for name, stats in snapshot.get("details", {}).get("inferensi_data_terpilih", snapshot.get("details", {}).get("inferensi_training", {})).items()],
                hide_index=True, width="stretch")
            for line in bundle["regression_interpretation"]:
                st.write(f"- {line}")
            points = snapshot.get("details", {}).get("titik_analisis", snapshot.get("details", {}).get("titik_uji", []))
            if points:
                st.markdown("**Aktual dan Estimasi Model**" if one_dataset else "**Perbandingan Penjualan Asli vs Prediksi**")
                st.dataframe([{
                    "Periode": f"{MONTHS[int(row['bulan']) - 1]} {row['tahun']}",
                    "Produk": row["nama_produk"], "X1 Produksi": row.get("jumlah_produksi"),
                    **({
                        "X2 Nilai Penjualan (juta Rp)": _revenue_millions(row.get("nilai_penjualan")),
                        "X3 Transaksi": row.get("jumlah_transaksi"),
                    } if is_3_variable else {"X2 Transaksi": row.get("jumlah_transaksi")}),
                    "Y Aktual": row["aktual"],
                    "Hasil Prediksi": row["prediksi"], "Selisih": row["residual"],
                } for row in points], hide_index=True, width="stretch")
    with tabs[3]:
        st.caption("Riwayat perkiraan penjualan disimpan terpisah dari catatan penjualan asli.")
        if not bundle["predictions"]:
            st.info("Belum ada riwayat prediksi pada filter ini.")
        st.dataframe([{
            "Tanggal Prediksi": row["prediksi_pada"],
            "Periode Target": f"{MONTHS[int(row['bulan']) - 1]} {row['tahun']}",
            "Produk": row["nama_produk"], "X1 Produksi": row["jumlah_produksi"],
            **({
                "X2 Nilai Penjualan (juta Rp)": row.get("nilai_penjualan"),
                "X3 Transaksi": row["jumlah_transaksi"],
            } if (row.get("model_type") or "2_variable") == "3_variable" else {
                "X2 Transaksi": row["jumlah_transaksi"],
            }),
            "Estimasi (desimal)": row["prediksi_kontinu"],
            "Perkiraan (unit)": row["prediksi_pembulatan"],
            "Model": row.get("model_name") or f"#{row['model_id']}",
            "Metode": "Regresi 3 Variabel"
            if (row.get("model_type") or "2_variable") == "3_variable" else "Regresi 2 Variabel",
            "Persamaan": row["persamaan_regresi"], "Dibuat Oleh": row["predicted_by"],
            "Status": "PREDIKSI",
        } for row in bundle["predictions"]], hide_index=True, width="stretch")


def render(user: dict) -> None:
    role = user["role"]
    require_permission(role, "view_reports")
    st.markdown('<span class="ssc-eyebrow">Pusat Laporan</span>', unsafe_allow_html=True)
    st.title("Laporan Prediksi Penjualan" if role == "owner" else "Laporan")
    st.caption(
        "Lihat dan unduh laporan prediksi penjualan. Hasil prediksi tidak dicampur dengan data aktual."
        if role == "owner" else
        "Lihat ringkasan data dan unduh laporan dalam format PDF atau Excel. "
        "Data penjualan asli, hasil analisis regresi, dan prediksi ditampilkan secara terpisah."
    )
    try:
        options = reports.build_report(role)
    except Exception:
        st.error("Data laporan belum dapat dimuat. Pastikan database sudah aktif.")
        return

    rows = options["actual_sales"]
    period_rows = rows + options["predictions"]
    if period_rows:
        periods = [(int(row["tahun"]), int(row["bulan"])) for row in period_rows]
        first_period, last_period = min(periods), max(periods)
        first_available = date(first_period[0], first_period[1], 1)
        last_available = date(last_period[0], last_period[1], 1)
    else:
        first_available = last_available = date.today().replace(day=1)

    with st.container(border=True):
        st.markdown('<div class="ssc-section-label">Filter Laporan</div>', unsafe_allow_html=True)
        row1_a, row1_b, row1_c = st.columns([1, 1, 1.6], gap="small")
        start_date = row1_a.date_input("Dari Bulan", value=first_available, key="report_start_date")
        end_date = row1_b.date_input("Sampai Bulan", value=last_available, key="report_end_date")
        products = options["products"]
        product_choices = {0: "Semua produk", **{int(row["id"]): f"{row['nama_produk']} ({row['kode_produk']})" for row in products}}
        product_id = row1_c.selectbox("Produk", list(product_choices), format_func=lambda value: product_choices[value], key="report_product_filter")

        selected_snapshot = None
        if role == "admin":
            snapshots = options["regression_snapshots"]
            if snapshots:
                selected_snapshot = st.selectbox(
                    "Hasil analisis regresi", [int(row["id"]) for row in snapshots],
                    format_func=lambda value: _selected_snapshot_label(next(row for row in snapshots if int(row["id"]) == value)),
                    key="report_snapshot_filter",
                )
            else:
                st.caption("Belum ada hasil analisis regresi tersimpan.")
            st.caption("Data penjualan dicatat per bulan; seluruh data pada rentang bulan yang dipilih akan ikut ditampilkan.")
        else:
            st.caption("Sesuai hak akses Pimpinan/Pemilik, laporan yang tersedia hanya laporan prediksi penjualan.")

    try:
        bundle = reports.build_report(
            role, start_date=start_date, end_date=end_date,
            product_id=product_id or None, snapshot_id=selected_snapshot,
        )
    except ValueError as exc:
        st.error(str(exc))
        return
    except Exception:
        st.error("Laporan gagal dibentuk. Data sumber tidak diubah.")
        return

    try:
        pdf = reports.export_pdf(role, bundle)
        excel = reports.export_excel(role, bundle)
    except Exception:
        st.error("Gagal membuat file laporan PDF/Excel. Silakan coba lagi.")
        return

    file_date = date.today().strftime("%Y%m%d")
    with st.container(border=True):
        info_col, pdf_col, xls_col = st.columns([2.2, 1, 1], vertical_alignment="center", gap="small")
        info_col.caption(
            f"Periode: {bundle['period_label']} · Aktual: {len(bundle['actual_sales'])} catatan · "
            f"Prediksi: {len(bundle['predictions'])} rencana · Dicetak {bundle['printed_at']:%d/%m/%Y %H:%M}"
        )
        pdf_col.download_button(
            "📥 Unduh Laporan PDF", pdf, file_name=f"laporan-saggy-{file_date}.pdf",
            mime="application/pdf", type="primary", width="stretch",
        )
        xls_col.download_button(
            "📊 Unduh Laporan Excel", excel, file_name=f"laporan-saggy-{file_date}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch",
        )

    _preview(bundle)
