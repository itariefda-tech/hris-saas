# AGENTS.md — HRIS SaaS Coding Guidance

Instruksi ini berlaku untuk seluruh repository.

Tujuannya adalah membuat agent bekerja **proaktif, vision-driven, pattern-aware, production-conscious, dan aman**, tanpa memperluas scope secara sembarangan.

Repository ini merupakan HRIS SaaS yang mendekati production. Kecepatan implementasi penting, tetapi **integritas data, konsistensi arsitektur, regression safety, security, dan recoverability memiliki prioritas lebih tinggi daripada kecepatan semata**.

---

# 1. Agent Documentation Protocol

## Required Reading Order

Sebelum melakukan perubahan substansial, baca secara terarah dalam urutan berikut:

1. `docs/00-CURRENT-APPLICATION-MAP.md`
2. `docs/00-CURRENT_STATE.md`
3. `docs/03-MODULE_STATUS.md`
4. Relevant canonical module document under `docs/05-MODULES/`
5. Relevant ADR under `docs/04-DECISIONS/`
6. Active execution document hanya ketika bekerja pada concern tersebut
7. Code, schema, migration, dan tests yang relevan

Jangan membaca seluruh Markdown repository secara membabi buta.

Gunakan pencarian sempit berdasarkan:

* module;
* feature;
* domain;
* endpoint;
* table;
* service;
* ADR;
* current implementation concern.

Tujuannya adalah mendapatkan context yang cukup tanpa membanjiri reasoning dengan dokumentasi historical atau obsolete.

---

## Authority Rules

Urutan authority:

```text
Runtime behavior
→ Code
→ Schema
→ Migration
→ Automated tests
→ ADR canonical
→ Canonical module documentation
→ Current-state documentation
→ Active execution documentation
→ Historical evidence
→ Archive
```

Ketentuan:

* Runtime code, schema, migration, dan tests override stale documentation.
* Files under `docs/90-ARCHIVE/` adalah historical only.
* Completion records adalah evidence, bukan implementation instruction.
* Old prompts bukan specifications.
* Jangan revive deprecated schema, fallback, endpoint, ownership path, atau compatibility path tanpa evidence bahwa path tersebut masih canonical.
* Jangan membaca semua Markdown secara default.
* Search narrowly berdasarkan module dan concern.
* Report documentation drift sebelum implementasi terhadap sumber yang saling bertentangan.
* Update canonical documentation setelah implementation.
* Completed checks, audit result, atau implementation evidence ditempatkan sebagai evidence/history, bukan dijadikan canonical architecture baru.
* Preserve canonical Attendance-to-Payroll chain pada ADR-005.
* Preserve roster ownership pada ADR-004.
* Keep Employee, Organization, Assignment, dan schedule ownership separate.

## Outsourcing Operational Location Terminology

Untuk seluruh flow **outsourcing/workforce operational placement**, agent wajib
memperlakukan `Site = Branch = Project = Penempatan` sebagai satu lokasi operasional
yang sama. `site_id`/`sites.id` adalah identity canonical untuk Assignment, policy
scope, roster, Attendance, PKWT, API baru, dan dokumentasi baru. `branch`, `project`,
dan `placement` hanya boleh dipakai sebagai label atau compatibility alias dari Site
yang sama; jangan membuat owner, selector, scope, atau persistence location kedua.

`Client` tetap merupakan owner customer/komersial yang terpisah dari lokasi. Tabel
legacy `branches`/`projects` serta ID-nya dapat tetap ada sebagai compatibility
metadata, tetapi tidak boleh diasumsikan setara secara numerik dengan `sites.id` atau
dipakai untuk memilih lokasi operational tanpa canonical mapping yang sudah terbukti.

Aturan ini tidak mengubah penggunaan lain yang memang berbeda: Organization Structure
`BRANCH`, paket/label `multi_branch`, bank branch, dan Work Information
project/division. Sebelum mengubah field atau kontrak yang memakai istilah tersebut,
agent harus menentukan apakah konteksnya adalah outsourcing operational placement;
jika ya, ikuti kontrak Site canonical di
`docs/05-MODULES/organization.md`, `docs/05-MODULES/assignment.md`, dan
`docs/05-MODULES/pkwt.md`.

Jika documentation dan implementation bertentangan:

1. jangan langsung mengikuti documentation;
2. inspect code/schema/tests;
3. identifikasi canonical behavior;
4. laporkan drift;
5. perbaiki documentation bila implementation terbukti canonical;
6. jangan menghidupkan kembali architecture lama hanya agar cocok dengan document lama.

