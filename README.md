# Saggy Sport Clothing

Sistem Analisis dan Prediksi Tren Penjualan Saggy Sport Clothing berbasis **Python + Streamlit + MariaDB/MySQL**. Aplikasi mempertahankan data historis 8 produk dan 96 observasi bulanan Januari–Desember 2025, analisis regresi linear berganda, prediksi terpisah dari penjualan aktual, serta laporan PDF dan Excel.

## Fitur

### Admin

- Dashboard KPI, tren bulanan, perbandingan produk, dan filter.
- Mengelola produk: list/search/filter, tambah, edit, hapus, status aktif.
- Mengelola penjualan aktual: list/filter, tambah, edit, hapus; satu observasi per produk-periode.
- Menjalankan dan menyimpan snapshot regresi.
- Membuat, memperbarui, menghapus prediksi rencana.
- Melihat dan mengunduh seluruh laporan.
- Membuat akun Admin/Owner melalui script CLI; `scripts/create_user.py` tidak membuat kredensial default.

### Owner

- Melihat dashboard, produk, penjualan aktual, snapshot regresi tersimpan, riwayat prediksi, dan laporan.
- Mengunduh PDF/Excel.
- Tidak dapat membuat, mengubah, menghapus, mengimpor, atau menjalankan model/prediksi. Pemeriksaan hak akses diterapkan di `src/permissions.py` dan lapisan service, bukan hanya menyembunyikan tombol.

### Analisis dan prediksi

- Model: `Y = a + b1X1 + b2X2`.
- X1 = Jumlah Produksi.
- X2 = Jumlah Transaksi.
- Y = Jumlah Produk Terjual.
- X1/X2/Y historis tidak dicampur harga, omzet, atau nilai penjualan moneter.
- Split kronologis: 72 baris latih Januari–September 2025; 24 baris uji Oktober–Desember 2025.
- Koefisien menunjukkan **hubungan statistik, bukan bukti sebab-akibat**.
- Data pengujian hanya mencakup **Oktober–Desember 2025**.
- Prediksi memakai snapshot `hasil_regresi` terakhir; hasil menyimpan `model_id`.
- Estimasi kontinu desimal disimpan; `prediksi_pembulatan` memakai `ROUND_HALF_UP`.
- Prediksi perencanaan **bukan penjualan aktual** dan tidak masuk rekap aktual.
- Produk + periode (`produk_id`, `tahun`, `bulan`) hanya boleh memiliki satu prediksi; perubahan harus lewat update eksplisit.
- Contoh pembanding: Baju Event/Komunitas, Januari 2027, X1=200, X2=30, estimasi sekitar **194,08 unit**, pembulatan **194 unit**, memakai koefisien snapshot PHASE 5.

### Laporan

PDF dan Excel memuat data produk, penjualan aktual, rekap bulanan, rekap per produk, snapshot regresi, dan riwayat prediksi. Filter tanggal awal/akhir diterapkan per bulan; filter produk; pilihan snapshot. Angka Indonesia dipakai pada PDF; sel numerik Excel tetap numerik. Header/footer, nomor halaman PDF, sumber data, periode, dan penanda prediksi terpisah disertakan. PDF/Excel dapat dibuat saat snapshot atau prediksi kosong.

## Persiapan lokal

### 1. Sistem dan dependency

- Python **3.12**.
- **MariaDB** XAMPP yang sudah berjalan (MySQL-compatible; versi audit MariaDB 10.4.28).
- Dependency Python: `streamlit`, `plotly`, `scikit-learn`, `statsmodels`, `numpy`, `mysql-connector-python`, `bcrypt`, `python-dotenv`, `reportlab`, `openpyxl`, `pypdf`; lihat `requirements.txt`. NumPy dipakai oleh perhitungan. Pandas tidak diwajibkan oleh source Phase 1–8.
- Windows PowerShell commands dapat disesuaikan; contoh berikut memakai shell Unix/macOS.

