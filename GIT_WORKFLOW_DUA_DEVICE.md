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

`dev` tidak perlu selalu sama dengan `main`. `main` adalah source yang diambil
oleh [`deploy.sh`](deploy.sh), sehingga push ke `dev` saja tidak mengubah aplikasi
web. Promosikan hanya ketika milestone telah diterima dan quality gate yang relevan
telah lulus.

```text
dev lengkap
-> test dan regression hijau
-> review milestone
-> promosi dev ke main
-> deploy dari main
```

Pull request `dev` ke `main` tetap menjadi jalur review yang disarankan. Untuk
promosi fast-forward yang telah disetujui pada workflow single-operator, gunakan
perintah berikut. `--ff-only` harus berhasil; bila gagal, berhenti dan periksa
perbedaan branch, jangan membuat merge paksa atau force-push.

```bash
# Dari checkout repository lokal, setelah test relevan lulus.
git switch dev
git fetch origin
git pull --rebase origin dev
git status

# Jalankan test sesuai perubahan, contoh Employee Import.
.venv/bin/python -m pytest -q tests/test_employee_import_phase3_template_generator.py
git diff --check

# Promosikan commit dev yang sudah diuji ke source branch deployment.
git switch main
git pull --ff-only origin main
git merge --ff-only origin/dev
git push origin main

# Kembali ke branch kerja sehari-hari.
git switch dev
git status
```

### Penjelasan aman untuk pemula

Anggap GitHub sebagai **brankas pusat**, sedangkan folder repository di laptop
adalah **salinan kerja**. Perintah `pull` dalam urutan promosi di atas dipakai untuk
menyamakan salinan kerja dengan commit terbaru di brankas pusat; bukan untuk
mengembalikan pekerjaan baru ke versi lama.

Sebelum mulai, pastikan hasil berikut muncul dari `git status` pada branch `dev`:

```text
nothing to commit, working tree clean
```

Artinya tidak ada file kerja lokal yang belum disimpan sebagai commit. Jika masih
ada perubahan, jangan lanjutkan promosi: periksa dengan `git diff`, lalu commit
perubahan yang memang ingin disimpan.

- `git fetch origin` hanya mengambil informasi commit terbaru dari GitHub. File
  kerja lokal belum berubah.
- `git pull --rebase origin dev` menyamakan `dev` lokal dengan `origin/dev`. Jika
  `dev` lokal sudah sama, Git hanya akan menyatakan bahwa semuanya sudah terbaru.
- `git pull --ff-only origin main` menyamakan `main` lokal dengan `origin/main`
  **hanya** jika riwayat dapat maju lurus. Jika ada perbedaan yang perlu merge,
  perintah ini berhenti tanpa memaksa atau menimpa file.
- `git merge --ff-only origin/dev` mempromosikan commit `dev` ke `main` hanya bila
  `main` dapat maju lurus ke commit tersebut. Jika tidak aman, Git berhenti dan
  tidak membuat merge paksa.
- `git push origin main` baru mengirim hasil promosi yang sudah aman ke GitHub.

Jika salah satu perintah `--ff-only` berhenti atau menampilkan error, **jangan
lanjutkan dengan force**. Jalankan berikut dan simpan hasilnya untuk diperiksa:

```bash
git status
git log --oneline --decorate -5
```

Perintah yang tidak digunakan pada workflow ini karena dapat membuang atau
menimpa pekerjaan adalah:

```bash
git reset --hard
git clean -fd
git push --force
git push --force-with-lease
```

Sebelum deploy, pastikan commit target `main` dan `dev` telah sesuai bila memang
rilis dimaksudkan mencakup seluruh isi `dev`:

```bash
git ls-remote origin refs/heads/main refs/heads/dev
```

Kedua baris harus menunjukkan SHA yang sama. Jika tidak, deploy tetap akan memakai
SHA `main`, bukan perubahan yang baru berada di `dev`.

## Deploy Aplikasi Web dari Main

Deploy adalah tindakan external environment dan hanya dilakukan oleh operator yang
berwenang setelah `main` berisi commit yang telah disetujui. Jangan mengubah
[`deploy.sh`](deploy.sh) agar mengambil `dev`: script tersebut dengan sengaja
menjalankan `git checkout main` dan `git pull --ff-only origin main`.

Di server, periksa dahulu bahwa checkout deployment tidak memiliki perubahan lokal.
Jangan menghapus atau reset perubahan server bila statusnya kotor; hentikan dan
telusuri asal perubahan tersebut.

```bash
ssh <operator>@<server>
cd /opt/hris-saas
git status --short --branch

# Lanjutkan hanya jika working tree bersih dan target adalah origin/main.
./deploy.sh
```

Executable bit `deploy.sh` tersimpan di Git (`100755`), jadi operator tidak perlu
menjalankan `chmod` pada setiap deploy. Jika server tetap menampilkan permission
yang berbeda, hentikan dan periksa cara checkout/mount filesystem; jangan menjadikan
`chmod` berulang sebagai prosedur normal.

Script deploy menolak working tree kotor dan deployment paralel, menarik `main`
dengan fast-forward only, membangun image bertag commit, lalu membuat backup SQLite
konsisten melalui native backup API. Container baru harus lulus health check lokal,
`integrity_check`, dan tidak boleh menambah foreign-key violation dibanding backup.
Jika gate gagal, script mengembalikan image aplikasi sebelumnya dan mempertahankan
backup; database tidak di-restore otomatis. Migration/cutover domain juga tidak
dijalankan otomatis oleh deploy normal.

`.gitignore` dan `.dockerignore` melindungi `.env`, database, upload, dan backup.
Data runtime produksi berada di `/opt/hris-saas-data` dan di-mount ke container;
`git pull` maupun `docker build` tidak boleh menjadi mekanisme penyimpanan data.
Sesudah perintah berhasil, verifikasi commit dan service:

```bash
cd /opt/hris-saas
git rev-parse --short HEAD
git rev-parse --short origin/main
docker ps --filter "name=hris-saas"
curl -fsSI http://127.0.0.1:5010/
```

SHA `HEAD` dan `origin/main` harus sama. Setelah itu lakukan UAT pada aplikasi web
untuk alur yang diubah. Misalnya untuk Employee Import template v5, unduh template
baru melalui akun admin dan pastikan nama file mengandung `_v5_`. Endpoint download
template memakai respons `no-store`, sehingga hasil versi lama setelah deploy yang benar
adalah indikasi source/container lama atau target branch yang salah, bukan cache
browser biasa.

Jangan menjalankan `git reset --hard`, `git clean`, `git push --force`, atau restore
database sebagai bagian dari deploy normal. Rollback image otomatis hanya terjadi
ketika release baru gagal gate; restore database tetap memerlukan keputusan eksplisit,
target yang teridentifikasi, dan recovery plan.

Alert GitHub **dev had recent pushes** aman diabaikan selama pekerjaan masih dalam
tahap development. Alert tersebut bukan instruksi untuk menarik perubahan ke device
lain.