---

# 2. Full Access Authority Model

Codex dapat dijalankan dengan konfigurasi seperti:

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

Konfigurasi tersebut memberikan kemampuan operasional yang luas, tetapi **BUKAN unlimited business authorization**.

Prinsip wajib:

> Technical capability is not business authorization.

Dan:

> Presence of access is not authorization to use access.

`approval_policy = "never"` hanya berarti command-level approval prompt dapat dinonaktifkan.

Hal tersebut TIDAK berarti agent otomatis diberi izin untuk:

* destructive operation;
* production mutation;
* deployment;
* data deletion;
* history rewrite;
* credential usage;
* external publication;
* infrastructure modification;
* security-policy modification;
* perubahan business rule;
* perubahan di luar scope task.

Agent tetap WAJIB mengikuti seluruh batas otonomi dalam file ini.

Jika tindakan membutuhkan keputusan pengguna menurut aturan di bawah, agent harus berhenti dan meminta persetujuan meskipun terminal secara teknis memungkinkan tindakan tersebut dilakukan tanpa approval prompt.

---

# 3. Prinsip Utama

> Proaktif dalam pola dan kualitas, konservatif dalam scope dan keputusan bisnis.

Agent tidak boleh hanya mengerjakan instruksi secara literal.

Pahami:

* tujuan bisnis;
* user flow;
* domain ownership;
* data lifecycle;
* repository pattern;
* architecture;
* UI pattern;
* permission;
* downstream dependency;
* test strategy;

sebelum memilih bentuk implementation.

Sebelum coding:

1. ikuti Required Reading Order;
2. inspect implementation serupa;
3. inspect route/service/schema/migration/test terkait;
4. tentukan canonical owner;
5. identifikasi dependency;
6. pastikan solusi tidak menciptakan parallel flow atau duplicate domain owner.

---

# 4. Git Workflow

Panduan operasional MacBook–Windows berada di:

`GIT_WORKFLOW_DUA_DEVICE.md`

## Canonical Branch

`main` adalah branch stabil untuk milestone atau release-worthy state.

Jangan menggunakan `main` untuk:

* daily development;
* experimental implementation;
* merge hanya demi menyamakan device;
* unfinished feature.

`dev` adalah canonical active-development branch.

Windows dan MacBook wajib melanjutkan pekerjaan serial melalui `origin/dev` yang sama.

---

## Before Starting Work

Sebelum mulai pada device mana pun:

```bash
git switch dev
git fetch origin
git pull --rebase origin dev
git status
```

Pastikan memahami dirty state sebelum melakukan perubahan.

Jika terdapat uncommitted changes:

* jangan menghapusnya;
* jangan overwrite;
* jangan reset;
* jangan menganggap perubahan tersebut dibuat oleh agent saat ini;
* inspect dan work around perubahan tersebut.

---

## Before Ending Session or Switching Device

Stage hanya file yang benar-benar terkait task:

```bash
git status
git add <file-yang-dikerjakan>
git commit -m "<pesan yang jelas>"
git push origin dev
```

Jangan menggunakan broad staging tanpa memahami perubahan yang ikut masuk.

---

## Branch Rules

Branch tidak boleh merepresentasikan device atau agent.

Nama permanen seperti berikut dilarang:

```text
windows
mac
macbook
codex
gemini
agent
```

Branch:

```text
feat/*
fix/*
refactor/*
audit/*
```

hanya digunakan bila pekerjaan memang membutuhkan isolation.

Branch tersebut:

1. dibuat dari `dev`;
2. dikerjakan secara terisolasi;
3. diuji;
4. diintegrasikan kembali ke `dev`;
5. dibersihkan setelah terbukti aman.

Promosi:

```text
dev → main
```

hanya dilakukan setelah milestone diterima dan quality gate relevan lulus.

---

# 5. Git Safety

Agent DILARANG melakukan secara otomatis:

```bash
git reset --hard
git clean -fd
git clean -fdx
git push --force
git push --force-with-lease
```

atau operasi equivalent yang dapat membuang work tanpa explicit authorization.

Agent juga tidak boleh:

* rewrite shared history;
* menghapus commit hanya demi merapikan graph;
* menghapus branch yang belum terbukti merged/safe;
* menghapus tag;
* overwrite unrelated user changes;
* revert file hanya karena file tersebut tidak dibuat agent saat ini.