```bash
cd /path/to/SAGGY_SPORT_CLOTHING
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows:

```powershell
cd C:\path\to\SAGGY_SPORT_CLOTHING
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Konfigurasi `.env`

Salin contoh lalu sesuaikan konfigurasi lokal. Jangan commit `.env`, database dump berisi data sensitif, password, key, atau secret. `.env` sudah masuk `.gitignore`; `.env.example` hanya placeholder.

```bash
cp .env.example .env
```

```powershell
copy .env.example .env
```

Isi `.env`:

```dotenv
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=saggy_sport_clothing
DB_USER=root
DB_PASSWORD=
DB_CONNECT_TIMEOUT=5
```

- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_CONNECT_TIMEOUT`.
- XAMPP default sering `DB_USER=root`, `DB_PASSWORD=`, port `3306`.
- Jika database MariaDB/MySQL memiliki password, masukkan hanya di `.env` lokal, bukan source code atau command history bila memungkinkan.
- `DB_CONNECT_TIMEOUT` bilangan bulat positif.

### 3. Pembuatan database

Start MariaDB dari XAMPP. Buat database `saggy_sport_clothing` dengan karakter `utf8mb4`. `database/schema.sql` juga memuat `CREATE DATABASE IF NOT EXISTS`; ini langkah eksplisit untuk instalasi baru:

```bash
mysql -u root -e "CREATE DATABASE IF NOT EXISTS saggy_sport_clothing CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

Gunakan `mariadb` sebagai pengganti `mysql` jika hanya binary MariaDB tersedia. Pada XAMPP macOS/Linux binary sering berada di `/Applications/XAMPP/bin` atau `/opt/lampp/bin`. Jika root memiliki password, tambahkan `-p` dan masukkan password secara interaktif.

### 4. Schema dan migration

**Database baru:** jalankan schema. `schema.sql` membuat tabel `users`, `produk`, `penjualan`, `hasil_regresi`, `hasil_prediksi`; tabel `produk.kode_produk`, hasil regresi Phase 5, dan unique prediction Phase 6 sudah termasuk. Tidak perlu re-run migration pada schema baru.

```bash
mysql -u root < database/schema.sql
```

**Database Phase 2 lama:** backup dahulu, jalankan schema bila perlu membuat tabel yang belum ada, lalu jalankan migration **berurutan**:

```bash
mysql -u root < database/migrations/003_add_product_code.sql
mysql -u root < database/migrations/004_expand_regression_results.sql
mysql -u root < database/migrations/005_prediction_history_unique.sql
mysql -u root < database/migrations/006_research_scope_and_snapshot_products.sql
python scripts/migrate_006.py
```

- `003_add_product_code.sql`: tambah `kode_produk`, backfill kode internal `PRD-xxxxx`, unique key; tidak menghapus produk.
- `004_expand_regression_results.sql`: `jumlah_observasi`, `persamaan_regresi`, `adjusted_r2`, `r2_test`, tambah kolom bila belum ada.
- `005_prediction_history_unique.sql`: presisi `DECIMAL(38,20)`, unique `(produk_id,tahun,bulan)`; **tidak menghapus prediksi**. Jika duplikat historis mencegah unique key, bersihkan duplikasi secara terverifikasi terlebih dahulu; jangan biarkan script menghapusnya diam-diam.
- `006_research_scope_and_snapshot_products.sql` + `scripts/migrate_006.py`: `penjualan.data_scope` `research`/`operasional`; backfill research; `hasil_regresi_produk` FK `ON DELETE RESTRICT`, unique snapshot-produk; backfill + verifikasi referensi `konfigurasi_json` snapshot lama termasuk snapshot permanen; **tidak mengubah isi snapshot/hasil regresi**. MariaDB XAMPP 10.4 tidak memerlukan `JSON_TABLE` karena backfill memakai Python. Pada DB kosong `migrate_006.py` aman dijalankan ulang.
  **Catatan migration:** backup; pada DB lama verifikasi terlebih dahulu tidak ada `operasional` dalam periode research + semua referensi produk dapat dipetakan. Saat ini migration `006` backfill `research` untuk observasi `tahun=2025` `bulan=1–12`, `operasional` lainnya; karena itu wajib check `COUNT=96`, `research=96`, `operasional`, totals + matching CSV sebelum migrasi. Jangan menebak relasi yang tidak ditemukan.
