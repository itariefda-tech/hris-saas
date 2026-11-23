/**
 * Payroll Generate Readiness Checker (Integrated on Analisa Data Page)
 * Evaluates operational readiness in 2 Tiers:
 * - Tier 1: Scope Project & Jabatan -> Gaji Bruto (Gross Salary) readiness
 * - Tier 2: Upstream Kehadiran & Scope Personal -> Gaji Net Final readiness
 * 
 * Displays direct results: "Sudah Siap Semua", "Gaji Bruto Siap (Menunggu Net)", or "Ada yang Belum Siap".
 * Connects seamlessly with Setup Payroll (Tab 01) and Records Existing (Tab 03).
 */
(() => {
  'use strict';

  // Prevent multiple initializations
  if (window.__payrollReadinessInitialized) return;
  window.__payrollReadinessInitialized = true;

  // Diagnostic Elements on Analisa Data Page
  const root = document.getElementById('gmiReadiness') || document.body;
  const btnRun = document.getElementById('btnRunGenerateReadiness');
  const btnExecuteBatchGenerate = document.getElementById('btnExecuteBatchGenerate');
  const overallBadge = document.getElementById('pdReadinessOverallBadge');
  const overallBanner = document.getElementById('pdReadinessOverallBanner');
  const kpiTotal = document.getElementById('pdReadinessKpiTotal');
  const kpiTotalBadge = document.getElementById('pdReadinessKpiTotalBadge');
  const kpiTotalSub = document.getElementById('pdReadinessKpiTotalSub');
  const kpiGross = document.getElementById('pdReadinessKpiGross');
  const kpiGrossBadge = document.getElementById('pdReadinessKpiGrossBadge');
  const kpiGrossDesc = document.getElementById('pdReadinessKpiGrossDesc');
  const kpiReady = document.getElementById('pdReadinessKpiReady');
  const kpiReadyBadge = document.getElementById('pdReadinessKpiReadyBadge');
  const kpiReadyDesc = document.getElementById('pdReadinessKpiReadyDesc');
  const kpiBlocked = document.getElementById('pdReadinessKpiBlocked');
  const kpiPeriod = document.getElementById('pdReadinessKpiPeriod');
  const kpiPeriodBadge = document.getElementById('pdReadinessKpiPeriodBadge');
  const kpiScheme = document.getElementById('pdReadinessKpiScheme');

  const cardTotal = document.getElementById('kpiCardTotal');
  const cardGross = document.getElementById('kpiCardGross');
  const cardReady = document.getElementById('kpiCardReady');
  const cardPeriod = document.getElementById('kpiCardPeriod');

  const filterAllCount = document.getElementById('pdReadinessFilterAllCount');
  const filterBlockedCount = document.getElementById('pdReadinessFilterBlockedCount');
  const filterGrossCount = document.getElementById('pdReadinessFilterGrossCount');
  const filterReadyCount = document.getElementById('pdReadinessFilterReadyCount');
  const summaryHint = document.getElementById('pdReadinessSummaryHint');
  const searchInput = document.getElementById('pdReadinessSearchInput');
  const tableBody = document.getElementById('pdReadinessTableBody');
  const footerEvaluatedAt = document.getElementById('pdReadinessFooterEvaluatedAt');

  // Employee Scope Callout & Page Controls
  const employeeScopeCallout = document.getElementById('pdEmployeeScopeReadinessCallout');
  const employeeSelect = document.getElementById('pdScopeEmployeeSelect');
  const periodInput = document.getElementById('pdContextPeriod');

  let currentEmployees = [];
  let currentFilter = 'blocked'; // Default to unready net to highlight issues immediately
  let currentSearch = '';
  let isLoading = false;
  let lastEvaluatedData = null;
  let readinessPage = 1;
  const readinessPageSize = 10;

  function getSiteId() {
    const ws = document.getElementById('payrollWorkspace');
    const siteSelect = document.getElementById('payrollProjectSelect') || document.getElementById('pdContextSite') || document.querySelector('select[name="site_id"]');
    return String(ws?.dataset.siteId || siteSelect?.value || '').trim();
  }

  function getPeriod() {
    const periodVal = String(periodInput?.value || '').trim();
    if (periodVal) return periodVal;
    const gmiStart = document.getElementById('gmiPeriodStart')?.value;
    if (gmiStart && gmiStart.length >= 7) return gmiStart.slice(0, 7);
    const searchPeriod = new URLSearchParams(location.search).get('period');
    if (searchPeriod) return searchPeriod;
    return new Date().toISOString().slice(0, 7);
  }

  function getCsrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content
      || document.querySelector('input[name="csrf_token"]')?.value
      || '';
  }

  // --- Diagnostic API Call ---
  async function checkReadiness(targetEmployeeId = null) {
    const siteId = getSiteId();
    const period = getPeriod();

    if (!siteId) {
      if (btnExecuteBatchGenerate) {
        btnExecuteBatchGenerate.disabled = true;
        btnExecuteBatchGenerate.title = 'Pilih Project terlebih dahulu';
      }
      if (overallBanner) overallBanner.style.display = 'none';
      if (overallBadge) {
        overallBadge.textContent = 'Pilih Project';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      }
      if (kpiTotal) kpiTotal.textContent = '—';
      if (kpiTotalSub) kpiTotalSub.textContent = 'Tentukan Project di selector filter di atas';
      if (kpiGross) kpiGross.textContent = '—';
      if (kpiGrossDesc) kpiGrossDesc.textContent = 'Pilih Project terlebih dahulu';
      if (kpiReady) kpiReady.textContent = '—';
      if (kpiReadyDesc) kpiReadyDesc.textContent = 'Pilih Project terlebih dahulu';
      if (kpiPeriod) kpiPeriod.textContent = '—';
      if (kpiScheme) kpiScheme.textContent = 'Pilih Project terlebih dahulu';
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:28px; color:var(--muted);">Silakan pilih Project terlebih dahulu pada filter lokasi di atas.</td></tr>`;
      }
      return;
    }

    if (!period) {
      if (btnExecuteBatchGenerate) {
        btnExecuteBatchGenerate.disabled = true;
        btnExecuteBatchGenerate.title = 'Tentukan Periode Payroll aktif terlebih dahulu';
      }
      if (overallBanner) overallBanner.style.display = 'none';
      if (overallBadge) {
        overallBadge.textContent = 'Pilih Periode';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      }
      if (kpiPeriod) kpiPeriod.textContent = '—';
      if (kpiScheme) kpiScheme.textContent = 'Tentukan Periode Payroll aktif';
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:28px; color:var(--muted);">Tentukan Periode Payroll aktif terlebih dahulu.</td></tr>`;
      }
      return;
    }

    isLoading = true;
    if (btnExecuteBatchGenerate) btnExecuteBatchGenerate.disabled = true;
    if (btnRun) {
      btnRun.disabled = true;
      btnRun.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" style="animation:spin 0.75s linear infinite;"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>`;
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
      if (btnExecuteBatchGenerate) {
        btnExecuteBatchGenerate.disabled = true;
        btnExecuteBatchGenerate.title = 'Pemeriksaan kesiapan gagal';
      }
      if (overallBanner) overallBanner.style.display = 'none';
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:#ef4444;"><strong style="display:block;margin-bottom:6px;">Gagal memuat kesiapan generate:</strong> ${escapeHtml(err.message)}</td></tr>`;
      }
      if (overallBadge && !targetEmployeeId) {
        overallBadge.textContent = 'Gagal Diperiksa';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
      }
    } finally {
      isLoading = false;
      if (btnRun) {
        btnRun.disabled = false;
        btnRun.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>`;
      }
    }
  }

  /**
   * DIRECT RESULT RENDERING (Blended 4-KPI Cards Mode)
   * Menggabungkan informasi banner dan ringkasan status langsung ke dalam Mode KPI Cards:
   * - Card 1: Total Karyawan & Penempatan Project
   * - Card 2: Gaji Bruto (Gross) - Tier 1 Scope Project & Rate
   * - Card 3: Gaji Net (Final) - Tier 2 Upstream Presensi & Overtime Locked
   * - Card 4: Periode Payroll & Skema Cutoff
   */
  function renderDirectProjectReadiness(data) {
    currentEmployees = data.employees || [];
    const total = data.total_employees ?? currentEmployees.length;
    const blockedCount = data.blocked_count ?? 0;
    const readyCount = data.ready_count ?? 0;
    const grossReadyCount = data.gross_ready_count ?? currentEmployees.filter(e => e.gross_ready).length;
    const grossBlockedCount = data.gross_blocked_count ?? (total - grossReadyCount);
    const grossOnlyCount = data.gross_only_count ?? currentEmployees.filter(e => e.gross_ready && !e.is_ready).length;

    // ── 1. KPI TOTAL KARYAWAN ──
    if (kpiTotal) kpiTotal.textContent = total;
    if (kpiTotalSub) {
      kpiTotalSub.textContent = total > 0 ? `${total} personil aktif di penempatan project` : 'Tidak ada personil aktif';
    }
    if (kpiTotalBadge) {
      kpiTotalBadge.textContent = `${total} Personil`;
      kpiTotalBadge.className = 'pd-kpi-pill pd-kpi-pill--blue';
    }

    // ── 2. KPI GAJI BRUTO (GROSS) — TIER 1 ──
    if (kpiGross) {
      kpiGross.textContent = total > 0 ? `${grossReadyCount} / ${total}` : '0';
    }
    if (total === 0) {
      if (kpiGrossDesc) kpiGrossDesc.textContent = 'Tidak ada personil di project ini';
      if (kpiGrossBadge) {
        kpiGrossBadge.textContent = 'Kosong';
        kpiGrossBadge.className = 'pd-kpi-pill pd-kpi-pill--blue';
      }
      if (cardGross) cardGross.className = 'project-kpi pd-readiness-kpi kpi-strip--blue';
      if (kpiGross) kpiGross.style.color = 'var(--text)';
    } else if (grossReadyCount === total) {
      if (kpiGrossDesc) kpiGrossDesc.textContent = `Lengkap untuk seluruh ${total} karyawan (Scope Project siap)`;
      if (kpiGrossBadge) {
        kpiGrossBadge.textContent = '100% Siap';
        kpiGrossBadge.className = 'pd-kpi-pill pd-kpi-pill--green';
      }
      if (cardGross) cardGross.className = 'project-kpi pd-readiness-kpi kpi-strip--green';
      if (kpiGross) kpiGross.style.color = '#10b981';
    } else if (grossReadyCount > 0) {
      if (kpiGrossDesc) kpiGrossDesc.textContent = `${grossReadyCount} siap • ${grossBlockedCount} belum memiliki rate gaji`;
      if (kpiGrossBadge) {
        kpiGrossBadge.textContent = `${grossBlockedCount} Belum Rate`;
        kpiGrossBadge.className = 'pd-kpi-pill pd-kpi-pill--amber';
      }
      if (cardGross) cardGross.className = 'project-kpi pd-readiness-kpi kpi-strip--amber';
      if (kpiGross) kpiGross.style.color = '#d97706';
    } else {
      if (kpiGrossDesc) kpiGrossDesc.textContent = `Belum ada komponen gaji Scope Project (${total} belum siap)`;
      if (kpiGrossBadge) {
        kpiGrossBadge.textContent = 'Belum Ada';
        kpiGrossBadge.className = 'pd-kpi-pill pd-kpi-pill--red';
      }
      if (cardGross) cardGross.className = 'project-kpi pd-readiness-kpi kpi-strip--red';
      if (kpiGross) kpiGross.style.color = '#ef4444';
    }

    // ── 3. KPI GAJI NET (FINAL) — TIER 2 ──
    if (kpiReady) {
      kpiReady.textContent = total > 0 ? `${readyCount} / ${total}` : '0';
    }
    if (kpiBlocked) kpiBlocked.textContent = blockedCount;

    if (total === 0) {
      if (kpiReadyDesc) kpiReadyDesc.textContent = 'Tidak ada personil aktif di project';
      if (kpiReadyBadge) {
        kpiReadyBadge.textContent = 'Kosong';
        kpiReadyBadge.className = 'pd-kpi-pill pd-kpi-pill--blue';
      }
      if (cardReady) cardReady.className = 'project-kpi pd-readiness-kpi kpi-strip--blue';
      if (kpiReady) kpiReady.style.color = 'var(--text)';
      currentFilter = 'all';
      if (summaryHint) summaryHint.textContent = 'Tidak ada personil aktif di Project ini pada periode terpilih.';
    } else if (readyCount === total) {
      if (kpiReadyDesc) kpiReadyDesc.textContent = `Seluruh personil siap generate slip (Timesheet & OT locked)`;
      if (kpiReadyBadge) {
        kpiReadyBadge.textContent = 'Siap Net';
        kpiReadyBadge.className = 'pd-kpi-pill pd-kpi-pill--green';
      }
      if (cardReady) cardReady.className = 'project-kpi pd-readiness-kpi kpi-strip--green';
      if (kpiReady) kpiReady.style.color = '#10b981';
      currentFilter = 'ready';
      if (summaryHint) summaryHint.textContent = `Semua ${readyCount} karyawan telah siap digenerate Net final.`;
    } else if (readyCount > 0) {
      if (kpiReadyDesc) kpiReadyDesc.textContent = `${readyCount} siap • ${blockedCount} terkendala Timesheet / Lembur`;
      if (kpiReadyBadge) {
        kpiReadyBadge.textContent = `${blockedCount} Terkendala`;
        kpiReadyBadge.className = 'pd-kpi-pill pd-kpi-pill--amber';
      }
      if (cardReady) cardReady.className = 'project-kpi pd-readiness-kpi kpi-strip--amber';
      if (kpiReady) kpiReady.style.color = '#d97706';
      currentFilter = 'blocked';
      if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang belum siap generate Net final.`;
    } else {
      if (kpiReadyDesc) kpiReadyDesc.textContent = `${blockedCount} personil terkendala kelengkapan / lock presensi`;
      if (kpiReadyBadge) {
        kpiReadyBadge.textContent = 'Belum Siap';
        kpiReadyBadge.className = 'pd-kpi-pill pd-kpi-pill--red';
      }
      if (cardReady) cardReady.className = 'project-kpi pd-readiness-kpi kpi-strip--red';
      if (kpiReady) kpiReady.style.color = '#ef4444';
      currentFilter = 'blocked';
      if (summaryHint) summaryHint.textContent = `Menampilkan ${blockedCount} karyawan yang belum siap generate.`;
    }

    // ── 4. KPI PERIODE & CUTOFF ──
    if (kpiPeriod) kpiPeriod.textContent = data.period || '—';
    const schemeLabel = data.cutoff_scheme === 'MID_MONTH' ? 'Tengah Bulan (16–15)' : 'Akhir Bulan';
    if (kpiScheme) {
      kpiScheme.textContent = `Skema ${schemeLabel} • Upstream siap`;
    }
    if (kpiPeriodBadge) {
      kpiPeriodBadge.textContent = data.cutoff_scheme === 'MID_MONTH' ? '16–15' : '01–31';
      kpiPeriodBadge.className = 'pd-kpi-pill pd-kpi-pill--purple';
    }
    if (cardPeriod) cardPeriod.className = 'project-kpi pd-readiness-kpi kpi-strip--purple';

    // ── Filter Tab Counts ──
    if (filterAllCount) filterAllCount.textContent = total;
    if (filterBlockedCount) filterBlockedCount.textContent = blockedCount;
    if (filterGrossCount) filterGrossCount.textContent = grossOnlyCount;
    if (filterReadyCount) filterReadyCount.textContent = readyCount;

    // ── Sembunyikan banner alert agar informasi tidak double ──
    if (overallBanner) {
      overallBanner.style.display = 'none';
    }

    // ── Overall Badge di Header Panel ──
    if (overallBadge) {
      if (total === 0) {
        overallBadge.textContent = 'TIDAK ADA KARYAWAN';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      } else if (readyCount === total) {
        overallBadge.textContent = `SUDAH SIAP SEMUA (Net: ${readyCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--green';
      } else if (grossReadyCount === total) {
        overallBadge.textContent = `GAJI BRUTO SIAP (${grossReadyCount}/${total}) • NET MENUNGGU (${blockedCount})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      } else if (grossReadyCount > 0) {
        overallBadge.textContent = `ADA YANG BELUM SIAP (Gross: ${grossReadyCount}, Net: ${readyCount})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--amber';
      } else {
        overallBadge.textContent = `BELUM SIAP SEMUA (${blockedCount}/${total})`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
      }
    }

    // ── Update Tombol Generate Payroll (1-Pintu Eksekusi) ──
    if (btnExecuteBatchGenerate) {
      if (total === 0) {
        btnExecuteBatchGenerate.disabled = true;
        btnExecuteBatchGenerate.title = 'Tidak ada personil aktif di project ini';
      } else if (readyCount === 0) {
        btnExecuteBatchGenerate.disabled = true;
        btnExecuteBatchGenerate.title = 'Belum ada karyawan yang siap Net Final. Selesaikan kendala absensi/lembur/rate terlebih dahulu.';
      } else {
        btnExecuteBatchGenerate.disabled = false;
        if (blockedCount > 0) {
          btnExecuteBatchGenerate.title = `${readyCount} karyawan siap digenerate (${blockedCount} belum siap akan dilewati).`;
        } else {
          btnExecuteBatchGenerate.title = `Seluruh ${total} karyawan siap digenerate Net final.`;
        }
      }
    }

    // Set Active Segmented Tab Button
    updateActiveFilterTab(currentFilter);

    // Header badge evaluated date (Format: DD/MM/YYYY)
    const headerEvaluatedBadge = document.getElementById('pdReadinessHeaderEvaluatedBadge');
    if (headerEvaluatedBadge) {
      const dt = data.evaluated_at ? new Date(data.evaluated_at) : new Date();
      const d = String(dt.getDate()).padStart(2, '0');
      const m = String(dt.getMonth() + 1).padStart(2, '0');
      const y = dt.getFullYear();
      headerEvaluatedBadge.textContent = `Evaluasi: ${d}/${m}/${y}`;
    }

    // Footer timestamp (compat fallback)
    if (footerEvaluatedAt && data.evaluated_at) {
      const dt = new Date(data.evaluated_at);
      footerEvaluatedAt.textContent = `Terakhir dievaluasi: ${dt.toLocaleDateString('id-ID')} ${dt.toLocaleTimeString('id-ID')}`;
    }

    // Render Table immediately showing unready or ready employees
    renderTable();
  }

  function updateActiveFilterTab(filterKey) {
    const filterButtons = [...document.querySelectorAll('[data-readiness-filter]')];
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
   * Column 5: Aksi (Buka Setup / Lihat Setup)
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

    const pageMsg = document.getElementById('pdReadinessPageMessage');
    const btnPrev = document.getElementById('pdReadinessPrev');
    const btnNext = document.getElementById('pdReadinessNext');
    const indicator = document.getElementById('pdReadinessPageIndicator');

    if (!filtered.length) {
      if (pageMsg) pageMsg.textContent = 'Tidak ada data karyawan yang cocok dengan filter.';
      if (btnPrev) btnPrev.disabled = true;
      if (btnNext) btnNext.disabled = true;
      if (indicator) indicator.textContent = 'Halaman 1 / 1';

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

    // Pagination calculations (10 rows per page)
    const totalItems = filtered.length;
    const totalPages = Math.max(1, Math.ceil(totalItems / readinessPageSize));
    if (readinessPage > totalPages) readinessPage = totalPages;
    if (readinessPage < 1) readinessPage = 1;
    const startIndex = (readinessPage - 1) * readinessPageSize;
    const endIndex = Math.min(startIndex + readinessPageSize, totalItems);
    const pageItems = filtered.slice(startIndex, endIndex);

    if (pageMsg) {
      pageMsg.textContent = `Menampilkan ${startIndex + 1}–${endIndex} dari ${totalItems} karyawan (${totalPages} halaman).`;
    }
    if (btnPrev) btnPrev.disabled = (readinessPage <= 1);
    if (btnNext) btnNext.disabled = (readinessPage >= totalPages);
    if (indicator) indicator.textContent = `Halaman ${readinessPage} / ${totalPages}`;

    const rows = pageItems.map(emp => {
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
          <button type="button" class="btn secondary sm" data-readiness-select="${emp.employee_id}" title="Lihat setup profil karyawan ini" style="width:100%; height:34px; font-size:12px; padding:0 10px; border-radius:8px; font-weight:600;">
            Lihat Setup
          </button>
        `;
      } else {
        actionHtml = `
          <button type="button" class="btn secondary sm" data-readiness-select="${emp.employee_id}" title="Buka form setup employee ini" style="width:100%; height:34px; font-size:12px; padding:0 10px; border-radius:8px; font-weight:600;">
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

  /**
   * Render Individual Employee Scope Callout on Tab 01 (Setup Payroll)
   */
  function renderEmployeeScopeCallout(emp) {
    if (!employeeScopeCallout || !emp) return;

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
              <strong style="color:#10b981;font-size:14px;">Siap Generate Gaji Net Final</strong>
              <span class="exec-badge-pill exec-badge-pill--green" style="font-size:11px;">Kesiapan Operasional Lengkap</span>
            </div>
            <p style="margin:0 0 4px;font-size:12.5px;color:var(--text);line-height:1.4;">${escapeHtml(emp.explanation || 'Seluruh data operasional, timesheet, lembur, dan policy gaji telah lengkap.')}</p>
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

  // --- Event Listeners on Page ---
  btnRun?.addEventListener('click', () => checkReadiness());

  function setReadinessFilter(filterKey) {
    currentFilter = filterKey;
    readinessPage = 1;
    updateActiveFilterTab(filterKey);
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
  }

  const filterButtons = [...document.querySelectorAll('[data-readiness-filter]')];
  filterButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      setReadinessFilter(btn.dataset.readinessFilter || 'all');
    });
  });

  // KPI Card clicks (Interactive Mode)
  cardTotal?.addEventListener('click', () => setReadinessFilter('all'));
  cardGross?.addEventListener('click', () => setReadinessFilter('gross-only'));
  cardReady?.addEventListener('click', () => {
    if (lastEvaluatedData && lastEvaluatedData.blocked_count > 0) {
      setReadinessFilter('blocked');
    } else {
      setReadinessFilter('ready');
    }
  });
  cardPeriod?.addEventListener('click', () => {
    const f = document.getElementById('gmiFilter');
    if (f) f.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  [cardTotal, cardGross, cardReady, cardPeriod].forEach(card => {
    card?.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        card.click();
      }
    });
  });

  searchInput?.addEventListener('input', e => {
    currentSearch = e.target.value.trim();
    readinessPage = 1;
    renderTable();
  });

  // Pagination buttons (10 rows per page)
  document.getElementById('pdReadinessPrev')?.addEventListener('click', () => {
    if (readinessPage > 1) {
      readinessPage--;
      renderTable();
      document.getElementById('pdReadinessPanel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });

  document.getElementById('pdReadinessNext')?.addEventListener('click', () => {
    readinessPage++;
    renderTable();
    document.getElementById('pdReadinessPanel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  // Table row click actions: "Buka Setup" -> Navigate to Tab 01 Setup Payroll (Scope Employee)
  tableBody?.addEventListener('click', e => {
    const selBtn = e.target.closest('[data-readiness-select]');
    if (selBtn) {
      const empId = selBtn.dataset.readinessSelect;

      // Switch to Tab 01 "Setup Payroll"
      const tabDesign = document.getElementById('gmiTabDesign') || document.querySelector('[data-gmi-tab="gmiDesign"]');
      if (tabDesign) {
        tabDesign.click();
      }

      // Switch to Scope Employee
      const empScopeRadio = document.querySelector('input[name="pd_setup_scope"][value="employee"]')
        || document.querySelector('[data-pd-setup-scope="employee"]');
      if (empScopeRadio) {
        empScopeRadio.checked = true;
        empScopeRadio.dispatchEvent(new Event('change', { bubbles: true }));
        empScopeRadio.click();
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

  // Listen to employee select change in Scope Employee (diagnose individual)
  employeeSelect?.addEventListener('change', () => {
    const val = employeeSelect.value;
    if (val) {
      checkReadiness(val);
    } else if (employeeScopeCallout) {
      employeeScopeCallout.style.display = 'none';
    }
  });

  // Period change: re-evaluate
  periodInput?.addEventListener('change', () => {
    checkReadiness();
  });

  // Project selector change: re-evaluate
  const projectSelect = document.getElementById('payrollProjectSelect');
  projectSelect?.addEventListener('change', () => {
    checkReadiness();
  });

  // When Tab 02 "Analisa Data" is clicked
  const tabReadiness = document.getElementById('gmiTabReadiness') || document.querySelector('[data-gmi-tab="gmiReadiness"]');
  tabReadiness?.addEventListener('click', () => {
    checkReadiness();
  });

  // Also listen to any [data-payroll-open-tab="gmiReadiness"]
  document.querySelectorAll('[data-payroll-open-tab="gmiReadiness"]').forEach(btn => {
    btn.addEventListener('click', () => {
      setTimeout(() => {
        checkReadiness();
      }, 50);
    });
  });

  // Guide step 4 button: Buka Analisa Data & Kesiapan
  const btnGuideOpenReadiness = document.getElementById('btnGuideOpenReadinessChecker');
  btnGuideOpenReadiness?.addEventListener('click', () => {
    const tabReadiness = document.getElementById('gmiTabReadiness') || document.querySelector('[data-gmi-tab="gmiReadiness"]');
    if (tabReadiness) {
      tabReadiness.click();
      tabReadiness.focus();
    }
    const guideModal = document.getElementById('payrollWorkflowGuideModal');
    if (guideModal && guideModal.classList.contains('show')) {
      guideModal.classList.remove('show');
      guideModal.setAttribute('aria-hidden', 'true');
    }
    setTimeout(() => {
      checkReadiness();
    }, 50);
  });

  // ── 1-Pintu Eksekusi Batch Generate Payroll ──
  btnExecuteBatchGenerate?.addEventListener('click', async () => {
    const siteId = getSiteId();
    const period = getPeriod();
    if (!siteId || !period) {
      alert('Silakan tentukan Project dan Periode Payroll aktif terlebih dahulu.');
      return;
    }

    const readyCount = lastEvaluatedData?.ready_count ?? 0;
    const total = lastEvaluatedData?.total_employees ?? 0;
    const blockedCount = lastEvaluatedData?.blocked_count ?? 0;

    if (readyCount === 0) {
      alert('Tidak dapat mengeksekusi Generate Payroll: Belum ada karyawan yang siap Net Final pada periode ini.');
      return;
    }

    let confirmMsg = `Jalankan Generate Payroll untuk periode ${period}?`;
    if (blockedCount > 0) {
      confirmMsg += `\n\nSebanyak ${readyCount} personil yang siap akan diproses. ${blockedCount} personil yang belum siap akan dilewati.`;
    } else {
      confirmMsg += `\n\nSeluruh ${total} personil siap diproses.`;
    }

    if (!window.confirm(confirmMsg)) return;

    btnExecuteBatchGenerate.disabled = true;
    const originalHtml = btnExecuteBatchGenerate.innerHTML;
    btnExecuteBatchGenerate.innerHTML = `<span class="spinner" style="width:13px;height:13px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;display:inline-block;animation:spin 0.75s linear infinite;margin-right:6px;"></span> Memproses…`;

    try {
      const response = await fetch('/api/payroll/generate-batch', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : ('idemp-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9)),
          ...(getCsrfToken() ? {'X-CSRF-Token': getCsrfToken()} : {})
        },
        body: JSON.stringify({
          period: period,
          site_id: siteId,
          workforce_scope: 'all'
        })
      });

      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok) {
        throw new Error(body.message || 'Generate batch payroll gagal.');
      }

      const msg = body.message || `Batch payroll selesai diproses (${body.succeeded || 0} slip dibuat).`;
      if (typeof window.showAlert === 'function') {
        window.showAlert(msg, 'success');
      } else {
        alert(msg);
      }

      // Sync period filter in Records Existing
      const periodSelect = document.getElementById('periodSelect');
      if (periodSelect) {
        if (![...periodSelect.options].some(o => o.value === period)) {
          periodSelect.add(new Option(period, period));
        }
        periodSelect.value = period;
      }

      // Switch to Tab 03 (Records Existing)
      const tabRecords = document.getElementById('gmiTabRecords') || document.querySelector('[data-gmi-tab="gmiRecords"]');
      if (tabRecords) {
        tabRecords.click();
      }

      // Trigger loadPayrollData if available
      if (typeof window.loadPayrollData === 'function') {
        window.loadPayrollData();
      }
    } catch (err) {
      if (typeof window.showAlert === 'function') {
        window.showAlert(`Gagal Generate: ${err.message}`, 'error');
      } else {
        alert(`Gagal Generate: ${err.message}`);
      }
    } finally {
      btnExecuteBatchGenerate.disabled = false;
      btnExecuteBatchGenerate.innerHTML = originalHtml;
    }
  });

  // Auto-run on page load
  setTimeout(() => {
    checkReadiness();
  }, 100);

  // Expose checkReadiness globally for other workspace components if needed
  window.checkPayrollGenerateReadiness = checkReadiness;
})();
