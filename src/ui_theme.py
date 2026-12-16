"""Tema UI modern bergaya Tailwind CSS untuk aplikasi Streamlit Saggy Sport Clothing."""

from html import escape
import base64
from pathlib import Path
import streamlit as st

LOGO_PATH = Path(__file__).resolve().parents[1] / "assets" / "saggy-logo.png"
LOGO_DATA_URI = "data:image/png;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")

TAILWIND_STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root {
    --tw-primary: #4F46E5;
    --tw-primary-hover: #4338CA;
    --tw-primary-soft: #EEF2FF;
    --tw-bg: #F8FAFC;
    --tw-surface: #FFFFFF;
    --tw-border: #E2E8F0;
    --tw-border-strong: #CBD5E1;
    --tw-text: #0F172A;
    --tw-muted: #64748B;
    --tw-sidebar-bg: #0F172A;
    --tw-sidebar-surface: #1E293B;
    --tw-shadow-sm: 0 1px 2px 0 rgba(15, 23, 42, 0.05);
    --tw-shadow-md: 0 4px 12px -2px rgba(15, 23, 42, 0.06), 0 2px 4px -2px rgba(15, 23, 42, 0.04);
}

html, body, [class*="css"], .stApp {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    color: var(--tw-text);
}

.stApp {
    background-color: var(--tw-bg);
    background-image:
        radial-gradient(at 0% 0%, rgba(79, 70, 229, 0.06) 0px, transparent 45%),
        radial-gradient(at 100% 0%, rgba(14, 165, 233, 0.05) 0px, transparent 40%);
    background-attachment: fixed;
}

/* Header & Main Container */
header[data-testid="stHeader"] {
    background: rgba(248, 250, 252, 0.85);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--tw-border);
}

/* Sembunyikan tombol Deploy, menu titik 3, dan toolbar bawaan Streamlit */
[data-testid="stAppDeployButton"],
[data-testid="stMainMenu"],
[data-testid="stToolbarActions"],
.stDeployButton,
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
}

.block-container {
    padding-top: 2.2rem !important;
    padding-bottom: 3rem !important;
    max-width: 1360px;
}

/* Typography */
h1, .stApp h1 {
    font-weight: 800 !important;
    letter-spacing: -0.025em !important;
    color: var(--tw-text) !important;
    font-size: 1.85rem !important;
    margin-bottom: 0.25rem !important;
}

h2, .stApp h2 {
    font-weight: 700 !important;
    letter-spacing: -0.02em !important;
    color: var(--tw-text) !important;
    font-size: 1.35rem !important;
    margin-top: 1.25rem !important;
}

h3, .stApp h3 {
    font-weight: 700 !important;
    letter-spacing: -0.015em !important;
    color: #1E293B !important;
    font-size: 1.1rem !important;
}

/* Dark Modern Sidebar */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0F172A 0%, #111C33 100%) !important;
    border-right: 1px solid rgba(148, 163, 184, 0.14);
}

section[data-testid="stSidebar"] * {
    color: #E2E8F0;
}

section[data-testid="stSidebar"] .stRadio > label {
    font-size: 0.72rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    color: #94A3B8 !important;
    margin-bottom: 0.5rem !important;
}

section[data-testid="stSidebar"] div[role="radiogroup"] {
    gap: 0.3rem;
}

section[data-testid="stSidebar"] div[role="radiogroup"] label {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 0.58rem 0.85rem !important;
    transition: all 0.16s ease;
    cursor: pointer;
    width: 100%;
}

/* Hilangkan lingkaran radio button pada menu sidebar */
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {
    display: none !important;
}

section[data-testid="stSidebar"] div[role="radiogroup"] label > div:last-child {
    margin-left: 0 !important;
}

section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background: rgba(255, 255, 255, 0.06);
    border-color: rgba(148, 163, 184, 0.14);
}

section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background: linear-gradient(90deg, rgba(79, 70, 229, 0.30) 0%, rgba(79, 70, 229, 0.12) 100%) !important;
    border: 1px solid rgba(129, 140, 248, 0.45) !important;
    border-left: 3px solid #818CF8 !important;
    box-shadow: 0 4px 12px -4px rgba(79, 70, 229, 0.35);
}

