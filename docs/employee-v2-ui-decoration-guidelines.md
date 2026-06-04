# Employee V2 UI Decoration Guidelines

Dokumen ini menjadi catatan acuan untuk dekorasi UI, transisi, dan rasa perpindahan halaman/panel Employee V2. Fokusnya bukan menambah hiasan sebanyak mungkin, tetapi membuat UI terasa cepat, jelas, dan hidup tanpa membebani dashboard.

## Prinsip Utama

Employee V2 adalah dashboard kerja harian, jadi dekorasi harus mendukung kecepatan baca dan rasa responsif.

- Dekorasi dipakai untuk memberi konteks, status, dan arah gerak.
- Animasi harus singkat, ringan, dan tidak mengunci interaksi.
- Jangan membuat user menunggu animasi sebelum konten bisa dipakai.
- Hindari dekor yang membuat layout bergeser.
- Hindari elemen visual besar yang tidak membawa informasi.
- Semua transisi harus tetap aman untuk `prefers-reduced-motion`.

## Perbandingan Auth dan Employee V2

Auth terasa sangat cepat karena perpindahan panel hanya menggeser elemen yang sudah ada di DOM.

Pola auth:

- semua panel sudah tersedia sejak awal
- pindah panel memakai CSS transform
- tidak fetch API saat pindah
- tidak render ulang template
- tidak init ulang modul besar

Employee V2 berbeda karena datanya lebih berat.

Pola Employee V2:

- panel atau halaman bisa lazy-load
- pindah antar grup bisa fetch partial
- server render HTML fragment
- browser parse HTML
- DOM di-swap
- module page di-init ulang
- state seperti payload, title, body class, bottom nav, camera, GPS, patrol, dan report ikut disinkronkan

Karena itu target dekor Employee V2 adalah membuat perpindahan terasa setara auth, tanpa memaksa semua konten berat dimuat dari awal.

## Strategi Rasa Cepat

### 1. Prefetch Saat Idle

Setelah halaman aktif tampil, sistem boleh memuat calon halaman berikutnya secara diam-diam.

Prioritas yang disarankan:

- dari Attendance: HRD, Home, Patrol, Guard Tour
- dari HRD: Attendance, Home, Patrol, Guard Tour
- dari Patrol: Attendance, Guard Tour, HRD, Home
- dari Guard Tour: Attendance, Patrol, HRD, Home
- dari Home: Attendance, HRD, Patrol, Guard Tour

Prefetch harus menghormati `navigator.connection.saveData`.

### 2. Prefetch Saat Ada Intent

Begitu user mulai hover, focus, touch, atau pointer down pada nav, partial boleh langsung diminta.

Tujuannya: fetch dimulai sebelum click selesai, sehingga waktu tunggu terasa lebih pendek.

### 3. Cache Partial Lebih Lama

Partial Employee V2 boleh dicache beberapa menit untuk menghindari gap saat user bolak-balik halaman.

Data realtime tetap bisa diperbarui oleh API kecil setelah panel tampil.

### 4. Lazy Detail, Bukan Lazy Shell

Shell visual sebaiknya muncul cepat. Detail berat seperti map, camera, QR, report panjang, dan timeline penuh boleh menyusul.

Targetnya:

- konten utama langsung terlihat
- data detail refresh diam-diam
- user tidak melihat layar kosong

## Aturan Transisi Mobile

Transisi mobile hanya dipakai kalau benar-benar halus di device real. Jika animasi swap terasa patah, berat, atau membuat klik terasa terlambat, dekor tersebut harus dihapus dan performa diprioritaskan.

Pola yang boleh dicoba:

- durasi sekitar 200-260ms
- transform `translate3d`
- opacity kecil di awal
- arah kanan/kiri mengikuti urutan nav atau panel
- tidak memakai animasi tinggi/width yang memicu layout berat

Contoh rasa:

- pindah ke menu kanan: konten masuk dari kanan
- kembali ke menu kiri: konten masuk dari kiri
- tidak perlu animasi keluar yang kompleks

Yang dihindari:

- fade terlalu lambat
- scale besar
- blur berat
- animasi shadow berlebihan
- animasi yang membuat scroll position terasa lompat

Catatan implementasi 2026-06-04: animasi swap mobile Employee V2 dicabut setelah uji perangkat karena terasa patah. Optimasi yang dipertahankan adalah prefetch, cache partial, dan warm lazy panel karena lebih membantu performa tanpa menambah beban visual.

## Dekorasi Visual

Dekorasi Employee V2 sebaiknya fungsional.

Gunakan dekor untuk:

- menunjukkan status aktif
- membedakan grup halaman
- memberi hierarchy pada hero, menu, panel, dan bottom nav
- memberi feedback saat loading atau swap
- menjaga rasa premium tanpa mengorbankan keterbacaan

Hindari:

- ornamen besar tanpa fungsi
- gradient berlebihan
- banyak glow yang saling bertabrakan
- card di dalam card
- teks instruksi panjang di UI
- layout yang berubah ukuran saat hover atau aktif

## Bottom Nav

Bottom nav adalah pusat orientasi Employee V2.

Aturan:

- active state harus jelas
- liquid/fab effect boleh ada, tapi tidak boleh memperlambat klik
- saat partial loading, nav boleh menampilkan state loading ringan
- label harus tetap terbaca di mobile
- route disabled harus benar-benar tidak tampil atau tidak aktif

## Group Shell

Group shell dipakai untuk Attendance, Patrol Ops, Guard Tour, dan HRD.

Aturan:

- menu anak tetap di tempat
- hanya panel aktif yang visible
- panel yang belum dibuka boleh lazy
- setelah idle, panel lazy boleh di-warm
- saat panel berpindah, animasi cukup pada panel konten, bukan seluruh layout

## Batas Dekorasi

Dekorasi dianggap berlebihan jika:

- membuat halaman terasa lebih lambat
- user harus menunggu animasi
- input/form terasa lambat merespons
- scroll menjadi berat
- teks kalah oleh visual
- state aktif tidak jelas

Dekorasi dianggap berhasil jika:

- halaman terasa cepat meskipun ada fetch
- user tahu sedang berada di mana
- perpindahan terasa natural
- UI tetap nyaman untuk kerja berulang
- performa mobile tetap stabil

## Checklist Sebelum Merge

- Pindah antar bottom nav tidak terasa kosong.
- Pindah panel anak dalam satu grup terasa instan setelah idle warm.
- Tidak ada layout shift besar saat hover/active/loading.
- Transisi mobile tidak berjalan saat `prefers-reduced-motion`.
- Cache asset sudah dibump jika CSS/JS berubah.
- JS syntax check lolos.
- Jika test otomatis timeout, catat di final response.

## File Terkait

- `static/js/employee_v2_navigation.js`
- `static/js/employee_v2_group_shell.js`
- `static/css/employee_v2.css`
- `static/css/employee_v2.groups.css`
- `templates/dashboard/employee_v2.html`
- `templates/dashboard/employee_v2_attendance_group.html`
- `templates/dashboard/employee_v2_patrol_group.html`
- `templates/dashboard/employee_v2_guardtur_group.html`
- `templates/dashboard/employee_v2_personal_group.html`
- `templates/dashboard/employee_v2_page.html`