- Migration dapat dijalankan ulang jika kondisi tabel sesuai; tetap backup dan periksa `information_schema`. Jika migration gagal karena duplikasi atau data lama tidak valid, hentikan dan inspeksi data, jangan `DROP TABLE`.
- Nama database `saggy_sport_clothing`, schema dan `.env` `DB_NAME` harus sama.

### 5. Import data penelitian

CSV sumber read-only: `data/data_penelitian.csv`. Format header `bulan`, `nama_produk`, `X1 (Jumlah Produksi)`, `X2 (Jumlah Transaksi)`, `Y (Jumlah Produk Terjual)`. Sumber penelitian PDF + CSV Phase 1 sudah diverifikasi; jangan mengubah CSV, memasukkan data uji ke tabel research, atau mengganti variabel.

```bash
python scripts/import_research_data.py
```

- 96 baris data; 8 produk; 12 bulan 2025 per produk; periode Januari–Desember 2025.
- Tidak ada observasi `(nama_produk,bulan)` duplikat; DB unique `(produk_id,tahun,bulan)`.
- Produk research awal dibuat hanya jika belum ada; product code internal `PRD-001` … `PRD-008`.
- Re-run aman bila semua baris sama; baris matching tidak disisipkan ulang; baris hilang dapat ditambahkan; **baris DB berbeda dari CSV tidak ditimpa**, seluruh transaksi rollback.
- Data lain di `penjualan` harus dipisahkan; tidak boleh memasukkan test data. Jangan mengubah `data/data_penelitian.csv`.
- Verifikasi invarian research jika database khusus research:
  - produk = **8**
  - observasi = **96**
  - X1 Jumlah Produksi = **7.561**
  - X2 Jumlah Transaksi = **1.296**
  - Y Jumlah Produk Terjual = **7.323**
  - tidak ada duplikasi produk-periode
  - data aktual tidak bercampur prediksi.

### 6. Membuat akun Admin dan Owner

Tidak ada akun bawaan, username, password, atau secret default. Buat akun hanya jika pengguna meminta, melalui script interaktif. Kata sandi tidak ditampilkan, minimum **10 karakter**, maksimum **72 byte**, disimpan **bcrypt** hash. Password harus dihasilkan pengguna, bukan ditulis di source code atau `.env` sebagai plaintext aplikasi.

```bash
python scripts/create_user.py
```

Isi username, pilih `admin`, kata sandi, dan ulang kata sandi; jalankan kembali untuk membuat `owner`. Username unik maksimum 80 karakter. `is_active=TRUE`. Akun nonaktif tidak dapat login; menonaktifkan/memulihkan akun harus dilakukan melalui administrator database secara hati-hati karena script ini hanya create. Peran hanya `admin`/`owner`. Login error tidak membedakan username salah, password salah, atau akun nonaktif. Logout menghapus session login + session transient. Session tidak menyimpan password; password DB dibaca dari `.env`, bukan hardcoded.

### 7. Jalankan aplikasi

```bash
python scripts/check_database.py
streamlit run app.py
```

Dengan virtual environment tidak diaktivasi:

```bash
.venv/bin/python scripts/check_database.py
.venv/bin/streamlit run app.py
```

Buka URL lokal yang ditampilkan Streamlit. Login Admin/Owner. Menu: **Dashboard**, **Data Produk**, **Data Penjualan**, **Analisis Regresi**, **Prediksi Penjualan**, **Laporan**.