section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
    color: #FFFFFF !important;
    font-weight: 600 !important;
}

section[data-testid="stSidebar"] .stButton > button {
    background: rgba(255, 255, 255, 0.07) !important;
    color: #F1F5F9 !important;
    border: 1px solid rgba(148, 163, 184, 0.22) !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: all 0.16s ease !important;
}

section[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(239, 68, 68, 0.18) !important;
    border-color: rgba(248, 113, 113, 0.45) !important;
    color: #FECACA !important;
}

section[data-testid="stSidebar"] div[data-testid="stImage"] {
    background: #FFFFFF;
    border-radius: 10px;
    padding: 0.3rem;
    margin-bottom: 0.7rem;
}

div[data-testid="stImage"] {
    display: flex;
    justify-content: center;
}

/* Brand & User Cards inside Sidebar */
.ssc-brand-card {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.85rem 0.9rem;
    border-radius: 14px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(148, 163, 184, 0.14);
    margin-bottom: 0.9rem;
}

.ssc-brand-icon {
    width: 40px;
    height: 40px;
    border-radius: 11px;
    background: linear-gradient(135deg, #4F46E5 0%, #0EA5E9 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.2rem;
    font-weight: 800;
    color: #FFFFFF !important;
    box-shadow: 0 6px 14px -3px rgba(79, 70, 229, 0.5);
    flex-shrink: 0;
}

.ssc-brand-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: #FFFFFF !important;
    line-height: 1.2;
}

.ssc-brand-sub {
    font-size: 0.72rem;
    color: #94A3B8 !important;
    margin-top: 2px;
}

.ssc-user-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.7rem 0.85rem;
    border-radius: 12px;
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.14);
    margin-bottom: 0.75rem;
}

.ssc-user-name {
    font-size: 0.86rem;
    font-weight: 600;
    color: #F8FAFC !important;
}

.ssc-role-badge {
    font-size: 0.68rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    padding: 0.22rem 0.55rem;
    border-radius: 999px;
}

.ssc-role-admin {
    background: rgba(79, 70, 229, 0.25);
    color: #C7D2FE !important;
    border: 1px solid rgba(129, 140, 248, 0.4);
}

.ssc-role-owner {
    background: rgba(16, 185, 129, 0.2);
    color: #A7F3D0 !important;
    border: 1px solid rgba(52, 211, 153, 0.35);
}

/* KPI Metric Cards */
div[data-testid="stMetric"] {
    background: var(--tw-surface);
    border: 1px solid var(--tw-border);
    border-top: 3px solid var(--tw-primary);
    border-radius: 14px;
    padding: 0.95rem 1.1rem !important;
    min-height: 108px;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: var(--tw-shadow-sm);
    transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
}

div[data-testid="stMetric"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 24px -8px rgba(79, 70, 229, 0.18), var(--tw-shadow-sm);
    border-color: #C7D2FE;
    border-top-color: #4338CA;
}

div[data-testid="stMetricLabel"] p {
    font-size: 0.7rem !important;
    font-weight: 700 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.045em !important;
    color: var(--tw-muted) !important;
    line-height: 1.3 !important;
}

div[data-testid="stMetricValue"] {
    font-size: 1.38rem !important;
    font-weight: 800 !important;
    color: var(--tw-text) !important;
    letter-spacing: -0.02em !important;
    line-height: 1.25 !important;
}

div[data-testid="stMetricValue"] > div {
    white-space: normal !important;
    overflow-wrap: break-word !important;
}

/* Bordered Containers (st.container(border=True)) as Tailwind Cards */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--tw-surface) !important;
    border: 1px solid var(--tw-border) !important;
    border-radius: 16px !important;
    box-shadow: var(--tw-shadow-sm) !important;
    padding: 0.35rem 0.45rem !important;
    margin-bottom: 0.85rem !important;
}

/* Status Pill Strip */
.ssc-pill-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin: 0.35rem 0 1.1rem 0;
}

