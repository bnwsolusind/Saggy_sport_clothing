# Saggy Sport Clothing — Sistem Analisis & Prediksi Penjualan

Aplikasi web berbasis **Python**, **Streamlit**, dan **MariaDB/MySQL** untuk pengelolaan data produk, pencatatan penjualan bulanan, analisis regresi linear berganda (2 dan 3 variabel), prediksi penjualan, serta ekspor laporan PDF dan Excel bagi **Toko Sablon Saggy Sport Clothing**.

---

## Cara Instalasi

### 1. Prasyarat
- **Python 3.10+** (disarankan Python 3.12)
- **XAMPP** atau server **MariaDB / MySQL**

### 2. Clone Repository & Install Dependensi

**macOS / Linux:**
```bash
git clone https://github.com/bnwsolusind/Saggy_sport_clothing.git
cd Saggy_sport_clothing
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/bnwsolusind/Saggy_sport_clothing.git
cd Saggy_sport_clothing
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Konfigurasi File `.env`

Salin `.env.example` menjadi `.env`:
```bash
cp .env.example .env
```

Sesuaikan pengaturan database lokal di dalam `.env`:
```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=saggy_sport_clothing
DB_USER=root
DB_PASSWORD=
DB_CONNECT_TIMEOUT=5
```

### 4. Buat Database & Impor Struktur Tabel

1. Jalankan service **MySQL / MariaDB** di XAMPP Control Panel.
2. Buat database `saggy_sport_clothing` dan impor `database/schema.sql`:
   ```bash
   mysql -u root -e "CREATE DATABASE IF NOT EXISTS saggy_sport_clothing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
   mysql -u root saggy_sport_clothing < database/schema.sql
   ```
   *(Di macOS dengan XAMPP, perintah `mysql` berada di `/Applications/XAMPP/xamppfiles/bin/mysql`. Struktur tabel juga dapat diimpor melalui phpMyAdmin.)*
3. Pastikan koneksi berhasil:
   ```bash
   python scripts/check_database.py
   ```

### 5. Buat Akun Login (`admin` & `owner`)

```bash
python scripts/create_user.py admin admin admin
python scripts/create_user.py owner owner owner
```
*(Ganti username dan password sesuai kebutuhan; password disimpan dalam bentuk hash `bcrypt`.)*

### 6. Jalankan Aplikasi

```bash
streamlit run app.py
```
Buka browser dan akses **http://localhost:8501**.

---

## Cara Penggunaan

### Hak Akses Peran
- **Admin:** Memiliki akses penuh ke seluruh menu (**Dashboard**, **Data Produk**, **Data Penjualan**, **Analisis Regresi**, **Prediksi Penjualan**, dan **Laporan**).
- **Owner:** Memiliki akses pantau baca-saja untuk melihat **Dashboard** serta melihat dan mengunduh **Laporan** (PDF & Excel).

### Panduan Tiap Menu

1. **📊 Dashboard**
   - Menampilkan ringkasan KPI (Total Produksi, Total Transaksi, Produk Terjual, Jumlah Produk, Jumlah Catatan), grafik tren penjualan bulanan, perbandingan antarproduk, serta tabel **Ringkasan Penjualan & Arah Tren per Produk** (`Naik`, `Fluktuatif`, `Menurun`).
   - Gunakan filter **Tahun**, **Bulan**, dan **Nama Produk** untuk menyaring tampilan data.

2. **📦 Data Produk**
   - **Input Satuan:** Klik **➕ Tambah Produk**, isi Kode Produk, Nama Produk, Harga Jual (Rp), Deskripsi, dan Status. Gunakan ikon **✏️** untuk mengubah atau **🗑️** untuk menghapus pada kolom **Aksi**.
   - **Import Massal:** Klik **📤 Import** → klik **📄 Unduh Template Excel Produk** → isi data produk → unggah file `.xlsx` atau `.csv` → klik **🚀 Proses Import Produk**.
   - **Export:** Klik **📥 Export** untuk mengunduh seluruh data produk dalam format Excel.

3. **🧾 Data Penjualan**
   - **Input Satuan:** Klik **➕ Tambah Penjualan**, pilih produk, bulan/tahun, masukkan Jumlah Produksi, Jumlah Transaksi, dan Jumlah Terjual. Kolom **Nilai Penjualan** bersifat opsional — jika dikosongkan, sistem otomatis menghitung `Harga Jual Produk × Jumlah Terjual`.
   - **Import Massal:** Klik **📤 Import** → klik **📄 Unduh Template Excel Penjualan** → isi data penjualan (mendukung format rekap bulanan maupun format catatan harian yang otomatis direkap per bulan) → unggah `.xlsx` atau `.csv` → klik **🚀 Proses Import Penjualan**.
   - **Export:** Klik **📥 Export** untuk mengunduh data penjualan dalam format Excel.

4. **📈 Analisis Regresi**
   - Buka menu **Analisis Regresi**, lalu pilih metode pada dropdown **Pilih Metode Regresi**:
     - **Regresi 2 Variabel:** menggunakan Produksi & Transaksi.
     - **Regresi 3 Variabel:** menggunakan Produksi, Nilai Penjualan (juta Rupiah), & Transaksi.
   - Persamaan regresi, tingkat akurasi (`R²`, `Adjusted R²`, `MAE`, `MSE`, `RMSE`, `MAPE`), grafik analisis, rincian koefisien statistik, serta popup tabel data historis dan perbandingan asli vs prediksi akan dihitung otomatis dari seluruh data penjualan.
   - Klik **💾 Simpan Hasil** agar model dapat digunakan pada menu **Prediksi Penjualan** dan **Laporan**.

5. **🎯 Prediksi Penjualan**
   - Pilih model regresi tersimpan pada dropdown bagian atas.
   - **Tab Prediksi Satuan (Manual):** Pilih produk, bulan dan tahun target, masukkan rencana Jumlah Produksi, Nilai Penjualan (khusus 3 variabel), dan Jumlah Transaksi → klik **Hitung prediksi** → klik **Simpan prediksi**.
   - **Tab Prediksi Otomatis (1 Tahun):** Pilih Tahun Target dan Tahun Data Acuan Historis → klik **🚀 Hitung Prediksi 1 Tahun** untuk melihat tabel matriks prediksi 12 bulan bagi seluruh produk aktif → klik **💾 Simpan Semua Prediksi ke Riwayat**.

6. **📄 Laporan**
   - Tentukan rentang bulan, produk, dan hasil analisis regresi yang ingin disertakan.
   - Tinjau isi laporan pada tab pratinjau, lalu klik **📥 Unduh Laporan PDF** atau **📊 Unduh Laporan Excel**.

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

---

## Pengujian

```bash
python -m unittest discover -s tests -v
```
Untuk menyertakan pengujian integrasi MariaDB lokal:
```bash
RUN_MYSQL_INTEGRATION=1 python -m unittest discover -s tests -v
```
