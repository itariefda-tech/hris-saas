---
title: "UI/UX Default Admin Dashboard Rules"
document_type: reference
status: ACTIVE
module: ui-ux
last_verified: 2026-09-27
verified_against_commit: worktree
supersedes: []
code_references:
  - templates/dashboard/base.html
  - static/css/dashboard.css
  - static/js/sidebar.js
---

> Approved UI reference. Canonical module/domain rules and runtime evidence take precedence.

# UI/UX Default Admin Dashboard Rules

## Status

- Status: Approved UI/UX Guardrail
- Scope: Admin Dashboard
- Applies to: all admin modules, templates, future feature pages, and agent-generated UI

## Design Character

Karakter UI resmi Admin Dashboard adalah `Calm Enterprise Dashboard`.

Admin dashboard harus terlihat modern, soft, lapang, profesional, enterprise, dan konsisten. UI tidak boleh terasa sesak, penuh tempelan, terlalu ramai, norak, atau seperti kumpulan halaman dari banyak desainer berbeda. Semua modul admin harus terasa satu keluarga visual.

## Golden Rule

Sebelum membuat UI baru, agent wajib melihat default UI/UX yang sudah ada di:

- `templates/dashboard/base.html`
- `static/css/dashboard.css`
- `templates/dashboard/admin_overview.html`
- `templates/organization/clients/index.html`
- modul admin lain yang sudah stabil

Agent tidak boleh membuat gaya baru jika komponen default sudah tersedia.

## Default Files as Source of Truth

- `templates/dashboard/base.html` adalah source of truth untuk layout global admin: sidebar, topbar, avatar, theme, language, settings, logout, dan content shell.
- `static/css/dashboard.css` adalah source of truth untuk style admin dashboard.
- Halaman admin baru wajib extend `dashboard/base.html`.
- Halaman admin baru wajib memakai class existing lebih dulu sebelum membuat class baru.
- Class baru hanya boleh dibuat jika ada kebutuhan reusable yang belum tertutup oleh class default.

## Working methods and Bulk Operations navigation

- Global module pages, Project Workspace and Bulk Operations are peer ways of working
  over canonical data and domain services. Their page context must remain distinct.
- Bulk Operations has exactly one top-level sidebar link immediately before Calendar,
  a matrix icon, its own `active=bulk_operations`, and `aria-current="page"` when active.
  It must not activate Employee or HR Management, nor appear in their submenus.
- Calendar visibility/permission must not gate Bulk. Preserve the current Bulk
  role, Employee entitlement/view access and per-domain mutation guards.
- Project content must not contain a Bulk menu, tab, embedded grid or contextual
  shortcut. The shared application sidebar can navigate to the independent Bulk page;
  the Project UI must not create a Site-specific Bulk route or writer.
- A List Employee shortcut may carry its filters. A Site filter inside Bulk only
  constrains the authorized cohort and does not make it a Project-owned workspace.
- Expanded desktop, collapsed desktop and mobile rail use the shared navigation styles;
  the link retains its title and accessible name when visible labels are hidden.

## Sidebar collapse

- `dashboard/base.html`, `dashboard.css`, dan `sidebar.js` tetap menjadi satu jalur
  layout, style, dan state sidebar. Script dimuat satu kali setelah markup sidebar,
  sebelum konten utama; state tersimpan memakai `gmi_sidebar_collapsed`.
- Desktop berpindah langsung antara lebar 220px dan 84px. Jangan menambahkan transisi
  grid, width, padding, atau ikon collapse: label/submenu berubah secara langsung,
  sehingga animasi ukuran membuat perubahan layout berjalan tidak serempak.
- Mobile sampai 900px tetap memakai rail 72px. Padding collapsed desktop hanya berlaku
  di atas breakpoint tersebut; toggle preferensi tidak mengubah ukuran rail mobile.
- Style submenu hover/aktif ditulis sekali per state dan override tema. Jangan
  mempertahankan deklarasi lama lalu menimpanya dengan blok selector yang sama.
  Hover submenu tidak menggeser padding teks; active state tetap memakai aksen existing.
