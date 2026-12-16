-- Saggy Sport Clothing — skema Phase 2
-- Jalankan dengan kredensial lingkungan MariaDB Anda melalui klien mysql.

CREATE DATABASE IF NOT EXISTS saggy_sport_clothing
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE saggy_sport_clothing;

CREATE TABLE IF NOT EXISTS users (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    username VARCHAR(80) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'owner') NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login_at DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_users_username (username),
    KEY idx_users_role_active (role, is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS produk (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    kode_produk VARCHAR(40) NOT NULL,
    nama_produk VARCHAR(150) NOT NULL,
    harga_jual DECIMAL(24,4) NULL COMMENT 'Harga jual per unit (Rupiah)',
    deskripsi TEXT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_produk_kode (kode_produk),
    UNIQUE KEY uq_produk_nama (nama_produk),
    KEY idx_produk_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS penjualan (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    produk_id BIGINT UNSIGNED NOT NULL,
    tahun SMALLINT UNSIGNED NOT NULL,
    bulan TINYINT UNSIGNED NOT NULL,
    jumlah_produksi INT UNSIGNED NULL COMMENT 'X1: unit; NULL hanya jika belum tersedia dari sumber',
    nilai_penjualan DECIMAL(24,4) NULL COMMENT 'X2 model3: Nilai Penjualan Rupiah',
    jumlah_transaksi INT UNSIGNED NULL COMMENT 'X2 model2/X3 model3: transaksi',
    jumlah_terjual INT UNSIGNED NULL COMMENT 'Y: unit; NULL hanya jika belum tersedia dari sumber',
    data_scope ENUM('research', 'operasional') NOT NULL DEFAULT 'operasional',
    catatan_sumber VARCHAR(500) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_penjualan_produk_periode (produk_id, tahun, bulan),
    KEY idx_penjualan_periode (tahun, bulan),
    CONSTRAINT fk_penjualan_produk FOREIGN KEY (produk_id)
        REFERENCES produk (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_penjualan_bulan CHECK (bulan BETWEEN 1 AND 12)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS hasil_regresi (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    created_by BIGINT UNSIGNED NOT NULL,
    model_name VARCHAR(120) NOT NULL DEFAULT 'Regresi Linear Berganda',
    model_version VARCHAR(80) NOT NULL,
    waktu_analisis DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    jumlah_observasi INT UNSIGNED NOT NULL DEFAULT 0,
    train_mulai DATE NULL,
    train_selesai DATE NULL,
    test_mulai DATE NULL,
    test_selesai DATE NULL,
    jumlah_baris_latih INT UNSIGNED NOT NULL,
    jumlah_baris_uji INT UNSIGNED NOT NULL,
    model_type ENUM('2_variable', '3_variable') NOT NULL DEFAULT '2_variable',
    konstanta_a DECIMAL(24,10) NOT NULL,
    koefisien_b1 DECIMAL(24,10) NOT NULL,
    koefisien_b2 DECIMAL(24,10) NOT NULL,
    koefisien_b3 DECIMAL(24,10) NULL,
    persamaan_regresi VARCHAR(500) NULL,
    r2 DECIMAL(18,10) NULL COMMENT 'R-squared pada data training',
    adjusted_r2 DECIMAL(18,10) NULL COMMENT 'Adjusted R-squared pada data training',
    r2_test DECIMAL(18,10) NULL COMMENT 'R-squared pada data testing berbasis waktu',
    mae DECIMAL(24,10) NULL,
    mse DECIMAL(28,10) NULL,
    rmse DECIMAL(24,10) NULL,
    mape DECIMAL(18,10) NULL,
    konfigurasi_json LONGTEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_regresi_created (waktu_analisis),
    CONSTRAINT fk_regresi_user FOREIGN KEY (created_by)
        REFERENCES users (id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS hasil_regresi_produk (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    hasil_regresi_id BIGINT UNSIGNED NOT NULL,
    produk_id BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_hasil_regresi_produk (hasil_regresi_id, produk_id),
    KEY idx_hasil_regresi_produk_produk (produk_id),
    CONSTRAINT fk_hasil_regresi_produk_analisis
        FOREIGN KEY (hasil_regresi_id) REFERENCES hasil_regresi (id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_hasil_regresi_produk_produk
        FOREIGN KEY (produk_id) REFERENCES produk (id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS hasil_prediksi (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    produk_id BIGINT UNSIGNED NOT NULL,
    model_id BIGINT UNSIGNED NOT NULL,
    created_by BIGINT UNSIGNED NOT NULL,
    tahun SMALLINT UNSIGNED NOT NULL,
    bulan TINYINT UNSIGNED NOT NULL,
    jumlah_produksi INT UNSIGNED NOT NULL,
    nilai_penjualan DECIMAL(24,4) NULL COMMENT 'X2 model3 dalam juta Rupiah',
    jumlah_transaksi INT UNSIGNED NOT NULL,
    prediksi_kontinu DECIMAL(38,20) NOT NULL,
    prediksi_pembulatan BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_prediksi_produk_periode (produk_id, tahun, bulan),
    KEY idx_prediksi_periode (tahun, bulan),
    KEY idx_prediksi_produk (produk_id),
    CONSTRAINT fk_prediksi_produk FOREIGN KEY (produk_id)
        REFERENCES produk (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_prediksi_model FOREIGN KEY (model_id)
        REFERENCES hasil_regresi (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_prediksi_user FOREIGN KEY (created_by)
        REFERENCES users (id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_prediksi_bulan CHECK (bulan BETWEEN 1 AND 12)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
