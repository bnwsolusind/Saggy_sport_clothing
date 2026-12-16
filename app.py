"""Aplikasi Streamlit Saggy Sport Clothing."""

import streamlit as st

from src.auth import authenticate
from src.db import check_database_connection
from src.pages import dashboard as dashboard_page
from src.pages import products as product_page
from src.pages import predictions as prediction_page
from src.pages import reports as reports_page
from src.pages import regression as regression_page
from src.pages import sales as sales_page
from src.permissions import require_permission
from src.ui_theme import LOGO_PATH, apply_modern_theme, render_login_header, render_sidebar_header

st.set_page_config(page_title="Saggy Sport Clothing", page_icon=str(LOGO_PATH), layout="wide")


def logout() -> None:
    st.session_state.clear()
    st.rerun()


def login_page() -> None:
    _, center_col, _ = st.columns([1, 1.35, 1])
    with center_col:
        render_login_header()
        with st.form("login_form"):
            username = st.text_input("Nama pengguna", placeholder="Masukkan nama pengguna")
            password = st.text_input("Kata sandi", type="password", placeholder="Masukkan kata sandi")
            submitted = st.form_submit_button("Masuk", width="stretch")
        if submitted:
            try:
                user = authenticate(username, password)
            except Exception:
                st.error("Layanan database tidak tersedia. Silakan coba lagi atau hubungi administrator.")
                return
            if user:
                st.session_state["user"] = user
                st.rerun()
            st.error("Nama pengguna atau kata sandi salah, atau akun tidak aktif.")


def main() -> None:
    apply_modern_theme()
    user = st.session_state.get("user")
    if not user:
        login_page()
        return

    with st.sidebar:
        render_sidebar_header(user)
        st.button("Keluar", on_click=logout, width="stretch")

    role = user.get("role")
    if role not in {"admin", "owner"}:
        st.session_state.pop("user", None)
        st.error("Peran akun tidak dikenali. Silakan masuk kembali.")
        st.rerun()

    MENU_ICONS = {
        "Dashboard": "📊  Dashboard",
        "Data Produk": "👕  Data Produk",
        "Data Penjualan": "🧾  Data Penjualan",
        "Analisis Regresi": "📈  Analisis Regresi",
        "Prediksi Penjualan": "🎯  Prediksi Penjualan",
        "Laporan": "📄  Laporan",
    }
    admin_menu_options = [
        "Dashboard", "Data Produk", "Data Penjualan",
        "Analisis Regresi", "Prediksi Penjualan", "Laporan",
    ]
    menu_options = admin_menu_options if role == "admin" else ["Dashboard", "Laporan"]
    if st.session_state.get("main_menu") not in menu_options:
        st.session_state["main_menu"] = "Dashboard"

    menu = st.sidebar.radio(
        "Menu",
        menu_options,
        format_func=lambda item: MENU_ICONS.get(item, item),
        key="main_menu",
    )
    if menu != "Analisis Regresi":
        for key in (
            "regression_live_result",
            "regression_live_signature",
            "regression_live_saved_signature",
            "regression_live_saved_id",
        ):
            st.session_state.pop(key, None)
    if menu == "Dashboard":
        require_permission(role, "view_dashboard")
        dashboard_page.render(user)
    elif menu == "Data Produk":
        require_permission(role, "view_products")
        product_page.render(user)
    elif menu == "Data Penjualan":
        require_permission(role, "view_sales")
        sales_page.render(user)
    elif menu == "Analisis Regresi":
        require_permission(role, "view_regression")
        regression_page.render(user)
    elif menu == "Prediksi Penjualan":
        require_permission(role, "view_predictions")
        prediction_page.render(user)
    elif menu == "Laporan":
        require_permission(role, "view_reports")
        reports_page.render(user)
    else:
        st.title("Aplikasi Saggy Sport Clothing")
        ok, message = check_database_connection()
        (st.success if ok else st.error)(message)


if __name__ == "__main__":
    main()
