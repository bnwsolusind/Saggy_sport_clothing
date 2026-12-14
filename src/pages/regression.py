"""Halaman hasil regresi: eksekusi Admin, baca hasil tersimpan untuk Owner."""

from datetime import date
from html import escape

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from src.permissions import require_permission
from src.services import regression

MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _number(value, digits: int = 3) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _period_label(year: int, month: int) -> str:
    return f"{MONTHS[int(month) - 1]} {int(year)}"


def _apply_axes(fig: go.Figure) -> None:
    fig.update_xaxes(showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1")
    fig.update_yaxes(showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1")


def _add_trendline(fig: go.Figure, x_vals: list[float], y_vals: list[float], color: str) -> None:
    if len(x_vals) < 2 or len(set(x_vals)) < 2:
        return
    slope, intercept = np.polyfit(np.asarray(x_vals, dtype=float), np.asarray(y_vals, dtype=float), 1)
    x_line = [min(x_vals), max(x_vals)]
    y_line = [slope * x + intercept for x in x_line]
    fig.add_trace(go.Scatter(
        x=x_line, y=y_line, mode="lines", name="Garis tren",
        line={"color": color, "width": 2.5, "dash": "dash"},
    ))


def _charts(details: dict, *, key_prefix: str = "reg") -> None:
    points = details.get("titik_uji", [])
    observations = details.get("observasi", [])
    monthly = details.get("agregasi_uji_bulanan", [])
    if not points or not observations:
        st.info("Snapshot tidak memiliki data grafik.")
        return

    actual = [float(point["aktual"]) for point in points]
    predicted = [float(point["prediksi"]) for point in points]
    low = min(actual + predicted)
    high = max(actual + predicted)
    actual_prediction = go.Figure()
    actual_prediction.add_trace(go.Scatter(
        x=actual, y=predicted, mode="markers", name="Observasi uji",
        text=[point["nama_produk"] for point in points],
        customdata=[_period_label(point["tahun"], point["bulan"]) for point in points],
        marker={"size": 10, "color": "#2563EB", "opacity": 0.8},
        hovertemplate="%{text}<br>%{customdata}<br>Aktual: %{x:,.1f}<br>Prediksi: %{y:,.1f}<extra></extra>",
    ))
    actual_prediction.add_trace(go.Scatter(
        x=[low, high], y=[low, high], mode="lines", name="Garis ideal",
        line={"color": "#6B7280", "dash": "dash"},
    ))
    actual_prediction.update_layout(
        title="Nilai aktual dan prediksi pada data uji", xaxis_title="Aktual Y (unit)",
        yaxis_title="Prediksi Y (unit)", template="plotly_white", height=370,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
    )
    _apply_axes(actual_prediction)

    residuals = go.Figure(go.Scatter(
        x=predicted,
        y=[float(point["residual"]) for point in points],
        mode="markers",
        name="Residual uji",
        text=[point["nama_produk"] for point in points],
        customdata=[_period_label(point["tahun"], point["bulan"]) for point in points],
        marker={"size": 9, "color": "#8B5CF6", "opacity": 0.75},
        hovertemplate="%{text}<br>%{customdata}<br>Prediksi: %{x:,.1f}<br>Residual: %{y:,.1f}<extra></extra>",
    ))
    residuals.add_hline(y=0, line_dash="dash", line_color="#DC2626")
    residuals.update_layout(
        title="Selisih (Residual) pada data uji", xaxis_title="Prediksi Y (unit)",
        yaxis_title="Selisih (aktual − prediksi, unit)", template="plotly_white", height=370,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
    )
    _apply_axes(residuals)

    obs_label = f"{len(observations)} observasi"
    x1_vals = [float(row["jumlah_produksi"]) for row in observations]
    y_vals = [float(row["jumlah_terjual"]) for row in observations]
    x1_chart = go.Figure(go.Scatter(
        x=x1_vals,
        y=y_vals,
        mode="markers", name=obs_label, marker={"color": "#059669", "opacity": 0.65, "size": 8},
        text=[row["nama_produk"] for row in observations],
        customdata=[_period_label(row["tahun"], row["bulan"]) for row in observations],
        hovertemplate="%{text}<br>%{customdata}<br>X1: %{x}<br>Y: %{y}<extra></extra>",
    ))
    _add_trendline(x1_chart, x1_vals, y_vals, "#047857")
    x1_chart.update_layout(
        title="Hubungan jumlah produksi (X1) dan Y", xaxis_title="X1 — Produksi (unit)",
        yaxis_title="Y — Terjual (unit)", template="plotly_white", height=370,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
    )
    _apply_axes(x1_chart)

    is_3_variable = (details.get("model_type") or "2_variable") == "3_variable"
    x2_values = [float(row["nilai_penjualan"]) / 1_000_000 for row in observations] if is_3_variable \
        else [float(row["jumlah_transaksi"]) for row in observations]
    x2_chart = go.Figure(go.Scatter(
        x=x2_values,
        y=y_vals,
        mode="markers", name=obs_label, marker={"color": "#F59E0B", "opacity": 0.65, "size": 8},
        text=[row["nama_produk"] for row in observations],
        customdata=[_period_label(row["tahun"], row["bulan"]) for row in observations],
        hovertemplate="%{text}<br>%{customdata}<br>X2: %{x}<br>Y: %{y}<extra></extra>",
    ))
    _add_trendline(x2_chart, x2_values, y_vals, "#D97706")
    x2_chart.update_layout(
        title=(
            "Hubungan Nilai Penjualan X2 (juta Rupiah) dan Y" if is_3_variable
            else "Hubungan jumlah transaksi (X2) dan Y"
        ),
        xaxis_title="X2 — Nilai Penjualan (juta Rupiah)" if is_3_variable else "X2 — Transaksi",
        yaxis_title="Y — Terjual (unit)", template="plotly_white", height=370,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
    )
    _apply_axes(x2_chart)

    period_chart = go.Figure()
    dates = [date(int(row["tahun"]), int(row["bulan"]), 1) for row in monthly]
    tick_labels = [_period_label(row["tahun"], row["bulan"]) for row in monthly]
    for key, name, color in (
        ("aktual", "Aktual Y", "#059669"),
        ("prediksi", "Prediksi Y", "#2563EB"),
    ):
        period_chart.add_trace(go.Scatter(
            x=dates, y=[row[key] for row in monthly], mode="lines+markers",
            name=name, line={"color": color, "width": 3}, marker={"size": 9},
        ))
    period_chart.update_layout(
        title="Aktual dan prediksi menurut periode uji", xaxis_title="Periode",
        yaxis_title="Jumlah produk terjual (unit)", template="plotly_white", height=370,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
    )
    period_chart.update_xaxes(
        tickmode="array", tickvals=dates, ticktext=tick_labels,
        showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2,
    )
    period_chart.update_yaxes(
        showgrid=True, gridcolor="#E2E8F0", showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1",
    )

    col_left, col_right = st.columns(2)
    col_left.plotly_chart(actual_prediction, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_actual_pred")
    col_right.plotly_chart(residuals, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_residuals")
    col_left.plotly_chart(x1_chart, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_x1")
    col_right.plotly_chart(x2_chart, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_x2")
    if is_3_variable:
        x3_vals = [float(row["jumlah_transaksi"]) for row in observations]
        x3_chart = go.Figure(go.Scatter(
            x=x3_vals,
            y=y_vals,
            mode="markers", name=obs_label, marker={"color": "#8B5CF6", "opacity": 0.65, "size": 8},
            text=[row["nama_produk"] for row in observations],
            customdata=[_period_label(row["tahun"], row["bulan"]) for row in observations],
            hovertemplate="%{text}<br>%{customdata}<br>X3: %{x}<br>Y: %{y}<extra></extra>",
        ))
        _add_trendline(x3_chart, x3_vals, y_vals, "#7C3AED")
        x3_chart.update_layout(
            title="Hubungan jumlah transaksi (X3) dan Y", xaxis_title="X3 — Transaksi",
            yaxis_title="Y — Terjual (unit)", template="plotly_white", height=370,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
            margin={"l": 25, "r": 20, "t": 60, "b": 40}, separators=",.",
        )
        _apply_axes(x3_chart)
        st.plotly_chart(x3_chart, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_x3")
    st.plotly_chart(period_chart, width="stretch", config={"displayModeBar": False}, key=f"{key_prefix}_period")


def _interpretation(result: dict) -> list[str]:
    b1 = float(result["koefisien_b1"])
    b2 = float(result["koefisien_b2"])
    sign1 = "menambah" if b1 >= 0 else "mengurangi"
    sign2 = "menambah" if b2 >= 0 else "mengurangi"
    sentences = [
        f"Setiap kenaikan produksi 1 unit cenderung {sign1} perkiraan penjualan sebesar "
        f"{_number(abs(b1), 4)} unit (dengan faktor lain tetap).",
    ]
    if (result.get("model_type") or "2_variable") == "3_variable":
        b3 = float(result["koefisien_b3"])
        sign3 = "menambah" if b3 >= 0 else "mengurangi"
        sentences.extend([
            f"Setiap kenaikan nilai penjualan Rp1 juta cenderung {sign2} perkiraan penjualan sebesar "
            f"{_number(abs(b2), 4)} unit (dengan faktor lain tetap).",
            f"Setiap kenaikan 1 transaksi cenderung {sign3} perkiraan penjualan sebesar "
            f"{_number(abs(b3), 4)} unit (dengan faktor lain tetap).",
        ])
    else:
        sentences.append(
            f"Setiap kenaikan 1 transaksi cenderung {sign2} perkiraan penjualan sebesar "
            f"{_number(abs(b2), 4)} unit (dengan faktor lain tetap)."
        )
    r2_val = result.get("r2_test") if result.get("r2_test") is not None else result.get("r2")
    test_start = result.get("test_mulai")
    test_end = result.get("test_selesai")
    if isinstance(test_start, date) and isinstance(test_end, date):
        if test_start.year == test_end.year:
            period_text = f"{MONTHS[test_start.month - 1]}–{MONTHS[test_end.month - 1]} {test_end.year}"
        else:
            period_text = f"{MONTHS[test_start.month - 1]} {test_start.year}–{MONTHS[test_end.month - 1]} {test_end.year}"
    else:
        period_text = "seluruh periode yang tersedia"
    if r2_val is not None and float(r2_val) < 0:
        sentences.append(
            "Tingkat kecocokan model (R²) bernilai negatif; prediksi model belum lebih baik dari rata-rata penjualan."
        )
    elif r2_val is not None:
        sentences.append(
            f"Tingkat kecocokan model (R²) sebesar {_number(float(r2_val) * 100, 2)}% "
            f"menunjukkan proporsi variasi penjualan yang berhasil dijelaskan model pada periode {period_text}."
        )
    sentences.append(
        "Angka di atas merupakan estimasi statistik untuk membantu perencanaan produksi dan stok."
    )
    return sentences


def _paginated_dataframe(rows: list[dict], *, key_prefix: str) -> None:
    total = len(rows)
    if total == 0:
        st.info("Tidak ada data untuk ditampilkan.")
        return
    c1, c2, c3 = st.columns([1.1, 1.1, 2.0], vertical_alignment="bottom", gap="small")
    page_size = c1.selectbox(
        "Baris per halaman",
        [15, 25, 50, 0],
        index=0,
        format_func=lambda v: "Semua" if v == 0 else f"{v} baris",
        key=f"{key_prefix}_page_size",
    )
    if page_size == 0:
        total_pages = 1
        page = 1
        c2.markdown("<div style='height: 1px'></div>", unsafe_allow_html=True)
        visible = rows
        start_idx, end_idx = 1, total
    else:
        total_pages = max(1, (total + page_size - 1) // page_size)
        page_key = f"{key_prefix}_page_num"
        current_page = int(st.session_state.get(page_key, 1))
        if current_page < 1 or current_page > total_pages:
            st.session_state[page_key] = min(max(current_page, 1), total_pages)
        page = int(c2.number_input(
            f"Halaman (1–{total_pages})",
            min_value=1,
            max_value=total_pages,
            step=1,
            key=page_key,
        ))
        start_zero = (page - 1) * page_size
        visible = rows[start_zero : start_zero + page_size]
        start_idx = start_zero + 1
        end_idx = start_zero + len(visible)
    c3.caption(f"Menampilkan {start_idx}–{end_idx} dari {total} data (Halaman {page} dari {total_pages})")
    st.dataframe(visible, hide_index=True, width="stretch")


@st.dialog("Data Historis yang Digunakan", width="large")
def _history_data_dialog(observations: list[dict], *, is_3_variable: bool) -> None:
    rows = [{
        "Periode": _period_label(row["tahun"], row["bulan"]),
        "Nama Produk": row["nama_produk"],
        "Produksi (unit)": row["jumlah_produksi"],
        **({
            "Nilai Penjualan (jt Rp)": round(float(row["nilai_penjualan"]) / 1_000_000, 4),
            "Jumlah Transaksi": row["jumlah_transaksi"],
        } if is_3_variable else {"Jumlah Transaksi": row["jumlah_transaksi"]}),
        "Terjual (unit)": row["jumlah_terjual"],
    } for row in observations]
    _paginated_dataframe(rows, key_prefix="reg_history_modal")


@st.dialog("Perbandingan Penjualan Asli vs Prediksi", width="large")
def _comparison_data_dialog(test_points: list[dict]) -> None:
    rows = [{
        "Periode": _period_label(point["tahun"], point["bulan"]),
        "Nama Produk": point["nama_produk"],
        "Penjualan Asli (unit)": _number(point["aktual"], 2),
        "Hasil Prediksi (unit)": _number(point["prediksi"], 2),
        "Selisih": _number(point["residual"], 2),
    } for point in test_points]
    _paginated_dataframe(rows, key_prefix="reg_compare_modal")


def _render_result(result: dict, *, key_prefix: str = "reg") -> None:
    details = result.get("details", {})
    model_type = result.get("model_type") or "2_variable"
    is_3_variable = model_type == "3_variable"
    train_start = result.get("train_mulai")
    train_end = result.get("train_selesai")
    test_start = result.get("test_mulai")
    test_end = result.get("test_selesai")
    header_prefix = (
        f"Analisis #{result['id']} · {result['waktu_analisis']}"
        if result.get("id")
        else "Perhitungan Dinamis (Live — belum disimpan ke riwayat)"
    )
    is_full_data = (
        train_start == test_start
        and train_end == test_end
        and result.get("jumlah_baris_latih") == result.get("jumlah_baris_uji")
    )
    if is_full_data:
        st.caption(
            f"{header_prefix} · "
            f"{result['jumlah_observasi']} catatan penjualan · "
            f"Periode {train_start}–{train_end}"
        )
    else:
        st.caption(
            f"{header_prefix} · "
            f"{result['jumlah_observasi']} catatan penjualan · "
            f"Periode {train_start}–{test_end}"
        )

    model_label = "Regresi Linear Berganda 3 Variabel" if is_3_variable else "Regresi Linear Berganda 2 Variabel"
    eq_text = escape(str(result.get("persamaan_regresi") or "Persamaan tidak tersimpan"))
    if is_3_variable:
        chips_html = (
            '<span class="ssc-var-chip"><strong>X1</strong> Jumlah Produksi (unit)</span>'
            '<span class="ssc-var-chip"><strong>X2</strong> Nilai Penjualan (juta Rp)</span>'
            '<span class="ssc-var-chip"><strong>X3</strong> Jumlah Transaksi</span>'
            '<span class="ssc-var-chip"><strong>Y</strong> Produk Terjual (unit)</span>'
        )
    else:
        chips_html = (
            '<span class="ssc-var-chip"><strong>X1</strong> Jumlah Produksi (unit)</span>'
            '<span class="ssc-var-chip"><strong>X2</strong> Jumlah Transaksi</span>'
            '<span class="ssc-var-chip"><strong>Y</strong> Produk Terjual (unit)</span>'
        )

    st.markdown(
        f"""
        <div class="ssc-equation-card">
            <div class="ssc-equation-label">{model_label}</div>
            <div class="ssc-equation-formula">{eq_text}</div>
        </div>
        <div class="ssc-var-row">{chips_html}</div>
        """,
        unsafe_allow_html=True,
    )
    if details.get("jumlah_data_dikeluarkan", 0):
        st.warning(f"{details['jumlah_data_dikeluarkan']} catatan dilewati karena datanya belum lengkap.")
    else:
        total_obs = result.get("jumlah_observasi", 0)
        st.success(f"{total_obs} catatan penjualan berhasil diolah.")

    tab_summary, tab_charts, tab_stats = st.tabs([
        "📊 Ringkasan & Akurasi",
        "📈 Grafik Analisis",
        "📋 Rincian Statistik & Data",
    ])

    with tab_summary:
        st.subheader("Tingkat Akurasi Model")
        metric_cols = st.columns(4, gap="medium")
        r2_val = result.get("r2") if result.get("r2") is not None else result.get("r2_train")
        mape_val = result.get("mape")
        if mape_val is None:
            accuracy_label = "—"
        elif float(mape_val) < 10:
            accuracy_label = "Sangat Baik"
        elif float(mape_val) < 20:
            accuracy_label = "Baik"
        else:
            accuracy_label = "Cukup"
        metric_cols[0].metric("Koefisien Determinasi (R²)", f"{_number(float(r2_val) * 100, 2)}%" if r2_val is not None else "—")
        metric_cols[1].metric("Adjusted R²", _number(result.get("adjusted_r2"), 4))
        metric_cols[2].metric("MAE (Rata-rata Galat)", f"{_number(result.get('mae'), 2)} unit")
        metric_cols[3].metric("RMSE", f"{_number(result.get('rmse'), 2)} unit")
        st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)
        metric_cols = st.columns(4, gap="medium")
        metric_cols[0].metric("MSE", f"{_number(result.get('mse'), 2)} unit²")
        metric_cols[1].metric("MAPE (Persentase Galat)", f"{_number(mape_val, 2)}%" if mape_val is not None else "Tidak valid")
        metric_cols[2].metric("Jumlah Data Diolah", result.get("jumlah_observasi", 0))
        metric_cols[3].metric("Kategori Akurasi", accuracy_label)

        with st.container(border=True):
            st.subheader("Interpretasi Hasil")
            for sentence in _interpretation(result):
                st.write(f"- {sentence}")

    with tab_charts:
        _charts(details, key_prefix=key_prefix)

    with tab_stats:
        st.subheader("Rincian Koefisien & Uji Statistik")
        inference = details.get("inferensi_training", {})
        coefficient_terms = ["Konstanta (a)", "X1 — Jumlah Produksi"]
        if is_3_variable:
            coefficient_terms.extend(["X2 — Nilai Penjualan (juta Rupiah)", "X3 — Jumlah Transaksi"])
        else:
            coefficient_terms.append("X2 — Jumlah Transaksi")
        coefficient_rows = []
        for term in coefficient_terms:
            values = inference.get(term, {})
            coefficient_rows.append({
                "Parameter": term,
                "Koefisien": _number(values.get("koefisien"), 6),
                "Standard error": _number(values.get("standard_error"), 6),
                "t": _number(values.get("t"), 4),
                "p-value": f"{float(values['p_value']):.4g}" if values.get("p_value") is not None else "—",
                "CI 95% bawah": _number(values.get("ci_95_bawah"), 6),
                "CI 95% atas": _number(values.get("ci_95_atas"), 6),
            })
        st.dataframe(coefficient_rows, hide_index=True, width="stretch")
        st.caption("Angka statistik di atas dihitung dari seluruh data penjualan untuk melihat seberapa kuat pengaruh tiap variabel.")

        observations = details.get("observasi", [])
        test_points = details.get("titik_uji", [])
        if observations or test_points:
            st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)
            btn_col1, btn_col2 = st.columns(2, gap="medium")
            if observations:
                if btn_col1.button(
                    f"📋 Lihat Data Historis ({len(observations)} data)",
                    width="stretch",
                    key=f"{key_prefix}_open_history_modal",
                ):
                    _history_data_dialog(observations, is_3_variable=is_3_variable)
            if test_points:
                if btn_col2.button(
                    f"📊 Lihat Perbandingan Asli vs Prediksi ({len(test_points)} data)",
                    width="stretch",
                    key=f"{key_prefix}_open_compare_modal",
                ):
                    _comparison_data_dialog(test_points)


def render(user: dict) -> None:
    role = user["role"]
    require_permission(role, "view_regression")
    st.markdown('<span class="ssc-eyebrow">Analisis Statistik</span>', unsafe_allow_html=True)
    st.title("Analisis Regresi Linear Berganda")
    st.caption(
        "Pilih metode Regresi 2 Variabel (Produksi & Transaksi) atau Regresi 3 Variabel "
        "(Produksi, Nilai Penjualan, & Transaksi) untuk menghitung rumus prediksi penjualan."
    )

    try:
        history = regression.list_saved_results(role)
    except Exception:
        st.error("Riwayat analisis belum dapat dimuat. Periksa koneksi database.")
        return

    mode_tabs = (
        st.tabs(["⚡ Hitung Dinamis (Live)", "🗂️ Riwayat Tersimpan"])
        if role == "admin"
        else None
    )

    if role == "admin" and mode_tabs is not None:
        require_permission(role, "run_regression")
        with mode_tabs[0]:
            with st.container(border=True):
                st.markdown('<div class="ssc-section-label">Pengaturan Metode Analisis</div>', unsafe_allow_html=True)
                c1, c2 = st.columns([2.4, 1], vertical_alignment="bottom", gap="small")
                model_choice = c1.selectbox(
                    "Pilih Metode Regresi",
                    ["", "2_variable", "3_variable"],
                    format_func={
                        "": "— Pilih Hitungan Variabel —",
                        "2_variable": "Regresi 2 Variabel (Produksi & Transaksi)",
                        "3_variable": "Regresi 3 Variabel (Produksi, Nilai Penjualan, & Transaksi)",
                    }.get,
                    key="regression_model_type",
                )
                save_clicked = c2.button(
                    "💾 Simpan Hasil",
                    type="primary",
                    width="stretch",
                    disabled=not bool(model_choice),
                    key="run_regression",
                )

            if save_clicked and model_choice:
                with st.spinner("Menyimpan hasil analisis ke database..."):
                    try:
                        saved = regression.run_and_save(
                            role,
                            int(user["id"]),
                            model_choice,
                            train_ratio=1.0,
                        )
                        st.session_state["selected_regression_id"] = saved["id"]
                        st.session_state["regression_snapshot"] = saved["id"]
                        st.session_state["regression_flash_success"] = (
                            f"Hasil analisis #{saved['id']} berhasil disimpan dan siap digunakan di menu Prediksi Penjualan."
                        )
                        st.rerun()
                    except regression.RegressionDataError as exc:
                        st.error(f"Analisis dibatalkan karena data belum valid:\n\n{exc}")
                    except Exception:
                        st.error("Analisis gagal disimpan. Pastikan database terhubung dan data penjualan sudah lengkap.")

            flash_msg = st.session_state.pop("regression_flash_success", None)
            if flash_msg:
                st.success(flash_msg)

            if not model_choice:
                st.info("Silakan pilih hitungan variabel (Regresi 2 Variabel atau Regresi 3 Variabel) pada dropdown di atas untuk melihat hasil perhitungan.")
                live_result = None
            else:
                try:
                    live_result = regression.compute_current_analysis(
                        role,
                        model_choice,
                        train_ratio=1.0,
                    )
                except regression.RegressionDataError as exc:
                    st.warning(f"Data belum memenuhi syarat untuk metode ini:\n\n{exc}")
                    live_result = None
                except Exception:
                    st.error("Perhitungan dinamis gagal dijalankan. Pastikan database terhubung.")
                    live_result = None

            if live_result:
                _render_result(live_result, key_prefix="live")

        with mode_tabs[1]:
            if not history:
                st.info("Belum ada hasil analisis tersimpan. Klik **Simpan Hasil** pada tab Hitung Dinamis.")
            else:
                saved_id = st.session_state.get("selected_regression_id")
                default_index = next((index for index, row in enumerate(history) if row["id"] == saved_id), 0)
                labels = {
                    row["id"]: (
                        f"#{row['id']} · {'3 Variabel' if (row.get('model_type') or '2_variable') == '3_variable' else '2 Variabel'} · "
                        f"{row['waktu_analisis']} · {row['jumlah_observasi']} data"
                    )
                    for row in history
                }
                selected_id = st.selectbox(
                    "Pilih Riwayat Hasil Analisis", list(labels), index=default_index,
                    format_func=lambda result_id: labels[result_id], key="regression_snapshot",
                )
                try:
                    result = regression.get_result(role, int(selected_id))
                except Exception:
                    st.error("Riwayat analisis tidak dapat dimuat.")
                    result = None
                if result:
                    _render_result(result, key_prefix="saved")
        return

    if not history:
        st.info("Belum ada hasil analisis tersimpan. Admin harus menjalankan analisis terlebih dahulu.")
        return
    saved_id = st.session_state.get("selected_regression_id")
    default_index = next((index for index, row in enumerate(history) if row["id"] == saved_id), 0)
    labels = {
        row["id"]: (
            f"#{row['id']} · {'3 Variabel' if (row.get('model_type') or '2_variable') == '3_variable' else '2 Variabel'} · "
            f"{row['waktu_analisis']} · {row['jumlah_observasi']} data"
        )
        for row in history
    }
    selected_id = st.selectbox(
        "Pilih Riwayat Hasil Analisis", list(labels), index=default_index,
        format_func=lambda result_id: labels[result_id], key="regression_snapshot",
    )
    try:
        result = regression.get_result(role, int(selected_id))
    except Exception:
        st.error("Snapshot tidak dapat dimuat.")
        return
    if result:
        _render_result(result)
