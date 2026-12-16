"""Tampilan pencarian, filter, dan CRUD penjualan bulanan berbasis tabel aksi + modal dialog."""

from datetime import date
from html import escape
import math

import streamlit as st

from src.services import data_io, products, sales

MONTH_NAMES = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
SCOPE_LABELS = {"research": "Data Penelitian", "operasional": "Data Operasional"}


def _product_label(row: dict) -> str:
    return f"{row['kode_produk']} — {row['nama_produk']}"


def _format_int(value) -> str:
    if value is None:
        return "—"
    return f"{int(value):,}".replace(",", ".")


def _format_rupiah(value) -> str:
    if value is None:
        return "—"
    numeric = float(value)
    if numeric.is_integer():
        return "Rp " + f"{int(numeric):,}".replace(",", ".")
    return "Rp " + f"{numeric:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


@st.dialog("Tambah Data Penjualan", width="medium")
def _create_sale_dialog(role: str, active_products: list[dict]) -> None:
    if not active_products:
        st.info("Tambahkan dan aktifkan produk sebelum memasukkan data penjualan.")
        return
    product_choices = {_product_label(row): row["id"] for row in active_products}
    with st.form("sale_create_form"):
        p_col, y_col, m_col = st.columns([2, 1, 1.2])
        create_product_label = p_col.selectbox("Produk", list(product_choices), key="sale_create_product")
        create_year = y_col.number_input("Tahun", min_value=2000, max_value=2100, value=date.today().year, step=1)
        create_month = m_col.selectbox(
            "Bulan",
            list(range(1, 13)),
            format_func=lambda value: MONTH_NAMES[value - 1],
        )
        x1_col, x2_col, y_value_col = st.columns(3)
        production = x1_col.number_input("Jumlah Produksi (unit)", min_value=0, step=1)
        transactions = x2_col.number_input("Jumlah Transaksi", min_value=0, step=1)
        sold = y_value_col.number_input("Jumlah Terjual (unit)", min_value=0, step=1)
        revenue_input = st.text_input(
            "Nilai Penjualan",
            value="",
            placeholder="Masukkan nilai penjualan dalam Rupiah",
            help="Opsional dalam Rupiah; otomatis dihitung dari harga produk jika dikosongkan.",
        )
        source_note = st.text_input("Keterangan (opsional)", max_chars=500)
        submitted = st.form_submit_button("Simpan data penjualan", width="stretch")
    if submitted:
        try:
            sales.create_sale(
                role,
                product_choices[create_product_label],
                create_year,
                create_month,
                production,
                transactions,
                sold,
                source_note,
                nilai_penjualan=revenue_input,
            )
            st.session_state["sale_flash_success"] = "Data penjualan berhasil ditambahkan."
            st.rerun()
        except Exception as exc:
            st.error(f"Data penjualan tidak dapat disimpan: {exc}")


