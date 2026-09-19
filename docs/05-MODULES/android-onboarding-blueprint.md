---
title: Android Onboarding Blueprint
document_type: canonical
status: ACTIVE
module: android-mobile
owner: mobile-architecture
last_verified: 2026-09-19
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/account_provisioning.py
---
# Ringkasan Arsitektur Registrasi & Onboarding (Panduan Integrasi Android)

Dokumen ini adalah kesimpulan dari arsitektur backend HRIS SaaS terkait registrasi akun dan proses *onboarding* karyawan. Dokumen ini dirancang sebagai referensi panduan (blueprint) bagi *developer* Android untuk mengimplementasikan modul *onboarding* pada aplikasi `hris-android`.

---

## 1. Konsep Dasar Status Registrasi
Sebelum mengimplementasikan *flow* di sisi *mobile*, penting untuk menyamakan konsep *backend*:

* **"Registered" Hanyalah Label:** Pembuatan Assignment (penempatan) **tidak pernah** secara otomatis membuat akun login karyawan. Karyawan yang mendapat penempatan bisa saja belum memiliki akun login.
* **Filter "Registered":** Muncul murni karena sistem mencocokkan *email* di tabel `employees` dengan tabel `users`.
* **Pintu Masuk Terbatas:** Pendaftaran akun secara kanonikal hanya terjadi lewat **2 pintu sah**, yaitu Pendaftaran Mandiri (*Self-Register*) dan Didaftarkan oleh Admin (*Provisioning/Reset Password*).

---

## 2. Dua Jalur Onboarding API

Meskipun terdapat tiga skenario (Daftar Mandiri, Didaftarkan Admin, dan Reset Password), dari kacamata aplikasi Android, Anda hanya perlu membuat **2 jenis flow layar onboarding**.

### Flow A: Pendaftaran Mandiri (Self-Register)
Diperuntukkan bagi karyawan baru yang belum memiliki akun sama sekali dan menekan tombol "Daftar" di layar awal Android.

* **API Endpoint Utama:** `POST /api/auth/signup`
* **Cara Kerja (Android UI):**
  1. Karyawan mengisi form pendaftaran standar (Nama, Email, dsb).
  2. Karyawan diminta untuk membuat *Password* baru.
  3. Aplikasi membuka kamera untuk mengambil *Selfie* (Foto Referensi).
  4. Aplikasi mengirim seluruh data tersebut (Form, Password, dan File Selfie) dalam **satu request API**.
* **Hasil:** Jika sukses, akun langsung divalidasi dan berstatus `READY`. Karyawan bisa langsung diarahkan ke *Dashboard/Home*.

### Flow B: Gate Onboarding (Admin Provisioning & Reset Password)
Diperuntukkan bagi karyawan yang dibuatkan akunnya oleh Admin (menggunakan *password* sementara 72 jam) atau mereka yang baru saja di-reset *password*-nya.

> [!IMPORTANT]  
> Pada *flow* ini, saat *user* melakukan login dengan kredensial sementara, akses ke data operasional (seperti *Attendance*) akan **ditolak (blocked)** oleh server sampai proses *Setup* diselesaikan.

* **API Endpoint Utama:** Grup API `POST /account/setup/...`
* **Cara Kerja (Android UI):**
  1. Karyawan *login* menggunakan email dan *password* sementara.
  2. Aplikasi menerima balasan dari server (bisa berupa status kode khusus, HTTP 403 terbatas, atau *flag* profil) yang mengindikasikan bahwa status akun adalah `Setup pending`.
  3. **Router Android harus mengalihkan (*redirect*) pengguna ke layar "Onboarding Gate"**, alih-alih ke *Dashboard*.
  4. **Langkah 1 (Foto):** Karyawan diminta mengambil foto selfie referensi dan di-POST ke `/account/setup/photo`.
  5. **Langkah 2 (Password):** Karyawan diwajibkan mengubah *password* sementara mereka menjadi *password* baru permanen dan di-POST ke `/account/setup/password`.
  6. **Penyelesaian:** *Endpoint* penyelesaian ini akan mencabut *session token* yang lama dan menerbitkan sesi (*cookie/token*) yang baru.
  7. Aplikasi Android harus menyimpan sesi kredensial yang baru ini dan baru mengarahkan pengguna ke *Dashboard*.

---

## 3. Visualisasi Flow untuk Aplikasi Android

```mermaid
flowchart TD
    Start((Aplikasi Dibuka))
    
    Start --> ActionLogin[Tombol Login]
    Start --> ActionDaftar[Tombol Daftar]

    %% FLOW A: SELF REGISTER
    subgraph Flow A: Self-Register
        ActionDaftar --> FormSignup[Isi Form & Buat Password]
        FormSignup --> CaptureSelfie1[Ambil Foto Selfie]
        CaptureSelfie1 --> SubmitSignup[\POST /api/auth/signup\]
    end

    %% FLOW B: LOGIN & SETUP GATE
    subgraph Flow B: Login & Setup Gate
        ActionLogin --> InputCreds[Input Email & Password]
        InputCreds --> SubmitLogin[\POST /api/auth/login\]
        SubmitLogin --> CheckState{Cek Respon / Status Akun}
        
        CheckState --> |Status: Setup pending| GateScreen[Tampilkan Layar Onboarding]
        
        GateScreen --> CaptureSelfie2[Ambil Foto Referensi]
        CaptureSelfie2 --> APIPhoto[\POST /account/setup/photo\]
        APIPhoto --> InputNewPass[Input Password Permanen Baru]
        InputNewPass --> APIPass[\POST /account/setup/password\]
        APIPass --> UpdateSession[Sesi Diperbarui Otomatis oleh Server]
    end

    %% DASHBOARD
    UpdateSession --> Dashboard((Masuk Dashboard / Home))
    CheckState --> |Status: READY| Dashboard
    SubmitSignup --> |Sukses| Dashboard
```

## 4. Panduan Implementasi Khusus Android (Checklist)
Untuk tim *developer* Android, pastikan hal-hal berikut terakomodasi dalam *codebase* `hris-android`:

- [ ] **Global Interceptor:** Tambahkan *logic* pada *HTTP Interceptor* (misalnya di Retrofit/OkHttp) untuk menangkap respons *backend* ketika akun mendadak berubah menjadi `Setup pending` (misal karena di-reset oleh admin saat sesi masih berjalan). Paksa *logout* atau alihkan ke layar *Onboarding Gate*.
- [ ] **Multi-part Requests:** Siapkan modul *Camera* dan kompresi gambar (*bitmap scaling*) untuk API pengiriman *selfie*, mengingat API ini membutuhkan *upload* file baik pada Flow A maupun Flow B.
- [ ] **Session Handling setelah Gate:** Hati-hati dengan manajemen *Token/Session Cookie* pada langkah akhir Flow B (`/account/setup/password`). Pastikan aplikasi *mobile* Anda siap menangkap dan menggunakan sesi/kredensial baru yang diterbitkan server setelah penggantian *password* berhasil.