.ssc-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.3rem 0.7rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: #FFFFFF;
    color: #334155;
    border: 1px solid #E2E8F0;
    box-shadow: var(--tw-shadow-sm);
}

.ssc-pill-primary {
    background: #EEF2FF;
    color: #4338CA;
    border-color: #C7D2FE;
}

.ssc-section-label {
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748B;
    margin-bottom: 0.35rem;
}

.ssc-eyebrow {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    color: #4F46E5;
    background: #EEF2FF;
    border: 1px solid #C7D2FE;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    margin-bottom: 0.35rem;
}

.ssc-equation-card {
    background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
    color: #F8FAFC;
    border-radius: 14px;
    padding: 1.1rem 1.35rem;
    border: 1px solid rgba(129, 140, 248, 0.3);
    box-shadow: 0 10px 25px -8px rgba(15, 23, 42, 0.35);
    margin: 0.5rem 0 0.85rem 0;
}

.ssc-equation-label {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #A5B4FC;
    margin-bottom: 0.35rem;
}

.ssc-equation-formula {
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 1.08rem;
    font-weight: 700;
    color: #FFFFFF;
    word-break: break-word;
}

.ssc-var-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin: 0.4rem 0 0.75rem 0;
}

.ssc-var-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.28rem 0.7rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: #F8FAFC;
    color: #334155;
    border: 1px solid #E2E8F0;
}

.ssc-var-chip strong {
    color: #4F46E5;
}

/* Modal Dialog Styling (lebih lebar & modern) */
div[role="dialog"] {
    min-width: min(720px, 92vw) !important;
    border-radius: 18px !important;
    border: 1px solid var(--tw-border) !important;
    box-shadow: 0 25px 50px -12px rgba(15, 23, 42, 0.22) !important;
}

/* Custom Tailwind Table Helpers */
.ssc-th {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.055em;
    color: #64748B;
    padding: 0.25rem 0;
}

.ssc-table-divider {
    border: 0;
    border-top: 1px solid #E2E8F0;
    margin: 0.45rem 0;
}

.ssc-code-badge {
    display: inline-block;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 0.78rem;
    font-weight: 600;
    padding: 0.2rem 0.5rem;
    border-radius: 7px;
    background: #F1F5F9;
    color: #334155;
    border: 1px solid #E2E8F0;
}

.ssc-status-badge {
    display: inline-flex;
    align-items: center;
    font-size: 0.72rem;
    font-weight: 700;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
}

.ssc-status-active {
    background: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
}

.ssc-status-inactive {
    background: #F1F5F9;
    color: #64748B;
    border: 1px solid #CBD5E1;
}

/* Forms, Expanders, Charts & Tables as Modern Cards */
div[data-testid="stForm"] {
    background: var(--tw-surface);
    border: 1px solid var(--tw-border) !important;
    border-radius: 16px !important;
    padding: 1.4rem 1.5rem !important;
    box-shadow: var(--tw-shadow-md);
}

div[data-testid="stExpander"] {
    background: var(--tw-surface);
    border: 1px solid var(--tw-border) !important;
    border-radius: 14px !important;
    box-shadow: var(--tw-shadow-sm);
    overflow: hidden;
    margin-bottom: 0.75rem;
}

div[data-testid="stExpander"] summary {
    font-weight: 600 !important;
    color: var(--tw-text) !important;
}

div[data-testid="stPlotlyChart"] {
    background: var(--tw-surface);
    border: 1px solid var(--tw-border);
    border-radius: 14px;
    padding: 0.75rem 0.75rem 0.35rem 0.75rem;
    box-shadow: var(--tw-shadow-sm);
    margin-bottom: 1rem;
}

div[data-testid="stDataFrame"] {
    border: 1px solid var(--tw-border);
    border-radius: 12px;
    overflow: hidden;
    box-shadow: var(--tw-shadow-sm);
}

/* Buttons */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
    border-radius: 10px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.1rem !important;
    transition: all 0.16s ease !important;
}

.stButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
.stFormSubmitButton > button {
    background: linear-gradient(135deg, #4F46E5 0%, #4338CA 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 4px 10px -2px rgba(79, 70, 229, 0.35) !important;
}

.stButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
.stFormSubmitButton > button:hover {
    filter: brightness(1.06);
    transform: translateY(-1px);
    box-shadow: 0 6px 14px -2px rgba(79, 70, 229, 0.45) !important;
}

.stButton > button[kind="secondary"],
.stDownloadButton > button {
    background: var(--tw-surface) !important;
    color: var(--tw-text) !important;
    border: 1px solid var(--tw-border-strong) !important;
    box-shadow: var(--tw-shadow-sm) !important;
}

.stButton > button[kind="secondary"]:hover,
.stDownloadButton > button:hover {
    background: #F1F5F9 !important;
    border-color: #94A3B8 !important;
}

/* Inputs & Selectboxes */
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div,
textarea {
    border-radius: 10px !important;
    border-color: var(--tw-border-strong) !important;
    background-color: var(--tw-surface) !important;
}

div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within,
textarea:focus {
    border-color: var(--tw-primary) !important;
    box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.14) !important;
}

/* Tabs */
div[data-baseweb="tab-list"] {
    background: #F1F5F9;
    padding: 0.25rem;
    border-radius: 12px;
    gap: 0.25rem;
    border: 1px solid #E2E8F0;
    width: fit-content;
}

button[data-baseweb="tab"] {
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    color: var(--tw-muted) !important;
    padding: 0.45rem 0.95rem !important;
    border-radius: 9px !important;
    transition: all 0.15s ease !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    background: #FFFFFF !important;
    color: var(--tw-primary) !important;
    box-shadow: var(--tw-shadow-sm) !important;
}

div[data-baseweb="tab-highlight"] {
    display: none !important;
}

/* Alerts & Code Blocks */
div[data-testid="stAlert"] {
    border-radius: 12px !important;
    border: 1px solid var(--tw-border) !important;
}

pre, code {
    border-radius: 10px !important;
}

/* Login Hero */
.ssc-login-hero {
    text-align: center;
    margin: 1.5rem 0 1.25rem 0;
}

.ssc-login-title {
    font-size: 1.65rem;
    font-weight: 800;
    color: #0F172A;
    letter-spacing: -0.025em;
    margin: 0;
    text-align: center;
}

.ssc-login-sub {
    font-size: 0.92rem;
    color: #64748B;
    margin-top: 0.3rem;
    text-align: center;
}
</style>
"""


def apply_modern_theme() -> None:
    """Injeksi stylesheet modern bergaya Tailwind CSS."""
    st.markdown(TAILWIND_STYLE, unsafe_allow_html=True)


def render_login_header() -> None:
    """Header kartu login modern di tengah halaman."""
    st.markdown(
        f"""
        <div class="ssc-login-hero">
            <img src="{LOGO_DATA_URI}" alt="Logo Saggy Sport Clothing"
                 style="display:block;width:min(100%, 300px);height:auto;margin:0 auto 14px auto;">
            <div class="ssc-login-title">Saggy Sport Clothing</div>
            <div class="ssc-login-sub">Sistem Analisis &amp; Prediksi Tren Penjualan</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_header(user: dict) -> None:
    """Brand header dan kartu profil pengguna di sidebar."""
    username = escape(str(user.get("username", "")))
    role = str(user.get("role", "")).lower()
    role_label = "Pimpinan/Pemilik (Owner)" if role == "owner" else escape(role.capitalize())
    role_class = "ssc-role-admin" if role == "admin" else "ssc-role-owner"
    st.image(str(LOGO_PATH), width=205)
    st.markdown(
        f"""
        <div class="ssc-brand-card">
            <div>
                <div class="ssc-brand-title">Saggy Sport Clothing</div>
                <div class="ssc-brand-sub">Analisis &amp; Prediksi Penjualan</div>
            </div>
        </div>
        <div class="ssc-user-card">
            <div class="ssc-user-name">{username}</div>
            <span class="ssc-role-badge {role_class}">{role_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

