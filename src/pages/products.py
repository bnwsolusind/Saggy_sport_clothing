"""Tampilan pencarian dan CRUD produk berbasis tabel aksi + modal dialog."""

from datetime import date
from html import escape
import streamlit as st

from src.services import data_io, products


def _format_rupiah(value) -> str:
    if value is None:
        return "—"
    numeric = float(value)
    if numeric.is_integer():
        return "Rp " + f"{int(numeric):,}".replace(",", ".")
    return "Rp " + f"{numeric:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


@st.dialog("Tambah Produk", width="medium")
def _create_product_dialog(role: str) -> None:
    with st.form("product_create_form"):
        code = st.text_input(
            "Kode produk",
            max_chars=40,
            placeholder="Masukkan kode produk",
            help="Kode unik (2–40 karakter, boleh huruf, angka, tanda hubung, atau garis bawah).",
        )
        name = st.text_input("Nama produk", max_chars=150, placeholder="Masukkan nama produk")
        price = st.text_input("Harga jual per unit (Rp, opsional)", value="", placeholder="Masukkan nominal dalam Rupiah")
        description = st.text_area("Deskripsi (opsional)", placeholder="Keterangan bahan atau catatan produk")
        submitted = st.form_submit_button("Simpan produk", width="stretch")
    if submitted:
        try:
            products.create_product(role, code, name, description, harga_jual=price)
            st.session_state["product_flash_success"] = "Produk berhasil ditambahkan."
            st.rerun()
        except Exception as exc:
            st.error(f"Produk tidak dapat disimpan: {exc}")


@st.dialog("Edit Produk", width="medium")
def _edit_product_dialog(role: str, selected: dict) -> None:
    field_key = f"product_edit_{selected['id']}"
    current_price = selected.get("harga_jual")
    price_default = (
        ""
        if current_price is None
        else f"{float(current_price):.0f}" if float(current_price).is_integer() else str(current_price)
    )
    with st.form("product_edit_form"):
        code = st.text_input("Kode produk", value=selected["kode_produk"], max_chars=40, key=f"{field_key}_code")
        name = st.text_input("Nama produk", value=selected["nama_produk"], max_chars=150, key=f"{field_key}_name")
        price = st.text_input(
            "Harga jual per unit (Rp, opsional)",
            value=price_default,
            key=f"{field_key}_price",
        )
        description = st.text_area(
            "Deskripsi",
            value=selected["deskripsi"] or "",
            key=f"{field_key}_description",
        )
        is_active = st.checkbox("Produk aktif", value=bool(selected["is_active"]), key=f"{field_key}_active")
        submitted = st.form_submit_button("Simpan perubahan", width="stretch")
    if submitted:
        try:
            products.update_product(role, selected["id"], code, name, description, is_active, harga_jual=price)
            st.session_state["product_flash_success"] = "Perubahan produk tersimpan."
            st.rerun()
        except Exception as exc:
            st.error(f"Produk tidak dapat diperbarui: {exc}")


@st.dialog("Hapus Produk")
def _delete_product_dialog(role: str, selected: dict) -> None:
    st.warning(
        f"Anda akan menghapus produk **{selected['nama_produk']}** (`{selected['kode_produk']}`). "
        "Tindakan ini tidak dapat dibatalkan."
    )
    with st.form("product_delete_form"):
        confirmed = st.checkbox(
            f"Saya memahami produk {selected['nama_produk']} akan dihapus permanen.",
            key=f"product_delete_confirm_{selected['id']}",
        )
        submitted = st.form_submit_button("Hapus produk", type="primary", width="stretch")
    if submitted:
        if not confirmed:
            st.warning("Centang konfirmasi sebelum menghapus.")
        else:
            try:
                products.delete_product(role, selected["id"])
                st.session_state["product_flash_success"] = "Produk berhasil dihapus."
                st.rerun()
            except Exception as exc:
                st.error(f"Produk tidak dapat dihapus: {exc}")


@st.dialog("Import Data Produk", width="medium")
def _import_products_dialog(role: str) -> None:
    st.caption(
        "Unggah file **Excel (.xlsx)** atau **CSV (.csv)** dengan header: "
        "`Kode Produk`, `Nama Produk`, `Harga Jual (Rp)`, `Deskripsi`, `Status`."
    )
    st.download_button(
        "📄 Unduh Template Excel Produk",
        data=data_io.export_products_template_excel(),
        file_name="template-data-produk.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
        key="download_product_template",
    )
    uploaded = st.file_uploader(
        "Pilih file Excel (.xlsx) atau CSV (.csv)",
        type=["xlsx", "csv"],
        key="product_import_uploader",
    )
    update_existing = st.checkbox(
        "Perbarui data jika Kode atau Nama Produk sudah terdaftar",
        value=True,
        key="product_import_update_existing",
    )
    if st.button("🚀 Proses Import Produk", type="primary", width="stretch", disabled=uploaded is None, key="run_product_import"):
        try:
            result = data_io.import_products_file(
                role,
                uploaded.getvalue(),
                uploaded.name,
                update_existing=update_existing,
            )
            msg = (
                f"Import produk selesai: **{result['inserted']} baru**, "
                f"**{result['updated']} diperbarui**, **{result['skipped']} dilewati**."
            )
            if result["errors"]:
                st.warning(msg)
                st.error("Sebagian baris gagal diproses:\n\n" + "\n".join(f"• {e}" for e in result["errors"][:15]))
            else:
                st.session_state["product_flash_success"] = msg
                st.rerun()
        except Exception as exc:
            st.error(f"Import produk gagal: {exc}")


