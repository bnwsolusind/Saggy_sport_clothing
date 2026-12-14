-- Migrasi Phase 3: tambahkan kode produk pada tabel Phase 2 yang sudah ada.
USE saggy_sport_clothing;

SET @column_exists = (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'produk' AND COLUMN_NAME = 'kode_produk'
);
SET @ddl = IF(@column_exists = 0,
    'ALTER TABLE produk ADD COLUMN kode_produk VARCHAR(40) NULL AFTER id',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl;
EXECUTE migration_stmt;
DEALLOCATE PREPARE migration_stmt;

UPDATE produk
SET kode_produk = CONCAT('PRD-', LPAD(id, 5, '0'))
WHERE kode_produk IS NULL OR TRIM(kode_produk) = '';

SET @index_exists = (
    SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'produk' AND INDEX_NAME = 'uq_produk_kode'
);
SET @ddl = IF(@index_exists = 0,
    'ALTER TABLE produk ADD UNIQUE KEY uq_produk_kode (kode_produk)',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl;
EXECUTE migration_stmt;
DEALLOCATE PREPARE migration_stmt;

ALTER TABLE produk MODIFY COLUMN kode_produk VARCHAR(40) NOT NULL;
