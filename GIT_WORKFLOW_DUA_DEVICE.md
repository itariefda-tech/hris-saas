# Workflow Git Dua Device: MacBook dan Windows PC

Dokumen ini adalah panduan operasional untuk bekerja sendiri secara bergantian
antara MacBook dan Windows PC pada repository yang sama.

## Branch Utama

```text
main = versi stabil untuk milestone atau release
dev  = development aktif yang dipakai MacBook dan Windows
```

Pekerjaan harian dilakukan di `dev`. Tombol GitHub **Compare & pull request** tidak
digunakan untuk sinkronisasi antar-device. Pull request `dev` ke `main` hanya dibuat
ketika sebuah milestone sudah selesai dan quality gate relevan telah lulus.

## Siklus Wajib Antar-Device

```text
Selesai di device A
-> commit
-> push ke origin/dev
-> pindah device
-> fetch dan pull origin/dev di device B
-> baru mulai coding
```

Jangan mengerjakan repository yang sama secara bersamaan pada kedua device. Pastikan
push dari device sebelumnya selesai sebelum mulai bekerja pada device berikutnya.

## Mulai Sesi di Device Mana Pun

Jalankan sebelum mengubah file:

```bash
git switch dev
git fetch origin
git pull --rebase origin dev
git status
```

Kondisi yang diharapkan:

```text
On branch dev
Your branch is up to date with 'origin/dev'.
nothing to commit, working tree clean
```

Jika `dev` belum tersedia secara lokal pada device tersebut, lakukan satu kali:

```bash
git fetch origin
git switch -c dev --track origin/dev
git status
```

## Selesai Sesi Sebelum Pindah Device

Periksa perubahan dan stage hanya file yang memang dikerjakan:

```bash
git status
git add <file-yang-dikerjakan>
git commit -m "<pesan perubahan yang jelas>"
git push origin dev
git status
```

Jangan memakai `git add .` tanpa memeriksa status terlebih dahulu. Pastikan perintah
push berhasil dan branch tidak tertinggal sebelum menutup device.

## Contoh: Malam di Windows, Siang di MacBook

Selesai bekerja di Windows:

```bash
git switch dev
git status
git add <file-yang-dikerjakan>
git commit -m "feat(employee): lanjutkan validasi import XLSX"
git push origin dev
```

Mulai bekerja di MacBook:

```bash
git switch dev
git fetch origin
git pull --rebase origin dev
git status
```

Selesai bekerja di MacBook:

```bash
git status
git add <file-yang-dikerjakan>
git commit -m "test(employee): tambah regression import XLSX"
git push origin dev
```

Saat kembali ke Windows, ulangi langkah **Mulai Sesi di Device Mana Pun**.

## Jika Ada Perubahan Lokal Saat Pull

Jangan menjalankan `reset --hard` atau menghapus file. Periksa dahulu:

```bash
git status
git diff
```

Jika perubahan sudah layak disimpan, commit lalu pull:

```bash
git add <file-yang-dikerjakan>
git commit -m "wip: simpan pekerjaan sebelum sinkronisasi"
git pull --rebase origin dev
```

Jika perubahan benar-benar sementara, simpan dengan stash:

```bash
git stash push -u -m "sementara sebelum sinkronisasi dev"
git pull --rebase origin dev
git stash pop
```

Jika rebase atau `stash pop` menghasilkan conflict, hentikan perubahan lanjutan,
pahami kedua versi, selesaikan secara semantik, lalu jalankan test relevan sebelum
push. Jangan memilih semua `ours` atau `theirs` secara buta.

## Aturan Branch

- Jangan membuat branch berdasarkan device seperti `windows`, `mac`, atau
  `macbook-dev`.
- Jangan membuat permanent branch berdasarkan agent seperti `codex` atau `gemini`.
- Gunakan `feat/*`, `fix/*`, `refactor/*`, atau `audit/*` hanya jika pekerjaan
  memang memerlukan isolasi.
- Temporary task branch dibuat dari `dev`, diuji, digabung kembali ke `dev`, lalu
  dihapus setelah seluruh commit terbukti aman.
- Jangan force-push `main` atau `dev` untuk merapikan commit graph.

## Promosi ke Main

`dev` tidak perlu selalu sama dengan `main`. Ketika milestone telah diterima:

```text
dev lengkap
-> test dan regression hijau
-> review milestone
-> pull request dev ke main
-> merge
```

Alert GitHub **dev had recent pushes** aman diabaikan selama pekerjaan masih dalam
tahap development. Alert tersebut bukan instruksi untuk menarik perubahan ke device
lain.