@st.dialog("Edit Data Penjualan", width="medium")
def _edit_sale_dialog(role: str, selected: dict, active_products: list[dict]) -> None:
    edit_products = {_product_label(row): row["id"] for row in active_products}
    if selected["produk_id"] not in edit_products.values():
        edit_products[_product_label(selected)] = selected["produk_id"]
    current_product_label = next(
        label for label, product_id in edit_products.items() if product_id == selected["produk_id"]
    )
    field_key = f"sale_edit_{selected['id']}"
    current_rev = selected.get("nilai_penjualan")
    rev_default = (
        ""
        if current_rev is None
        else f"{float(current_rev):.0f}" if float(current_rev).is_integer() else str(current_rev)
    )
    with st.form("sale_edit_form"):
        e_p, e_y, e_m = st.columns([2, 1, 1.2])
        edited_product_label = e_p.selectbox(
            "Produk",
            list(edit_products),
            index=list(edit_products).index(current_product_label),
            key=f"{field_key}_product",
        )
        edited_year = e_y.number_input(
            "Tahun",
            min_value=2000,
            max_value=2100,
            value=int(selected["tahun"]),
            step=1,
            key=f"{field_key}_year",
        )
        edited_month = e_m.selectbox(
            "Bulan",
            list(range(1, 13)),
            index=int(selected["bulan"]) - 1,
            format_func=lambda value: MONTH_NAMES[value - 1],
            key=f"{field_key}_month",
        )
        e_x1, e_x2, e_yval = st.columns(3)
        edited_production = e_x1.number_input(
            "Jumlah Produksi (unit)",
            min_value=0,
            value=int(selected["jumlah_produksi"] or 0),
            step=1,
            key=f"{field_key}_production",
        )
        edited_transactions = e_x2.number_input(
            "Jumlah Transaksi",
            min_value=0,
            value=int(selected["jumlah_transaksi"] or 0),
            step=1,
            key=f"{field_key}_transactions",
        )
        edited_sold = e_yval.number_input(
            "Jumlah Terjual (unit)",
            min_value=0,
            value=int(selected["jumlah_terjual"] or 0),
            step=1,
            key=f"{field_key}_sold",
        )
        edited_revenue = st.text_input(
            "Nilai Penjualan",
            value=rev_default,
            key=f"{field_key}_revenue",
            help="Opsional dalam Rupiah; otomatis dihitung dari harga produk jika dikosongkan.",
        )
        edited_note = st.text_input(
            "Keterangan (opsional)",
            value=selected["catatan_sumber"] or "",
            max_chars=500,
            key=f"{field_key}_note",
        )
        submitted = st.form_submit_button("Simpan perubahan", width="stretch")
    if submitted:
        try:
            sales.update_sale(
                role,
                selected["id"],
                edit_products[edited_product_label],
                edited_year,
                edited_month,
                edited_production,
                edited_transactions,
                edited_sold,
                edited_note,
                nilai_penjualan=edited_revenue,
            )
            st.session_state["sale_flash_success"] = "Perubahan data penjualan tersimpan."
            st.rerun()
        except Exception as exc:
            st.error(f"Data penjualan tidak dapat diperbarui: {exc}")


@st.dialog("Hapus Data Penjualan")
def _delete_sale_dialog(role: str, selected: dict) -> None:
    period = f"{MONTH_NAMES[int(selected['bulan']) - 1]} {selected['tahun']}"
    st.warning(
        f"Anda akan menghapus observasi **{selected['nama_produk']}** (`{selected['kode_produk']}`) "
        f"periode **{period}**. Tindakan ini tidak dapat dibatalkan."
    )
    with st.form("sale_delete_form"):
        confirmed = st.checkbox(
            f"Saya memahami observasi {selected['kode_produk']} — {period} akan dihapus.",
            key=f"sale_delete_confirm_{selected['id']}",
        )
        submitted = st.form_submit_button("Hapus data penjualan", type="primary", width="stretch")
    if submitted:
        if not confirmed:
            st.warning("Centang konfirmasi sebelum menghapus.")
        else:
            try:
                sales.delete_sale(role, selected["id"])
                st.session_state["sale_flash_success"] = "Data penjualan berhasil dihapus."
                st.rerun()
            except Exception as exc:
                st.error(f"Data penjualan tidak dapat dihapus: {exc}")


