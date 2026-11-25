(() => {
  'use strict';

  const modal = document.getElementById('projectDeductionImportModal');
  const openBtn = document.getElementById('btnOpenProjectDeductionImportModal');
  if (!modal || !openBtn || modal.dataset.initialized === '1') return;
  modal.dataset.initialized = '1';

  const closeX = document.getElementById('btnCloseProjectDeductionModalX');
  const closeFooter = document.getElementById('btnCloseProjectDeductionModalFooter');
  const exportBtn = document.getElementById('btnExportDeductionTemplate');
  const importBtn = document.getElementById('btnImportDeductionXlsx');
  const refreshBtn = document.getElementById('btnRefreshDeductionMatrix');
  const fileInput = document.getElementById('projectDeductionXlsxInput');
  const statusEl = document.getElementById('projectDeductionImportStatus');
  const tbody = document.getElementById('projectDeductionMatrixBody');
  const subtitleEl = document.getElementById('projectDeductionImportSubtitle');
  const scopeBadge = document.getElementById('projectDeductionScopeBadge');

  const workspace = document.getElementById('payrollWorkspace');
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

  const moneyFmt = (val) => {
    const num = Number(val || 0);
    return `Rp ${new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 }).format(num)}`;
  };

  const escapeHtml = (str) => String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

  const getSiteId = () => workspace?.dataset.siteId || document.getElementById('payrollProjectSelect')?.value || '';
  const getPeriod = () => document.getElementById('pdContextPeriod')?.value || document.getElementById('period')?.value || workspace?.dataset.reviewPeriod || '';

  const setStatus = (text, tone = 'info') => {
    if (!statusEl) return;
    statusEl.textContent = text;
    if (tone === 'error') {
      statusEl.style.color = '#ef4444';
      statusEl.style.borderColor = 'rgba(239,68,68,0.35)';
    } else if (tone === 'success') {
      statusEl.style.color = '#10b981';
      statusEl.style.borderColor = 'rgba(16,185,129,0.35)';
    } else {
      statusEl.style.color = 'var(--muted)';
      statusEl.style.borderColor = 'var(--border)';
    }
  };

  const syncHeaderMeta = (siteName = '', period = '') => {
    const p = period || getPeriod();
    if (subtitleEl) {
      subtitleEl.textContent = siteName
        ? `Project: ${siteName} · Periode: ${p} · 5 Potongan: Koperasi, Pinjaman, Wagely, Gajiku, Lain-lain`
        : `Periode: ${p} · 5 Potongan: Koperasi, Pinjaman, Wagely, Gajiku, Lain-lain`;
    }
    if (scopeBadge) {
      scopeBadge.textContent = p ? `Project · ${p}` : 'Scope Project';
    }
  };

  const renderMatrixRows = (rows) => {
    if (!tbody) return;
    if (!Array.isArray(rows) || rows.length === 0) {
      tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;padding:18px;" class="muted">Belum ada karyawan pada Project dan periode terpilih.</td></tr>';
      return;
    }

    tbody.innerHTML = rows.map((row, idx) => {
      const d = row.deductions || {};
      const status = String(row.payroll_status || 'none').toLowerCase();
      let statusBadge = '<span class="exec-badge-pill exec-badge-pill--blue">Profil</span>';
      if (status === 'draft') {
        statusBadge = '<span class="exec-badge-pill exec-badge-pill--amber">Draft + Profil</span>';
      } else if (status === 'approved') {
        statusBadge = '<span class="exec-badge-pill exec-badge-pill--green">Approved</span>';
      }
      const empSub = row.employee_number ? `<div class="muted" style="font-size:11px;">${escapeHtml(row.employee_number)}</div>` : '';
      return `
        <tr>
          <td style="text-align:center;">${idx + 1}</td>
          <td><strong>${escapeHtml(row.name || row.email)}</strong>${empSub}</td>
          <td>${escapeHtml(row.position_name || '—')}</td>
          <td style="text-align:right;font-variant-numeric:tabular-nums;">${moneyFmt(d.loan)}</td>
          <td style="text-align:right;font-variant-numeric:tabular-nums;">${moneyFmt(d.loan_office)}</td>
          <td style="text-align:right;font-variant-numeric:tabular-nums;">${moneyFmt(d.wagely)}</td>
          <td style="text-align:right;font-variant-numeric:tabular-nums;">${moneyFmt(d.gajiku)}</td>
          <td style="text-align:right;font-variant-numeric:tabular-nums;">${moneyFmt(d.potongan_lain)}</td>
          <td style="text-align:center;">${statusBadge}</td>
        </tr>
      `;
    }).join('');
  };

  const loadMatrix = async () => {
    const siteId = getSiteId();
    const period = getPeriod();
    if (!siteId) {
      renderMatrixRows([]);
      setStatus('Pilih Project terlebih dahulu pada filter di atas.', 'error');
      return;
    }
    syncHeaderMeta('', period);
    setStatus('Memuat matrix karyawan Project…', 'info');
    if (tbody) {
      tbody.innerHTML = '<tr><td colspan="9" style="text-align:center;padding:18px;" class="muted">Memuat data…</td></tr>';
    }
    try {
      const url = new URL(modal.dataset.listEndpoint, location.origin);
      url.searchParams.set('site_id', siteId);
      if (period) url.searchParams.set('period', period);
      const res = await fetch(url, { headers: { Accept: 'application/json' }, cache: 'no-store' });
      const body = await res.json();
      if (!res.ok || !body.ok) {
        throw new Error(body.message || 'Gagal memuat daftar potongan Project.');
      }
      const data = body.data || {};
      syncHeaderMeta(data.site_name || '', data.period || period);
      renderMatrixRows(data.rows || []);
      setStatus(`Menampilkan ${(data.rows || []).length} karyawan pada Project terpilih. Export template, isi 5 kolom potongan, lalu import XLSX.`, 'info');
    } catch (err) {
      renderMatrixRows([]);
      setStatus(err.message || 'Gagal memuat matrix potongan.', 'error');
    }
  };

  const openModal = (e) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    if (!getSiteId()) {
      const alertEl = document.getElementById('payrollAlert');
      if (alertEl) {
        alertEl.textContent = 'Pilih Project terlebih dahulu sebelum menggunakan Import Potongan XLSX.';
        alertEl.className = 'alert error';
        alertEl.style.display = 'block';
      }
      modal.classList.add('show');
      modal.setAttribute('aria-hidden', 'false');
      loadMatrix();
      return;
    }
    modal.classList.add('show');
    modal.setAttribute('aria-hidden', 'false');
    if (fileInput) fileInput.value = '';
    loadMatrix();
  };

  const closeModal = () => {
    modal.classList.remove('show');
    modal.setAttribute('aria-hidden', 'true');
  };

  openBtn.addEventListener('click', openModal);
  closeX?.addEventListener('click', closeModal);
  closeFooter?.addEventListener('click', closeModal);
  modal.addEventListener('click', (e) => {
    if (e.target === modal) closeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && modal.classList.contains('show')) closeModal();
  });
  refreshBtn?.addEventListener('click', loadMatrix);

  exportBtn?.addEventListener('click', () => {
    const siteId = getSiteId();
    const period = getPeriod();
    if (!siteId) {
      setStatus('Pilih Project terlebih dahulu.', 'error');
      return;
    }
    const url = new URL(modal.dataset.templateEndpoint, location.origin);
    url.searchParams.set('site_id', siteId);
    if (period) url.searchParams.set('period', period);
    window.location.href = url.toString();
  });

  importBtn?.addEventListener('click', async () => {
    const siteId = getSiteId();
    const period = getPeriod();
    const file = fileInput?.files?.[0];
    if (!siteId) {
      setStatus('Pilih Project terlebih dahulu.', 'error');
      return;
    }
    if (!file) {
      setStatus('Pilih file XLSX yang sudah diisi terlebih dahulu.', 'error');
      return;
    }
    importBtn.disabled = true;
    setStatus('Mengunggah dan memproses file XLSX…', 'info');
    try {
      const formData = new FormData();
      if (csrfToken) formData.append('csrf_token', csrfToken);
      formData.append('site_id', siteId);
      if (period) formData.append('period', period);
      formData.append('file', file);

      const res = await fetch(modal.dataset.importEndpoint, {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {}),
        },
        body: formData,
      });
      const body = await res.json();
      if (!res.ok || !body.ok) {
        throw new Error(body.message || 'Gagal mengimport file XLSX.');
      }
      const data = body.data || {};
      renderMatrixRows(data.rows || []);
      setStatus(body.message || 'Import potongan berhasil diterapkan.', 'success');
      if (fileInput) fileInput.value = '';
      if (typeof window.loadPayrollData === 'function') {
        window.loadPayrollData();
      }
      window.dispatchEvent(new CustomEvent('payroll-project-deductions-imported', {
        detail: { site_id: siteId, period: data.period || period, data },
      }));
    } catch (err) {
      setStatus(err.message || 'Gagal mengimport file XLSX.', 'error');
    } finally {
      importBtn.disabled = false;
    }
  });
})();
