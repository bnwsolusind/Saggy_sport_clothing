"""Halaman hasil regresi: eksekusi Admin, baca hasil tersimpan untuk Owner."""

from datetime import date
from html import escape

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from src.permissions import require_permission
from src.services import regression, sales

MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _number(value, digits: int | None = None) -> str:
    if value is None:
        return "—"
    if digits is not None:
        formatted = f"{float(value):,.{digits}f}"
    else:
        formatted = repr(float(value))
        if "e" not in formatted.lower():
            whole, dot, fraction = formatted.partition(".")
            formatted = f"{int(whole):,}{dot}{fraction}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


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
    points = details.get("titik_analisis", details.get("titik_uji", []))
    observations = details.get("observasi", [])
    monthly = details.get("agregasi_analisis_bulanan", details.get("agregasi_uji_bulanan", []))
    if not points or not observations:
        st.info("Snapshot tidak memiliki data grafik.")
        return

    actual = [float(point["aktual"]) for point in points]
    predicted = [float(point["prediksi"]) for point in points]
    low = min(actual + predicted)
    high = max(actual + predicted)
    actual_prediction = go.Figure()
    actual_prediction.add_trace(go.Scatter(
        x=actual, y=predicted, mode="markers", name="Observasi data terpilih",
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
        title="Nilai aktual dan estimasi model pada data terpilih", xaxis_title="Aktual Y (unit)",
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
        name="Residual data terpilih",
        text=[point["nama_produk"] for point in points],
        customdata=[_period_label(point["tahun"], point["bulan"]) for point in points],
        marker={"size": 9, "color": "#8B5CF6", "opacity": 0.75},
        hovertemplate="%{text}<br>%{customdata}<br>Prediksi: %{x:,.1f}<br>Residual: %{y:,.1f}<extra></extra>",
    ))
    residuals.add_hline(y=0, line_dash="dash", line_color="#DC2626")
    residuals.update_layout(
        title="Selisih (Residual) pada data terpilih", xaxis_title="Estimasi Y (unit)",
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
        title="Aktual dan estimasi model menurut periode", xaxis_title="Periode",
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
        f"{_number(abs(b1))} unit (dengan faktor lain tetap).",
    ]
    if (result.get("model_type") or "2_variable") == "3_variable":
        b3 = float(result["koefisien_b3"])
        sign3 = "menambah" if b3 >= 0 else "mengurangi"
        sentences.extend([
            f"Setiap kenaikan nilai penjualan Rp1 juta cenderung {sign2} perkiraan penjualan sebesar "
            f"{_number(abs(b2))} unit (dengan faktor lain tetap).",
            f"Setiap kenaikan 1 transaksi cenderung {sign3} perkiraan penjualan sebesar "
            f"{_number(abs(b3))} unit (dengan faktor lain tetap).",
        ])
    else:
        sentences.append(
            f"Setiap kenaikan 1 transaksi cenderung {sign2} perkiraan penjualan sebesar "
            f"{_number(abs(b2))} unit (dengan faktor lain tetap)."
        )
    r2_val = result.get("r2_train") if result.get("r2_train") is not None else result.get("r2")
    test_start = result.get("train_mulai")
    test_end = result.get("train_selesai")
    if isinstance(test_start, date) and isinstance(test_end, date):
        if test_start.year == test_end.year:
            period_text = f"{MONTHS[test_start.month - 1]}–{MONTHS[test_end.month - 1]} {test_end.year}"
        else:
            period_text = f"{MONTHS[test_start.month - 1]} {test_start.year}–{MONTHS[test_end.month - 1]} {test_end.year}"
    else:
        period_text = "periode data terpilih"
    if r2_val is not None and float(r2_val) < 0:
        sentences.append(
            "Tingkat kecocokan model (R²) bernilai negatif; prediksi model belum lebih baik dari rata-rata penjualan."
        )
    elif r2_val is not None:
        sentences.append(
            f"Tingkat kecocokan model (R²) sebesar {_number(float(r2_val) * 100)}% "
            f"menunjukkan proporsi variasi penjualan pada data yang sama dengan data pembentukan model ({period_text}); "
            "ini bukan ukuran performa pada data baru."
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
    header_prefix = (
        f"Analisis: {escape(str(result.get('model_name') or ''))} · {result['waktu_analisis']}"
        if result.get("id")
        else "Perhitungan Dinamis (Live — belum disimpan ke riwayat)"
    )
    is_one_dataset = details.get("evaluation_mode") == "selected_data_in_sample"
    if is_one_dataset:
        st.caption(
            f"{header_prefix} · {result['jumlah_observasi']} observasi terpilih · "
            f"Periode {train_start}–{train_end} · tanpa pemisahan latih/uji"
        )
    elif result.get("jumlah_baris_uji"):
        st.caption(
            f"{header_prefix} · {result['jumlah_observasi']} observasi · "
            f"Data latih {result.get('train_mulai')}–{result.get('train_selesai')} "
            f"({result.get('jumlah_baris_latih')} baris), data uji {result.get('test_mulai')}–{result.get('test_selesai')} "
            f"({result.get('jumlah_baris_uji')} baris)"
        )
    else:
        st.caption(f"{header_prefix} · {result['jumlah_observasi']} observasi · rincian pemisahan tidak tercatat")
    scope_labels = {"research": "Data penelitian", "operasional": "Data operasional", "all": "Semua data"}
    if details.get("data_scope"):
        products = ", ".join(details.get("produk_terpilih", [])) or "—"
        st.caption(f"Cakupan: {scope_labels.get(details['data_scope'], details['data_scope'])} · Produk: {products}")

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
        st.subheader("Kecocokan Model pada Data Terpilih")
        metric_cols = st.columns(4, gap="medium")
        r2_val = result.get("r2_train") if result.get("r2_train") is not None else result.get("r2")
        mape_val = result.get("mape")
        if mape_val is None:
            accuracy_label = "—"
        elif float(mape_val) < 10:
            accuracy_label = "Sangat Baik"
        elif float(mape_val) < 20:
            accuracy_label = "Baik"
        else:
            accuracy_label = "Cukup"
        metric_cols[0].metric("R² pada data terpilih" if is_one_dataset else "R² data latih", f"{_number(float(r2_val) * 100)}%" if r2_val is not None else "—")
        metric_cols[1].metric("Adjusted R²", _number(result.get("adjusted_r2")))
        metric_cols[2].metric("MAE pada data terpilih" if is_one_dataset else "MAE data uji", f"{_number(result.get('mae'))} unit")
        metric_cols[3].metric("RMSE pada data terpilih" if is_one_dataset else "RMSE data uji", f"{_number(result.get('rmse'))} unit")
        st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)
        metric_cols = st.columns(4, gap="medium")
        metric_cols[0].metric("MSE", f"{_number(result.get('mse'))} unit²")
        metric_cols[1].metric("MAPE (Persentase Galat)", f"{_number(mape_val)}%" if mape_val is not None else "Tidak valid")
        metric_cols[2].metric("Jumlah Data Diolah", result.get("jumlah_observasi", 0))
        metric_cols[3].metric("Kategori MAPE", accuracy_label)

        with st.container(border=True):
            st.subheader("Interpretasi Hasil")
            for sentence in _interpretation(result):
                st.write(f"- {sentence}")

    with tab_charts:
        _charts(details, key_prefix=key_prefix)

    with tab_stats:
        st.subheader("Rincian Koefisien & Statistik Data Terpilih")
        inference = details.get("inferensi_data_terpilih", details.get("inferensi_training", {}))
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
                "Koefisien": _number(values.get("koefisien")),
                "Standard error": _number(values.get("standard_error")),
                "t": _number(values.get("t")),
                "p-value": _number(values.get("p_value")),
                "CI 95% bawah": _number(values.get("ci_95_bawah")),
                "CI 95% atas": _number(values.get("ci_95_atas")),
            })
        st.dataframe(coefficient_rows, hide_index=True, width="stretch")
        st.caption(
            "Koefisien dan metrik dihitung dari kumpulan data yang sama. Hasil ini menggambarkan kecocokan pada data terpilih, bukan performa pada data baru. "
            "Hubungan statistik tidak otomatis membuktikan sebab-akibat."
            if is_one_dataset else
            "Koefisien dan statistik snapshot historis mengikuti konfigurasi saat disimpan. Hubungan statistik tidak otomatis membuktikan sebab-akibat."
        )

        observations = details.get("observasi", [])
        analysis_points = details.get("titik_analisis", details.get("titik_uji", []))
        if observations or analysis_points:
            st.markdown("<div style='height: 0.5rem'></div>", unsafe_allow_html=True)
            btn_col1, btn_col2 = st.columns(2, gap="medium")
            if observations:
                if btn_col1.button(
                    f"📋 Lihat Data Historis ({len(observations)} data)",
                    width="stretch",
                    key=f"{key_prefix}_open_history_modal",
                ):
                    _history_data_dialog(observations, is_3_variable=is_3_variable)
            if analysis_points:
                if btn_col2.button(
                    f"📊 Lihat Aktual vs Estimasi ({len(analysis_points)} data)",
                    width="stretch",
                    key=f"{key_prefix}_open_compare_modal",
                ):
                    _comparison_data_dialog(analysis_points)


