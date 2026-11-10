(() => {
  'use strict';

  const root = document.getElementById('gmiDesign');
  if (!root || root.dataset.readinessInitialized) return;
  root.dataset.readinessInitialized = '1';

  const card = document.getElementById('pdGenerateReadinessCard');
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
  const searchInput = document.getElementById('pdReadinessSearchInput');
  const filterButtons = card ? [...card.querySelectorAll('[data-readiness-filter]')] : [];
  const tableBody = document.getElementById('pdReadinessTableBody');
  const btnBatch = document.getElementById('btnBatchGenerateFromReadiness');
  const btnBatchLabel = document.getElementById('btnBatchGenerateLabel');
  const employeeScopeCallout = document.getElementById('pdEmployeeScopeReadinessCallout');
  const employeeSelect = document.getElementById('pdScopeEmployeeSelect');
  const periodInput = document.getElementById('pdContextPeriod');

  let currentEmployees = [];
  let currentFilter = 'all';
  let currentSearch = '';
  let isLoading = false;

  function getSiteId() {
    const ws = document.getElementById('payrollWorkspace');
    return String(root.dataset.siteId || ws?.dataset.siteId || '').trim();
  }

  function getPeriod() {
    return String(periodInput?.value || '').trim();
  }

  function getCsrfToken() {
    return document.querySelector('meta[name="csrf-token"]')?.content
      || document.querySelector('input[name="csrf_token"]')?.value
      || '';
  }

  async function checkReadiness(targetEmployeeId = null) {
    const siteId = getSiteId();
    const period = getPeriod();

    if (!siteId) {
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:var(--muted);">Pilih Project pada filter lokasi di atas untuk memeriksa kesiapan generate.</td></tr>`;
      }
      if (overallBadge) {
        overallBadge.textContent = 'Pilih Project';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      }
      return;
    }

    if (!period) {
      if (tableBody) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:var(--muted);">Tentukan Periode Payroll aktif terlebih dahulu.</td></tr>`;
      }
      return;
    }

    isLoading = true;
    if (btnRun) {
      btnRun.disabled = true;
      btnRun.innerHTML = `<span class="spinner" style="width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;display:inline-block;animation:spin 0.75s linear infinite;"></span> Memeriksa Kesiapan…`;
    }
    if (overallBadge) {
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
      if (targetEmployeeId && employeeScopeCallout) {
        renderEmployeeScopeCallout(data.employees?.[0]);
      } else {
        renderProjectReadiness(data);
      }
    } catch (err) {
      if (tableBody && !targetEmployeeId) {
        tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:20px; color:#ef4444;"><strong style="display:block;margin-bottom:6px;">Gagal memuat kesiapan:</strong> ${err.message}</td></tr>`;
      }
      if (overallBadge) {
        overallBadge.textContent = 'Gagal Diperiksa';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
      }
    } finally {
      isLoading = false;
      if (btnRun) {
        btnRun.disabled = false;
        btnRun.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" style="margin-right:4px;"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg> Cek Kesiapan Generate`;
      }
    }
  }

  function renderProjectReadiness(data) {
    currentEmployees = data.employees || [];

    if (kpiTotal) kpiTotal.textContent = data.total_employees ?? '0';
    if (kpiReady) kpiReady.textContent = data.ready_count ?? '0';
    if (kpiBlocked) kpiBlocked.textContent = data.blocked_count ?? '0';
    if (kpiPeriod) kpiPeriod.textContent = data.period || '—';
    if (kpiScheme) {
      kpiScheme.textContent = `Skema: ${data.cutoff_scheme === 'MID_MONTH' ? 'Tengah Bulan (16–15)' : 'Akhir Bulan'}`;
    }

    if (filterAllCount) filterAllCount.textContent = currentEmployees.length;
    if (filterBlockedCount) filterBlockedCount.textContent = data.blocked_count;
    if (filterReadyCount) filterReadyCount.textContent = data.ready_count;

    if (overallBadge) {
      if (data.overall_status === 'READY') {
        overallBadge.textContent = 'SIAP GENERATE';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--green';
      } else if (data.overall_status === 'EMPTY') {
        overallBadge.textContent = 'TIDAK ADA KARYAWAN';
        overallBadge.className = 'exec-badge-pill exec-badge-pill--blue';
      } else {
        overallBadge.textContent = `${data.blocked_count} BELUM SIAP`;
        overallBadge.className = 'exec-badge-pill exec-badge-pill--red';
      }
    }

    if (overallBanner) {
      overallBanner.style.display = 'block';
      if (data.overall_status === 'READY') {
        overallBanner.className = 'alert success';
        overallBanner.innerHTML = `<strong>Kesiapan Lengkap:</strong> ${data.overall_message}`;
      } else if (data.overall_status === 'EMPTY') {
        overallBanner.className = 'alert info';
        overallBanner.textContent = data.overall_message;
      } else {
        overallBanner.className = 'alert warning';
        overallBanner.innerHTML = `<strong>Perhatian Kesiapan:</strong> ${data.overall_message}`;
      }
    }

    if (btnBatch) {
      if (data.ready_count > 0) {
        btnBatch.style.display = 'inline-flex';
        if (btnBatchLabel) {
          btnBatchLabel.textContent = `Generate ${data.ready_count} Karyawan yang Siap`;
        }
      } else {
        btnBatch.style.display = 'none';
      }
    }

    renderTable();
  }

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
        (e.employee_email || '').toLowerCase().includes(q) ||
        (e.position_name || '').toLowerCase().includes(q)
      );
    }

    if (!filtered.length) {
      tableBody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:24px; color:var(--muted);">Tidak ada karyawan yang sesuai filter "${currentFilter}".</td></tr>`;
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
        ? 'SIAP DENGAN CATATAN'
        : 'BELUM SIAP (BLOCKER)';

      const d = emp.details || {};
      const sal = d.salary || {};
      const ts = d.timesheet || {};
      const ot = d.overtime || {};

      const salaryPill = sal.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="${sal.label || ''}">Rp ${(sal.amount || 0).toLocaleString('id-ID')}</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red">Gaji Belum Ada</span>`;

      const tsPill = ts.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="Timesheet #${ts.timesheet_id} Approved & Locked">Timesheet Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red" title="${ts.status ? 'Status: ' + ts.status : 'Belum Ada'}">Timesheet Blocker</span>`;

      const otPill = ot.ready
        ? `<span class="exec-badge-pill exec-badge-pill--green" title="Overtime Lock #${ot.lock_id}">Lembur Locked</span>`
        : `<span class="exec-badge-pill exec-badge-pill--red">Lembur Unlock</span>`;

      let explanationHtml = '';
      if (emp.blockers && emp.blockers.length > 0) {
        const items = emp.blockers.map(b => `<li style="margin-bottom:4px;">${escapeHtml(b)}</li>`).join('');
        explanationHtml = `
          <div style="background:rgba(239, 68, 68, 0.08); border:1px solid rgba(239, 68, 68, 0.25); border-radius:8px; padding:8px 12px; font-size:12.5px; color:var(--text);">
            <strong style="color:#ef4444; display:block; margin-bottom:4px;">Mengapa belum bisa di-generate:</strong>
            <ul style="margin:0; padding-left:18px; color:var(--text);">${items}</ul>
          </div>
        `;
      } else {
        explanationHtml = `
          <div style="background:rgba(16, 185, 129, 0.08); border:1px solid rgba(16, 185, 129, 0.25); border-radius:8px; padding:8px 12px; font-size:12.5px; color:var(--text);">
            <strong style="color:#10b981; display:block; margin-bottom:2px;">Kesiapan Terverifikasi:</strong>
            <span style="color:var(--text);">${escapeHtml(emp.explanation || 'Seluruh prasyarat kalkulasi telah terpenuhi.')}</span>
          </div>
        `;
      }

      let actionHtml = '';
      if (isReady) {
        actionHtml = `
          <button type="button" class="btn primary sm" data-readiness-generate="${emp.employee_email}" style="width:100%; height:32px; font-size:12px; padding:0 8px;">
            Generate
          </button>
        `;
      } else {
        actionHtml = `
          <button type="button" class="btn secondary sm" data-readiness-select="${emp.employee_id}" style="width:100%; height:32px; font-size:12px; padding:0 8px;">
            Pilih di Form
          </button>
        `;
      }

      return `
        <tr style="border-bottom: 1px solid var(--border);">
          <td style="padding: 12px 14px; vertical-align: top;">
            <div style="font-weight: 750; font-size: 13.5px; color: var(--text);">${escapeHtml(emp.employee_name)}</div>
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

  // Event Listeners
  btnRun?.addEventListener('click', () => checkReadiness());

  filterButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      filterButtons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentFilter = btn.dataset.readinessFilter || 'all';
      renderTable();
    });
  });

  searchInput?.addEventListener('input', e => {
    currentSearch = e.target.value.trim();
    renderTable();
  });

  // Table click actions (single generate or select employee)
  tableBody?.addEventListener('click', async e => {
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

    const selBtn = e.target.closest('[data-readiness-select]');
    if (selBtn) {
      const empId = selBtn.dataset.readinessSelect;
      // Switch to Scope Employee
      const empScopeRadio = root.querySelector('input[name="pd_setup_scope"][value="employee"]');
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
      }, 100);
    }
  });

  // Batch generate from readiness tool
  btnBatch?.addEventListener('click', async () => {
    const siteId = getSiteId();
    const period = getPeriod();
    if (!siteId || !period) return;

    if (!window.confirm(`Generate Payroll secara batch untuk seluruh karyawan yang siap di Project ini pada periode ${period}?`)) {
      return;
    }

    btnBatch.disabled = true;
    const oldText = btnBatch.innerHTML;
    btnBatch.innerHTML = `<span class="spinner" style="width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;display:inline-block;animation:spin 0.75s linear infinite;margin-right:6px;"></span> Memproses Batch Generate…`;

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

  // Listen to employee select change in Scope Employee
  employeeSelect?.addEventListener('change', () => {
    const val = employeeSelect.value;
    if (val) {
      checkReadiness(val);
    } else if (employeeScopeCallout) {
      employeeScopeCallout.style.display = 'none';
    }
  });

  // Period change
  periodInput?.addEventListener('change', () => {
    checkReadiness();
  });

  // Initial auto check when siteId is available
  if (getSiteId()) {
    setTimeout(() => checkReadiness(), 150);
  }
})();
