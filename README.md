# Saggy Sport Clothing — Sistem Analisis & Prediksi Penjualan

Aplikasi web untuk pengelolaan data produk, pencatatan penjualan bulanan, analisis regresi linear berganda, prediksi penjualan, serta pelaporan PDF dan Excel untuk **Toko Sablon Saggy Sport Clothing**.

Dibangun menggunakan **Python**, **Streamlit**, **MariaDB/MySQL**, **Plotly**, **scikit-learn**, dan **statsmodels**.

---

## Fitur Utama

### 1. Dashboard Penjualan
- Ringkasan KPI: Total Produksi, Total Transaksi, Produk Terjual, Jumlah Produk, dan Jumlah Catatan.
- Filter dinamis berdasarkan **Tahun**, **Bulan**, dan **Nama Produk**.
- Grafik tren penjualan bulanan dan perbandingan antarproduk.
- Tabel **Ringkasan Penjualan & Arah Tren per Produk** (`Naik`, `Fluktuatif`, `Menurun`) yang dihitung otomatis dari data bulanan.

### 2. Data Produk
- Tambah, edit, hapus, cari, dan filter status produk (`Aktif` / `Nonaktif`) beserta **Harga Jual per unit (Rp)**.
- **Export Excel (`.xlsx`)**, **Unduh Template Excel**, dan **Import massal (`.xlsx` / `.csv`)**.

### 3. Data Penjualan
- Pencatatan penjualan bulanan per produk (Produksi, Nilai Penjualan, Transaksi, Terjual) dengan paginasi.
- Perhitungan **Nilai Penjualan (Rp)** otomatis dari `Harga Jual Produk × Jumlah Terjual` jika dikosongkan.
- **Export Excel (`.xlsx`)**, **Unduh Template Excel**, dan **Import massal (`.xlsx` / `.csv`)** — mendukung format rekap bulanan maupun format catatan harian yang otomatis direkap per bulan.

### 4. Analisis Regresi Linear Berganda
- Mendukung dua pilihan metode secara dinamis:
  - **Regresi 2 Variabel:** Jumlah Produksi & Jumlah Transaksi.
  - **Regresi 3 Variabel:** Jumlah Produksi, Nilai Penjualan (juta Rupiah), & Jumlah Transaksi.
- Perhitungan dilakukan secara dinamis menggunakan metode *Ordinary Least Squares (OLS)* dari seluruh data penjualan yang tersimpan di database.
- Menampilkan persamaan regresi, metrik akurasi (`R²`, `Adjusted R²`, `MAE`, `MSE`, `RMSE`, `MAPE`), grafik analisis, tabel koefisien & uji statistik, serta popup perbandingan penjualan asli vs prediksi dengan paginasi.
- Menyimpan riwayat hasil analisis ke database untuk digunakan pada menu Prediksi dan Laporan.

### 5. Prediksi Penjualan
- **Prediksi Satuan (Manual):** Memperkirakan jumlah produk terjual untuk produk dan bulan/tahun tertentu menggunakan model regresi tersimpan.
- **Prediksi Otomatis (1 Tahun):** Menghitung proyeksi penjualan 12 bulan sekaligus untuk seluruh produk aktif berdasarkan data historis bulan sebelumnya, lengkap dengan tabel matriks rekap 12 bulan dan simpan massal ke riwayat.
- Data prediksi disimpan terpisah dan tidak mengubah data penjualan asli.

### 6. Laporan (PDF & Excel)
- Filter berdasarkan rentang bulan, produk, dan hasil analisis regresi tersimpan.
- Pratinjau langsung di aplikasi serta unduh dokumen **PDF** dan **Excel (`.xlsx`)** siap cetak.

### 7. Manajemen Hak Akses
- **Admin:** Akses penuh ke seluruh menu (Dashboard, Data Produk, Data Penjualan, Analisis Regresi, Prediksi Penjualan, Laporan).
- **Owner:** Akses baca-saja untuk memantau **Dashboard** dan mengunduh **Laporan** (PDF/Excel).

