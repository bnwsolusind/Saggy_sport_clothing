-- PHASE 6: pertahankan presisi estimasi desimal dan cegah prediksi ganda
-- untuk produk-periode yang sama. Tidak menghapus baris prediksi yang sudah ada.
USE saggy_sport_clothing;

ALTER TABLE hasil_prediksi
    MODIFY COLUMN prediksi_kontinu DECIMAL(38,20) NOT NULL;

SET @index_exists = (SELECT COUNT(*) FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'hasil_prediksi'
      AND INDEX_NAME = 'uq_prediksi_produk_periode');
SET @ddl = IF(@index_exists = 0,
    'ALTER TABLE hasil_prediksi ADD UNIQUE KEY uq_prediksi_produk_periode (produk_id, tahun, bulan)',
    'SELECT 1');
PREPARE migration_stmt FROM @ddl; EXECUTE migration_stmt; DEALLOCATE PREPARE migration_stmt;
