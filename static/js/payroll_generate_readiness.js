/**
 * Payroll Generate Readiness Checker (Executive Modal Standard)
 * Evaluates operational readiness in 2 Tiers:
 * - Tier 1: Scope Project & Jabatan -> Gaji Bruto (Gross Salary) readiness
 * - Tier 2: Upstream Kehadiran & Scope Personal -> Gaji Net Final readiness
 * 
 * Displays direct results: "Sudah Siap Semua", "Gaji Bruto Siap (Menunggu Net)", or "Ada yang Belum Siap".
 * Connects seamlessly with the 3-Step Sequential Workflow Stepper on the page.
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
  const kpiGross = document.getElementById('pdReadinessKpiGross');
  const kpiReady = document.getElementById('pdReadinessKpiReady');
  const kpiBlocked = document.getElementById('pdReadinessKpiBlocked');
  const kpiPeriod = document.getElementById('pdReadinessKpiPeriod');
  const kpiScheme = document.getElementById('pdReadinessKpiScheme');
  const filterAllCount = document.getElementById('pdReadinessFilterAllCount');
  const filterBlockedCount = document.getElementById('pdReadinessFilterBlockedCount');
  const filterGrossCount = document.getElementById('pdReadinessFilterGrossCount');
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

  // Workflow Stepper Elements
  const stepperCard = document.getElementById('pdWorkflowStepperCard');
  const stepCard1 = document.getElementById('pdStepCard1');
  const stepCard2 = document.getElementById('pdStepCard2');
  const stepCard3 = document.getElementById('pdStepCard3');
  const stepperActiveBadge = document.getElementById('pdStepperActiveScopeBadge');
  const btnStepperOpenGuide = document.getElementById('btnStepperOpenGuide');
  const btnGuideOpenReadiness = document.getElementById('btnGuideOpenReadinessChecker');

  let currentEmployees = [];
  let currentFilter = 'blocked'; // Default to unready net to highlight issues immediately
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

  // --- Workflow Stepper Synchronization ---
  function updateStepperActiveState(scope) {
    if (!stepCard1 || !stepCard2) return;
    if (scope === 'project') {
      stepCard1.classList.add('is-active');
      stepCard1.style.border = '1.5px solid var(--accent)';
      stepCard2.classList.remove('is-active');
      stepCard2.style.border = '1px solid var(--border)';
      stepCard3?.classList.remove('is-active');
      if (stepCard3) stepCard3.style.border = '1px solid var(--border)';
      if (stepperActiveBadge) {
        stepperActiveBadge.textContent = 'Langkah Aktif: 1. Scope Project (Dasar Gross)';
        stepperActiveBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      }
    } else if (scope === 'bulk') {
      stepCard1.classList.remove('is-active');
      stepCard1.style.border = '1px solid var(--border)';
      stepCard2.classList.add('is-active');
      stepCard2.style.border = '1.5px solid var(--accent)';
      stepCard3?.classList.remove('is-active');
      if (stepCard3) stepCard3.style.border = '1px solid var(--border)';
      if (stepperActiveBadge) {
        stepperActiveBadge.textContent = 'Langkah Aktif: 2. Scope Bulk Employee (Akselerasi Input)';
        stepperActiveBadge.className = 'exec-badge-pill exec-badge-pill--purple';
      }
    } else if (scope === 'employee' || scope === 'personal') {
      stepCard1.classList.remove('is-active');
      stepCard1.style.border = '1px solid var(--border)';
      stepCard2.classList.remove('is-active');
      stepCard2.style.border = '1px solid var(--border)';
      stepCard3?.classList.add('is-active');
      if (stepCard3) stepCard3.style.border = '1.5px solid #10b981';
      if (stepperActiveBadge) {
        stepperActiveBadge.textContent = 'Langkah Aktif: 3. Scope Personal (Validasi Gaji Net)';
        stepperActiveBadge.className = 'exec-badge-pill exec-badge-pill--green';
      }
    }
  }
  window.updateStepperActiveState = updateStepperActiveState;

  // Bind Stepper Cards
  stepCard1?.addEventListener('click', () => {
    const projRadio = document.querySelector('input[name="pd_setup_scope"][value="project"]')
      || document.querySelector('[data-pd-setup-scope="project"]');
    if (projRadio) {
      projRadio.checked = true;
      projRadio.dispatchEvent(new Event('change', { bubbles: true }));
      projRadio.click();
    }
    updateStepperActiveState('project');
  });

  stepCard2?.addEventListener('click', () => {
    const siteId = getSiteId();
    if (!siteId) {
      alert('Silakan pilih Project terlebih dahulu pada filter lokasi di atas.');
      return;
    }
    const bulkRadio = document.querySelector('input[name="pd_setup_scope"][value="bulk"]')
      || document.querySelector('[data-pd-setup-scope="bulk"]');
    if (bulkRadio && !bulkRadio.disabled) {
      bulkRadio.checked = true;
      bulkRadio.dispatchEvent(new Event('change', { bubbles: true }));
      bulkRadio.click();
    }
    updateStepperActiveState('bulk');
  });

  stepCard3?.addEventListener('click', () => {
    const siteId = getSiteId();
    if (!siteId) {
      alert('Silakan pilih Project terlebih dahulu pada filter lokasi di atas.');
      return;
    }
    const empRadio = document.querySelector('input[name="pd_setup_scope"][value="employee"]')
      || document.querySelector('[data-pd-setup-scope="employee"]');
    if (empRadio && !empRadio.disabled) {
      empRadio.checked = true;
      empRadio.dispatchEvent(new Event('change', { bubbles: true }));
      empRadio.click();
    }
    updateStepperActiveState('personal');
  });

  btnStepperOpenGuide?.addEventListener('click', () => {
    const guideBtn = document.getElementById('btnOpenPayrollGuide');
    if (guideBtn) {
      guideBtn.click();
    } else {
      const guideModal = document.getElementById('payrollWorkflowGuideModal');
      if (guideModal) {
        guideModal.classList.add('show');
        guideModal.setAttribute('aria-hidden', 'false');
      }
    }
  });

  btnGuideOpenReadiness?.addEventListener('click', () => {
    const guideClose = document.getElementById('btnClosePayrollGuide');
    if (guideClose) guideClose.click();
    const guideModal = document.getElementById('payrollWorkflowGuideModal');
    if (guideModal) {
      guideModal.classList.remove('show');
      guideModal.setAttribute('aria-hidden', 'true');
    }
    openModal();
  });

  // Keep stepper in sync with radio button clicks on page
  document.querySelectorAll('[data-pd-setup-scope]').forEach(input => {
    input.addEventListener('change', () => {
      if (input.checked) {
        updateStepperActiveState(input.value);
      }
    });
  });

  window.addEventListener('payroll-policy-scope-change', (e) => {
    const detail = e.detail || {};
    if (detail.scope === 'project') {
      updateStepperActiveState('project');
    } else if (detail.mode === 'bulk') {
      updateStepperActiveState('bulk');
    } else {
      updateStepperActiveState('personal');
    }
  });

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
   * DIRECT RESULT RENDERING (2-Tier Readiness Model)
   * Tier 1: Scope Project & Jabatan -> Gaji Bruto (Gross) Ready
   * Tier 2: Upstream Kehadiran & Scope Personal -> Gaji Net Final Ready
   */
  function renderDirectProjectReadiness(data) {
    currentEmployees = data.employees || [];
    const total = data.total_employees ?? currentEmployees.length;
    const blockedCount = data.blocked_count ?? 0;
    const readyCount = data.ready_count ?? 0;
    const grossReadyCount = data.gross_ready_count ?? currentEmployees.filter(e => e.gross_ready).length;
    const grossBlockedCount = data.gross_blocked_count ?? (total - grossReadyCount);
    const grossOnlyCount = data.gross_only_count ?? currentEmployees.filter(e => e.gross_ready && !e.is_ready).length;

    // Update Modal Subtitle with Site Name and Period
    if (modalSubtitle) {
      modalSubtitle.textContent = `Project ${data.site_name || 'Project'} | Periode ${data.period || ''} (${data.period_start || ''} s/d ${data.period_end || ''})`;
    }

    // KPIs
    if (kpiTotal) kpiTotal.textContent = total;
    if (kpiGross) kpiGross.textContent = grossReadyCount;
    if (kpiReady) kpiReady.textContent = readyCount;
    if (kpiBlocked) kpiBlocked.textContent = blockedCount;
    if (kpiPeriod) kpiPeriod.textContent = data.period || '—';
    if (kpiScheme) {
      kpiScheme.textContent = `Skema: ${data.cutoff_scheme === 'MID_MONTH' ? 'Tengah Bulan (16–15)' : 'Akhir Bulan'}`;
    }

    // Filter Tab Counts
    if (filterAllCount) filterAllCount.textContent = total;
    if (filterBlockedCount) filterBlockedCount.textContent = blockedCount;
    if (filterGrossCount) filterGrossCount.textContent = grossOnlyCount;
    if (filterReadyCount) filterReadyCount.textContent = readyCount;

    // DIRECT RESULT BANNER & OVERALL BADGE
    if (overallBanner && overallBadge) {
      overallBanner.style.display = 'block';

      if (total === 0) {
        overallBadge.textContent = 'TIDAK ADA KARYAWAN';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
        overallBanner.className = 'alert info';
        overallBanner.innerHTML = `<strong>Tidak Ada Karyawan:</strong> ${escapeHtml(data.overall_message || 'Tidak ada personil aktif tercatat di penempatan ini.')}`;
        currentFilter = 'all';
        if (summaryHint) summaryHint.textContent = 'Tidak ada personil aktif di Project ini pada periode terpilih.';
      } else if (readyCount === total) {
        // SUDAH SIAP SEMUA (Net Final)
        overallBadge.textContent = `SUDAH SIAP SEMUA (Net: ${readyCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--green';
        overallBanner.className = 'alert success';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:12px;">
            <span style="font-size:22px;line-height:1;">✅</span>
            <div style="flex:1;">
              <strong style="font-size:15px;color:#10b981;display:block;margin-bottom:3px;">Kesiapan Lengkap: Seluruh Personil Siap Generate Gaji Net Final!</strong>
              <div style="font-size:13px;line-height:1.45;color:var(--text);">
                Seluruh <strong>${total} karyawan</strong> pada Project <strong>${escapeHtml(data.site_name)}</strong> periode <strong>${escapeHtml(data.period)}</strong> telah memenuhi prasyarat lengkap (Gaji Pokok/Jabatan lengkap, Timesheet locked, Overtime locked). Slip Gaji Net resmi dapat langsung di-generate.
              </div>
            </div>
          </div>
        `;
        currentFilter = 'ready';
        if (summaryHint) summaryHint.textContent = `Semua ${readyCount} karyawan telah siap digenerate Net final.`;
      } else if (grossReadyCount === total) {
        // GAJI BRUTO SIAP SEMUA, NET MENUNGGU PRESENSI/LEMBUR
        overallBadge.textContent = `GAJI BRUTO SIAP (${grossReadyCount}/${total}) • NET MENUNGGU (${blockedCount})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
        overallBanner.className = 'alert info';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:12px;">
            <span style="font-size:22px;line-height:1;">💡</span>
            <div style="flex:1;">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
                <strong style="font-size:15px;color:#2563eb;">Tier 1 Lengkap: Gaji Bruto (Gross) Siap Dihitung</strong>
                <span class="exec-badge-pill exec-badge-pill--blue" style="font-size:11px;">Scope Project Terpenuhi</span>
              </div>
              <div style="font-size:13px;line-height:1.45;color:var(--text);margin-bottom:8px;">
                Form Policy dan Komponen Gaji Jabatan pada <strong>Scope Project</strong> telah lengkap untuk seluruh <strong>${total} karyawan</strong>. <em>Estimasi Gaji Bruto (Gross) global sudah dapat dikalkulasi dari master data tanpa menunggu absensi riil.</em>
              </div>
              <div style="padding:10px 12px;background:color-mix(in srgb, var(--panel) 85%, var(--border));border-radius:10px;font-size:12.5px;color:var(--text);line-height:1.4;">
                <strong style="color:#d97706;">Status Tier 2 (Gaji Net Final):</strong> Masih ada <strong>${blockedCount} karyawan</strong> yang belum bisa di-generate slip Net resminya karena data operasional Kehadiran (Timesheet &amp; Overtime) periode ${escapeHtml(data.period)} belum berstatus <strong>APPROVED &amp; LOCKED</strong> di modul Kehadiran.
              </div>
            </div>
          </div>
        `;
        currentFilter = 'blocked';
        if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang menunggu penguncian Timesheet/Lembur untuk Net final.`;
      } else if (grossReadyCount > 0) {
        // PARTIAL GROSS & NET
        overallBadge.textContent = `ADA YANG BELUM SIAP (Gross: ${grossReadyCount}, Net: ${readyCount})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--amber';
        overallBanner.className = 'alert warning';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:12px;">
            <span style="font-size:22px;line-height:1;">⚠️</span>
            <div style="flex:1;">
              <strong style="font-size:15px;color:#d97706;display:block;margin-bottom:3px;">Ada yang Belum Siap (Sebagian Data Lengkap)</strong>
              <div style="font-size:13px;line-height:1.45;color:var(--text);margin-bottom:6px;">
                <strong>Gaji Bruto (Gross):</strong> Siap untuk <strong>${grossReadyCount} dari ${total} karyawan</strong> (${grossBlockedCount} belum memiliki rate gaji).<br>
                <strong>Gaji Net Final:</strong> ${readyCount} karyawan siap, <strong>${blockedCount} karyawan masih terkendala</strong> penguncian Timesheet/Lembur atau kelengkapan data.
              </div>
            </div>
          </div>
        `;
        currentFilter = 'blocked';
        if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang belum siap generate Net final.`;
      } else {
        // BELUM SIAP SEMUA
        overallBadge.textContent = `BELUM SIAP SEMUA (${blockedCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
        overallBanner.className = 'alert danger';
        overallBanner.innerHTML = `
          <div style="display:flex;align-items:flex-start;gap:12px;">
            <span style="font-size:22px;line-height:1;">🚫</span>
            <div style="flex:1;">
              <strong style="font-size:15px;color:#ef4444;display:block;margin-bottom:3px;">Belum Siap Semua!</strong>
              <div style="font-size:13px;line-height:1.45;color:var(--text);">
                Seluruh <strong>${total} karyawan</strong> pada Project <strong>${escapeHtml(data.site_name)}</strong> belum dapat di-generate. Komponen gaji Scope Project belum diatur dan data kehadiran belum dikunci.
              </div>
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
          btnBatchLabel.textContent = `Generate ${readyCount} Karyawan (Net Final)`;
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
   * Column 1: Karyawan & Jabatan
   * Column 2: Status Net Final (Badge)
   * Column 3: Gaji Bruto (Gross) & Sumber
   * Column 4: Parameter & Kendala Net Final (Timesheet, Lembur, BPJS, Pajak)
   * Column 5: Aksi (Generate / Buka Setup)
   */
  function renderTable() {
    if (!tableBody) return;

    let filtered = currentEmployees.slice();

    if (currentFilter === 'blocked') {
      filtered = filtered.filter(e => !e.is_ready);
    } else if (currentFilter === 'gross-only') {
      filtered = filtered.filter(e => e.gross_ready && !e.is_ready);
    } else if (currentFilter === 'ready') {
      filtered = filtered.filter(e => e.is_ready);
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
              <strong style="font-size:14px; display:block; margin-bottom:4px;">Tidak Ada Karyawan yang Terkendala Net Final</strong>
              <span style="font-size:12.5px; color:var(--muted);">Seluruh personil yang dievaluasi telah memenuhi syarat generate Net.</span>
            </td>
          </tr>
        `;
      } else if (currentFilter === 'gross-only') {
        tableBody.innerHTML = `
          <tr>
            <td colspan="5" style="text-align:center; padding:32px; color:var(--muted);">
              <div style="font-size:24px; margin-bottom:6px;">ℹ️</div>
              <strong style="font-size:14px; display:block; margin-bottom:4px;">Tidak Ada Personil "Siap Gross Saja"</strong>
              <span style="font-size:12.5px;">Semua personil yang memiliki gaji pokok mungkin sudah siap Net final atau belum ada komponen gaji.</span>
            </td>
          </tr>
        `;
      } else if (currentFilter === 'ready') {
        tableBody.innerHTML = `
          <tr>
            <td colspan="5" style="text-align:center; padding:32px; color:var(--muted);">
              <div style="font-size:24px; margin-bottom:6px;">📋</div>
              <strong style="font-size:14px; display:block; margin-bottom:4px;">Belum Ada Karyawan yang Siap Net Final</strong>
              <span style="font-size:12.5px;">Selesaikan penguncian Timesheet dan Overtime di modul Kehadiran agar slip Net dapat dihitung.</span>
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
      const isNetReady = emp.is_ready;
      const isGrossReady = emp.gross_ready;

      let netStatusClass = 'exec-badge-pill--red';
      let netStatusText = 'BELUM LENGKAP';

      if (isNetReady) {
        netStatusClass = emp.status === 'WARNING' ? 'exec-badge-pill--amber' : 'exec-badge-pill--green';
        netStatusText = emp.status === 'WARNING' ? 'SIAP NET (CATATAN)' : 'SIAP NET FINAL';
      } else if (isGrossReady) {
        netStatusClass = 'exec-badge-pill--blue';
        netStatusText = 'GROSS SAJA (MENUNGGU NET)';
      }

      const d = emp.details || {};
      const sal = d.salary || {};
      const ts = d.timesheet || {};
      const ot = d.overtime || {};

      // Gross Salary Display
      const grossAmount = emp.gross_amount || sal.amount || 0;
      let grossHtml = '';
      if (isGrossReady && grossAmount > 0) {
        grossHtml = `
          <div style="font-weight: 800; font-size: 13.5px; color: var(--text); font-variant-numeric: tabular-nums;">
            Rp ${grossAmount.toLocaleString('id-ID')}
          </div>
          <div style="font-size: 11px; color: var(--muted); margin-top: 2px;">
            ${escapeHtml(emp.gross_label || sal.label || 'Scope Project')}
          </div>
        `;
      } else {
        grossHtml = `
          <span class="exec-badge-pill exec-badge-pill--red" style="font-size: 11px;">Gaji Belum Ada</span>
          <div style="font-size: 11px; color: var(--muted); margin-top: 2px;">Lengkapi di Project / Bulk</div>
        `;
      }

      // Parameter Badges (Pills)
      const tsPill = ts.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" style="font-size:10.5px;" title="Timesheet #${ts.timesheet_id} Approved & Locked">Timesheet Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" style="font-size:10.5px;" title="${ts.status ? 'Status: ' + escapeHtml(ts.status) : 'Timesheet Belum Ada / Belum Dikunci'}">Timesheet Belum Kunci</span>`;

      const otPill = ot.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" style="font-size:10.5px;" title="Overtime Lock #${ot.lock_id}">Lembur Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" style="font-size:10.5px;" title="Lembur Belum Dikunci">Lembur Belum Kunci</span>`;

      // Explanation Box
      let explanationHtml = '';
      if (isNetReady) {
        explanationHtml = `
          <div style="background:rgba(16, 185, 129, 0.08); border:1px solid rgba(16, 185, 129, 0.25); border-radius:8px; padding:8px 12px; font-size:12px; color:var(--text);">
            <strong style="color:#10b981; display:block; margin-bottom:2px; font-size:11.5px;">Kesiapan Net Terverifikasi:</strong>
            <span style="color:var(--text); line-height:1.4;">${escapeHtml(emp.explanation || 'Seluruh prasyarat kalkulasi telah terpenuhi.')}</span>
          </div>
        `;
      } else if (isGrossReady) {
        const items = (emp.blockers || []).map(b => `<li style="margin-bottom:2px;">${escapeHtml(b)}</li>`).join('');
        explanationHtml = `
          <div style="background:rgba(59, 130, 246, 0.06); border:1px solid rgba(59, 130, 246, 0.2); border-radius:8px; padding:8px 12px; font-size:12px; color:var(--text);">
            <div style="display:flex;align-items:center;gap:6px;margin-bottom:4px;">
              <span class="exec-badge-pill exec-badge-pill--blue" style="font-size:10px;">Gaji Bruto Siap</span>
              <span style="font-size:11px; color:#d97706; font-weight:700;">Menunggu Prasyarat Net:</span>
            </div>
            <ul style="margin:0; padding-left:16px; color:var(--text); line-height:1.4;">${items}</ul>
          </div>
        `;
      } else {
        const items = (emp.blockers || []).map(b => `<li style="margin-bottom:2px;">${escapeHtml(b)}</li>`).join('');
        explanationHtml = `
          <div style="background:rgba(239, 68, 68, 0.08); border:1px solid rgba(239, 68, 68, 0.25); border-radius:8px; padding:8px 12px; font-size:12px; color:var(--text);">
            <strong style="color:#ef4444; display:block; margin-bottom:3px; font-size:11.5px;">Komponen Gaji &amp; Operasional Belum Lengkap:</strong>
            <ul style="margin:0; padding-left:16px; color:var(--text); line-height:1.4;">${items}</ul>
          </div>
        `;
      }

      let actionHtml = '';
      if (isNetReady) {
        actionHtml = `
          <button type="button" class="btn primary sm" data-readiness-generate="${escapeHtml(emp.employee_email)}" style="width:100%; height:32px; font-size:12px; padding:0 8px; font-weight:700;">
            Generate Net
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
            <span class="exec-badge-pill ${netStatusClass}" style="font-size: 10.5px;">${netStatusText}</span>
          </td>
          <td style="padding: 12px 14px; vertical-align: top;">
            ${grossHtml}
          </td>
          <td style="padding: 12px 14px; vertical-align: top;">
            <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-bottom:6px;">
              ${tsPill}
              ${otPill}
            </div>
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
              <strong style="color:#10b981;font-size:14px;">Karyawan SIAP untuk Generate Payroll (Net Final)</strong>
              <span class="exec-badge-pill exec-badge-pill--green" style="font-size:11px;">Prasyarat Lengkap</span>
            </div>
            <p style="margin:0;font-size:13px;color:var(--text);line-height:1.4;">${escapeHtml(emp.explanation)}</p>
          </div>
        </div>
      `;
    } else if (emp.gross_ready) {
      employeeScopeCallout.style.background = 'color-mix(in srgb, #3b82f6 8%, var(--panel))';
      employeeScopeCallout.style.borderColor = 'rgba(59, 130, 246, 0.4)';
      const items = (emp.blockers || []).map(b => `<li style="margin-bottom:3px;">${escapeHtml(b)}</li>`).join('');
      employeeScopeCallout.innerHTML = `
        <div style="display:flex;align-items:flex-start;gap:12px;">
          <div style="width:32px;height:32px;border-radius:8px;background:rgba(59,130,246,0.15);display:flex;align-items:center;justify-content:center;color:#2563eb;flex-shrink:0;">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
          </div>
          <div style="flex:1;">
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
              <strong style="color:#2563eb;font-size:14px;">Gaji Bruto (Gross) Siap: Rp ${(emp.gross_amount || 0).toLocaleString('id-ID')}</strong>
              <span class="exec-badge-pill exec-badge-pill--blue" style="font-size:11px;">Scope Project Terpenuhi</span>
              <span class="exec-badge-pill exec-badge-pill--amber" style="font-size:11px;">Menunggu Net Final</span>
            </div>
            <p style="margin:0 0 4px;font-size:12.5px;color:var(--text);line-height:1.4;">
              Gaji pokok dan rate jabatan telah disiapkan dari <em>${escapeHtml(emp.gross_label || 'Scope Project')}</em>. Namun untuk kalkulasi <strong>Gaji Net final</strong> resmi, masih menunggu penguncian operasional:
            </p>
            <ul style="margin:0;padding-left:18px;font-size:12px;color:var(--text);line-height:1.4;">${items}</ul>
          </div>
        </div>
      `;
    } else {
      employeeScopeCallout.style.background = 'color-mix(in srgb, #ef4444 8%, var(--panel))';
      employeeScopeCallout.style.borderColor = 'rgba(239, 68, 68, 0.4)';
      const items = (emp.blockers || []).map(b => `<li style="margin-bottom:3px;">${escapeHtml(b)}</li>`).join('');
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
            <p style="margin:0 0 4px;font-size:12.5px;color:var(--text);font-weight:600;">Penyebab mengapa karyawan ini belum dapat dihitung slip gajinya:</p>
            <ul style="margin:0;padding-left:18px;font-size:12px;color:var(--text);line-height:1.4;">${items}</ul>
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
          summaryHint.textContent = 'Menampilkan karyawan yang belum siap generate Net final beserta rincian kendalanya.';
        } else if (currentFilter === 'gross-only') {
          summaryHint.textContent = 'Menampilkan karyawan yang Gaji Bruto sudah siap namun masih menunggu penguncian kehadiran untuk Net final.';
        } else if (currentFilter === 'ready') {
          summaryHint.textContent = 'Menampilkan karyawan yang sudah siap generate Net final (Timesheet & Lembur locked).';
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
          genBtn.textContent = 'Generate Net';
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
      const empScopeRadio = document.querySelector('input[name="pd_setup_scope"][value="employee"]')
        || document.querySelector('[data-pd-setup-scope="employee"]');
      if (empScopeRadio) {
        empScopeRadio.checked = true;
        empScopeRadio.dispatchEvent(new Event('change', { bubbles: true }));
        empScopeRadio.click();
      }
      updateStepperActiveState('employee');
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
