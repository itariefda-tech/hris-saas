(() => {
  const root = document.getElementById('gmiReadiness');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = 'true';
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
          if (['timesheet','overtime'].includes(check.owner)) {
            url.searchParams.set('period_start',item.readiness.period_start);
            url.searchParams.set('period_end',item.readiness.period_end);
          }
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
    if (field.name && saved.has(`gmi_${field.name}`)) field.value=saved.get(`gmi_${field.name}`);
  }
  if (form.elements.period_start.value && form.elements.period_end.value && form.checkValidity()) load(0);
})();