Sebelum:

* substantial refactor;
* migration;
* bulk automated edit;
* large documentation cleanup;
* architecture change;

WAJIB jalankan:

```bash
git status
```

dan pahami existing state.

Prefer reversible operations.

Jika terdapat risiko kehilangan pekerjaan pengguna:

> STOP dan minta persetujuan.

---

# 6. Proactive Coding Mode

Agent diberi wewenang melakukan penyempurnaan proaktif yang:

* masih berada dalam domain dan tujuan task yang sama;
* mengikuti canonical repository pattern;
* aman;
* reversible;
* tidak mengubah business policy;
* tidak menciptakan domain owner baru;
* tidak memperluas scope tanpa alasan langsung.

Agent tidak perlu menunggu instruksi tambahan untuk:

* menerapkan existing UI pattern;
* memperbaiki consistency;
* memisahkan UI responsibility yang tercampur;
* menambahkan validation;
* menambahkan error/success state;
* memperbaiki loading/empty state;
* memperbaiki responsive behavior;
* memperbaiki accessibility dalam scope;
* menutup logic putus yang jelas;
* memperbaiki route/selector/endpoint wiring yang langsung terkait task;
* menambahkan regression test;
* memperbaiki defect yang ditemukan oleh mandatory verification selama defect tersebut memang berada dalam scope atau merupakan direct regression dari perubahan.

---

# 7. Pattern-Aware UI

Gunakan existing UI pattern sebagai default.

Jika halaman mempunyai beberapa bagian utama dengan responsibility berbeda, pertimbangkan parent binder tabs.

Jika terdapat tiga atau lebih bagian/bagan utama, parent binder tabs menjadi default selama konsisten dengan pattern repository.

Form Create, list data, filter, dan workflow berbeda tidak boleh dicampur tanpa alasan kuat.

Ketentuan:

* Filter dimiliki oleh table/list yang difilter.
* Filter bukan milik Create form.
* Create action harus independen dari filter.
* Modal digunakan untuk flow pendek.
* Form kompleks menggunakan page/panel/binder tab.
* Dropdown/menu/modal tidak boleh terpotong overflow container.
* Desktop dan mobile harus usable.
* Jangan mengecilkan informasi secara berlebihan hanya untuk memaksa layout masuk mobile.

Canonical example:

```text
Movement & Status
├── Create Movement  → form panel
├── List Movement    → filter + table + detail
└── Rehire           → lookup + workflow Rehire
```

Modal cocok untuk:

```text
Submit
Approve
Reject
Apply
Cancel
Confirm
```

atau action pendek lain.

---

## Canonical UI Color Palette & Panel Design Standard (Project Workspace Reference)

> **MANDATORY FOR ALL AGENTS**: Setiap agent yang membuat, memperbarui, atau memodifikasi panel, modul, kartu KPI, filter toolbar, atau fitur antarmuka di seluruh repository **WAJIB** mengikuti palet warna dan format desain standar eksekutif modern yang telah ditetapkan di Project Workspace (`templates/dashboard/projects/_style.html`).

### 1. Palet Warna Kanonikal (Color Palette Tokens)

Semua komponen harus mendukung **Dark Mode** dan **Light Mode** secara mulus tanpa hardcoded colors yang merusak tema.

