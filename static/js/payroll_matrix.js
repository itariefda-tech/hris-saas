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
      tab.classList.toggle('primary',selected);
      tab.classList.toggle('active',selected);
      const panel = document.getElementById(tab.dataset.gmiTab);
      panel.setAttribute('role','tabpanel');
      panel.setAttribute('aria-labelledby',tab.id);
      panel.hidden = !selected;
    }
    const url = new URL(location.href); url.searchParams.set('payroll_tab',id);
    history.replaceState(null,'',url);
  }
  if (tabs.length) {
    document.getElementById('gmiTabs').hidden=false;
    for (const [index,tab] of tabs.entries()) {
      tab.addEventListener('click', () => selectTab(tab.dataset.gmiTab));
      tab.addEventListener('keydown', event => {
        let target;
        if (event.key==='ArrowRight') target=(index+1)%tabs.length;
        if (event.key==='ArrowLeft') target=(index+tabs.length-1)%tabs.length;
        if (event.key==='Home') target=0;
        if (event.key==='End') target=tabs.length-1;
        if (target!==undefined) {event.preventDefault();tabs[target].click();tabs[target].focus();}
      });
    }
    const requested = new URLSearchParams(location.search).get('payroll_tab');
    const defaultTab = tabs.some(t=>t.dataset.gmiTab==='gmiDesign') ? 'gmiDesign' : (tabs[0]?.dataset?.gmiTab || 'gmiDesign');
    selectTab(tabs.some(t=>t.dataset.gmiTab===requested) ? requested : defaultTab);
    for (const button of document.querySelectorAll('[data-payroll-open-tab]')) {
      button.addEventListener('click', () => {
        const tab = tabs.find(t => t.dataset.gmiTab === button.dataset.payrollOpenTab);
        if (tab) {selectTab(tab.dataset.gmiTab);tab.focus();}
        const guideModal = document.getElementById('payrollWorkflowGuideModal');
        if (guideModal && guideModal.classList.contains('show')) {
          guideModal.classList.remove('show');
          guideModal.setAttribute('aria-hidden', 'true');
        }
      });
    }
  }
  const form = document.getElementById('gmiFilter');
  const rows = document.getElementById('gmiRows');
  const details = document.getElementById('gmiDetails');
  const message = document.getElementById('gmiMessage');
  const next = document.getElementById('gmiNext');
  const view = document.getElementById('gmiView');
  const status = document.getElementById('gmiStatus');
  let items = [], nextAfter = null, requestId = 0, controller;
  const node = (tag, text, className) => {
    const el = document.createElement(tag); el.textContent = text;
    if (className) el.className = className;
    return el;
  };
  function show(item) {
    details.replaceChildren(node('h4', `Sumber ${item.name}`));
    details.append(node('p', `Periode ${item.readiness.period_start} – ${item.readiness.period_end}. Diperiksa ${item.readiness.evaluated_at}.`));
    const snapshots = node('section', '', 'gmi-check');
    snapshots.append(node('h4', 'Snapshot Payroll tersimpan'));
    snapshots.append(node('p', 'Hasil existing untuk periode persis ini; bukan hasil kalkulasi GMI baru.'));
    if (!item.snapshots?.length) snapshots.append(node('p', 'Belum ada snapshot yang cocok untuk periode dan jenis run ini.'));
    for (const snapshot of item.snapshots || []) {
      const money = value => value === null ? '—' : new Intl.NumberFormat('id-ID', {style:'currency',currency:'IDR'}).format(value);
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
      if (view.value === 'detailed') {
        box.append(node('p', `Penanggung jawab: ${check.owner} · Tahap: ${check.stages.join(', ')}`));
        const trace = node('details', '');
        trace.append(node('summary', 'Technical trace'), node('p', `Reason: ${check.reason_code}; policy: ${check.policy_ids.join(', ') || '—'}; source revision: ${item.readiness.source_revision}`));
        box.append(trace);
      }
      if (check.resolution_url) {
        const url = new URL(check.resolution_url, location.origin);
        if (url.origin === location.origin) {
          if (['timesheet','overtime','assignment'].includes(check.owner)) {
            if (form.elements.site_id.value) url.searchParams.set('site_id', form.elements.site_id.value);
            url.searchParams.set('employee_id',String(item.employee_id));
            url.searchParams.set('period_start',item.readiness.period_start);
            url.searchParams.set('period_end',item.readiness.period_end);
          }
          if (check.owner==='assignment') {url.searchParams.set('tab','list');url.searchParams.set('date_mode','range');}
          const a = node('a', 'Buka workspace sumber'); a.href = url.href;
          box.append(a);
        }
      }
      details.append(box);
    }
  }
  function render() {
    rows.replaceChildren(); details.replaceChildren();
    const visible = items.filter(item => !status.value || item.readiness.status === status.value);
    for (const item of visible) {
      const tr = document.createElement('tr'); tr.append(node('td', `${item.name} (#${item.employee_id})`));
      const checks = Object.fromEntries(item.readiness.checks.map(c => [c.key, c]));
      for (const key of ['compensation','assignment','attendance','overtime','bpjs','tax','bank','payroll']) {
        const value = key === 'payroll' ? item.readiness.status : checks[key]?.status || 'BLOCKED';
        const td = node('td', ''); const badge = node('span', value, 'gmi-badge'); badge.dataset.status = value; td.append(badge); tr.append(td);
      }
      const td = document.createElement('td'); const button = node('button', 'Lihat sumber', 'btn secondary');
      button.type = 'button'; button.addEventListener('click', () => show(item)); td.append(button); tr.append(td); rows.append(tr);
    }
    if (!visible.length) { const tr = document.createElement('tr'), td = node('td', 'Tidak ada hasil pada halaman/filter ini.'); td.colSpan=10; tr.append(td); rows.append(tr); }
  }
  async function load(cursor=0) {
    if (!form.reportValidity()) return;
    controller?.abort(); controller = new AbortController(); const id = ++requestId;
    items=[]; render(); next.disabled=true; message.textContent='Memeriksa sumber…'; root.setAttribute('aria-busy','true');
    const query = new URLSearchParams(new FormData(form)); query.set('after', String(cursor));
    const current = new URL(location.href);
    for (const [key,value] of query) current.searchParams.set(`gmi_${key}`,value);
    history.replaceState(null,'',current);
    try {
      const response = await fetch(`/api/payroll/readiness/matrix?${query}`, {signal:controller.signal, cache:'no-store'});
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error('Sumber belum dapat dimuat. Periksa akses dan periode, lalu coba lagi.');
      if (id !== requestId) return;
      items=body.data.items; nextAfter=body.data.next_after; next.disabled=nextAfter === null;
      message.textContent=`${items.length} Employee pada halaman ini. Diagnostik saja; belum mengizinkan kalkulasi GMI.`; render();
    } catch(error) { if (id === requestId && error.name !== 'AbortError') message.textContent='Sumber belum dapat dimuat. Periksa akses dan periode, lalu coba lagi.'; }
    finally { if (id === requestId) root.removeAttribute('aria-busy'); }
  }
  form.addEventListener('submit', event => {event.preventDefault();load(0);});
  form.addEventListener('input', () => {controller?.abort();++requestId;items=[];render();next.disabled=true;root.removeAttribute('aria-busy');message.textContent='Filter berubah. Periksa ulang sumber.';});
  document.getElementById('gmiRetry').addEventListener('click', () => load(0));
  next.addEventListener('click', () => load(nextAfter));
  status.addEventListener('change',render);view.addEventListener('change',render);
  const saved = new URLSearchParams(location.search);
  for (const field of form.elements) {
    if (field.name && field.name !== 'site_id' && saved.has(`gmi_${field.name}`)) field.value=saved.get(`gmi_${field.name}`);
  }
  if (form.elements.period_start.value && form.elements.period_end.value && form.checkValidity()) load(0);
})();
