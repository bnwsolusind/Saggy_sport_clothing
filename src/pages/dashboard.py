"""Dashboard KPI dan grafik tren untuk Admin serta Owner (baca-saja)."""

from datetime import date
from html import escape

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from src.permissions import require_permission
from src.services import dashboard, predictions

MONTHS = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
COLORS = {
    "jumlah_produksi": "#4F46E5",
    "jumlah_transaksi": "#8B5CF6",
    "jumlah_terjual": "#10B981",
}
LABELS = {
    "jumlah_produksi": "Jumlah Produksi (unit)",
    "jumlah_transaksi": "Jumlah Transaksi",
    "jumlah_terjual": "Jumlah Produk Terjual (unit)",
}


def _format_number(value: int | float) -> str:
    return f"{int(value):,}".replace(",", ".")


def _period_text(snapshot: dict) -> str:
    rows = snapshot["rows"]
    if not rows:
        return "Tidak ada observasi pada filter ini"
    periods = sorted((int(row["tahun"]), int(row["bulan"])) for row in rows)
    start, end = periods[0], periods[-1]
    if start == end:
        return f"{MONTHS[start[1] - 1]} {start[0]}"
    return f"{MONTHS[start[1] - 1]} {start[0]} – {MONTHS[end[1] - 1]} {end[0]}"


def _trend_figure(monthly: list[dict]) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    dates = [date(int(row["tahun"]), int(row["bulan"]), 1) for row in monthly]
    period_labels = [f"{MONTHS[month - 1]} {year}" for year, month in
                     ((int(row["tahun"]), int(row["bulan"])) for row in monthly)]
    month_short = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
    for field in ("jumlah_produksi", "jumlah_transaksi", "jumlah_terjual"):
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=[row[field] for row in monthly],
                customdata=period_labels,
                mode="lines+markers",
                name=LABELS[field],
                line={"color": COLORS[field], "width": 3},
                marker={"size": 7},
                hovertemplate="%{customdata}<br>%{y:,.0f}<extra>%{fullData.name}</extra>",
            ),
            secondary_y=(field == "jumlah_transaksi"),
        )
    fig.update_layout(
        title={"text": "Tren Penjualan Bulanan", "font": {"size": 16, "color": "#0F172A"}},
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=390,
        margin={"l": 20, "r": 20, "t": 68, "b": 25},
        legend={"orientation": "h", "y": 1.13, "x": 0},
        hovermode="x unified",
        template="plotly_white",
        separators=",.",
    )
    fig.update_xaxes(
        title_text="Bulan", showgrid=True, gridcolor="#E2E8F0",
        showline=True, linecolor="#CBD5E1", linewidth=1.2,
        tickmode="array", tickvals=dates,
        ticktext=[f"{month_short[int(row['bulan']) - 1]} {row['tahun']}" for row in monthly],
    )
    fig.update_yaxes(
        title_text="Produksi dan produk terjual (unit)", secondary_y=False,
        rangemode="tozero", showgrid=True, gridcolor="#E2E8F0",
        showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1",
    )
    fig.update_yaxes(
        title_text="Transaksi", secondary_y=True, rangemode="tozero",
        showgrid=False, showline=True, linecolor="#CBD5E1", linewidth=1.2,
    )
    return fig


def _product_figure(products: list[dict], field: str) -> go.Figure:
    ordered = sorted(products, key=lambda row: (row[field], row["nama_produk"].casefold()))
    names = [row["nama_produk"] for row in ordered]
    values = [row[field] for row in ordered]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=names,
            orientation="h",
            marker_color=COLORS[field],
            text=[_format_number(value) for value in values],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        title={"text": LABELS[field], "font": {"size": 15, "color": "#0F172A"}},
        font={"family": "Plus Jakarta Sans, sans-serif", "color": "#475569"},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=380,
        margin={"l": 20, "r": 55, "t": 55, "b": 20},
        template="plotly_white",
        showlegend=False,
        separators=",.",
    )
    fig.update_xaxes(
        title_text="Jumlah", rangemode="tozero", showgrid=True, gridcolor="#E2E8F0",
        showline=True, linecolor="#CBD5E1", linewidth=1.2, zerolinecolor="#CBD5E1",
    )
    fig.update_yaxes(
        title_text="", categoryorder="array", categoryarray=names,
        showline=True, linecolor="#CBD5E1", linewidth=1.2,
    )
    return fig


