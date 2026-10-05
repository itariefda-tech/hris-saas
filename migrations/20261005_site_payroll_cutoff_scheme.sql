-- Migration: Add payroll_cutoff_scheme to sites table
-- Supports:
--   'MONTH_END': 1 - Akhir Bulan (Default & Fallback)
--   'MID_MONTH': 16 - 15 Bulan Berikutnya

ALTER TABLE sites ADD COLUMN payroll_cutoff_scheme TEXT DEFAULT 'MONTH_END';
UPDATE sites SET payroll_cutoff_scheme = 'MONTH_END' WHERE payroll_cutoff_scheme IS NULL OR payroll_cutoff_scheme = '';
