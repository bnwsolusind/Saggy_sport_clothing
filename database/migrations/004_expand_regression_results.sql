-- Phase 5: tambah ringkasan yang diperlukan untuk evaluasi time-based split.
-- Aman dijalankan ulang dan tidak menghapus/mengubah hasil analisis yang sudah ada.
USE saggy_sport_clothing;

SET @column_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'jumlah_observasi');
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_regresi ADD COLUMN jumlah_observasi INT UNSIGNED NOT NULL DEFAULT 0 AFTER waktu_analisis',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'persamaan_regresi');
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_regresi ADD COLUMN persamaan_regresi VARCHAR(500) NULL AFTER koefisien_b2',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'adjusted_r2');
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_regresi ADD COLUMN adjusted_r2 DECIMAL(18,10) NULL AFTER r2',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SET @column_exists = (SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_regresi' AND COLUMN_NAME = 'r2_test');
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE hasil_regresi ADD COLUMN r2_test DECIMAL(18,10) NULL AFTER adjusted_r2',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;