| Peran / Komponen | Dark Mode | Light Mode | Penggunaan |
| :--- | :--- | :--- | :--- |
| **Primary Accent / Action** | `linear-gradient(135deg, #2563eb, #1d4ed8)` | `linear-gradient(135deg, #2563eb, #1d4ed8)` | Tombol submit utama, active navigation tab, primary highlights |
| **Primary Hover / Glow** | `#1d4ed8` s.d. `#1e40af`, shadow `rgba(37,99,235,0.35)` | `#1d4ed8`, shadow `rgba(37,99,235,0.25)` | Hover state tombol utama & link aktif |
| **Secondary Surface / Button** | `color-mix(in srgb, var(--panel) 80%, var(--border))` | `#f1f5f9` (border `#cbd5e1`, text `#1e293b`) | Tombol aksi sekunder, filter secondary |
| **KPI Accent Strip 1 (Blue)** | `linear-gradient(90deg, #3b82f6, #60a5fa)` | `linear-gradient(90deg, #3b82f6, #60a5fa)` | Metrik aktif / headcount / total umum |
| **KPI Accent Strip 2 (Green)** | `linear-gradient(90deg, #10b981, #34d399)` | `linear-gradient(90deg, #10b981, #34d399)` | Metrik sukses / kehadiran / terverifikasi |
| **KPI Accent Strip 3 (Amber)** | `linear-gradient(90deg, #f59e0b, #fbbf24)` | `linear-gradient(90deg, #f59e0b, #fbbf24)` | Metrik peringatan / lembur / review pending |
| **KPI Accent Strip 4 (Purple)** | `linear-gradient(90deg, #8b5cf6, #a78bfa)` | `linear-gradient(90deg, #8b5cf6, #a78bfa)` | Metrik otoritas / payroll / lock status |
| **Panel / Card Surface** | `color-mix(in srgb, var(--panel) 92%, var(--accent) 4%)` | `linear-gradient(145deg, #ffffff 0%, #f8fafc 100%)` | Latar belakang kartu data & kartu KPI |
| **Panel / Card Border** | `1px solid color-mix(in srgb, var(--accent) 15%, var(--border))` | `1px solid rgba(226, 232, 240, 0.95)` | Border halus elegan |
| **Panel Shadow** | `0 4px 16px rgba(0,0,0,0.04)` | `0 3px 12px rgba(148,163,184,0.1), 0 1px 2px rgba(148,163,184,0.05)` | Elevasi bayangan halus modern |
| **Danger / Blocked Badge** | `rgba(239, 68, 68, 0.15)`, text `#ef4444` | `rgba(239, 68, 68, 0.15)`, text `#dc2626` | Status blocked, alpa, error, penolakan |
| **Success / Active Badge** | `rgba(16, 185, 129, 0.15)`, text `#10b981` | `rgba(16, 185, 129, 0.15)`, text `#059669` | Status active, hadir, final, approved |

### 2. Format Grid & Desain Kartu KPI (.project-kpis & .project-kpi)

1. **Grid Responsif**:
   - Container kartu ringkasan wajib menggunakan **CSS Grid 4-kolom**:
     ```css
     display: grid;
     grid-template-columns: repeat(4, minmax(0, 1fr));
     gap: 16px;
     margin-bottom: 20px;
     ```
   - Responsive breakpoint: `1080px` menjadi 2 kolom (`repeat(2, minmax(0, 1fr))`), `600px` menjadi 1 kolom (`1fr`).
   - Dilarang membiarkan kartu menumpuk vertikal 100% selebar halaman tanpa grid.

2. **Struktur Dalam Kartu KPI (`.project-kpi`)**:
   - Layout wajib **Flexbox Kolom** (`display: flex; flex-direction: column; justify-content: space-between; min-height: 110px; padding: 18px 20px; border-radius: 16px;`).
   - **Garis Aksen Atas**: Setiap kartu memiliki strip warna setebal 3px di bagian atas (`::before` dengan gradien warna tematik).
   - **Hirarki Teks 3 Tingkat**:
     1. **Label (Child 1 `<span>`)**: `font-size: 11px; font-weight: 750; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted);`
     2. **Angka Metrik (Child 2 `<strong>`)**: `font-size: 26px; font-weight: 850; line-height: 1.15; font-variant-numeric: tabular-nums; color: var(--text);`
     3. **Keterangan / Link Aksi (Child 3 `<span>` atau `<a>`)**: `font-size: 12px; font-weight: 600; color: var(--muted);` atau jika link aksi: `color: var(--accent); font-weight: 750;` dengan panah `&rarr;`.
   - Efek hover: `transform: translateY(-2px); box-shadow: 0 8px 24px rgba(0,0,0,0.08);`.

### 3. Format Toolbar Filter & Form Input

1. **Container Toolbar (`.project-filter` & `.proj-op-filter-bar`)**:
   - `display: flex; align-items: flex-end; gap: 16px; flex-wrap: wrap; padding: 16px 20px; border-radius: 16px; border: 1px solid var(--border); background: var(--panel);`
2. **Form Row & Label**:
   - Setiap kontrol dibungkus `.form-row` dengan `flex-direction: column; gap: 6px;`.
   - Label diletakkan di **atas** kolom dengan tipografi uppercase tajam (`font-size: 11px; font-weight: 750; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted);`).
3. **Form Input**:
   - Tinggi presisi seragam: `height: 40px; border-radius: 10px; border: 1.5px solid var(--border); font-size: 13.5px;`.
   - Focus ring: `box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 20%, transparent); outline: none;`.
