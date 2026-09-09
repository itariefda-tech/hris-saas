---
title: Roster Matrix PDF Export Draft
document_type: execution
status: DRAFT
module: shift-work-mode
concern: roster-pdf-export
owner: shift-work-mode
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - app.py
  - templates/dashboard/admin_rosters.html
  - tests/
---

# Rancangan Export Matrix Roster ke PDF

> **DRAFT / BELUM DIIMPLEMENTASIKAN.** Dokumen ini adalah rencana execution, bukan
> deskripsi fitur runtime. Endpoint, renderer ReportLab, tombol PDF, dan keputusan UAT
> di bawah belum boleh dianggap tersedia sampai dibuktikan oleh code dan tests.

## Tujuan

Menyediakan export roster bulanan dari tab **Daftar Roster** menjadi dokumen PDF
berbentuk matriks Employee per tanggal, mengikuti format operasional jadwal tugas
seperti dokumen referensi pengguna.

Export harus tetap mengikuti authority roster canonical, tenant isolation, Site
operational, permission pengguna, dan publication/lock yang sudah tersedia.

## Titik Masuk UI

Tambahkan tombol **PDF** pada filter tab **Daftar Roster**, berdekatan dengan tombol
Apply.

Ketentuan tombol:

- menggunakan Bulan dan Site/Project dari filter Daftar Roster;
- disabled sampai Site dipilih;
- satu proses export hanya mencakup satu Site dan satu bulan;
- Employee filter dapat digunakan bila dibutuhkan untuk export terbatas;
- tidak membuat panel export baru;
- kegagalan validasi ditampilkan sebagai alert yang jelas.

## Format Dokumen

- Ukuran kertas: **A3 Landscape**.
- Satu file untuk satu Site dan satu bulan.
- Jumlah kolom tanggal mengikuti kalender aktual bulan tersebut.
- September 2026 menampilkan tanggal 1-30, bukan tanggal 31.
- Contoh nama file:
  `Jadwal_Shift_PT_Farmarindo_September_2026.pdf`.

### Header

Header dokumen memuat:

- logo perusahaan;
- judul `SCHEDULE / JADWAL TUGAS SECURITY` atau judul operasional yang
  dikonfigurasi;
- nama perusahaan penyedia tenaga kerja;
- Project/Site;
- periode awal dan akhir bulan;
- nomor dokumen jika tersedia.

Label Project pada dokumen tetap merupakan representasi UI dari Site canonical.
Tidak dibuat owner atau persistence Project kedua.

### Matriks Roster

Kolom utama:

1. No.
2. Nama Employee.
3. Jabatan.
4. Tanggal 1 sampai hari terakhir bulan.
5. H.K atau jumlah hari kerja.

Aturan isi:

- kode Shift berasal dari `code` Shift yang tersimpan;
- Off Day ditampilkan sebagai `O`;
- sel Off Day diberi latar merah;
- shift kerja menggunakan latar normal;
- jika ada kode yang bertabrakan, gunakan kode unik maksimal dua karakter;
- H.K menghitung hari roster kerja dan tidak menghitung Off Day;
- total hari kerja merupakan penjumlahan H.K seluruh Employee.

Urutan Employee:

1. Crew;
2. Danru;
3. Anggota;
4. Nama Employee.

### Footer

Footer memuat:

- legenda kode Shift;
- jam mulai dan selesai setiap Shift;
- total hari kerja;
- area tanda tangan HRD;
- area tanda tangan Operation;
- area tanda tangan Koordinator/Chief;
- area tanda tangan Danru.

## Status Draft dan Official

PDF dapat dibuat sebelum maupun setelah roster dikunci, tetapi sumber dan statusnya
harus terlihat jelas.

### Draft

- digunakan jika roster belum memiliki publication aktif;
- membaca roster canonical yang sedang tersimpan;
- menampilkan watermark `DRAFT - BELUM DI-LOCK`;
- tidak boleh dianggap sebagai dokumen final Attendance.

### Official

- digunakan jika periode dan Site memiliki publication aktif yang konsisten;
- jadwal dibaca dari publication snapshot, bukan diam-diam dari roster yang telah
  berubah setelah publication;
- menampilkan status `OFFICIAL`;
- menyertakan waktu publication dan identitas actor bila diperlukan;
- drift atau checksum tidak konsisten harus memblokir export Official dan mengarahkan
  operator melakukan Lock Roster Ulang.

## Validasi Sebelum Export

Export diblokir jika:

- Site belum dipilih;
- bulan tidak valid;
- Site berada di luar tenant atau akses Client Admin;
- tidak ada roster pada periode tersebut;
- roster memiliki Shift yang tidak valid;
- kode Shift untuk matriks tidak dapat dibedakan;
- export Official diminta tetapi publication tidak konsisten.

Kondisi Employee tanpa jabatan perlu ditampilkan sebagai peringatan. Kebijakan akhir
apakah kondisi tersebut memblokir export atau memakai label `-` ditentukan saat UAT.

## Perilaku untuk Data Besar

- header dan kolom tanggal diulang pada setiap halaman;
- baris Employee dibagi otomatis ke beberapa halaman;
- area tanda tangan hanya tampil pada halaman terakhir;
- ukuran font tidak diperkecil berlebihan;
- tabel tetap memakai seluruh kolom tanggal pada setiap halaman;
- jumlah maksimal baris per halaman ditentukan setelah render visual pertama.

## Rancangan Endpoint

Endpoint baru:

```text
GET /dashboard/admin/rosters/export.pdf?month=YYYY-MM&site_id=<site_id>
```

Parameter opsional:

```text
employee_user_id=<employee_user_id>
```

Endpoint wajib:

- memakai guard permission yang sama dengan Daftar Roster;
- menyelesaikan tenant dari pengguna aktif;
- memvalidasi Site terhadap tenant dan akses Client Admin;
- tidak menerima Client atau Project ID sebagai owner lokasi alternatif;
- mengembalikan `application/pdf` dengan nama file yang aman;
- tidak mengubah roster, publication, atau data Attendance.

## Komponen Implementasi

### Matrix Builder

Builder mengubah data roster menjadi struktur:

```text
Site + periode
  -> daftar tanggal kalender
  -> daftar Employee terurut
  -> Shift/Off per Employee per tanggal
  -> H.K per Employee
  -> total hari kerja
  -> legenda Shift yang benar-benar digunakan
```

Builder harus terpisah dari renderer PDF agar hasil matriks dapat diuji tanpa membuat
file PDF.

### PDF Renderer

Gunakan **ReportLab** untuk menghasilkan PDF langsung di server karena:

- tidak bergantung pada browser atau Chromium di VPS;
- mendukung tabel, warna, garis, pagination, dan landscape;
- menghasilkan file PDF langsung, bukan meminta pengguna menjalankan Print to PDF;
- cocok untuk layout matriks yang deterministik.

Penambahan dependency harus dipastikan kompatibel dengan environment Windows lokal
dan Ubuntu VPS sebelum deployment.

### UI

Tombol PDF mengirim Bulan dan Site yang sedang aktif. Tombol menampilkan status
disabled serta tooltip jika Site belum dipilih. Tidak ada perubahan pada export CSV
publication yang sudah ada; CSV tetap berfungsi sebagai data audit.

## Urutan Implementasi

1. Buat matrix builder dari roster canonical dan publication snapshot.
2. Buat renderer PDF A3 landscape.
3. Tambahkan endpoint export dengan permission dan tenant guard.
4. Tambahkan tombol PDF pada filter Daftar Roster.
5. Tambahkan validasi Draft, Official, dan publication drift.
6. Lakukan pemeriksaan struktur dan targeted regression.
7. Lakukan UAT visual menggunakan roster PT. Farmarindo September 2026.
8. Sesuaikan lebar kolom, font, jumlah baris per halaman, logo, dan tanda tangan dari
   hasil UAT.

## Kriteria UAT

- filter Site wajib sebelum export;
- PDF hanya memuat Site yang dipilih;
- periode September 2026 hanya memiliki tanggal 1-30;
- seluruh Employee dan Shift sesuai Daftar Roster;
- Off Day berwarna merah dan memakai kode `O`;
- H.K dan total hari kerja benar;
- legenda Shift dan jam kerja sesuai master Shift;
- header, logo, Project, periode, serta tanda tangan terbaca;
- multi-page mengulang header tanpa memotong baris;
- Draft dan Official dapat dibedakan dengan jelas;
- Client Admin tidak dapat mengekspor Site di luar scope;
- export tidak mengubah data roster atau membuat duplikasi.

## Keputusan yang Ditahan untuk UAT

- judul dokumen bersifat tetap atau dapat dikonfigurasi per Site;
- sumber nomor dokumen;
- nama penandatangan diambil dari konfigurasi atau dikosongkan;
- Employee tanpa jabatan memblokir export atau memakai `-`;
- batas baris Employee per halaman;
- posisi dan ukuran final logo.
