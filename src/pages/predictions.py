"""UI prediksi rencana; hasil prediksi ditampilkan terpisah dari data aktual."""

from datetime import date, datetime
from html import escape
import plotly.graph_objects as go
import streamlit as st

from src.permissions import require_permission
from src.services import predictions
from src.services import sales

MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _format(value, digits: int = 2) -> str:
    return f"{float(value):,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _render_result(result: dict, *, saved: bool = False) -> None:
    st.subheader("Hasil prediksi tersimpan" if saved else "Pratinjau hasil prediksi")
    model_type = result.get("model_type") or "2_variable"
    cols = st.columns(3)
    cols[0].metric("Estimasi Penjualan", f"{_format(result['prediksi_kontinu'], 4)} unit")
    cols[1].metric("Perkiraan (Pembulatan)", f"{int(result['prediksi_pembulatan']):,}".replace(",", ".") + " unit")
    cols[2].metric("Periode Target", f"{MONTHS[int(result['bulan']) - 1]} {result['tahun']}")
    if model_type == "3_variable":
        st.caption("Metode: Regresi 3 Variabel")
        st.write(
            f"**Produk:** {result['nama_produk']} · **Produksi:** {_format(result['jumlah_produksi'], 0)} unit · "
            f"**Nilai Penjualan:** {_format(result.get('nilai_penjualan') or 0, 4)} jt Rp · "
            f"**Transaksi:** {_format(result['jumlah_transaksi'], 0)}"
        )
    else:
        st.caption("Metode: Regresi 2 Variabel")
        st.write(
            f"**Produk:** {result['nama_produk']} · **Produksi:** {_format(result['jumlah_produksi'], 0)} unit · "
            f"**Transaksi:** {_format(result['jumlah_transaksi'], 0)}"
        )
    st.code(result.get("persamaan_regresi") or "Persamaan tidak tersedia", language=None)
    st.caption("Perkiraan ini digunakan untuk perencanaan produksi/stok dan tidak mengubah data penjualan asli.")
    st.caption(
        f"Model: {result.get('model_name') or 'Nama model tidak tersedia'} · "
        f"{result.get('model_version', '')} · analisis {result.get('waktu_analisis')}"
    )
    prediction_date = result.get("prediksi_pada") or result.get("created_at")
    st.caption(f"Tanggal prediksi: {prediction_date}")
    if result.get("warnings"):
        for warning in result["warnings"]:
            st.warning(warning)
    st.caption(
        "Estimasi desimal adalah hasil hitung asli dari rumus regresi, sedangkan pembulatan "
        "menampilkan perkiraan jumlah unit terdekat."
    )


