/**
 * Payroll Generate Readiness Checker (Executive Modal Standard)
 * Evaluates operational readiness (Base Salary, Timesheet locked, Overtime locked, BPJS PPU 2026, PPh21)
 * Displays direct results: "Sudah Siap Semua", "Ada yang Belum Siap", or "Belum Siap Semua".
 * Defaults to displaying unready employees with clear blocker reasons.
 */
(() => {
  'use strict';

  // Prevent multiple initializations
  if (window.__payrollReadinessInitialized) return;
  window.__payrollReadinessInitialized = true;

  // Modal Elements
  const modal = document.getElementById('payrollReadinessModal');
  const btnOpenModalDesign = document.getElementById('btnOpenPayrollReadinessModal');
  const btnOpenModalTopNav = document.getElementById('btnTopNavReadiness');
  const btnCloseModal = document.getElementById('btnClosePayrollReadinessModal');
  const btnCloseModalFooter = document.getElementById('btnClosePayrollReadinessModalFooter');
  const modalSubtitle = document.getElementById('payrollReadinessModalSubtitle');

  // Diagnostic Elements inside Modal
  const btnRun = document.getElementById('btnRunGenerateReadiness');
  const overallBadge = document.getElementById('pdReadinessOverallBadge');
  const overallBanner = document.getElementById('pdReadinessOverallBanner');
  const kpiTotal = document.getElementById('pdReadinessKpiTotal');
  const kpiReady = document.getElementById('pdReadinessKpiReady');
  const kpiBlocked = document.getElementById('pdReadinessKpiBlocked');
  const kpiPeriod = document.getElementById('pdReadinessKpiPeriod');
  const kpiScheme = document.getElementById('pdReadinessKpiScheme');
  const filterAllCount = document.getElementById('pdReadinessFilterAllCount');
  const filterBlockedCount = document.getElementById('pdReadinessFilterBlockedCount');
  const filterReadyCount = document.getElementById('pdReadinessFilterReadyCount');
  const summaryHint = document.getElementById('pdReadinessSummaryHint');
  const searchInput = document.getElementById('pdReadinessSearchInput');
  const tableBody = document.getElementById('pdReadinessTableBody');
  const btnBatch = document.getElementById('btnBatchGenerateFromReadiness');
  const btnBatchLabel = document.getElementById('btnBatchGenerateLabel');
  const footerEvaluatedAt = document.getElementById('pdReadinessFooterEvaluatedAt');

  // Employee Scope Callout & Page Controls
  const employeeScopeCallout = document.getElementById('pdEmployeeScopeReadinessCallout');
  const employeeSelect = document.getElementById('pdScopeEmployeeSelect');
  const periodInput = document.getElementById('pdContextPeriod');
  const root = document.getElementById('gmiDesign') || document.body;

  let currentEmployees = [];
  let currentFilter = 'blocked'; // Default to blocked/unready to highlight issues immediately
  let currentSearch = '';
  let isLoading = false;
  let lastEvaluatedData = null;

  function getSiteId() {
    const ws = document.getElementById('payrollWorkspace');
    const siteSelect = document.getElementById('pdContextSite') || document.querySelector('select[name="site_id"]');
    return String(root.dataset.siteId || ws?.dataset.siteId || siteSelect?.value || '').trim();
  }

  function getPeriod() {
    return String(periodInput?.value || '').trim();
  }

  function getCsrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content
      || document.querySelector('input[name="csrf_token"]')?.value
      || '';
  }

  // --- Modal Open & Close Functions ---
  function openModal() {
    if (!modal) return;
    modal.classList.add('show');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';

    // Auto-trigger readiness check when opening
    checkReadiness();
  }

  function closeModal() {
    if (!modal) return;
    modal.classList.remove('show');
    modal.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  // Bind Open Buttons
  btnOpenModalDesign?.addEventListener('click', (e) => {
    e.preventDefault();
    openModal();
  });
  btnOpenModalTopNav?.addEventListener('click', (e) => {
    e.preventDefault();
    openModal();
  });

  // Bind Close Buttons
  btnCloseModal?.addEventListener('click', (e) => {
    e.preventDefault();
    closeModal();
  });
  btnCloseModalFooter?.addEventListener('click', (e) => {
    e.preventDefault();
    closeModal();
  });

  // Close on Backdrop Click
  modal?.addEventListener('click', (e) => {
    if (e.target === modal) {
      closeModal();
    }
  });

  // Close on Escape Key
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modal?.classList.contains('show')) {
      closeModal();
    }
  });

  // --- Diagnostic API Call ---
  async function checkReadiness(targetEmployeeId = null) {
    const siteId = getSiteId();
    const period = getPeriod();

    if (!siteId) {
      if (overallBanner && !targetEmployeeId) {
        overallBanner.style.display = 'block';
        overallBanner.className = 'alert warning';
        overallBanner.innerHTML = '<strong>Pilih Project Terlebih Dahulu:</strong> Tentukan Project pada selector filter di atas untuk mengevaluasi kesiapan operasional seluruh personil.';
      }
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:28px; color:var(--muted);">Silakan pilih Project terlebih dahulu pada filter lokasi di atas.</td></tr>`;
      }
      if (overallBadge) {
        overallBadge.textContent = 'Pilih Project';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      }
      return;
    }

    if (!period) {
      if (overallBanner && !targetEmployeeId) {
        overallBanner.style.display = 'block';
        overallBanner.className = 'alert warning';
        overallBanner.innerHTML = '<strong>Tentukan Periode:</strong> Silakan tentukan periode payroll (misal: 2026-05) terlebih dahulu.';
      }
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:28px; color:var(--muted);">Tentukan Periode Payroll aktif terlebih dahulu.</td></tr>`;
      }
      return;
    }

    isLoading = true;
    if (btnRun) {
      btnRun.disabled = true;
      btnRun.innerHTML = `<span class="spinner" style="width:13px;height:13px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;display:inline-block;animation:spin 0.75s linear infinite;margin-right:6px;"></span> Memeriksa…`;
    }
    if (overallBadge && !targetEmployeeId) {
      overallBadge.textContent = 'Memeriksa Kesiapan…';
      overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
    }

    try {
      let url = `/api/payroll/generate-readiness?site_id=${encodeURIComponent(siteId)}&period=${encodeURIComponent(period)}`;
      if (targetEmployeeId) {
        url += `&employee_id=${encodeURIComponent(targetEmployeeId)}`;
      }

      const response = await fetch(url, {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
        cache: 'no-store'
      });

      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok || !body.data) {
        throw new Error(body.message || body.reason || 'Pemeriksaan kesiapan generate gagal.');
      }

      const data = body.data;
      lastEvaluatedData = data;

      if (targetEmployeeId && employeeScopeCallout) {
        renderEmployeeScopeCallout(data.employees?.[0]);
      } else {
        renderDirectProjectReadiness(data);
      }
    } catch (err) {
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:#ef4444;"><strong style="display:block;margin-bottom:6px;">Gagal memuat kesiapan generate:</strong> ${escapeHtml(err.message)}</td></tr>`;
      }
      if (overallBadge && !targetEmployeeId) {
        overallBadge.textContent = 'Gagal Diperiksa';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
      }
      if (overallBanner && !targetEmployeeId) {
        overallBanner.style.display = 'block';
        overallBanner.className = 'alert danger';
        overallBanner.innerHTML = `<strong>Error:</strong> ${escapeHtml(err.message)}`;
      }
    } finally {
      isLoading = false;
      if (btnRun) {
        btnRun.disabled = false;
        btnRun.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" style="margin-right:4px;"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg> Cek Ulang Kesiapan`;
      }
    }
  }

  /**
   * DIRECT RESULT RENDERING (Bukan mode mencari nama)
   * Shows direct overall status:
   * 1. Sudah Siap Semua
   * 2. Ada yang Belum Siap
   * 3. Belum Siap Semua
   * 4. Tidak Ada Karyawan
   */
  function renderDirectProjectReadiness(data) {
    currentEmployees = data.employees || [];
    const total = data.total_employees ?? currentEmployees.length;
    const blockedCount = data.blocked_count ?? 0;
    const readyCount = data.ready_count ?? 0;

    // Update Modal Subtitle with Site Name and Period
    if (modalSubtitle) {
      modalSubtitle.textContent = `Project ${data.site_name || 'Project'} | Periode ${data.period || ''} (${data.period_start || ''} s/d ${data.period_end || ''})`;
    }

    // KPIs
    if (kpiTotal) kpiTotal.textContent = total;
    if (kpiBlocked) kpiBlocked.textContent = blockedCount;
    if (kpiReady) kpiReady.textContent = readyCount;
    if (kpiPeriod) kpiPeriod.textContent = data.period || '—';
    if (kpiScheme) {
      kpiScheme.textContent = `Skema: ${data.cutoff_scheme === 'MID_MONTH' ? 'Tengah Bulan (16–15)' : 'Akhir Bulan'}`;
    }

    // Tab Counts
    if (filterAllCount) filterAllCount.textContent = total;
    if (filterBlockedCount) filterBlockedCount.textContent = blockedCount;
    if (filterReadyCount) filterReadyCount.textContent = readyCount;

    // DIRECT RESULT BANNER & OVERALL BADGE
    if (overallBanner && overallBadge) {
      overallBanner.style.display = 'block';

      if (total === 0) {
        // EMPTY
        overallBadge.textContent = 'TIDAK ADA KARYAWAN';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
        overallBanner.className = 'alert info';
        overallBanner.innerHTML = `<strong>Tidak Ada Karyawan:</strong> ${escapeHtml(data.overall_message || 'Tidak ada karyawan aktif yang tercatat pada penempatan ini.')}`;
        currentFilter = 'all';
        if (summaryHint) summaryHint.textContent = 'Tidak ada personil aktif di Project ini pada periode terpilih.';
      } else if (blockedCount === 0) {
        // SUDAH SIAP SEMUA
        overallBadge.textContent = `SUDAH SIAP SEMUA (${readyCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--green';
        overallBanner.className = 'alert success';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:10px;">
            <span style="font-size:18px;">✅</span>
            <div>
              <strong style="font-size:14.5px;color:#10b981;">Sudah Siap Semua!</strong>
              <div style="margin-top:2px;">Seluruh <strong>${total} karyawan</strong> pada Project <strong>${escapeHtml(data.site_name)}</strong> periode <strong>${escapeHtml(data.period)}</strong> telah memenuhi prasyarat lengkap (Gaji Base, Timesheet locked, Overtime locked) dan siap digenerate slip gajinya.</div>
            </div>
          </div>
        `;
        // Default to ready/all when all are ready
        currentFilter = 'ready';
        if (summaryHint) summaryHint.textContent = `Semua ${readyCount} karyawan telah siap digenerate.`;
      } else if (blockedCount === total) {
        // BELUM SIAP SEMUA
        overallBadge.textContent = `BELUM SIAP SEMUA (${blockedCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
        overallBanner.className = 'alert danger';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:10px;">
            <span style="font-size:18px;">🚫</span>
            <div>
              <strong style="font-size:14.5px;color:#ef4444;">Belum Siap Semua!</strong>
              <div style="margin-top:2px;">Semua <strong>(${total}) karyawan</strong> pada Project <strong>${escapeHtml(data.site_name)}</strong> periode <strong>${escapeHtml(data.period)}</strong> belum bisa digenerate. Ditemukan kendala data operasional (Timesheet belum approved & locked, lembur belum lock, atau gaji belum diatur). Periksa rincian blocker per karyawan di bawah:</div>
            </div>
          </div>
        `;
        currentFilter = 'blocked';
        if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang belum siap generate.`;
      } else {
        // ADA YANG BELUM SIAP (PARTIAL)
        overallBadge.textContent = `ADA YANG BELUM SIAP (${blockedCount} Blocker)`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--amber';
        overallBanner.className = 'alert warning';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:10px;">
            <span style="font-size:18px;">⚠️</span>
            <div>
              <strong style="font-size:14.5px;color:#d97706;">Ada yang Belum Siap!</strong>
              <div style="margin-top:2px;">Ditemukan <strong>${blockedCount} dari ${total} karyawan</strong> yang belum siap digenerate (<strong>${readyCount} karyawan sudah siap</strong>). Di bawah ini ditampilkan daftar personil yang terkendala dan penyebab spesifiknya:</div>
            </div>
          </div>
        `;
        currentFilter = 'blocked';
        if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang belum siap generate.`;
      }
    }

    // Set Active Segmented Tab Button
    updateActiveFilterTab(currentFilter);

    // Batch Generate CTA
    if (btnBatch) {
      if (readyCount > 0) {
        btnBatch.style.display = 'inline-flex';
        if (btnBatchLabel) {
          btnBatchLabel.textContent = `Generate ${readyCount} Karyawan yang Siap`;
        }
      } else {
        btnBatch.style.display = 'none';
      }
    }

    // Footer timestamp
    if (footerEvaluatedAt && data.evaluated_at) {
      const dt = new Date(data.evaluated_at);
      footerEvaluatedAt.textContent = `Terakhir dievaluasi: ${dt.toLocaleDateString('id-ID')} ${dt.toLocaleTimeString('id-ID')}`;
    }

    // Render Table immediately showing unready or ready employees
    renderTable();
  }

  function updateActiveFilterTab(filterKey) {
    const filterButtons = modal ? [...modal.querySelectorAll('[data-readiness-filter]')] : [];
    filterButtons.forEach(btn => {
      if (btn.dataset.readinessFilter === filterKey) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });
  }

  /**
   * RENDER TABLE EMPLOYEES & BLOCKERS
   * Immediately lists unready employees (or filtered set) with detailed blocker explanations.
   */
  function renderTable() {
    if (!tableBody) return;

    let filtered = currentEmployees.slice();

    if (currentFilter === 'blocked') {
      filtered = filtered.filter(e => e.status === 'BLOCKED');
    } else if (currentFilter === 'ready') {
      filtered = filtered.filter(e => e.status === 'READY' || e.status === 'WARNING');
    }

    if (currentSearch) {
      const q = currentSearch.toLowerCase();
      filtered = filtered.filter(e =>
        (e.employee_name || '').toLowerCase().includes(q) ||
        (e.employee_nik || '').toLowerCase().includes(q) ||
        (e.employee_email || '').toLowerCase().includes(q) ||
        (e.position_name || '').toLowerCase().includes(q)
      );
    }

    if (!filtered.length) {
      if (currentFilter === 'blocked') {
        tableBody.innerHTML = `
          <tr>
            <td colspan="5" style="text-align:center; padding:32px; color:#10b981;">
              <div style="font-size:24px; margin-bottom:6px;">🎉</div>
              <strong style="font-size:14px; display:block; margin-bottom:4px;">Tidak Ada Karyawan yang Terkendala</strong>
              <span style="font-size:12.5px; color:var(--muted);">Seluruh personil yang dievaluasi telah memenuhi syarat generate.</span>
            </td>
          </tr>
        `;
      } else if (currentFilter === 'ready') {
        tableBody.innerHTML = `
          <tr>
            <td colspan="5" style="text-align:center; padding:32px; color:var(--muted);">
              <div style="font-size:24px; margin-bottom:6px;">📋</div>
              <strong style="font-size:14px; display:block; margin-bottom:4px;">Belum Ada Karyawan yang Siap</strong>
              <span style="font-size:12.5px;">Selesaikan kendala data pada tab <strong>"Belum Siap"</strong> agar slip dapat digenerate.</span>
            </td>
          </tr>
        `;
      } else {
        tableBody.innerHTML = `
          <tr>
            <td colspan="5" style="text-align:center; padding:28px; color:var(--muted);">
              Tidak ada data karyawan yang cocok dengan pencarian "${escapeHtml(currentSearch)}".
            </td>
          </tr>
        `;
      }
      return;
    }

    const rows = filtered.map(emp => {
      const isReady = emp.is_ready;
      const statusClass = emp.status === 'READY'
        ? 'exec-badge-pill--green'
        : emp.status === 'WARNING'
        ? 'exec-badge-pill--amber'
        : 'exec-badge-pill--red';
      const statusText = emp.status === 'READY'
        ? 'SIAP GENERATE'
        : emp.status === 'WARNING'
        ? 'SIAP (CATATAN)'
        : 'BELUM SIAP (BLOCKER)';

      const d = emp.details || {};
      const sal = d.salary || {};
      const ts = d.timesheet || {};
      const ot = d.overtime || {};

      const salaryPill = sal.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="${escapeHtml(sal.label || '')}">Rp ${(sal.amount || 0).toLocaleString('id-ID')}</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" title="Gaji Pokok / Rate Kompensasi belum diatur">Gaji Belum Ada</span>`;

      const tsPill = ts.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="Timesheet #${ts.timesheet_id} Approved & Locked">Timesheet Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" title="${ts.status ? 'Status: ' + escapeHtml(ts.status) : 'Timesheet Belum Ada / Belum Dikunci'}">Timesheet Blocker</span>`;

      const otPill = ot.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="Overtime Lock #${ot.lock_id}">Lembur Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" title="Lembur Belum Dikunci">Lembur Unlock</span>`;

      let explanationHtml = '';
      if (emp.blockers && emp.blockers.length > 0) {
        const items = emp.blockers.map(b => `<li style="margin-bottom:3px;">${escapeHtml(b)}</li>`).join('');
        explanationHtml = `
          <div style="background:rgba(239, 68, 68, 0.08); border:1px solid rgba(239, 68, 68, 0.25); border-radius:8px; padding:8px 12px; font-size:12.5px; color:var(--text);">
            <strong style="color:#ef4444; display:block; margin-bottom:4px; font-size:12px;">Penyebab mengapa belum bisa di-generate:</strong>
            <ul style="margin:0; padding-left:16px; color:var(--text); line-height:1.4;">${items}</ul>
          </div>
        `;
      } else {
        explanationHtml = `
          <div style="background:rgba(16, 185, 129, 0.08); border:1px solid rgba(16, 185, 129, 0.25); border-radius:8px; padding:8px 12px; font-size:12.5px; color:var(--text);">
            <strong style="color:#10b981; display:block; margin-bottom:2px; font-size:12px;">Kesiapan Terverifikasi:</strong>
            <span style="color:var(--text);">${escapeHtml(emp.explanation || 'Seluruh prasyarat kalkulasi telah terpenuhi.')}</span>
          </div>
        `;
      }

      let actionHtml = '';
      if (isReady) {
        actionHtml = `
          <button type="button" class="btn primary sm" data-readiness-generate="${escapeHtml(emp.employee_email)}" style="width:100%; height:32px; font-size:12px; padding:0 8px; font-weight:700;">
            Generate
          </button>
        `;
      } else {
        actionHtml = `
          <button type="button" class="btn secondary sm" data-readiness-select="${emp.employee_id}" title="Buka form setup employee ini" style="width:100%; height:32px; font-size:12px; padding:0 8px;">
            Buka Setup
          </button>
        `;
      }

      const nikText = emp.employee_nik ? `<span style="font-size:11px; color:var(--muted); margin-left:6px;">(NIK: ${escapeHtml(emp.employee_nik)})</span>` : '';

      return `
        <tr style="border-bottom: 1px solid var(--border);">
          <td style="padding: 12px 14px; vertical-align: top;">
            <div style="font-weight: 750; font-size: 13.5px; color: var(--text);">
              ${escapeHtml(emp.employee_name)} ${nikText}
            </div>
            <div style="font-size: 12px; color: var(--muted); margin-top: 2px;">${escapeHtml(emp.position_name || 'Tanpa Jabatan')}</div>
            <div style="font-size: 11px; color: var(--muted);">${escapeHtml(emp.employee_email)}</div>
          </td>
          <td style="padding: 12px 14px; vertical-align: top;">
            <span class="exec-badge-pill ${statusClass}" style="font-size: 11px;">${statusText}</span>
          </td>
          <td style="padding: 12px 14px; vertical-align: top;">
            <div style="display: flex; flex-direction: column; gap: 4px;">
              <div>${salaryPill}</div>
              <div>${tsPill}</div>
              <div>${otPill}</div>
            </div>
          </td>
          <td style="padding: 12px 14px; vertical-align: top;">
            ${explanationHtml}
          </td>
          <td style="padding: 12px 14px; vertical-align: top; text-align: center;">
            ${actionHtml}
          </td>
        </tr>
      `;
    }).join('');

    tableBody.innerHTML = rows;
  }

  // --- Scope Employee Callout Renderer ---
  function renderEmployeeScopeCallout(emp) {
    if (!employeeScopeCallout) return;
    if (!emp) {
      employeeScopeCallout.style.display = 'none';
      return;
    }

    employeeScopeCallout.style.display = 'block';
    if (emp.is_ready) {
      employeeScopeCallout.style.background = 'color-mix(in srgb, #10b981 8%, var(--panel))';
      employeeScopeCallout.style.borderColor = 'rgba(16, 185, 129, 0.4)';
      employeeScopeCallout.innerHTML = `
        <div style="display:flex;align-items:flex-start;gap:12px;">
          <div style="width:32px;height:32px;border-radius:8px;background:rgba(16,185,129,0.15);display:flex;align-items:center;justify-content:center;color:#10b981;flex-shrink:0;">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
          </div>
          <div style="flex:1;">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
              <strong style="color:#10b981;font-size:14px;">Karyawan SIAP untuk Generate Payroll</strong>
              <span class="exec-badge-pill exec-badge-pill--green" style="font-size:11px;">Prasyarat Lengkap</span>
            </div>
            <p style="margin:0;font-size:13px;color:var(--text);line-height:1.4;">${escapeHtml(emp.explanation)}</p>
          </div>
        </div>
      `;
    } else {
      employeeScopeCallout.style.background = 'color-mix(in srgb, #ef4444 8%, var(--panel))';
      employeeScopeCallout.style.borderColor = 'rgba(239, 68, 68, 0.4)';
      const items = (emp.blockers || []).map(b => `<li style="margin-bottom:4px;">${escapeHtml(b)}</li>`).join('');
      employeeScopeCallout.innerHTML = `
        <div style="display:flex;align-items:flex-start;gap:12px;">
          <div style="width:32px;height:32px;border-radius:8px;background:rgba(239,68,68,0.15);display:flex;align-items:center;justify-content:center;color:#ef4444;flex-shrink:0;">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
          </div>
          <div style="flex:1;">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
              <strong style="color:#ef4444;font-size:14px;">Employee Belum Bisa Di-generate</strong>
              <span class="exec-badge-pill exec-badge-pill--red" style="font-size:11px;">${emp.blockers?.length || 0} Blocker</span>
            </div>
            <p style="margin:0 0 6px;font-size:13px;color:var(--text);font-weight:600;">Penyebab mengapa karyawan ini belum dapat dihitung slip gajinya:</p>
            <ul style="margin:0;padding-left:18px;font-size:12.5px;color:var(--text);line-height:1.4;">${items}</ul>
          </div>
        </div>
      `;
    }
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // --- Event Listeners inside Modal ---
  btnRun?.addEventListener('click', () => checkReadiness());

  const filterButtons = modal ? [...modal.querySelectorAll('[data-readiness-filter]')] : [];
  filterButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      filterButtons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentFilter = btn.dataset.readinessFilter || 'all';
      if (summaryHint) {
        if (currentFilter === 'blocked') {
          summaryHint.textContent = 'Menampilkan karyawan yang belum siap generate beserta rincian kendalanya.';
        } else if (currentFilter === 'ready') {
          summaryHint.textContent = 'Menampilkan karyawan yang sudah siap generate slip gajinya.';
        } else {
          summaryHint.textContent = 'Menampilkan seluruh karyawan dalam cohort penempatan.';
        }
      }
      renderTable();
    });
  });

  searchInput?.addEventListener('input', e => {
    currentSearch = e.target.value.trim();
    renderTable();
  });

  // Table row click actions
  tableBody?.addEventListener('click', async e => {
    // Single generate
    const genBtn = e.target.closest('[data-readiness-generate]');
    if (genBtn) {
      const email = genBtn.dataset.readinessGenerate;
      if (email && window.confirm(`Generate payroll untuk ${email} periode ${getPeriod()}?`)) {
        genBtn.disabled = true;
        genBtn.textContent = 'Generating…';
        try {
          const res = await fetch('/api/payroll/generate', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRF-Token': getCsrfToken()
            },
            body: JSON.stringify({
              employee_email: email,
              period: getPeriod(),
              site_id: getSiteId()
            })
          });
          const body = await res.json().catch(() => ({}));
          if (!res.ok || !body.ok) throw new Error(body.message || 'Generate gagal.');
          alert(`Payroll untuk ${email} berhasil di-generate!`);
          checkReadiness();
        } catch (err) {
          alert(`Gagal: ${err.message}`);
          genBtn.disabled = false;
          genBtn.textContent = 'Generate';
        }
      }
      return;
    }

    // "Buka Setup" -> Close modal and navigate to Scope Employee for this employee
    const selBtn = e.target.closest('[data-readiness-select]');
    if (selBtn) {
      const empId = selBtn.dataset.readinessSelect;
      closeModal();

      // Switch to Scope Employee
      const empScopeRadio = document.querySelector('input[name="pd_setup_scope"][value="employee"]');
      if (empScopeRadio) {
        empScopeRadio.checked = true;
        empScopeRadio.dispatchEvent(new Event('change', { bubbles: true }));
      }
      setTimeout(() => {
        if (employeeSelect) {
          employeeSelect.value = empId;
          employeeSelect.dispatchEvent(new Event('change', { bubbles: true }));
          employeeSelect.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }, 150);
    }
  });

  // Batch generate from modal
  btnBatch?.addEventListener('click', async () => {
    const siteId = getSiteId();
    const period = getPeriod();
    if (!siteId || !period) return;

    if (!window.confirm(`Generate Payroll secara batch untuk seluruh karyawan yang siap di Project ini pada periode ${period}?`)) {
      return;
    }

    btnBatch.disabled = true;
    const oldText = btnBatch.innerHTML;
    btnBatch.innerHTML = `<span class="spinner" style="width:13px;height:13px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;display:inline-block;animation:spin 0.75s linear infinite;margin-right:6px;"></span> Memproses Batch Generate…`;

    try {
      const res = await fetch('/api/payroll/generate-batch', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': getCsrfToken()
        },
        body: JSON.stringify({
          site_id: siteId,
          period: period
        })
      });
      const body = await res.json().catch(() => ({}));
      if (!res.ok || !body.ok) {
        throw new Error(body.message || 'Batch generate gagal.');
      }
      alert(`Batch Payroll Selesai!\nTotal diproses: ${body.total || 0}\nBerhasil: ${body.succeeded || 0}\nGagal/Dilewati: ${body.failed || 0}`);
      checkReadiness();
    } catch (err) {
      alert(`Gagal batch generate: ${err.message}`);
    } finally {
      btnBatch.disabled = false;
      btnBatch.innerHTML = oldText;
    }
  });

  // Listen to employee select change in Scope Employee (diagnose individual)
  employeeSelect?.addEventListener('change', () => {
    const val = employeeSelect.value;
    if (val) {
      checkReadiness(val);
    } else if (employeeScopeCallout) {
      employeeScopeCallout.style.display = 'none';
    }
  });

  // Period change: re-evaluate if modal is open or employee scope callout is visible
  periodInput?.addEventListener('change', () => {
    if (modal?.classList.contains('show')) {
      checkReadiness();
    } else if (employeeSelect?.value && employeeScopeCallout?.style.display !== 'none') {
      checkReadiness(employeeSelect.value);
    }
  });

  // Expose checkReadiness globally for other workspace components if needed
  window.checkPayrollGenerateReadiness = checkReadiness;
  window.openPayrollReadinessModal = openModal;
  window.closePayrollReadinessModal = closeModal;
})();