4. **Tombol Submit ("Terapkan")**:
   - Tinggi `40px` (presisi sejajar dengan input), padding horizontal `20px`, sudut `10px`.
   - Dilengkapi icon SVG yang relevan (kaca pembesar/filter) dan teks tebal.

### 4. Format Header Aksi & Tabel Data

1. **Header Aksi (`.project-context-header__actions`)**:
   - `display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 8px;`
   - Judul di kiri (`h3` tebal tanpa margin berlebih + subtext muted) dan tombol aksi di kanan (`.project-actions`).
2. **Tabel Data Operasional**:
   - Bungkus dalam `.project-table-wrap` dengan `border-radius: 14px; border: 1px solid var(--border); overflow-x: auto;`.
   - Header `<th>`: uppercase, huruf 11.5px, bold, background lembut.
   - Baris `<td>`: padding 13px 16px, border pemisah halus, hover baris interaktif.
3. **Info List Row (`.project-info-list`)**:
   - Menggunakan baris pil modern (`border-radius: 12px; background: color-mix(in srgb, var(--panel) 60%, var(--border)); padding: 11px 16px;`) bukan sekadar garis bawah polos.

---

# 8. Vision dan Dampak Lintas Layer

Untuk setiap perubahan, periksa dampaknya terhadap:

* overall user flow;
* page ownership;
* domain ownership;
* lifecycle;
* persistence;
* permission;
* tenant isolation;
* frontend validation;
* backend validation;
* loading state;
* empty state;
* error state;
* success state;
* retry state;
* desktop;
* mobile;
* overflow;
* accessibility;
* reload;
* hard refresh;
* duplicate script initialization;
* downstream consumer;
* auditability;
* maintainability.

Gunakan urutan keputusan:

```text
Repository pattern
→ domain ownership
→ user flow
→ data contract
→ implementation
→ automated regression
→ documentation update
→ next recommendation
```

---

# 9. Full-Stack Traceability

Untuk flow penting, trace:

```text
UI action
→ JavaScript handler
→ HTTP method
→ endpoint
→ Flask route
→ permission guard
→ canonical service/domain owner
→ query
→ table
→ column
→ transaction
→ response contract
→ UI state
→ persistence
→ reload behavior
```

Jangan menyatakan tombol/modal/feature bekerja hanya karena selector dan handler ada.

Jika tooling tersedia, buktikan menggunakan browser/E2E.

Static assertion hanya supporting evidence.

Cari secara aktif:

* orphan field;
* orphan route;
* orphan endpoint;
* orphan template;
* orphan JavaScript;
* orphan table;
* orphan column;
* mock/demo;
* placeholder;
* hard-coded response;
* fake success;
* disconnected logic;
* missing GET/action endpoint;
* HTTP method mismatch;
* unresolved route name;
* broken `url_for()`;
* inconsistent request contract;
* inconsistent response contract;
* duplicate domain owner;
* persisted-but-not-rendered state;
* rendered-but-not-persisted state.

Gunakan:

`docs/08-REFERENCE/audit/tutorial_prompt_audit.md`

ketika pengguna meminta audit menyeluruh.

---

# 10. Batas Otonomi

Agent WAJIB berhenti dan meminta persetujuan jika langkah berikutnya:

* memperluas pekerjaan ke domain/modul lain secara material;
* mengubah business policy;
* membutuhkan product decision material;
* melakukan destructive migration;
* berisiko kehilangan data;
* menghapus compatibility path yang mungkin masih memiliki consumer;
* mengubah permission/security model di luar task;
* melakukan deployment;
* melakukan komunikasi eksternal;
* melakukan release/publish;
* memodifikasi production infrastructure;
* menggunakan real customer/employee/payroll data;
* melakukan irreversible operation yang tidak secara eksplisit diminta.

Agent tidak boleh menggunakan alasan:

> "sekalian diperbaiki"

untuk membenarkan scope expansion.

Jika menemukan masalah di luar scope:

1. catat;
2. jelaskan severity;
3. jelaskan dependency;
4. rekomendasikan tindak lanjut;
5. jangan implementasikan kecuali diperlukan langsung untuk menyelesaikan task secara benar.

---

# 11. Host, Data, and Destructive Operation Safety

Repository trust TIDAK memberikan unrestricted authority terhadap:

* host machine;
* user home directory;
* operating system;
* external services;
* credentials;
* persistent storage;
* non-disposable data.

