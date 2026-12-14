USE saggy_sport_clothing;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'produk' AND COLUMN_NAME = 'harga_jual'
);
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE produk ADD COLUMN harga_jual DECIMAL(24,4) NULL COMMENT ''Harga jual per unit (Rupiah)'' AFTER nama_produk',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;

SELECT 'Migration 008 schema selesai: kolom produk.harga_jual siap digunakan.' AS informasi;

