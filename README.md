# Saggy Sport Clothing — Sistem Analisis & Prediksi Penjualan

Aplikasi web berbasis **Python**, **Streamlit**, dan **MariaDB/MySQL** untuk pengelolaan produk dan penjualan, analisis regresi linear berganda, prediksi penjualan, serta ekspor laporan PDF dan Excel bagi **Toko Sablon Saggy Sport Clothing**.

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

Isi semua variabel koneksi di `.env` dengan nilai dari lingkungan MariaDB Anda. Aplikasi tidak menyediakan fallback host, nama database, username, password, atau timeout di kode.

### 4. Buat Database & Impor Struktur Tabel

1. Jalankan service **MySQL / MariaDB** di XAMPP Control Panel.
2. Impor `database/schema.sql` memakai akun dan host database dari `.env` (klien akan meminta password):
   ```bash
   set -a
   source .env
   set +a
   mysql --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password < database/schema.sql
   ```
   *(Di macOS dengan XAMPP, perintah `mysql` berada di `/Applications/XAMPP/xamppfiles/bin/mysql`. Struktur tabel juga dapat diimpor melalui phpMyAdmin.)*
3. Pastikan koneksi berhasil:
   ```bash
   python scripts/check_database.py
   ```

### 5. Terapkan Migrasi dan Impor Data Penelitian

Setelah database dibuat, jalankan berkas migrasi SQL yang tersedia secara berurutan sesuai nomor:
```bash
set -a
source .env
set +a
for migration in database/migrations/*.sql; do
  mysql --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password "$DB_NAME" < "$migration"
done
```

Impor dataset penelitian hanya jika verifikasi menunjukkan observasi penelitian belum dimuat. Script memeriksa 96 observasi dan menolak konflik tanpa menimpa data:
```bash
python scripts/import_research_data.py
```
Script bersifat idempotent untuk observasi yang sudah cocok; jangan menjalankannya untuk menimpa data operasional.

### 6. Buat Akun Login (`admin` & `owner`)

```bash
python scripts/create_user.py
```
Masukkan username, role, dan password ketika diminta. Password tidak ditulis pada perintah terminal dan disimpan sebagai hash `bcrypt`. Jalankan kembali untuk membuat akun kedua.

### 7. Jalankan Aplikasi

```bash
streamlit run app.py
```
Buka browser dan akses **http://localhost:8501**.

---

## Cara Penggunaan

### Hak Akses Peran
- **Admin:** Memiliki akses penuh ke seluruh menu (**Dashboard**, **Data Produk**, **Data Penjualan**, **Analisis Regresi**, **Prediksi Penjualan**, dan **Laporan**).
- **Owner/Pimpinan:** Dapat membuka **Dashboard/Beranda** dan melihat serta mengunduh **Laporan Prediksi Penjualan**. Owner tidak dapat membuka menu pengelolaan produk/penjualan, menjalankan analisis, atau membuat prediksi.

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
   - Admin memilih **Hitungan variabel** (2 atau 3), **Periode mulai/akhir**, dan produk yang akan dianalisis. Daftar periode dibuat dari semua data di database sehingga periode 2026 dan periode baru berikutnya ikut tersedia. Tabel pratinjau menampilkan observasi terpilih.
   - Model penelitian 2 variabel menggunakan X1 **Jumlah Produksi**, X2 **Jumlah Transaksi**, dan Y **Jumlah Produk Terjual**. Model eksploratif 3 variabel yang tersedia memakai nilai penjualan sebagai prediktor tambahan; hasilnya bukan model variabel penelitian yang disepakati.
   - Satu kumpulan data terpilih dipakai untuk menghitung koefisien serta metrik in-sample. Tidak ada pemisahan data latih dan uji; metrik ini tidak mengukur performa pada data baru.
   - Isi **Nama Analisis**, lalu klik **📊 Hitung Analisis** untuk melihat hasil. Setelah memeriksa persamaan dan metrik, klik **💾 Simpan Snapshot**. Nama tersebut digunakan di riwayat, pilihan model prediksi, dan laporan.

5. **🎯 Prediksi Penjualan**
   - Pilih model regresi tersimpan pada dropdown bagian atas. Snapshot lama yang memakai konfigurasi terdahulu tetap ditampilkan sesuai data saat snapshot dibuat.
   - **Tab Prediksi Satuan (Manual):** Pilih produk, bulan dan tahun target, masukkan rencana Jumlah Produksi, Nilai Penjualan (khusus 3 variabel), dan Jumlah Transaksi → klik **Hitung prediksi** → klik **Simpan prediksi**.
   - **Tab Prediksi Otomatis (1 Tahun):** Pilih Tahun Target dan Tahun Data Acuan Historis → klik **🚀 Hitung Prediksi 1 Tahun** untuk melihat tabel matriks prediksi 12 bulan bagi seluruh produk aktif → klik **💾 Simpan Semua Prediksi ke Riwayat**.

6. **📄 Laporan**
   - Tentukan rentang bulan, produk, dan hasil analisis regresi yang ingin disertakan.
   - Tinjau isi laporan pada tab pratinjau, lalu klik **📥 Unduh Laporan PDF** atau **📊 Unduh Laporan Excel**.

---

## Backup & Restore Database

**Backup:**
```bash
mysqldump --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password "$DB_NAME" > backup_saggy_sport_clothing.sql
```

**Restore:**
```bash
mysql --host="$DB_HOST" --port="$DB_PORT" --user="$DB_USER" --password "$DB_NAME" < backup_saggy_sport_clothing.sql
```
