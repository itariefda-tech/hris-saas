# PKWT Import Specification

Preview menerima `.xlsx`, membaca sheet pertama, mengabaikan kolom terbilang, mencocokkan Employee berdasarkan NIK dan Assignment aktif berdasarkan Employee + Project + Penempatan. Hasil setiap baris adalah `READY` atau `ERROR`; duplicate nomor surat ditolak. Preview tidak melakukan commit dan tidak membuat master data baru.

Commit import massal sengaja belum dibuka sampai token preview/idempotency dan konfirmasi pengguna diterapkan.