def render(user: dict) -> None:
    role = user["role"]
    require_permission(role, "view_regression")
    st.markdown('<span class="ssc-eyebrow">Analisis Statistik</span>', unsafe_allow_html=True)
    st.title("Analisis Regresi Linear Berganda")
    st.caption(
        "Pilih hitungan variabel, periode, dan produk yang dianalisis. Semua data menjadi sumber filter. Satu kumpulan data terpilih digunakan "
        "untuk menghitung koefisien serta metrik; tidak ada pembagian data latih dan uji."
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
            try:
                all_rows = sales.list_sales(role)
            except Exception:
                st.error("Data penjualan tidak dapat dimuat. Periksa koneksi database.")
                return
            with st.container(border=True):
                st.markdown('<div class="ssc-section-label">Pilih Model dan Data Analisis</div>', unsafe_allow_html=True)
                analysis_name = st.text_input(
                    "Nama Analisis (untuk snapshot)",
                    max_chars=120,
                    placeholder="Masukkan nama analisis",
                    help="Nama ini akan tampil pada riwayat, pilihan model prediksi, dan laporan.",
                    key="regression_analysis_name",
                )
                model_choice = st.selectbox(
                    "Hitungan variabel",
                    [regression.MODEL_2_VARIABLE, regression.MODEL_3_VARIABLE],
                    index=0,
                    format_func=lambda value: (
                        "2 variabel: X1 Produksi, X2 Transaksi → Y Terjual"
                        if value == regression.MODEL_2_VARIABLE else
                        "3 variabel: X1 Produksi, X2 Nilai Penjualan, X3 Transaksi → Y Terjual"
                    ),
                    key="regression_model_type",
                )
                if model_choice == regression.MODEL_3_VARIABLE:
                    st.info("X2 menggunakan nilai penjualan total dalam juta Rupiah; X3 menggunakan jumlah transaksi.")
                    st.markdown(
                        "**Variabel yang digunakan (3 variabel)**  \n"
                        "X1 = Jumlah Produksi (unit) · X2 = Nilai Penjualan total (juta Rupiah) · "
                        "X3 = Jumlah Transaksi · Y = Jumlah Produk Terjual (unit)"
                    )
                else:
                    st.markdown(
                        "**Variabel yang digunakan (2 variabel)**  \n"
                        "X1 = Jumlah Produksi (unit) · X2 = Jumlah Transaksi · "
                        "Y = Jumlah Produk Terjual (unit)"
                    )
                period_start, period_end, product_ids, selected_rows = _analysis_selection(all_rows)
                if period_start > period_end:
                    st.warning("Periode mulai harus sama atau lebih awal dari periode akhir.")
                calculate_clicked = st.button(
                    "📊 Hitung Analisis",
                    type="primary",
                    width="stretch",
                    disabled=not bool(selected_rows) or period_start > period_end,
                    key="calculate_regression",
                )

            selection_signature = (
                model_choice, period_start, period_end, tuple(sorted(product_ids)),
            )
            stored_signature = st.session_state.get("regression_live_signature")
            if stored_signature is not None and stored_signature != selection_signature:
                st.session_state.pop("regression_live_result", None)
                st.session_state.pop("regression_live_signature", None)
                st.session_state.pop("regression_live_saved_signature", None)
                stored_signature = None
            live_result = (
                st.session_state.get("regression_live_result")
                if stored_signature == selection_signature else None
            )

            if calculate_clicked and selected_rows:
                st.session_state.pop("regression_live_result", None)
                st.session_state.pop("regression_live_signature", None)
                st.session_state.pop("regression_live_saved_signature", None)
                live_result = None
                with st.spinner("Menghitung regresi dari data terpilih..."):
                    try:
                        live_result = regression.compute_current_analysis(
                            role,
                            model_choice,
                            period_start=period_start,
                            period_end=period_end,
                            product_ids=product_ids,
                        )
                        st.session_state["regression_live_result"] = live_result
                        st.session_state["regression_live_signature"] = selection_signature
                        st.session_state.pop("regression_live_saved_signature", None)
                    except regression.RegressionDataError as exc:
                        st.error(f"Analisis dibatalkan karena data belum valid:\n\n{exc}")
                    except Exception:
                        st.error("Perhitungan analisis gagal. Pastikan database terhubung dan data terpilih valid.")

            flash_msg = st.session_state.pop("regression_flash_success", None)
            if flash_msg:
                st.success(flash_msg)

            if not selected_rows:
                st.info("Tidak ada observasi pada filter tersebut. Pilih rentang periode atau produk lain.")
                live_result = None

            if live_result:
                already_saved = st.session_state.get("regression_live_saved_signature") == selection_signature
                if not analysis_name.strip() and not already_saved:
                    st.info("Isi Nama Analisis sebelum menyimpan snapshot.")
                save_clicked = st.button(
                    f"✅ Hasil ‘{analysis_name.strip()}’ tersimpan"
                    if already_saved else "💾 Simpan Hasil",
                    type="secondary",
                    width="stretch",
                    disabled=already_saved or not analysis_name.strip(),
                    key="save_regression_snapshot",
                )
                if save_clicked:
                    try:
                        saved = regression.save_analysis_result(
                            role, int(user["id"]), live_result,
                            analysis_name=analysis_name,
                        )
                        st.session_state["regression_live_result"] = saved
                        st.session_state["selected_regression_id"] = saved["id"]
                        st.session_state["regression_snapshot"] = saved["id"]
                        st.session_state["regression_live_saved_signature"] = selection_signature
                        st.session_state["regression_live_saved_id"] = saved["id"]
                        st.session_state["regression_flash_success"] = (
                            f"Analisis ‘{saved.get('model_name') or analysis_name.strip()}’ tersimpan "
                            "dan siap digunakan di menu Prediksi Penjualan."
                        )
                        st.rerun()
                    except Exception:
                        st.error("Snapshot gagal disimpan. Pastikan database terhubung dan hasil analisis masih valid.")
                _render_result(live_result, key_prefix="live")
            elif selected_rows and not calculate_clicked:
                st.info("Data belum dihitung. Tinjau pilihan data, lalu klik **Hitung Analisis** untuk melihat hasil.")

        with mode_tabs[1]:
            if not history:
                st.info("Belum ada hasil analisis tersimpan. Hitung analisis, isi namanya, lalu simpan snapshot.")
            else:
                saved_id = st.session_state.get("selected_regression_id")
                default_index = next((index for index, row in enumerate(history) if row["id"] == saved_id), 0)
                labels = {
                    row["id"]: (
                        f"{row.get('model_name') or 'Analisis'} · "
                        f"{'3 Variabel' if (row.get('model_type') or '2_variable') == '3_variable' else '2 Variabel'} · "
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


def _analysis_selection(all_rows: list[dict]) -> tuple[tuple[int, int], tuple[int, int], list[int], list[dict]]:
    """Tampilkan filter, lalu kembalikan observasi yang akan masuk ke satu analisis."""
    periods = sorted({(int(row["tahun"]), int(row["bulan"])) for row in all_rows})
    col_start, col_end = st.columns(2)
    if not periods:
        col_start.info("Belum ada periode data")
        col_end.info("Belum ada periode data")
        start_period = end_period = (2000, 1)
    else:
        formatter = lambda p: _period_label(p[0], p[1])
        start_period = col_start.selectbox("Periode mulai", periods, index=0, format_func=formatter, key="reg_period_start")
        end_period = col_end.selectbox("Periode akhir", periods, index=len(periods) - 1, format_func=formatter, key="reg_period_end")
    selected_period_rows = all_rows
    scoped_periods = [
        (int(row["tahun"]), int(row["bulan"])) for row in selected_period_rows
        if start_period <= (int(row["tahun"]), int(row["bulan"])) <= end_period
    ]
    eligible = [row for row in selected_period_rows if start_period <= (int(row["tahun"]), int(row["bulan"])) <= end_period]
    products = sorted({(int(row["produk_id"]), row["nama_produk"]) for row in eligible}, key=lambda item: item[1].casefold())
    product_labels = {product_id: name for product_id, name in products}
    selected_products = st.multiselect(
        "Produk yang dianalisis (kosong berarti semua produk pada filter)",
        [product_id for product_id, _ in products],
        default=[product_id for product_id, _ in products],
        format_func=product_labels.get,
        key="reg_product_ids",
    )
    if selected_products:
        eligible = [row for row in eligible if int(row["produk_id"]) in set(selected_products)]
    st.caption(f"Semua data · {len(eligible)} observasi terpilih · {len(set(scoped_periods))} periode · {len(selected_products) if selected_products else len(products)} produk")
    if eligible:
        preview = [{
            "Periode": _period_label(row["tahun"], row["bulan"]),
            "Produk": row["nama_produk"],
            "X1 Produksi": row["jumlah_produksi"],
            "X2 Transaksi": row["jumlah_transaksi"],
            "Y Terjual": row["jumlah_terjual"],
        } for row in eligible]
        with st.expander("Tinjau baris data yang akan dianalisis", expanded=False):
            st.dataframe(preview, hide_index=True, width="stretch")
    selected_ids = list(selected_products) if selected_products else [product_id for product_id, _ in products]
    return start_period, end_period, selected_ids, eligible