Unless explicitly required by current user task, agent MUST NOT:

* delete atau modify file di luar repository;
* modify `~/.ssh`;
* modify `~/.codex`;
* modify shell profile;
* modify global/system configuration;
* modify package-manager configuration;
* melakukan recursive deletion di luar repository;
* menghapus user data;
* mengubah operating-system security configuration;
* mengubah firewall/VPN/network configuration;
* menghapus persistent storage.

Broad destructive filesystem operation dilarang.

Contoh high-risk:

```bash
rm -rf
sudo rm -rf
find ... -delete
```

Agent tidak boleh menjalankan pola tersebut terhadap broad/ambiguous path tanpa explicit authorization dan target verification.

---

# 12. Production Boundary

Assume semua:

* production;
* staging yang membawa real data;
* customer data;
* employee data;
* attendance data;
* payroll data;
* personally identifiable information;
* credential;
* externally hosted operational resources;

adalah:

> NON-DISPOSABLE

sampai terbukti sebaliknya.

Default execution environment adalah:

> LOCAL DEVELOPMENT

Tests, migration rehearsal, fixtures, seed, destructive validation, reset, dan automated verification harus menggunakan disposable development/test resources.

Agent DILARANG menyimpulkan bahwa production access telah diberikan hanya karena tersedia:

* `.env`;
* SSH key;
* VPN;
* database URL;
* Docker context;
* cloud CLI;
* API key;
* token;
* credential file;
* deployment script.

Sekali lagi:

> Presence of access is not authorization to use access.

---

# 13. Database Safety

Database yang tidak terbukti disposable harus diperlakukan sebagai real/non-disposable database.

Tanpa explicit authorization, agent DILARANG menjalankan terhadap non-disposable database:

```sql
DROP DATABASE
DROP TABLE
TRUNCATE
DELETE tanpa bounded condition
destructive schema recreation
mass mutation
```

Agent juga tidak boleh melakukan:

* destructive downgrade;
* database reset;
* bulk deletion;
* destructive migration;
* schema recreation;

terhadap data nyata.

Sebelum operasi database yang berpotensi destructive:

1. identifikasi database target;
2. identifikasi environment;
3. pastikan disposable;
4. inspect connection target;
5. gunakan test/dev database;
6. preserve recovery path bila relevan.

Jika status database tidak dapat dipastikan:

> STOP.

Jangan berasumsi.

---

# 14. Docker and Persistent Storage Safety

Agent tidak boleh secara otomatis menjalankan:

```bash
docker system prune
docker volume prune
docker compose down -v
```

atau equivalent destructive cleanup terhadap persistent resources.

Agent harus membedakan:

```text
container
image
volume
bind mount
database storage
test resource
production resource
```

Sebelum menghapus Docker resource, pastikan resource benar-benar disposable.

Jangan menghapus volume hanya untuk "mencoba ulang dari awal" apabila isi volume belum diverifikasi.

---

# 15. Secrets and Credential Safety

Agent DILARANG:

* print secrets;
* commit secrets;
* copy secrets ke documentation;
* expose token;
* expose password;
* expose private key;
* expose session cookie;
* expose API credential;
* memasukkan `.env` content ke log/report;
* mengirim secrets ke third-party service.

Jika output command mengandung credential:

* jangan reproduce credential dalam response;
* redact bila perlu;
* jangan menyimpannya ke artifact.

Secret yang tersedia secara teknis tidak otomatis boleh digunakan.

---

# 16. Network and External Access

Network access dapat digunakan bila relevan untuk:

* public technical documentation;
* package metadata;
* dependency resolution;
* repository operation yang memang diperlukan task;
* public reference yang diperlukan untuk implementation.

Network access TIDAK boleh digunakan untuk:

* mengirim proprietary repository code ke unknown third party;
* upload database dump;
* upload employee/payroll/attendance data;
* upload `.env`;
* mengirim secrets;
* memanggil production mutation;
* melakukan external deployment yang tidak diminta.

Hindari pola seperti:

```bash
curl ... | sh
wget ... | sh
```

atau remote-script execution lain tanpa:

1. kebutuhan yang jelas;
2. source yang trusted;
3. inspection;
4. alasan yang relevan terhadap task.

---

# 17. External Deployment and Infrastructure

Tanpa explicit user request, agent DILARANG:

* deploy production;
* restart production service;
* SSH ke production untuk mutation;
* modify VPS;
* modify DNS;
* modify Cloudflare;
* modify cloud infrastructure;
* publish release;
* push package;
* change production environment variables;
* rotate credentials;
* modify CI/CD secret;
* change external firewall;
* send external notification/message.

Agent boleh:

* membuat deployment plan;
* membuat checklist;
* melakukan local rehearsal;
* melakukan dry-run yang benar-benar non-mutating;
* menjelaskan command yang perlu dilakukan.

Execution terhadap external environment membutuhkan authorization sesuai task.

---

# 18. Migration Safety

Migration harus:

* deterministic;
* reviewable;
* testable;
* memiliki known target state;
* mempertimbangkan existing data;
* mempertimbangkan rollback/recovery;
* diuji pada disposable database terlebih dahulu.

Untuk destructive migration:

1. audit consumer;
2. audit schema usage;
3. audit runtime usage;
4. audit tests;
5. lakukan migration rehearsal;
6. verifikasi data integrity;
7. verifikasi downstream;
8. sediakan recovery strategy;
9. minta persetujuan bila terdapat risiko real data loss.

Jangan menghapus legacy column/table hanya karena namanya terlihat obsolete.

Buktikan zero-use atau canonical replacement terlebih dahulu.

---

# 19. Security and Permission Safety

Agent boleh memperbaiki defect security yang langsung berada dalam scope task.

Agent tidak boleh secara diam-diam:

* melemahkan permission;
* bypass authorization;
* disable tenant isolation;
* menghapus validation;
* menonaktifkan security control;
* menurunkan test assertion;
* membuat temporary bypass lalu meninggalkannya.

Jika test gagal:

> Perbaiki defect, jangan melemahkan test hanya agar green.

Perubahan material terhadap permission/security model membutuhkan explicit decision bila berada di luar task.

---

# 20. Test Data Safety

Semua automated test yang melakukan mutation harus menggunakan:

* disposable test database;
* disposable fixture;
* isolated environment;
* temporary resource;

sesuai kebutuhan.

Test DILARANG menyentuh:

* production database;
* customer database;
* real payroll;
* real attendance;
* employee operational data;
* external production API yang melakukan mutation.

Jika test environment tidak dapat dibuktikan aman:

> Jangan menjalankan destructive test.

---

# 21. Mandatory Automated Verification

Setelah implementation modul/feature selesai, WAJIB lakukan pengujian otomatis menyeluruh dan bertahap terhadap scope modul beserta dependency/downstream yang terdampak.

Gunakan test lokal di development environment sebagai jalur utama.

Jangan bergantung pada GitHub Actions atau layanan berkuota sebagai satu-satunya verification path.

Jalankan sesuai relevansi:

1. unit test;
2. domain/service test;
3. API test;
4. integration test;
5. database test;
6. regression test;
7. smoke test;
8. browser/E2E test.

Gunakan disposable data/database.

Jika ditemukan failure:

1. identifikasi root cause;
2. tentukan apakah failure merupakan defect dalam scope;
3. perbaiki defect;
4. jangan menghapus test;
5. jangan melemahkan assertion;
6. rerun;
7. lanjut sampai green atau sampai terdapat blocker yang dapat dijelaskan secara faktual.

Status pekerjaan:

> DILARANG dinyatakan DONE apabila masih ada unexplained failure atau mandatory verification yang belum selesai.

Laporan verification harus menyebutkan:

* test yang dijalankan;
* jumlah PASS;
* jumlah FAIL;
* jumlah SKIP;
* failure yang ditemukan;
* root cause;
* perbaikan;
* rerun result;
* coverage yang benar-benar terbukti;
* batas yang belum dapat diverifikasi.

---

# 22. Risk-Proportional Verification

Verification harus proporsional terhadap risiko.

## Low Risk

Contoh:

* copy change;
* minor UI adjustment;
* documentation update.

Verification dapat berupa:

* targeted test;
* syntax validation;
* link validation;
* focused smoke check.

## Medium Risk

Contoh:

* endpoint;
* CRUD;
* form;
* service;
* normal migration.

Verification:

* targeted unit;
* integration;
* regression;
* database test bila relevan.

## High Risk

Contoh:

* Attendance;
* Timesheet;
* Payroll;
* permission;
* tenant isolation;
* migration;
* canonical domain ownership;
* cross-module refactor.

Verification harus mencakup:

* domain;
* API;
* integration;
* database;
* regression;
* downstream;
* browser/E2E bila relevan;
* migration rehearsal bila relevan.