@st.dialog("Import Data Penjualan", width="medium")
def _import_sales_dialog(role: str) -> None:
    st.caption(
        "Mendukung format **Tabel 4.26 (Bulanan)**: "
        "`No`, `Nama Barang`, `Bulan`, `Tahun`, `Jumlah Produksi (X1)`, `Nilai Penjualan (X2)`, `Jumlah Transaksi (X3)`, `Jumlah Terjual (Y)` "
        "— serta **Tabel 4.2 (Harian)** yang otomatis direkap per bulan."
    )
    st.download_button(
        "📄 Unduh Template Excel Penjualan (Format asd.pdf)",
        data=data_io.export_sales_template_excel(),
        file_name="template-data-penjualan.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
        key="download_sales_template",
    )
    uploaded = st.file_uploader(
        "Pilih file Excel (.xlsx) atau CSV (.csv)",
        type=["xlsx", "csv"],
        key="sales_import_uploader",
    )
    default_year = int(st.number_input(
        "Tahun Default (dipakai jika kolom Tahun kosong di file)",
        min_value=2000,
        max_value=2100,
        value=date.today().year,
        step=1,
        key="sales_import_default_year",
    ))
    update_existing = st.checkbox(
        "Timpa data penjualan jika produk & bulan/tahun sudah ada",
        value=True,
        key="sales_import_update_existing",
    )
    auto_create_products = st.checkbox(
        "Buat produk baru otomatis jika Nama Barang belum terdaftar",
        value=True,
        key="sales_import_auto_create_products",
    )
    if st.button("🚀 Proses Import Penjualan", type="primary", width="stretch", disabled=uploaded is None, key="run_sales_import"):
        try:
            result = data_io.import_sales_file(
                role,
                uploaded.getvalue(),
                uploaded.name,
                update_existing=update_existing,
                auto_create_products=auto_create_products,
                default_year=default_year,
            )
            extra_prod = f", **{result['created_products']} produk baru dibuat**" if result["created_products"] else ""
            msg = (
                f"Import penjualan selesai ({result['detected_format']}): "
                f"**{result['inserted']} baru**, **{result['updated']} diperbarui**, "
                f"**{result['skipped']} dilewati**{extra_prod}."
            )
            if result["errors"]:
                st.warning(msg)
                st.error("Sebagian baris gagal diproses:\n\n" + "\n".join(f"• {e}" for e in result["errors"][:15]))
            else:
                st.session_state["sale_flash_success"] = msg
                st.rerun()
        except Exception as exc:
            st.error(f"Import penjualan gagal: {exc}")