def render(user: dict) -> None:
    role = user["role"]
    is_admin = role == "admin"

    header_col, action_col = st.columns([2.6, 2.2], vertical_alignment="bottom")
    with header_col:
        st.markdown('<span class="ssc-eyebrow">Master Data</span>', unsafe_allow_html=True)
        st.title("Data Produk")
        st.caption("Kelola daftar produk, harga jual per unit, dan status aktif.")
    with action_col:
        if is_admin:
            b1, b2, b3 = st.columns([1, 1, 1.35], gap="small")
            try:
                all_products_export = products.list_products(role)
                b1.download_button(
                    "📥 Export",
                    data=data_io.export_products_excel(all_products_export),
                    file_name=f"data-produk-{date.today():%Y%m%d}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                    key="export_products_btn",
                )
            except Exception:
                pass
            if b2.button("📤 Import", width="stretch", key="open_product_import_dialog"):
                _import_products_dialog(role)
            if b3.button("➕ Tambah Produk", type="primary", width="stretch", key="open_product_create_dialog"):
                _create_product_dialog(role)

    flash_msg = st.session_state.pop("product_flash_success", None)
    if flash_msg:
        st.success(flash_msg)

    with st.container(border=True):
        search_col, status_col = st.columns([3, 1], gap="small")
        search = search_col.text_input(
            "Cari kode, nama, atau deskripsi",
            placeholder="Ketik kode atau nama produk...",
            key="product_search",
        )
        active = status_col.selectbox(
            "Status",
            ["all", "active", "inactive"],
            format_func={"all": "Semua", "active": "Aktif", "inactive": "Nonaktif"}.get,
            key="product_status_filter",
        )

    try:
        rows = products.list_products(role, search=search, active=active)
    except Exception as exc:
        st.error(f"Data produk tidak dapat dimuat: {exc}")
        return

    st.caption(f"{len(rows)} produk ditemukan")
    if not rows:
        st.info("Belum ada data produk yang cocok dengan filter.")
        return

    col_ratios = [1.05, 1.9, 1.25, 2.2, 0.9, 1.15] if is_admin else [1.1, 2.1, 1.3, 2.6, 1.0]
    with st.container(border=True):
        header_cols = st.columns(col_ratios, gap="small")
        headers = ["Kode", "Nama Produk", "Harga Jual", "Deskripsi", "Status"] + (["Aksi"] if is_admin else [])
        for col, title in zip(header_cols, headers):
            col.markdown(f'<div class="ssc-th">{title}</div>', unsafe_allow_html=True)

        for row in rows:
            st.markdown('<hr class="ssc-table-divider">', unsafe_allow_html=True)
            row_cols = st.columns(col_ratios, gap="small", vertical_alignment="center")
            row_cols[0].markdown(
                f'<span class="ssc-code-badge">{escape(str(row["kode_produk"]))}</span>',
                unsafe_allow_html=True,
            )
            row_cols[1].markdown(f"**{escape(str(row['nama_produk']))}**")
            row_cols[2].write(_format_rupiah(row.get("harga_jual")))
            desc = row.get("deskripsi") or "—"
            row_cols[3].caption(desc)
            if row["is_active"]:
                row_cols[4].markdown(
                    '<span class="ssc-status-badge ssc-status-active">Aktif</span>',
                    unsafe_allow_html=True,
                )
            else:
                row_cols[4].markdown(
                    '<span class="ssc-status-badge ssc-status-inactive">Nonaktif</span>',
                    unsafe_allow_html=True,
                )

            if is_admin:
                btn_edit, btn_del = row_cols[5].columns(2, gap="small")
                if btn_edit.button(
                    "✏️",
                    key=f"product_edit_btn_{row['id']}",
                    help=f"Edit {row['nama_produk']}",
                    width="stretch",
                ):
                    _edit_product_dialog(role, row)
                if btn_del.button(
                    "🗑️",
                    key=f"product_delete_btn_{row['id']}",
                    help=f"Hapus {row['nama_produk']}",
                    width="stretch",
                ):
                    _delete_product_dialog(role, row)