def render(user: dict) -> None:
    role = user["role"]
    require_permission(role, "view_dashboard")
    st.markdown('<span class="ssc-eyebrow">Ringkasan Penjualan</span>', unsafe_allow_html=True)
    st.title("Dashboard Penjualan")
    st.caption("Ringkasan penjualan dan tren produk Saggy Sport Clothing.")
    try:
        options = dashboard.dashboard_filter_options(role)
    except Exception:
        st.error("Data dashboard tidak dapat dimuat. Periksa koneksi database.")
        return

    years = ["Semua"] + options["years"]
    product_rows = options["products"]
    product_options = {"Semua produk": None}
    product_options.update({
        f"{row['kode_produk']} — {row['nama_produk']}": row["id"]
        for row in product_rows
    })
    with st.container(border=True):
        st.markdown('<div class="ssc-section-label">Filter Data</div>', unsafe_allow_html=True)
        filter_columns = st.columns([1, 1.2, 2.2], gap="small")
        selected_year = filter_columns[0].selectbox("Tahun", years, key="dashboard_year")
        selected_month = filter_columns[1].selectbox(
            "Bulan", ["Semua"] + list(range(1, 13)),
            format_func=lambda value: value if value == "Semua" else MONTHS[value - 1],
            key="dashboard_month",
        )
        selected_product = filter_columns[2].selectbox(
            "Nama produk", list(product_options), key="dashboard_product"
        )
    try:
        snapshot = dashboard.build_dashboard(
            role,
            year=None if selected_year == "Semua" else selected_year,
            month=None if selected_month == "Semua" else selected_month,
            product_id=product_options[selected_product],
        )
    except Exception:
        st.error("Filter dashboard gagal diterapkan. Periksa koneksi database.")
        return

    period_html = escape(_period_text(snapshot))
    role_badge = "Mode: Owner (Baca-saja)" if role == "owner" else f"Peran: {escape(role.capitalize())}"
    st.markdown(
        f"""
        <div class="ssc-pill-row">
            <span class="ssc-pill ssc-pill-primary">Periode: {period_html}</span>
            <span class="ssc-pill">{snapshot['jumlah_observasi']} Catatan</span>
            <span class="ssc-pill">{role_badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    totals = snapshot["totals"]
    kpi_columns = st.columns(5, gap="medium")
    kpis = [
        ("Total Produksi", totals["jumlah_produksi"], "Total unit yang diproduksi"),
        ("Total Transaksi", totals["jumlah_transaksi"], "Total transaksi penjualan"),
        ("Produk Terjual", totals["jumlah_terjual"], "Total unit yang terjual"),
        ("Jumlah Produk", snapshot["jumlah_produk"], "Jumlah jenis produk sesuai filter"),
        ("Jumlah Catatan", snapshot["jumlah_observasi"], "Jumlah catatan penjualan bulanan"),
    ]
    for column, (label, value, help_text) in zip(kpi_columns, kpis):
        column.metric(label, _format_number(value), help=help_text)

    st.markdown("<div style='height: 0.75rem'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.subheader("Data Penjualan Aktual vs Prediksi")
        try:
            prediction_count: int | str = len(predictions.list_predictions(role))
        except Exception:
            prediction_count = "—"
            st.error("Jumlah prediksi tidak dapat dimuat.")
        info_col, pred_col = st.columns([2.5, 1], gap="medium", vertical_alignment="center")
        with info_col:
            st.write(
                f"Terdapat **{_format_number(snapshot['jumlah_observasi'])}** catatan penjualan aktual "
                f"dengan total **{_format_number(totals['jumlah_terjual'])} unit** produk terjual pada filter aktif."
            )
            st.caption(
                "Seluruh angka di atas berasal dari data penjualan asli. "
                "Hasil prediksi dicatat terpisah pada menu Prediksi Penjualan."
            )
        with pred_col:
            st.metric("Data Prediksi (Terpisah)", prediction_count)

    if not snapshot["rows"]:
        st.info("Tidak ada data untuk kombinasi filter yang dipilih.")
        return

    st.plotly_chart(_trend_figure(snapshot["monthly"]), width="stretch", config={"displayModeBar": False})
    st.subheader("Perbandingan Antarproduk")
    chart_tabs = st.tabs(["Produk Terjual", "Produksi", "Transaksi"])
    fields = ["jumlah_terjual", "jumlah_produksi", "jumlah_transaksi"]
    for tab, field in zip(chart_tabs, fields):
        with tab:
            st.plotly_chart(
                _product_figure(snapshot["by_product"], field),
                width="stretch",
                config={"displayModeBar": False},
            )

    high_low = st.columns(2, gap="medium")
    top = snapshot["top_product"]
    bottom = snapshot["bottom_product"]
    high_low[0].metric(
        "Penjualan tertinggi",
        top["nama_produk"] if top else "—",
        f"{_format_number(top['jumlah_terjual'])} unit" if top else "",
    )
    high_low[1].metric(
        "Penjualan terendah",
        bottom["nama_produk"] if bottom else "—",
        f"{_format_number(bottom['jumlah_terjual'])} unit" if bottom else "",
    )

    product_trends = snapshot.get("product_trends") or []
    if product_trends:
        st.markdown("<div style='height: 0.75rem'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.subheader("Ringkasan Penjualan & Arah Tren per Produk")
            st.caption(
                "Dihitung otomatis dari data penjualan bulanan yang aktif pada filter "
                "(kemiringan tren linear per bulan)."
            )
            trend_badge = {
                "Naik": "📈 Naik",
                "Menurun": "📉 Menurun",
                "Fluktuatif": "〰️ Fluktuatif",
                "Data Terbatas": "➖ Data Terbatas",
            }
            trend_rows = []
            for item in product_trends:
                hi_y, hi_m = item["bulan_tertinggi"]
                lo_y, lo_m = item["bulan_terendah"]
                slope = item["perubahan_per_bulan"]
                slope_str = (
                    f"{slope:+.2f} unit/bln".replace(".", ",")
                    if item["jumlah_bulan"] >= 2
                    else "—"
                )
                trend_rows.append({
                    "Produk": item["nama_produk"],
                    "Total Terjual (unit)": _format_number(item["total_terjual"]),
                    "Rata-rata / Bulan": f"{item['rata_rata']:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."),
                    "Bulan Tertinggi": f"{MONTHS[hi_m - 1]} {hi_y} ({_format_number(item['nilai_tertinggi'])})",
                    "Bulan Terendah": f"{MONTHS[lo_m - 1]} {lo_y} ({_format_number(item['nilai_terendah'])})",
                    "Perubahan / Bulan": slope_str,
                    "Arah Tren": trend_badge.get(item["arah_tren"], item["arah_tren"]),
                })
            st.dataframe(trend_rows, hide_index=True, width="stretch")