---

## Prasyarat

- **Python 3.10+** (disarankan Python 3.12)
- **MariaDB / MySQL** (misalnya melalui XAMPP)

---

## Instalasi & Menjalankan Secara Lokal

### 1. Clone Repository & Siapkan Virtual Environment

```bash
git clone https://github.com/bnwsolusind/Saggy_sport_clothing.git
cd Saggy_sport_clothing
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Untuk Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Konfigurasi Database (`.env`)

Salin file contoh konfigurasi dan sesuaikan dengan koneksi MariaDB/MySQL lokal Anda:

```bash
cp .env.example .env
```

Isi file `.env`:

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=saggy_sport_clothing
DB_USER=root
DB_PASSWORD=
DB_CONNECT_TIMEOUT=5
```

### 3. Buat Database & Impor Struktur Tabel

Pastikan service **MySQL / MariaDB** sudah berjalan, lalu jalankan:

```bash
mysql -u root -e "CREATE DATABASE IF NOT EXISTS saggy_sport_clothing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -u root saggy_sport_clothing < database/schema.sql
```

*(Jika memakai XAMPP di macOS, binary `mysql` biasanya berada di `/Applications/XAMPP/xamppfiles/bin/mysql`. Struktur tabel juga dapat diimpor langsung melalui phpMyAdmin.)*

Verifikasi koneksi database:

```bash
python scripts/check_database.py
```

### 4. Buat Akun Pengguna

Buat akun **Admin** dan **Owner** menggunakan script CLI (password disimpan terenkripsi dengan `bcrypt`):

```bash
python scripts/create_user.py
```

Atau langsung lewat argumen:

```bash
python scripts/create_user.py <username> <password> admin
python scripts/create_user.py <username> <password> owner
```

### 5. Jalankan Aplikasi

```bash
streamlit run app.py
```

Buka URL yang tampil di terminal (default: `http://localhost:8501`).

---

## Struktur Proyek

```text
├── app.py                     # Entry point & navigasi aplikasi Streamlit
├── config.py                  # Pembacaan konfigurasi environment (.env)
├── requirements.txt           # Daftar dependensi Python
├── database/
│   ├── schema.sql             # Struktur tabel lengkap MariaDB/MySQL
│   └── migrations/            # File migrasi tambahan untuk database lama
├── scripts/
│   ├── check_database.py      # Cek koneksi & tabel database
│   ├── create_user.py         # Membuat akun Admin / Owner
│   └── backfill_nilai_penjualan.py
├── src/
│   ├── auth.py                # Autentikasi & hashing password (bcrypt)
│   ├── db.py                  # Koneksi database MariaDB/MySQL
│   ├── permissions.py         # Pengaturan hak akses Admin & Owner
│   ├── ui_theme.py            # Styling antarmuka modern
│   ├── pages/                 # Halaman UI (dashboard, products, sales, regression, predictions, reports)
│   ├── repositories/          # Query database
│   └── services/              # Logika bisnis, perhitungan OLS, export/import Excel & PDF
└── tests/                     # Unit test & integration test
```

---

## Backup & Restore Database

**Backup:**

```bash
mysqldump -u root saggy_sport_clothing > backup_saggy_sport_clothing.sql
```

**Restore:**

```bash
mysql -u root saggy_sport_clothing < backup_saggy_sport_clothing.sql
```

*(Tambahkan `-p` jika user `root` MariaDB/MySQL Anda menggunakan password.)*

---

## Pengujian

Menjalankan unit test:

```bash
python -m unittest discover -s tests -v
```

Menjalankan seluruh unit test beserta pengujian integrasi MariaDB lokal:

```bash
RUN_MYSQL_INTEGRATION=1 python -m unittest discover -s tests -v
```
