USE saggy_sport_clothing;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'penjualan' AND COLUMN_NAME = 'nilai_penjualan'
);
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE penjualan ADD COLUMN nilai_penjualan DECIMAL(24,4) NULL AFTER jumlah_produksi',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_prediksi' AND COLUMN_NAME = 'nilai_penjualan'
);
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_prediksi ADD COLUMN nilai_penjualan DECIMAL(24,4) NULL AFTER jumlah_produksi',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'model_type'
);
SET @ddl = IF(@column_exists = 0,
    "ALTER TABLE hasil_regresi ADD COLUMN model_type ENUM('2_variable','3_variable') NOT NULL DEFAULT '2_variable' AFTER jumlah_baris_uji",
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'koefisien_b3'
);
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_regresi ADD COLUMN koefisien_b3 DECIMAL(24,10) NULL AFTER koefisien_b2',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

UPDATE hasil_regresi
SET model_type = '2_variable'
WHERE model_type IS NULL OR model_type = '';

SELECT 'Migration 007 schema selesai. X2 revenue harus diisi hanya dari sumber historis terverifikasi.' AS informasi;