- Tombol memakai ukuran/padding sidebar sendiri agar `.btn` umum tidak menimpanya.
  Keyboard, `aria-controls`, `aria-expanded`, storage yang tidak tersedia, dan
  inisialisasi script berulang harus tetap bekerja tanpa timer atau animation loop.
- Regression lokal: `tests/test_sidebar_collapsed_layout.py` dan
  `tests/test_sidebar_browser.py`. Browser test memakai context sintetis, asset asli,
  Playwright dan Chrome lokal; tidak membuka database atau endpoint operasional.

## Typography Rules

- Font global mengikuti dashboard existing: `"Segoe UI", system-ui, -apple-system, sans-serif`.
- Dilarang menambahkan font baru tanpa keputusan design system.
- Body text default: 14px.
- Muted/helper text: 12px sampai 13px.
- Section title: 18px.
- Table header: 12px.
- Table body: 14px.
- Button text: 14px.
- KPI value boleh lebih besar, tetapi tetap mengikuti style existing.
- Hindari ukuran font acak seperti 13.5px, 15.5px, 17px, kecuali ada alasan teknis kuat.
- Jangan membuat heading dengan inline style.

## Spacing and Breathing Room Rules

Pemilik project tidak menyukai UI yang sesak. Padding, gap, dan whitespace harus terasa lega.

Default spacing:

- Page content desktop: mengikuti `.content`, jangan dipersempit.
- Card padding default: 14px sampai 16px.
- Section gap: 16px sampai 18px.
- Card-to-card spacing: 12px sampai 16px.
- Form grid gap: 14px.
- Button padding default: 10px 14px.
- Table cell padding default: 10px 12px.
- Jangan memakai padding/margin random.
- Jangan membuat komponen terlalu rapat hanya agar semua muat di satu layar.
- Jika data banyak, gunakan hierarchy, collapsible, tabs, filters, atau table scroll, bukan mengecilkan font sembarangan.

## Layout Rules

Struktur halaman admin baru wajib:

- Extend `dashboard/base.html`.
- Set `active`.
- Set `heading`.
- Set `subtitle`.
- Gunakan urutan umum:
  1. optional KPI section
  2. optional filter/action card
  3. main card
  4. table/form/content
  5. empty state
  6. notes/help text jika perlu

Dilarang:

- Membuat sidebar baru.
- Membuat topbar baru.
- Membuat container utama baru yang tidak mengikuti `.shell` dan `.content`.
- Membuat layout full custom tanpa alasan kuat.

## Card Rules

Default:

- Gunakan `.card`.
- Radius default mengikuti dashboard existing.
- Padding default mengikuti dashboard existing.
- Jangan membuat card dengan radius, shadow, atau gradient baru sembarangan.
- Card boleh punya variant hanya jika reusable.

Untuk admin overview:

- KPI card boleh lebih visual.
- Regular data card harus tetap tenang dan mudah dibaca.
- Jangan semua card dibuat gradient mencolok.

## Table Rules

HRIS banyak memakai tabel, jadi tabel wajib konsisten.

Default:

- Gunakan `.table`.
- Bungkus tabel dalam `.table-wrap`.
- Untuk tabel lebar gunakan `.table-wide` atau class table khusus yang sudah ada.
- Header 12px.
- Cell 14px.
- Cell padding 10px 12px.
- Status gunakan `.badge`.
- Teks panjang boleh wrap.
- Tabel besar boleh horizontal scroll di `.table-wrap`.
- Jangan mengecilkan font tabel sembarangan.
- Jangan membuat model tabel baru jika default cukup.

## Button Rules

Default:

- Gunakan `.btn`.
- Gunakan `.btn.primary` untuk aksi utama.
- Gunakan `.btn.secondary` untuk aksi sekunder.
- Gunakan ukuran button default.
- Jangan membuat warna button baru sembarangan.
- Action berbahaya seperti delete harus jelas, tetapi tetap mengikuti style sistem.
- Icon button harus konsisten dengan existing pattern.

## Form Rules

Default:

- Gunakan `.form-grid`.
- Gunakan `.form-row`.
- Gunakan `.label`.
- Gunakan `.input`.
- Label konsisten.
- Required field harus jelas.
- Helper text gunakan `.muted`.
- Validasi error gunakan `.alert.error`.
- Success/info gunakan `.alert.success` atau `.alert.info`.
- Jangan membuat input style baru sembarangan.

## Tab Rules

Default:

- Gunakan `.tabs`.
- Gunakan `.tab-btn`.
- Active tab mengikuti style existing.
- Jangan membuat tab model baru tanpa alasan kuat.
- Untuk banyak kategori gunakan tab atau filter, bukan membuat banyak section bertumpuk.

## Badge and Status Rules

Default:

- Gunakan `.badge`.
- Gunakan varian existing:
  - `.pending`
  - `.approved`
  - `.rejected`
  - `.primary`
  - `.success`
  - `.info`
  - `.warning`
  - `.secondary`

Status harus konsisten:

- pending = warning/orange
- approved/success = green
- rejected/error = red
- info = blue
- neutral = gray/slate

Jangan membuat warna status baru per modul.

## Theme Rules

Theme system yang sudah ada harus dihormati.

- Jangan hardcode warna utama jika bisa memakai CSS variable.
- Gunakan variable existing seperti `--bg`, `--panel`, `--muted`, `--text`, `--accent`, `--accent2`, `--border`.
- Jangan membuat theme switcher baru.
- Jangan menulis JS theme baru jika `dashboard_theme.js` sudah cukup.
- UI baru harus tetap baik di dark dan light theme.

## Icon Rules

- Gunakan gaya icon yang konsisten dengan admin dashboard existing.
- Jangan mencampur banyak library icon.
- Icon harus membantu pemahaman, bukan dekorasi berlebihan.
- Icon tidak boleh membuat halaman terasa ramai.

## Inline Style Rules

Inline style dilarang untuk style reusable.

Dilarang:

- `style="margin-top:12px"`
- `style="font-weight:700"`
- `style="font-size:14px"`
- `style="grid-template-columns: ..."` berulang

Yang benar:

- Buat class reusable di `dashboard.css`.
- Gunakan class existing jika sudah ada.

Inline style hanya boleh untuk kasus sangat kecil, temporary, atau value dinamis yang benar-benar tidak layak dijadikan class.

## Admin Overview Specific Rules

Admin overview adalah halaman referensi awal.

Aturan:

- Jangan membuat overview makin sesak.
- KPI harus ringkas.
- Grafik harus membantu keputusan, bukan sekadar hiasan.
- Bagian yang jarang dipakai lebih baik dibuat collapsible atau dipindah ke halaman detail.
- Summary, alerts, audit log harus mudah dibaca.
- Jangan menambah terlalu banyak card di overview tanpa hierarchy.

## Responsive Rules

- Desktop harus lega.
- Tablet harus tetap rapi.
- Mobile tidak boleh horizontal overflow kecuali tabel besar dalam `.table-wrap`.
- Jangan mengecilkan font ekstrem di mobile.
- Gunakan wrap, grid responsive, atau scroll table.

## Approved Canonical Panel & KPI Palette Standard (Project Workspace Reference)

Modul Project Workspace (`templates/dashboard/projects/_style.html` dan `templates/dashboard/projects/workspace.html`) telah disetujui sebagai **acuan resmi (gold standard)** untuk palet warna, kartu KPI, toolbar filter, dan panel data:

### Palet Warna & Visual Token:
1. **Primary Action Gradient**:
   - `linear-gradient(135deg, #2563eb, #1d4ed8)` (Royal Blue)
   - Hover: `#1d4ed8` s.d. `#1e40af`, shadow: `rgba(37, 99, 235, 0.25)`
2. **KPI 4-Color Accent Stripes**:
   - Metrik 1 (Headcount/Netral): `linear-gradient(90deg, #3b82f6, #60a5fa)` (Blue)
   - Metrik 2 (Sukses/Presensi): `linear-gradient(90deg, #10b981, #34d399)` (Emerald)
   - Metrik 3 (Warning/Lembur): `linear-gradient(90deg, #f59e0b, #fbbf24)` (Amber)
   - Metrik 4 (Otoritas/Payroll): `linear-gradient(90deg, #8b5cf6, #a78bfa)` (Purple)