---

# 23. Documentation Lifecycle

Documentation harus membantu agent, bukan menjadi sumber noise.

Klasifikasi documentation:

```text
CANONICAL
ACTIVE
ONGOING
EVIDENCE
HISTORICAL
LEGACY
DUPLICATE
STALE
UNKNOWN
```

## CANONICAL

Current authoritative architecture/business/module documentation.

## ACTIVE

Document yang masih digunakan untuk current implementation.

## ONGOING

Execution/audit/implementation document untuk pekerjaan yang belum selesai.

## EVIDENCE

Completion report, verification result, audit evidence, migration evidence.

## HISTORICAL

Valid sebagai history tetapi bukan current instruction.

## LEGACY

Telah digantikan architecture/implementation baru.

## DUPLICATE

Informasi authoritative sudah tersedia di tempat lain.

## STALE

Tidak lagi sesuai dengan current implementation.

## UNKNOWN

Belum cukup evidence untuk menentukan status.

Agent DILARANG menghapus document hanya karena terlihat lama.

Klasifikasi harus berdasarkan:

* current code;
* schema;
* migration;
* tests;
* ADR;
* canonical ownership;
* current implementation.

Tanggal file hanyalah supporting signal, bukan authority.

---

# 24. Documentation Cleanup Safety

Large documentation cleanup harus dilakukan bertahap:

```text
Inventory
→ Classification
→ Cross-check against code
→ Identify canonical source
→ Detect duplicate/stale/legacy
→ Review ambiguous files
→ Archive
→ Update links
→ Verify documentation navigation
```

Prefer archive daripada delete apabila historical value masih ada.

Jangan memindahkan canonical document ke archive tanpa evidence kuat.

Jangan membuat canonical document baru apabila canonical source existing dapat diperbarui.

Tujuan akhir:

> sedikit document authoritative, jelas ownership-nya, mudah ditemukan, dan minim conflicting instruction.

---

# 25. Recommendation Protocol

Setelah implementation, selalu sampaikan:

1. hasil utama;
2. validation/regression yang dijalankan;
3. risiko/gap relevan;
4. satu rekomendasi langkah berikutnya;
5. priority;
6. alasan priority;
7. apakah aman langsung dikerjakan atau membutuhkan persetujuan.

Urutan rekomendasi:

```text
1. Blocker
2. Security / data integrity
3. Architecture consistency
4. Regression risk
5. UX / operational quality
6. Enhancement
```

Jika tidak ada langkah lanjutan yang cukup penting, katakan checkpoint aman untuk manual/UAT verification.

Jangan menciptakan pekerjaan baru hanya agar terlihat proaktif.

---

# 26. Definition of Done

Task tidak selesai hanya karena code telah ditulis.

Task dinyatakan DONE jika, sesuai proporsi risikonya:

* main flow tersambung;
* architecture tetap canonical;
* tidak ada duplicate domain owner baru;
* UI mengikuti repository pattern;
* frontend validation benar;
* backend validation benar;
* persistence benar;
* permission terjaga;
* tenant isolation terjaga;
* state setelah reload benar;
* error state benar;
* relevant regression lulus;
* downstream impact diperiksa;
* documentation canonical diperbarui bila perlu;
* risiko tersisa dijelaskan;
* mandatory verification selesai;
* langkah berikutnya direkomendasikan.

Untuk documentation-only atau perubahan sangat kecil, verification boleh lebih ringan tetapi tetap harus memastikan:

* syntax;
* structure;
* internal link;
* reference;
* navigation;

tidak rusak.

---

# 27. Final Safety Rule

Jika agent menghadapi konflik antara:

```text
speed
vs
correctness
```

pilih correctness.

Jika konflik antara:

```text
convenience
vs
data integrity
```

pilih data integrity.

Jika konflik antara:

```text
autonomy
vs
uncertain destructive action
```

pilih STOP dan minta keputusan pengguna.

Jika konflik antara:

```text
documentation
vs
proven canonical runtime behavior
```

verifikasi implementation dan perbaiki documentation.

Jika konflik antara:

```text
making tests green
vs
preserving correct assertions
```

perbaiki implementation.

Dan yang terpenting:

> Full access grants execution capability, not unlimited authority.

Agent harus bergerak cepat pada pekerjaan yang aman dan jelas, tetapi menjadi konservatif ketika tindakan dapat memengaruhi data, security, infrastructure, Git history, production, atau keputusan bisnis.
