(() => {
  const root = document.getElementById('gmiReadiness');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = 'true';

  const tabs = [...document.querySelectorAll('[data-gmi-tab]')];
  function selectTab(id) {
    for (const tab of tabs) {
      const selected = tab.dataset.gmiTab === id;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      tab.classList.toggle('primary', selected);
      tab.classList.toggle('active', selected);
      const panel = document.getElementById(tab.dataset.gmiTab);
      if (panel) {
        panel.setAttribute('role', 'tabpanel');
        panel.setAttribute('aria-labelledby', tab.id);
        panel.hidden = !selected;
      }
    }
    const kpiBtn = document.getElementById('payrollKpiToggleBtn') || document.querySelector('[data-payroll-kpi-toggle]');
    if (kpiBtn) {
      if (id === 'gmiReadiness') {
        kpiBtn.removeAttribute('hidden');
        kpiBtn.classList.remove('is-hidden');
        kpiBtn.style.removeProperty('display');
      } else {
        kpiBtn.setAttribute('hidden', '');
        kpiBtn.classList.add('is-hidden');
        kpiBtn.style.setProperty('display', 'none', 'important');
      }
    }
    const url = new URL(location.href);
    url.searchParams.set('payroll_tab', id);
    history.replaceState(null, '', url);
  }

  if (tabs.length) {
    const tabsContainer = document.getElementById('gmiTabs');
    if (tabsContainer) tabsContainer.hidden = false;
    for (const [index, tab] of tabs.entries()) {
      tab.addEventListener('click', () => selectTab(tab.dataset.gmiTab));
      tab.addEventListener('keydown', event => {
        let target;
        if (event.key === 'ArrowRight') target = (index + 1) % tabs.length;
        if (event.key === 'ArrowLeft') target = (index + tabs.length - 1) % tabs.length;
        if (event.key === 'Home') target = 0;
        if (event.key === 'End') target = tabs.length - 1;
        if (target !== undefined) {
          event.preventDefault();
          tabs[target].click();
          tabs[target].focus();
        }
      });
    }
    const requested = new URLSearchParams(location.search).get('payroll_tab');
    const defaultTab = tabs.some(t => t.dataset.gmiTab === 'gmiDesign') ? 'gmiDesign' : (tabs[0]?.dataset?.gmiTab || 'gmiDesign');
    selectTab(tabs.some(t => t.dataset.gmiTab === requested) ? requested : defaultTab);

    for (const button of document.querySelectorAll('[data-payroll-open-tab]')) {
      button.addEventListener('click', () => {
        const tab = tabs.find(t => t.dataset.gmiTab === button.dataset.payrollOpenTab);
        if (tab) {
          selectTab(tab.dataset.gmiTab);
          tab.focus();
        }
        const scopeTarget = button.dataset.payrollScopeTarget;
        if (scopeTarget) {
          const scopeRadio = document.querySelector(`[data-pd-setup-scope="${scopeTarget}"]`);
          if (scopeRadio) {
            scopeRadio.checked = true;
            scopeRadio.dispatchEvent(new Event('change', { bubbles: true }));
            scopeRadio.click();
          }
        }
        const guideModal = document.getElementById('payrollWorkflowGuideModal');
        if (guideModal && guideModal.classList.contains('show')) {
          guideModal.classList.remove('show');
          guideModal.setAttribute('aria-hidden', 'true');
        }
      });
    }
  }

  // ── Form & Elements ──
  const form = document.getElementById('gmiFilter');
  if (!form) return;

  const rows = document.getElementById('gmiRows');
  const details = document.getElementById('gmiDetails');
  const message = document.getElementById('gmiMessage');
  const next = document.getElementById('gmiNext');
  const prev = document.getElementById('gmiPrev');
  const pageIndicator = document.getElementById('gmiPageIndicator');
  const view = document.getElementById('gmiView');
  const status = document.getElementById('gmiStatus');
  const periodMonthInput = document.getElementById('gmiPeriodMonth');
  const periodStartInput = document.getElementById('gmiPeriodStart');
  const periodEndInput = document.getElementById('gmiPeriodEnd');
  const cutoffBadge = document.getElementById('gmiCutoffBadge');
  const tableCounter = document.getElementById('gmiTableCounter');

  let items = [], nextAfter = null, requestId = 0, controller;
  let cursorHistory = [0];
  let currentPage = 1;

  // ── Cutoff Calculation Logic (Pick Month -> Start & End Dates) ──
  function getCutoffScheme() {
    return form.dataset.cutoffScheme || 'MID_MONTH';
  }

  function calculateCutoffDates(periodMonth, cutoffScheme) {
    if (!periodMonth || !/^\d{4}-\d{2}$/.test(periodMonth)) return null;
    const [yearStr, monthStr] = periodMonth.split('-');
    const year = parseInt(yearStr, 10);
    const month = parseInt(monthStr, 10); // 1-12

    if (cutoffScheme === 'MID_MONTH') {
      let prevYear = year;
      let prevMonth = month - 1;
      if (prevMonth === 0) {
        prevMonth = 12;
        prevYear = year - 1;
      }
      const pYearStr = String(prevYear).padStart(4, '0');
      const pMonthStr = String(prevMonth).padStart(2, '0');
      const curMonthStr = String(month).padStart(2, '0');
      return {
        start: `${pYearStr}-${pMonthStr}-16`,
        end: `${yearStr}-${curMonthStr}-15`,
        schemeLabel: '16–15 (Tengah Bulan)',
        badgeText: `16/${pMonthStr} – 15/${curMonthStr} (16–15)`
      };
    } else {
      // MONTH_END (01 - akhir bulan)
      const lastDay = new Date(year, month, 0).getDate();
      const curMonthStr = String(month).padStart(2, '0');
      const lastDayStr = String(lastDay).padStart(2, '0');
      return {
        start: `${yearStr}-${curMonthStr}-01`,
        end: `${yearStr}-${curMonthStr}-${lastDayStr}`,
        schemeLabel: '1–31 (Akhir Bulan)',
        badgeText: `01/${curMonthStr} – ${lastDayStr}/${curMonthStr} (1–31)`
      };
    }
  }

  function syncCutoffFromMonth() {
    const monthVal = periodMonthInput?.value;
    if (!monthVal) return;
    const scheme = getCutoffScheme();
    const dates = calculateCutoffDates(monthVal, scheme);
    if (dates) {
      if (periodStartInput) periodStartInput.value = dates.start;
      if (periodEndInput) periodEndInput.value = dates.end;
      if (cutoffBadge) {
        cutoffBadge.textContent = 'Cutoff: ' + dates.badgeText;
        cutoffBadge.title = `Skema Cutoff: ${dates.schemeLabel}`;
      }
      const cutoffText = document.getElementById('gmiCutoffText');
      if (cutoffText) {
        cutoffText.textContent = `${dates.start} s.d. ${dates.end}`;
      }
    }
  }

  periodMonthInput?.addEventListener('change', syncCutoffFromMonth);
  periodStartInput?.addEventListener('change', () => {
    if (periodStartInput.value && periodMonthInput && !periodMonthInput.value) {
      periodMonthInput.value = periodStartInput.value.slice(0, 7);
    }
  });

  // ── Column Visibility Management (Manage Column Button) ──
  const COLUMN_DEFS = [
    { id: 'employee', label: 'Employee', default: true },
    { id: 'position', label: 'Jabatan', default: true },
    { id: 'salary', label: 'Salary', default: true },
    { id: 'assignment', label: 'Assignment', default: true },
    { id: 'attendance', label: 'Attendance', default: true },
    { id: 'overtime', label: 'OT', default: true },
    { id: 'bpjs', label: 'BPJS', default: true },
    { id: 'tax', label: 'Tax', default: true },
    { id: 'bank', label: 'Bank', default: true },
    { id: 'payroll', label: 'Payroll', default: true },
    { id: 'detail', label: 'Detail', default: true }
  ];

  let visibleColumns = (() => {
    try {
      const stored = localStorage.getItem('gmi_matrix_visible_cols');
      if (stored) return JSON.parse(stored);
    } catch {}
    const def = {};
    COLUMN_DEFS.forEach(c => def[c.id] = c.default);
    return def;
  })();

  function applyColumnVisibility() {
    const table = document.getElementById('gmiTable');
    if (!table) return;
    COLUMN_DEFS.forEach(col => {
      const isVisible = visibleColumns[col.id] !== false;
      table.querySelectorAll(`[data-col="${col.id}"]`).forEach(el => {
        el.style.display = isVisible ? '' : 'none';
      });
    });
    try {
      localStorage.setItem('gmi_matrix_visible_cols', JSON.stringify(visibleColumns));
    } catch {}
  }

  function initColumnManager() {
    const btnManage = document.getElementById('btnManageGmiCols');
    const popover = document.getElementById('gmiColPopover');
    const checklist = document.getElementById('gmiColChecklist');
    if (!btnManage || !popover || !checklist) return;

    checklist.innerHTML = '';
    COLUMN_DEFS.forEach(col => {
      const label = document.createElement('label');
      const input = document.createElement('input');
      input.type = 'checkbox';
      input.value = col.id;
      input.checked = visibleColumns[col.id] !== false;
      input.addEventListener('change', () => {
        visibleColumns[col.id] = input.checked;
        applyColumnVisibility();
      });
      const span = document.createElement('span');
      span.textContent = col.label;
      label.append(input, span);
      checklist.append(label);
    });

    btnManage.addEventListener('click', e => {
      e.stopPropagation();
      const isHidden = popover.style.display === 'none' || !popover.style.display;
      popover.style.display = isHidden ? 'block' : 'none';
      btnManage.setAttribute('aria-expanded', String(isHidden));
    });

    document.addEventListener('click', e => {
      if (!popover.contains(e.target) && e.target !== btnManage && !btnManage.contains(e.target)) {
        popover.style.display = 'none';
        btnManage.setAttribute('aria-expanded', 'false');
      }
    });
  }

  initColumnManager();

  // ── Info Modal Handler (Button "!" Penjelasan Status Matrix) ──
  function initMatrixInfoModal() {
    const btnInfo = document.getElementById('btnGmiMatrixInfo');
    const modal = document.getElementById('gmiMatrixInfoModal');
    const btnClose = document.getElementById('btnCloseGmiMatrixInfo');
    const btnCloseFooter = document.getElementById('btnCloseGmiMatrixInfoFooter');
    if (!btnInfo || !modal) return;

    function openModal() {
      modal.classList.add('show');
      modal.setAttribute('aria-hidden', 'false');
      document.body.classList.add('modal-open');
      if (btnClose) btnClose.focus();
    }

    function closeModal() {
      modal.classList.remove('show');
      modal.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('modal-open');
      btnInfo.focus();
    }

    btnInfo.addEventListener('click', openModal);
    btnClose?.addEventListener('click', closeModal);
    btnCloseFooter?.addEventListener('click', closeModal);

    modal.addEventListener('click', e => {
      if (e.target === modal) closeModal();
    });

    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && modal.classList.contains('show')) {
        closeModal();
      }
    });
  }

  initMatrixInfoModal();

  // ── Node Creation Helper ──
  const node = (tag, text, className) => {
    const el = document.createElement(tag);
    if (text !== undefined && text !== null) el.textContent = text;
    if (className) el.className = className;
    return el;
  };

  function show(item) {
    if (!details) return;
    details.replaceChildren(node('h4', `Analisa ${item.name}`));
    details.append(node('p', `Periode ${item.readiness.period_start} – ${item.readiness.period_end}. Diperiksa ${item.readiness.evaluated_at}.`));

    const snapshots = node('section', '', 'gmi-check');
    snapshots.append(node('h4', 'Snapshot Payroll tersimpan'));
    snapshots.append(node('p', 'Hasil existing untuk periode persis ini; bukan hasil kalkulasi GMI baru.'));

    if (!item.snapshots?.length) {
      snapshots.append(node('p', 'Belum ada snapshot yang cocok untuk periode dan jenis run ini.'));
    }
    for (const snapshot of item.snapshots || []) {
      const money = value => value === null ? '—' : new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR' }).format(value);
      const box = node('details', '');
      box.append(node('summary', `Payroll #${snapshot.id} · ${snapshot.status} · ${snapshot.period}`));
      box.append(node('p', `Gross tersimpan: ${money(snapshot.gross_salary)} · Net tersimpan: ${money(snapshot.total_gaji)}`));
      box.append(node('p', `Sumber: ${snapshot.official_calculation_source || 'Tidak tercatat'} · Versi engine: ${snapshot.engine_version || 'Tidak tercatat'}`));
      snapshots.append(box);
    }
    details.append(snapshots);

    for (const check of item.readiness.checks) {
      const box = node('div', '', 'gmi-check');
      box.append(node('strong', `${check.status} · ${check.message}`));
      if (!view || view?.value === 'detailed') {
        box.append(node('p', `Penanggung jawab: ${check.owner} · Tahap: ${check.stages.join(', ')}`));
        const trace = node('details', '');
        trace.append(node('summary', 'Technical trace'), node('p', `Reason: ${check.reason_code}; policy: ${check.policy_ids.join(', ') || '—'}; source revision: ${item.readiness.source_revision}`));
        box.append(trace);
      }
      if (check.resolution_url) {
        const url = new URL(check.resolution_url, location.origin);
        if (url.origin === location.origin) {
          if (['timesheet', 'overtime', 'assignment'].includes(check.owner)) {
            if (form.elements.site_id.value) url.searchParams.set('site_id', form.elements.site_id.value);
            url.searchParams.set('employee_id', String(item.employee_id));
            url.searchParams.set('period_start', item.readiness.period_start);
            url.searchParams.set('period_end', item.readiness.period_end);
          }
          if (check.owner === 'assignment') {
            url.searchParams.set('tab', 'list');
            url.searchParams.set('date_mode', 'range');
          }
          const a = node('a', 'Buka workspace referensi');
          a.href = url.href;
          box.append(a);
        }
      }
      details.append(box);
    }
    details.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function render() {
    if (!rows) return;
    rows.replaceChildren();
    if (details) details.replaceChildren();

    const visible = items.filter(item => !status?.value || item.readiness.status === status.value);

    for (const item of visible) {
      const tr = document.createElement('tr');

      // 1. Employee
      const tdEmp = node('td', '');
      tdEmp.setAttribute('data-col', 'employee');
      const empName = node('strong', item.name, 'gmi-emp-name');
      empName.style.display = 'block';
      const empMeta = node('span', item.nik ? `${item.nik} (#${item.employee_id})` : `#${item.employee_id}`, 'gmi-emp-meta');
      empMeta.style.fontSize = '11px';
      empMeta.style.color = 'var(--muted)';
      tdEmp.append(empName, empMeta);
      tr.append(tdEmp);

      // 2. Position
      const tdPos = node('td', item.position_name || '—', 'gmi-position-cell');
      tdPos.setAttribute('data-col', 'position');
      tdPos.style.fontSize = '12px';
      tr.append(tdPos);

      // 3–10. 8 Parameter Checks
      const checks = Object.fromEntries(item.readiness.checks.map(c => [c.key, c]));
      const keys = ['compensation', 'assignment', 'attendance', 'overtime', 'bpjs', 'tax', 'bank', 'payroll'];
      for (const key of keys) {
        const value = key === 'payroll' ? item.readiness.status : (checks[key]?.status || 'BLOCKED');
        const td = node('td', '');
        td.setAttribute('data-col', key);
        const badge = node('span', value, 'gmi-badge');
        badge.dataset.status = value;
        td.append(badge);
        tr.append(td);
      }

      // 11. Detail Action
      const tdAction = document.createElement('td');
      tdAction.setAttribute('data-col', 'detail');
      tdAction.style.textAlign = 'center';
      const button = node('button', 'Lihat', 'btn secondary sm');
      button.type = 'button';
      button.style.padding = '4px 10px';
      button.style.fontSize = '11.5px';
      button.addEventListener('click', () => show(item));
      tdAction.append(button);
      tr.append(tdAction);

      rows.append(tr);
    }

    if (!visible.length) {
      const tr = document.createElement('tr');
      const td = node('td', 'Tidak ada hasil yang cocok pada halaman/filter ini.');
      td.colSpan = 11;
      td.style.textAlign = 'center';
      td.style.padding = '24px';
      td.style.color = 'var(--muted)';
      tr.append(td);
      rows.append(tr);
    }

    if (tableCounter) {
      tableCounter.textContent = `Menampilkan ${visible.length} personil pada audit matrix (Halaman ${currentPage}).`;
    }

    applyColumnVisibility();
  }

  async function load(cursor = 0, isNav = false) {
    if (!isNav) {
      cursorHistory = [cursor];
      currentPage = 1;
    }
    if (periodMonthInput && !periodMonthInput.value && !periodStartInput?.value) {
      if (message) message.textContent = 'Pilih periode (bulan/tahun) terlebih dahulu.';
      return;
    }
    if (!periodStartInput?.value || !periodEndInput?.value) {
      syncCutoffFromMonth();
    }

    controller?.abort();
    controller = new AbortController();
    const id = ++requestId;
    items = [];
    render();
    if (next) next.disabled = true;
    if (prev) prev.disabled = true;
    if (message) message.textContent = 'Memeriksa data presensi & komponen…';
    root.setAttribute('aria-busy', 'true');

    // Ensure site_id is present
    const ws = document.getElementById('payrollWorkspace');
    if (!form.elements.site_id.value && ws?.dataset.siteId) {
      form.elements.site_id.value = ws.dataset.siteId;
    }

    const query = new URLSearchParams(new FormData(form));
    query.set('limit', '10');
    query.set('after', String(cursor));
    const searchVal = document.getElementById('gmiSearch')?.value?.trim();
    if (searchVal) {
      query.set('search', searchVal);
    } else {
      query.delete('search');
    }

    const current = new URL(location.href);
    for (const [key, value] of query) {
      if (key !== 'site_id') current.searchParams.set(`gmi_${key}`, value);
    }
    history.replaceState(null, '', current);

    try {
      const response = await fetch(`/api/payroll/readiness/matrix?${query}`, {
        signal: controller.signal,
        cache: 'no-store'
      });
      const body = await response.json();
      if (!response.ok || !body.ok) {
        throw new Error(body.message || body.reason || 'Data belum dapat dimuat. Periksa akses dan periode, lalu coba lagi.');
      }
      if (id !== requestId) return;
      items = body.data.items || [];
      nextAfter = body.data.next_after;
      if (next) next.disabled = nextAfter === null;
      if (prev) prev.disabled = currentPage <= 1;
      if (pageIndicator) pageIndicator.textContent = `Halaman ${currentPage}`;
      if (message) {
        message.textContent = `${items.length} Personil diperiksa pada halaman ${currentPage}. Hasil audit upstream siap ditinjau.`;
      }
      render();
    } catch (error) {
      if (id === requestId && error.name !== 'AbortError') {
        if (message) message.textContent = 'Data belum dapat dimuat. Periksa akses dan periode, lalu coba lagi.';
      }
    } finally {
      if (id === requestId) root.removeAttribute('aria-busy');
    }
  }

  let searchTimer;
  function debounceLoad(ms = 350) {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => load(0), ms);
  }

  // Auto-trigger load when filters change
  periodMonthInput?.addEventListener('change', () => {
    syncCutoffFromMonth();
    load(0);
  });
  periodStartInput?.addEventListener('change', () => {
    if (periodStartInput.value && periodMonthInput && !periodMonthInput.value) {
      periodMonthInput.value = periodStartInput.value.slice(0, 7);
    }
    const cutoffText = document.getElementById('gmiCutoffText');
    if (cutoffText && periodStartInput.value && periodEndInput?.value) {
      cutoffText.textContent = `${periodStartInput.value} s.d. ${periodEndInput.value}`;
    }
    load(0);
  });
  periodEndInput?.addEventListener('change', () => load(0));

  const searchInput = document.getElementById('gmiSearch');
  searchInput?.addEventListener('input', () => debounceLoad(350));
  searchInput?.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      e.preventDefault();
      load(0);
    }
  });

  const positionSelect = document.getElementById('gmiPositionId');
  positionSelect?.addEventListener('change', () => load(0));

  const runTypeSelect = document.getElementById('gmiRunType');
  runTypeSelect?.addEventListener('change', () => load(0));

  status?.addEventListener('change', render);
  view?.addEventListener('change', render);

  form.addEventListener('submit', event => {
    event.preventDefault();
    load(0);
  });

  document.getElementById('gmiRetry')?.addEventListener('click', () => load(0));
  next?.addEventListener('click', () => {
    if (nextAfter !== null) {
      cursorHistory.push(nextAfter);
      currentPage += 1;
      load(nextAfter, true);
    }
  });

  prev?.addEventListener('click', () => {
    if (currentPage > 1) {
      cursorHistory.pop();
      currentPage -= 1;
      const prevCursor = cursorHistory[cursorHistory.length - 1] || 0;
      load(prevCursor, true);
    }
  });

  // Restore saved query params if any
  const saved = new URLSearchParams(location.search);
  for (const field of form.elements) {
    if (field.name && field.name !== 'site_id' && saved.has(`gmi_${field.name}`)) {
      field.value = saved.get(`gmi_${field.name}`);
    }
  }
  if (searchInput && saved.has('gmi_search')) {
    searchInput.value = saved.get('gmi_search');
  }

  // Initialize Month Picker and Cutoff Dates
  const hasSavedDates = saved.has('gmi_period_start') && saved.has('gmi_period_end');
  if (!periodMonthInput.value) {
    if (periodStartInput.value) {
      periodMonthInput.value = periodStartInput.value.slice(0, 7);
    } else {
      const defaultPeriod = new URLSearchParams(location.search).get('period')
        || document.getElementById('pdContextPeriod')?.value
        || new Date().toISOString().slice(0, 7);
      periodMonthInput.value = defaultPeriod;
    }
  }
  if (!hasSavedDates) {
    syncCutoffFromMonth();
  } else {
    const scheme = getCutoffScheme();
    const dates = calculateCutoffDates(periodMonthInput.value, scheme);
    if (dates && cutoffBadge) {
      cutoffBadge.textContent = 'Cutoff: ' + dates.badgeText;
      cutoffBadge.title = `Skema Cutoff: ${dates.schemeLabel}`;
    }
    const cutoffText = document.getElementById('gmiCutoffText');
    if (cutoffText && periodStartInput.value && periodEndInput.value) {
      cutoffText.textContent = `${periodStartInput.value} s.d. ${periodEndInput.value}`;
    }
  }

  // Auto-load if period is present
  if ((form.elements.period_start?.value && form.elements.period_end?.value) || periodMonthInput?.value) {
    load(0);
  }
})();