3. **Card & Panel Surfaces**:
   - Dark Mode: `color-mix(in srgb, var(--panel) 92%, var(--accent) 4%)`, border `1px solid color-mix(in srgb, var(--accent) 15%, var(--border))`, shadow `0 4px 16px rgba(0,0,0,0.04)`.
   - Light Mode: `linear-gradient(145deg, #ffffff 0%, #f8fafc 100%)`, border `1px solid rgba(226, 232, 240, 0.95)`, shadow `0 3px 12px rgba(148,163,184,0.1)`.
4. **KPI Summary Cards (`.project-kpis` & `.project-kpi`)**:
   - Wajib ditata dalam grid 4-kolom (`repeat(4, minmax(0, 1fr))`; 2 kolom pada $\le$ 1080px, 1 kolom pada mobile).
   - Layout kolom flexbox berjarak rapi (`padding: 18px 20px; min-height: 110px; border-radius: 16px;`).
   - Hirarki tipografi:
     - Label kecil huruf kapital (`font-size: 11px; font-weight: 750; text-transform: uppercase; color: var(--muted);`).
     - Angka nilai metrik 26px bold dengan angka tabular berjarak rapi (`font-variant-numeric: tabular-nums;`).
     - Subtext muted 12px atau link navigasi aksi berpanah `&rarr;`.
5. **Toolbar Filter (`.project-filter` / `.proj-op-filter-bar`)**:
   - Flexbox horizontal dengan item di-wrap.
   - Form-row vertikal dengan label uppercase di atas input.
   - Input tanggal/bulan tinggi seragam 40px, rounded 10px, dengan focus ring aksen lembut.
   - Tombol "Terapkan" tinggi 40px presisi sejajar dengan input, bergradien biru eksekutif dan ikon filter.
6. **Action Headers & Tables**:
   - Action headers memakai flex container (`.project-context-header__actions`) dengan judul di kiri dan grup tombol di kanan.
   - Tabel terbungkus `.project-table-wrap` berbingkai lembut dengan header 11.5px uppercase bold dan padding 13px 16px.

## Agent Rules

Saat agent diminta membuat modul admin baru, agent wajib:

1. Membaca dokumen ini.
2. Membaca `templates/dashboard/base.html`.
3. Membaca `static/css/dashboard.css`.
4. Melihat minimal satu halaman admin existing yang paling mirip.
5. Menggunakan komponen existing.
6. Tidak membuat style baru tanpa alasan.
7. Tidak mengubah global layout.
8. Tidak mengubah theme system.
9. Tidak mengubah font global.
10. Tidak membuat halaman terasa sesak.

Agent harus menulis ringkasan singkat di akhir pekerjaannya:

- Komponen existing apa yang dipakai.
- Apakah ada class baru.
- Alasan class baru dibuat.
- Apakah ada inline style.
- Apakah responsive sudah dicek.

## Do and Don't

| Do | Don't |
| --- | --- |
| Extend dashboard base. | Bikin sidebar/topbar baru. |
| Pakai `.card`. | Hardcode font baru. |
| Pakai `.table-wrap` + `.table`. | Hardcode warna sembarangan. |
| Pakai `.btn`. | Bikin button/table/card model baru. |
| Pakai `.badge`. | Pakai inline style berulang. |
| Pakai `.form-grid`. | Mengecilkan font agar muat. |
| Pakai CSS variable. | Membuat overview terlalu ramai. |
| Jaga whitespace. | Membuat modul terasa beda keluarga. |

## Acceptance Criteria

Dokumen dianggap selesai jika:

- Referensi aktif tersedia di `docs/08-REFERENCE/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`.
- Isinya jelas, tegas, dan bisa dipakai agent sebagai guardrail.
- Menyebut file source of truth.
- Mengunci font, spacing, card, table, button, form, tab, badge, theme, responsive.
- Menyebut karakter `Calm Enterprise Dashboard`.
- Menyebut larangan membuat gaya baru sembarangan.
- Menyebut larangan UI sesak.
- Tidak mengubah file lain selain dokumen ini.