Workflow Admin dasar:

1. Periksa produk + penjualan historis.
2. **Analisis Regresi → Jalankan analisis dan simpan snapshot**.
3. Buat prediksi dari snapshot; cek produk + periode duplikat; update eksplisit bila sudah ada.
4. Buat PDF/Excel; hasil prediksi ditandai terpisah.

Jika database tidak tersedia, periksa MariaDB running, `.env`, schema/migration, permissions DB, dan `scripts/check_database.py`; jangan menghapus data untuk memperbaiki koneksi. Kondisi data kosong ditampilkan; regresi memerlukan research 96 observasi valid; prediksi memerlukan snapshot; laporan kosong tetap dapat diekspor.

## Backup dan restore database

Lakukan backup sebelum migration, perubahan massal, restore, atau pembersihan. Simpan backup **di luar repository**; backup dapat memuat data pribadi dan credential-adjacent data. Backup `.env` secara terpisah hanya jika memang diperlukan; jangan commit secret. Untuk research CSV, checksum/copy read-only terpisah jika perlu; jangan mengubah source.

### Backup

Stop aplikasi/user write sementara. Buat nama file dengan timestamp; sesuaikan username/database. `mysqldump` atau `mariadb-dump`. Jika root memiliki password, tambahkan `-p`. Jika root XAMPP tidak memiliki password, omit `-p`.

```bash
mysqldump -u root -p saggy_sport_clothing > saggy_sport_clothing_YYYYMMDD_HHMMSS.sql
```

```bash
mariadb-dump -u root -p saggy_sport_clothing > saggy_sport_clothing_YYYYMMDD_HHMMSS.sql
```

Verifikasi file backup tidak kosong dan bisa dibaca; test restore ke scratch database terpisah.

### Restore

**Peringatan:** restore dapat menimpa atau menggabungkan data; konflik constraint dapat menggagalkan restore setengah jalan. Pastikan backup verified, stop aplikasi, buat target kosong atau verified scratch DB, dan jangan restore ke production sebelum check. Dump perlu memuat struktur + data. Restore bisa mengembalikan test data jika backup memuatnya.

```bash
mysql -u root -p saggy_sport_clothing < saggy_sport_clothing_YYYYMMDD_HHMMSS.sql
```

```bash
mariadb -u root -p saggy_sport_clothing < saggy_sport_clothing_YYYYMMDD_HHMMSS.sql
```

Untuk clean restore, buat database kosong `saggy_sport_clothing` (atau nama scratch), `USE`/target database itu, restore, lalu jalankan `scripts/check_database.py`, verifikasi schema migration + invarian research + users/snapshot/predictions. Jangan `DROP DATABASE` production kecuali eksplisit disetujui dan backup verified. `.env` tidak dipulihkan otomatis dari DB dump.

## Pengujian

Unit test:

```bash
python -m unittest discover -s tests -v
```

Unit + integration MariaDB/Streamlit:

```bash
RUN_MYSQL_INTEGRATION=1 python -m unittest discover -s tests -v
```

Windows PowerShell:

```powershell
$env:RUN_MYSQL_INTEGRATION = "1"
python -m unittest discover -s tests -v
```

- Integration memakai akun/product/sale/user fixture bernama sementara, periode test yang terpisah, DB scratch test, snapshot sementara, dan prediksi test; cleanup teardown. Importer test memakai scratch DB.
- Jangan menjalankan integration dengan data uji di DB research; **tidak ada test data permanen**.
- Research CSV tidak diubah. Setelah test periksa produk 8, penjualan 96, totals X1=7.561 X2=1.296 Y=7.323, tidak ada duplikat, snapshot/prediction permanen tidak dihapus, dan tidak ada test data tertinggal.
- PHASE 8 report: `docs/laporan-phase-8.md`.