def _comparison_chart(result: dict) -> None:
    figure = go.Figure()
    model_type = result.get("model_type") or "2_variable"
    if model_type == "3_variable":
        labels = [
            "Produksi X1 (unit)", "X2 Nilai Penjualan (juta Rupiah)", "X3 Transaksi", "Prediksi Y (unit)",
        ]
        values = [
            int(result["jumlah_produksi"]), float(result.get("nilai_penjualan") or 0),
            int(result["jumlah_transaksi"]), float(result["prediksi_kontinu"]),
        ]
        colors = ["#059669", "#F59E0B", "#8B5CF6", "#2563EB"]
    else:
        labels = ["Produksi X1 (unit)", "Transaksi X2 (transaksi)", "Prediksi Y (unit)"]
        values = [
            int(result["jumlah_produksi"]), int(result["jumlah_transaksi"]), float(result["prediksi_kontinu"]),
        ]
        colors = ["#059669", "#F59E0B", "#2563EB"]
    figure.add_trace(go.Bar(
        x=labels, y=values, text=[_format(value, 2) for value in values], textposition="outside",
        marker_color=colors, name="Input dan prediksi rencana",
        hovertemplate="%{x}<br>Nilai: %{y:,.2f}<extra></extra>",
    ))
    figure.update_layout(
        title="Input rencana dan hasil prediksi (bukan data aktual)",
        xaxis_title="Variabel dan satuan", yaxis_title="Nilai", template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        height=360, showlegend=False, margin={"l": 30, "r": 20, "t": 60, "b": 55}, separators=",.",
    )
    figure.update_xaxes(showline=True, linecolor="#CBD5E1", linewidth=1.2)
    figure.update_yaxes(showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1")
    st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def _trend_chart(role: str, product_id: int, product_name: str, preview: dict | None) -> None:
    actual_rows = sales.list_sales(role, product_id=product_id)
    history = go.Figure()
    actual_dates = [date(int(row["tahun"]), int(row["bulan"]), 1) for row in actual_rows]
    history.add_trace(go.Scatter(
        x=actual_dates, y=[row["jumlah_terjual"] for row in actual_rows],
        mode="lines+markers", name="Aktual historis Y", line={"color": "#059669", "width": 2},
        hovertemplate="%{x|%b %Y}<br>Aktual Y: %{y} unit<extra></extra>",
    ))
    saved = predictions.list_predictions(role, product_id=product_id)
    if saved:
        saved_sorted = sorted(saved, key=lambda row: (int(row["tahun"]), int(row["bulan"])))
        forecast_dates = [date(int(row["tahun"]), int(row["bulan"]), 1) for row in saved_sorted]
        history.add_trace(go.Scatter(
            x=forecast_dates, y=[float(row["prediksi_kontinu"]) for row in saved_sorted],
            mode="lines+markers" if len(saved_sorted) > 1 else "markers",
            name="Prediksi tersimpan",
            line={"color": "#2563EB", "width": 2.5, "dash": "dash"},
            marker={"color": "#2563EB", "size": 10, "symbol": "diamond"},
            customdata=[row["model_id"] for row in saved_sorted],
            hovertemplate="%{x|%b %Y}<br>Prediksi: %{y:.2f} unit<br>Model #%{customdata}<extra></extra>",
        ))
    if preview is not None:
        history.add_trace(go.Scatter(
            x=[date(int(preview["tahun"]), int(preview["bulan"]), 1)],
            y=[float(preview["prediksi_kontinu"])], mode="markers", name="Pratinjau prediksi",
            marker={"color": "#7C3AED", "size": 14, "symbol": "star"},
            hovertemplate="%{x|%b %Y}<br>Pratinjau: %{y:.2f} unit<extra></extra>",
        ))
    history.update_layout(
        title=f"Aktual historis dan prediksi terpisah — {product_name}",
        xaxis_title="Periode", yaxis_title="Jumlah produk terjual (unit)",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        template="plotly_white", height=390, margin={"l": 30, "r": 20, "t": 60, "b": 45},
    )
    history.update_xaxes(showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2)
    history.update_yaxes(showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1")
    st.plotly_chart(history, width="stretch", config={"displayModeBar": False})


def _render_history(role: str, products: list[dict]) -> None:
    st.subheader("Riwayat prediksi tersimpan")
    product_map = {int(row["id"]): row["nama_produk"] for row in products}
    choices = {0: "Semua produk", **{key: value for key, value in product_map.items()}}
    selected = st.selectbox(
        "Filter produk riwayat", list(choices), format_func=lambda value: choices[value],
        key="prediction_history_product",
    )
    rows = predictions.list_predictions(role, product_id=selected)
    if not rows:
        st.info("Belum ada prediksi tersimpan untuk filter ini.")
        return
    st.markdown("**Visualisasi prediksi tersimpan dan aktual historis**")
    _comparison_chart(rows[0])
    _trend_chart(role, int(rows[0]["produk_id"]), rows[0]["nama_produk"], None)
    st.dataframe([{
        "Periode Target": f"{MONTHS[int(row['bulan']) - 1]} {row['tahun']}",
        "Produk": row["nama_produk"], "Produksi": row["jumlah_produksi"],
        "Transaksi": row["jumlah_transaksi"],
        "Nilai Penjualan (jt Rp)": row.get("nilai_penjualan"),
        "Estimasi (desimal)": _format(row["prediksi_kontinu"], 4),
        "Perkiraan (unit)": row["prediksi_pembulatan"],
        "Metode": "Regresi 3 Variabel" if (row.get("model_type") or "2_variable") == "3_variable" else "Regresi 2 Variabel",
        "Model": row.get("model_name") or f"#{row['model_id']}",
        "Tanggal Prediksi": row["prediksi_pada"], "Dibuat oleh": row["predicted_by"],
    } for row in rows], hide_index=True, width="stretch")

    if role == "admin":
        with st.expander("🗑️ Hapus Riwayat Prediksi"):
            row_by_id = {int(row["id"]): row for row in rows}
            chosen_id = st.selectbox(
                "Pilih baris prediksi", list(row_by_id),
                format_func=lambda key: (
                    f"#{key} · {row_by_id[key]['nama_produk']} · "
                    f"{MONTHS[int(row_by_id[key]['bulan']) - 1]} {row_by_id[key]['tahun']}"
                ), key="delete_prediction_choice",
            )
            confirmed = st.checkbox("Saya yakin menghapus prediksi ini", key="confirm_delete_prediction")
            if st.button("Hapus prediksi", disabled=not confirmed, key="delete_prediction"):
                try:
                    predictions.delete_prediction(role, chosen_id)
                    st.success("Prediksi berhasil dihapus.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


def render(user: dict) -> None:
    role = user["role"]
    require_permission(role, "view_predictions")
    st.markdown('<span class="ssc-eyebrow">Perencanaan Penjualan</span>', unsafe_allow_html=True)
    st.title("Prediksi Penjualan")
    st.caption(
        "Hitung perkiraan jumlah produk terjual menggunakan hasil analisis regresi yang tersimpan. "
        "Hasil prediksi tidak mengubah data penjualan asli."
    )

    try:
        products = predictions.list_products(role)
        models = predictions.list_models(role)
    except Exception:
        st.error("Data produk, model, atau prediksi belum dapat dimuat dari database.")
        return

    if not models:
        st.warning("Belum ada hasil analisis regresi. Silakan jalankan analisis di menu Analisis Regresi terlebih dahulu.")
    else:
        st.info(f"Tersedia {len(models)} hasil analisis regresi. Pilih salah satu model di bawah untuk membuat prediksi.")

    preview = st.session_state.get("prediction_preview") if role == "admin" else None
    pending = st.session_state.get("pending_prediction")
    if role == "admin" and models:
        if not products:
            st.info("Tidak ada produk aktif untuk diprediksi.")
        else:
            labels = {int(row["id"]): f"{row['nama_produk']} ({row['kode_produk']})" for row in products}
            model_labels = {
                int(row["id"]): (
                    f"{row.get('model_name') or 'Nama analisis tidak tersedia'} · "
                    f"{'3 Variabel' if (row.get('model_type') or '2_variable') == '3_variable' else '2 Variabel'} · "
                    f"{row['waktu_analisis']} · {row.get('jumlah_observasi', 0)} observasi"
                )
                for row in models
            }
            today = datetime.now()
            chosen_snapshot = st.selectbox(
                "Pilih Model Regresi yang Digunakan (2 Variabel / 3 Variabel)",
                [0, *model_labels],
                format_func=lambda value: "Pilih hasil analisis regresi" if value == 0 else model_labels[value],
                key="prediction_snapshot_choice",
            )
            chosen_model = next((row for row in models if int(row["id"]) == chosen_snapshot), None)
            model_type = (chosen_model.get("model_type") or "2_variable") if chosen_model else "2_variable"
            if chosen_model:
                model_badge = "Regresi 3 Variabel (X1 Produksi, X2 Nilai Penjualan, X3 Transaksi)" if model_type == "3_variable" else "Regresi 2 Variabel (X1 Produksi, X2 Transaksi)"
                st.caption(
                    f"Nama analisis: **{chosen_model.get('model_name') or 'Nama model tidak tersedia'}** · "
                    f"{model_badge} · `{chosen_model.get('persamaan_regresi', '')}`"
                )

            tab_manual, tab_batch = st.tabs(["🎯 Prediksi Satuan (Manual)", "📅 Prediksi Otomatis (1 Tahun)"])

            with tab_manual:
                with st.form("prediction_form"):
                    chosen_product = st.selectbox("Produk", [0, *labels], format_func=lambda value: "Pilih produk" if value == 0 else labels[value])
                    left, right = st.columns(2)
                    month = left.selectbox("Bulan prediksi", range(1, 13), index=today.month - 1,
                                           format_func=lambda value: MONTHS[value - 1])
                    year = right.number_input("Tahun prediksi", min_value=2000, max_value=2100,
                                              value=today.year, step=1)
                    x1 = left.text_input("Jumlah Produksi", value="", placeholder="Masukkan bilangan bulat nonnegatif")
                    if model_type == "3_variable":
                        x2_revenue = left.text_input(
                            "Nilai Penjualan (juta Rupiah)", value="",
                            placeholder="Masukkan nilai dalam juta Rupiah",
                        )
                    else:
                        x2_revenue = None
                    x2 = right.text_input("Jumlah Transaksi", value="", placeholder="Masukkan bilangan bulat nonnegatif")
                    calculate = st.form_submit_button("Hitung prediksi", type="primary")
                if calculate:
                    st.session_state.pop("prediction_preview", None)
                    st.session_state.pop("pending_prediction", None)
                    try:
                        result = predictions.calculate_prediction(
                            role, chosen_product, year, month, x1, x2,
                            model_id=chosen_snapshot, nilai_penjualan=x2_revenue,
                        )
                        st.session_state["prediction_preview"] = result
                        duplicate = predictions.get_prediction_for_period(role, chosen_product, year, month)
                        if duplicate:
                            st.session_state["pending_prediction"] = {
                                "produk_id": chosen_product, "year": int(year), "month": month,
                                "production": x1, "transactions": x2,
                                "nilai_penjualan": x2_revenue, "model_id": chosen_snapshot,
                                "existing": duplicate,
                            }
                    except predictions.NoSavedModelError as exc:
                        st.warning(str(exc))
                    except (ValueError, TypeError) as exc:
                        st.error(str(exc))
                    except Exception:
                        st.error("Prediksi gagal. Periksa koneksi database dan model yang tersimpan.")
                    st.rerun()

                preview = st.session_state.get("prediction_preview") if role == "admin" else None
                if preview:
                    _render_result(preview)
                    _comparison_chart(preview)
                    _trend_chart(role, int(preview["produk_id"]), preview["nama_produk"], preview)
                    pending = st.session_state.get("pending_prediction")
                    if role == "admin":
                        if pending:
                            existing = pending["existing"]
                            st.warning(
                                f"Prediksi produk/periode ini sudah ada (#{existing['id']}, "
                                f"nilai lama {_format(existing['prediksi_kontinu'], 8)} unit). Pilih apakah akan memperbaruinya."
                            )
                            save_label = "Perbarui prediksi yang tersimpan"
                        else:
                            save_label = "Simpan prediksi"
                        if st.button(save_label, type="primary", key="save_prediction"):
                            try:
                                predictions.save_prediction(
                                    role, int(user["id"]), product_id=preview["produk_id"], year=preview["tahun"],
                                    month=preview["bulan"], production=preview["jumlah_produksi"],
                                    transactions=preview["jumlah_transaksi"],
                                    replace_existing=bool(pending), model_id=preview["model_id"],
                                    nilai_penjualan=preview.get("nilai_penjualan"),
                                )
                                st.session_state.pop("prediction_preview", None)
                                st.session_state.pop("pending_prediction", None)
                                st.success("Prediksi tersimpan; catatan ini terpisah dari data aktual.")
                                st.rerun()
                            except predictions.DuplicatePredictionError as exc:
                                st.warning(f"{exc} Muat ulang prediksi lama dan pilih pembaruan secara eksplisit.")
                            except Exception as exc:
                                st.error(f"Prediksi tidak berhasil disimpan: {exc}")

            with tab_batch:
                st.caption(
                    "Menghitung prediksi 12 bulan untuk seluruh produk aktif secara otomatis menggunakan "
                    "data historis bulan sebelumnya (Januari memakai data Desember, Februari memakai data Januari, dst.)."
                )
                try:
                    hist_years = sorted({int(row["tahun"]) for row in sales.list_sales(role)}, reverse=True)
                except Exception:
                    hist_years = []

                if not hist_years:
                    st.info("Belum ada data penjualan historis untuk dijadikan acuan prediksi otomatis.")
                else:
                    default_source = hist_years[0]
                    b_col1, b_col2, b_col3 = st.columns([1.2, 1.2, 1.4], vertical_alignment="bottom")
                    batch_target_year = b_col1.number_input(
                        "Tahun Prediksi (Target)",
                        min_value=2000,
                        max_value=2100,
                        value=default_source + 1,
                        step=1,
                        key="batch_target_year",
                    )
                    batch_source_year = b_col2.selectbox(
                        "Tahun Data Acuan Historis",
                        hist_years,
                        index=0,
                        key="batch_source_year",
                    )
                    if b_col3.button("🚀 Hitung Prediksi 1 Tahun", type="primary", width="stretch", key="run_batch_prediction"):
                        try:
                            batch_res = predictions.generate_batch_predictions(
                                role,
                                chosen_snapshot,
                                int(batch_target_year),
                                source_year=int(batch_source_year),
                            )
                            st.session_state["batch_prediction_preview"] = batch_res
                        except predictions.NoSavedModelError as exc:
                            st.warning(str(exc))
                        except (ValueError, TypeError) as exc:
                            st.error(str(exc))
                        except Exception as exc:
                            st.error(f"Prediksi otomatis gagal: {exc}")

                    batch_preview = st.session_state.get("batch_prediction_preview")
                    if batch_preview:
                        st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)
                        m_cols = st.columns(3)
                        m_cols[0].metric("Tahun Target", str(batch_preview["target_year"]))
                        m_cols[1].metric("Total Catatan Prediksi", f"{len(batch_preview['items'])} baris")
                        m_cols[2].metric(
                            "Total Estimasi 1 Tahun",
                            f"{int(batch_preview['grand_total']):,}".replace(",", ".") + " unit",
                        )
                        st.caption(
                            f"Acuan data: Tahun **{batch_preview['source_year']}** · "
                            f"Model #{batch_preview['model']['id']} (`{batch_preview['model'].get('persamaan_regresi', '')}`)"
                        )
                        month_short = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
                        matrix_rows = []
                        for row in batch_preview["matrix"]:
                            entry = {"Produk": row["nama_produk"]}
                            for m_idx, m_label in enumerate(month_short, start=1):
                                val = row["months"].get(m_idx)
                                entry[m_label] = "—" if val is None else int(val)
                            entry["Total"] = int(row["total"])
                            matrix_rows.append(entry)
                        total_row = {"Produk": "TOTAL"}
                        for m_idx, m_label in enumerate(month_short, start=1):
                            total_row[m_label] = int(batch_preview["monthly_totals"][m_idx])
                        total_row["Total"] = int(batch_preview["grand_total"])
                        matrix_rows.append(total_row)

                        st.markdown(f"**Rekapitulasi Prediksi Penjualan Tahun {batch_preview['target_year']} (unit)**")
                        st.dataframe(matrix_rows, hide_index=True, width="stretch")

                        if batch_preview.get("skipped"):
                            st.warning(
                                f"{len(batch_preview['skipped'])} kombinasi produk-bulan dilewati karena data acuan belum lengkap."
                            )

                        with st.expander("📋 Lihat Detail Prediksi per Bulan"):
                            detail_rows = []
                            for item in batch_preview["items"]:
                                row_dict = {
                                    "Bulan Target": f"{MONTHS[int(item['bulan']) - 1]} {item['tahun']}",
                                    "Acuan": f"{MONTHS[int(item['source_month']) - 1]} {item['source_year']}",
                                    "Produk": item["nama_produk"],
                                    "Produksi": int(item["jumlah_produksi"]),
                                }
                                if batch_preview["model_type"] == "3_variable":
                                    row_dict["Nilai Penjualan (jt Rp)"] = round(float(item.get("nilai_penjualan") or 0), 4)
                                row_dict["Transaksi"] = int(item["jumlah_transaksi"])
                                row_dict["Estimasi Y (desimal)"] = _format(item["prediksi_kontinu"], 4)
                                row_dict["Pembulatan (unit)"] = int(item["prediksi_pembulatan"])
                                detail_rows.append(row_dict)
                            st.dataframe(detail_rows, hide_index=True, width="stretch", height=360)

                        overwrite_existing = st.checkbox(
                            "Timpa prediksi lama jika produk & periode sudah tersimpan",
                            value=True,
                            key="batch_overwrite_existing",
                        )
                        if st.button("💾 Simpan Semua Prediksi ke Riwayat", type="primary", key="save_batch_predictions"):
                            try:
                                summary = predictions.save_batch_predictions(
                                    role,
                                    int(user["id"]),
                                    batch_preview["items"],
                                    replace_existing=overwrite_existing,
                                )
                                st.session_state.pop("batch_prediction_preview", None)
                                st.success(
                                    f"Berhasil menyimpan {summary['total_saved']} prediksi "
                                    f"({summary['inserted']} baru, {summary['updated']} diperbarui, "
                                    f"{summary['skipped_existing']} dilewati)."
                                )
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Gagal menyimpan prediksi massal: {exc}")

    _render_history(role, products)