def render(user: dict) -> None:
    role = user["role"]
    is_admin = role == "admin"

    try:
        all_rows = sales.list_sales(role)
        product_rows = products.list_products(role)
    except Exception as exc:
        st.error(f"Data penjualan tidak dapat dimuat: {exc}")
        return

    active_products = [row for row in product_rows if row["is_active"]]

    header_col, action_col = st.columns([2.5, 2.3], vertical_alignment="bottom")
    with header_col:
        st.markdown('<span class="ssc-eyebrow">Transaksi Bulanan</span>', unsafe_allow_html=True)
        st.title("Data Penjualan")
        st.caption(
            "Catat penjualan bulanan per produk. Model 2 Variabel memakai Produksi & Transaksi; "
            "Model 3 Variabel menambahkan Nilai Penjualan (Rp)."
        )
    with action_col:
        if is_admin:
            b1, b2, b3 = st.columns([1, 1, 1.45], gap="small")
            b1.download_button(
                "📥 Export",
                data=data_io.export_sales_excel(all_rows),
                file_name=f"data-penjualan-{date.today():%Y%m%d}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
                key="export_sales_btn",
            )
            if b2.button("📤 Import", width="stretch", key="open_sale_import_dialog"):
                _import_sales_dialog(role)
            if b3.button("➕ Tambah Penjualan", type="primary", width="stretch", key="open_sale_create_dialog"):
                _create_sale_dialog(role, active_products)

    flash_msg = st.session_state.pop("sale_flash_success", None)
    if flash_msg:
        st.success(flash_msg)

    years = sorted({row["tahun"] for row in all_rows} | {date.today().year}, reverse=True)
    product_options: dict[str, int | None] = {"Semua produk": None}
    product_options.update({_product_label(row): row["id"] for row in product_rows})

    with st.container(border=True):
        filter_cols = st.columns([2, 1, 1.2, 2], gap="small")
        search = filter_cols[0].text_input(
            "Cari produk/kode/catatan",
            placeholder="Ketik kata kunci...",
            key="sales_search",
        )
        year_label = filter_cols[1].selectbox("Tahun", ["Semua"] + years, key="sales_year_filter")
        month_label = filter_cols[2].selectbox(
            "Bulan",
            ["Semua"] + list(range(1, 13)),
            format_func=lambda value: value if value == "Semua" else MONTH_NAMES[value - 1],
            key="sales_month_filter",
        )
        product_label = filter_cols[3].selectbox("Produk", list(product_options), key="sales_product_filter")

    year = None if year_label == "Semua" else year_label
    month = None if month_label == "Semua" else month_label
    try:
        rows = sales.list_sales(
            role,
            search=search,
            year=year,
            month=month,
            product_id=product_options[product_label],
        )
    except Exception as exc:
        st.error(f"Filter penjualan gagal: {exc}")
        return

    if not rows:
        st.caption("0 observasi ditemukan")
        st.info("Belum ada data penjualan yang cocok dengan filter.")
        return

    total_rows = len(rows)
    info_col, size_col, page_col = st.columns([3, 1, 1.2], vertical_alignment="bottom")
    page_size_options = [15, 25, 50, 0]
    if st.session_state.get("sales_page_size") not in page_size_options:
        st.session_state["sales_page_size"] = 15
    page_size_choice = size_col.selectbox(
        "Baris per halaman",
        page_size_options,
        format_func=lambda v: f"Semua ({total_rows})" if v == 0 else str(v),
        key="sales_page_size",
    )
    effective_page_size = total_rows if page_size_choice == 0 else int(page_size_choice)
    total_pages = max(1, math.ceil(total_rows / effective_page_size))
    current_page = int(st.session_state.get("sales_page_number", 1))
    if current_page < 1 or current_page > total_pages:
        st.session_state["sales_page_number"] = min(max(1, current_page), total_pages)
    page_number = page_col.number_input(
        f"Halaman (1–{total_pages})",
        min_value=1,
        max_value=total_pages,
        value=st.session_state.get("sales_page_number", 1),
        step=1,
        key="sales_page_number",
    )
    start_idx = (int(page_number) - 1) * effective_page_size
    end_idx = min(start_idx + effective_page_size, total_rows)
    page_rows = rows[start_idx:end_idx]
    info_col.caption(f"Menampilkan {start_idx + 1}–{end_idx} dari **{total_rows}** catatan penjualan")

    col_ratios = [1.3, 2.2, 0.9, 1.4, 0.9, 0.9, 1.15] if is_admin else [1.4, 2.5, 1.0, 1.5, 1.0, 1.0]
    headers = ["Periode", "Produk", "Produksi", "Nilai Penjualan", "Transaksi", "Terjual"] + (
        ["Aksi"] if is_admin else []
    )
    with st.container(border=True):
        header_cols = st.columns(col_ratios, gap="small")
        for col, title in zip(header_cols, headers):
            col.markdown(f'<div class="ssc-th">{title}</div>', unsafe_allow_html=True)

        for row in page_rows:
            st.markdown('<hr class="ssc-table-divider">', unsafe_allow_html=True)
            row_cols = st.columns(col_ratios, gap="small", vertical_alignment="center")
            period_text = f"{MONTH_NAMES[int(row['bulan']) - 1]} {row['tahun']}"
            row_cols[0].write(period_text)
            row_cols[1].markdown(
                f'<span class="ssc-code-badge">{escape(str(row["kode_produk"]))}</span> '
                f'<strong>{escape(str(row["nama_produk"]))}</strong>',
                unsafe_allow_html=True,
            )
            row_cols[2].write(_format_int(row.get("jumlah_produksi")))
            row_cols[3].write(_format_rupiah(row.get("nilai_penjualan")))
            row_cols[4].write(_format_int(row.get("jumlah_transaksi")))
            row_cols[5].write(_format_int(row.get("jumlah_terjual")))

            if is_admin:
                btn_edit, btn_del = row_cols[6].columns(2, gap="small")
                if btn_edit.button(
                    "✏️",
                    key=f"sale_edit_btn_{row['id']}",
                    help=f"Edit {row['nama_produk']} ({period_text})",
                    width="stretch",
                ):
                    _edit_sale_dialog(role, row, active_products)
                if btn_del.button(
                    "🗑️",
                    key=f"sale_delete_btn_{row['id']}",
                    help=f"Hapus {row['nama_produk']} ({period_text})",
                    width="stretch",
                ):
                    _delete_sale_dialog(role, row)
