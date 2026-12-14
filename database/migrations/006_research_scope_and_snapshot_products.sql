USE saggy_sport_clothing;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'penjualan' AND COLUMN_NAME = 'data_scope'
);
SET @ddl = IF(@column_exists = 0,
    "ALTER TABLE penjualan ADD COLUMN data_scope ENUM('research', 'operasional') NULL DEFAULT NULL AFTER jumlah_terjual",
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

UPDATE penjualan
SET data_scope = 'research'
WHERE data_scope IS NULL
    AND tahun = 2025
    AND bulan BETWEEN 1 AND 12;

UPDATE penjualan
SET data_scope = 'operasional'
WHERE data_scope IS NULL;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'penjualan' AND COLUMN_NAME = 'data_scope'
);
SET @ddl = IF(@column_exists = 1,
    "ALTER TABLE penjualan MODIFY COLUMN data_scope ENUM('research', 'operasional') NOT NULL DEFAULT 'operasional'",
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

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

SELECT 'Migration schema 006 selesai; jalankan scripts/migrate_006.py untuk backfill snapshot-produk.' AS informasi;
