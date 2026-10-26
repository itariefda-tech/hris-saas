(() => {
  const root = document.getElementById('gmiDesign');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = 'true';
  const form = root.querySelector('#pdForm'), message = root.querySelector('#pdMessage');
  const results = root.querySelector('#pdResults'), rows = root.querySelector('#pdEarningRows');
  const tabs = [...root.querySelectorAll('[data-pd-tab]')];
  let contract, rate, requestId = 0, controller;
  const element = (tag, text) => {const node = document.createElement(tag); node.textContent = text; return node;};
  function savedSetup() {
    try {
      const saved = JSON.parse(localStorage.getItem(root.dataset.storageKey) || 'null');
      return saved?.version === contract?.version && saved.site_id === contract.project.site_id && saved.draft?.source_fingerprint === contract.source.fingerprint ? saved : null;
    } catch (_) {return null;}
  }
  function tab(id) {
    tabs.forEach(button => {
      const selected = button.dataset.pdTab === id;
      button.setAttribute('aria-selected', String(selected)); button.tabIndex = selected ? 0 : -1;
      button.classList.toggle('primary', selected); button.classList.toggle('secondary', !selected);
      document.getElementById(button.dataset.pdTab).hidden = !selected;
    });
  }
  tabs.forEach((button, index) => {
    button.addEventListener('click', () => tab(button.dataset.pdTab));
    button.addEventListener('keydown', event => {
      const target = event.key === 'ArrowRight' ? (index + 1) % tabs.length : event.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length : event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : undefined;
      if (target !== undefined) {event.preventDefault(); tabs[target].click(); tabs[target].focus();}
    });
  });
  function invalidate() {
    ++requestId; controller?.abort();
    root.querySelector('#pdCalculate').disabled = !rate;
    results.replaceChildren(element('p', 'Konfigurasi berubah. Periksa ulang setup.'));
  }
  function renderRate(saved) {
    rate = contract.rates.find(row => row.key === form.elements.rate_key.value);
    if (!saved && rate) saved = savedSetup()?.drafts?.[form.elements.period.value + ':' + rate.key]?.components;
    saved = Array.isArray(saved) ? saved.filter(row => row && typeof row.code === 'string' && typeof row.value === 'string') : [];
    rows.replaceChildren();
    root.querySelector('#pdScheduledDays').textContent = rate?.scheduled_days || '—';
    ['#pdCalculate', '#pdSave', '#pdReset'].forEach(id => {root.querySelector(id).disabled = !rate;});
    if (!rate) {
      const tr = document.createElement('tr'), td = element('td', 'Pilih periode dan jabatan untuk memuat tarif.');
      td.colSpan = 4; tr.append(td); rows.append(tr); invalidate(); return;
    }
    for (const component of rate.components) {
      const tr = document.createElement('tr'); tr.dataset.code = component.code;
      const input = document.createElement('input'); input.type = 'number'; input.min = '0'; input.max = '1000000000000'; input.step = '0.0001'; input.required = true;
      input.value = saved?.find(row => row.code === component.code)?.value ?? component.value ?? '';
      input.dataset.value = 'true'; input.setAttribute('aria-label', 'Nilai ' + component.name);
      const td = document.createElement('td'); td.append(input);
      tr.append(element('td', component.name), td, element('td', component.value === null ? 'Belum diisi pada sumber tarif' : new Intl.NumberFormat('id-ID', {maximumFractionDigits: 4}).format(component.value)), element('td', component.locator)); rows.append(tr);
    }
    invalidate();
  }
  function positions() {
    const select = form.elements.rate_key, month = Number(form.elements.period.value.slice(5));
    select.replaceChildren(element('option', month ? 'Pilih jabatan' : 'Pilih periode terlebih dahulu')); select.firstChild.value = '';
    contract.rates.filter(row => row.month === month).forEach(row => {const option = element('option', row.position); option.value = row.key; select.append(option);});
    select.disabled = !month; renderRate();
  }
  function read() {
    return {period: form.elements.period.value, rate_key: form.elements.rate_key.value,
      source_fingerprint: contract.source.fingerprint,
      components: [...rows.querySelectorAll('tr[data-code]')].map(row => ({code: row.dataset.code, value: row.querySelector('input').value}))};
  }
  async function load() {
    const id = ++requestId; controller?.abort(); controller = new AbortController();
    const signal = controller.signal;
    contract = undefined; rate = undefined; form.hidden = true; root.querySelector('#pdTabs').hidden = true;
    results.replaceChildren(); root.querySelector('#pdResult').hidden = true;
    message.setAttribute('role', 'status'); message.textContent = 'Memuat Setup Payroll…';
    if (!document.getElementById('payrollWorkspace').dataset.siteId) {message.textContent = 'Pilih satu Project pada filter di atas untuk membuka Setup Payroll.'; return;}
    try {
      const response = await fetch(root.dataset.endpoint, {signal, headers: {Accept: 'application/json'}});
      const payload = await response.json(); if (id !== requestId) return;
      if (!response.ok || !payload.ok) {message.setAttribute('role', 'alert'); throw new Error(payload.reason || 'Setup tidak dapat dimuat. Periksa akses, lalu coba lagi.');}
      contract = payload.data;
      root.querySelector('#pdProjectContext').textContent = contract.project.name + ' · ' + contract.source.source_project;
      root.querySelector('#pdSourceNotes').textContent = contract.source.source_notes.join(' ');
      form.reset(); positions();
      const saved = savedSetup();
      const valid = saved?.version === contract.version && saved.site_id === contract.project.site_id && saved.draft?.source_fingerprint === contract.source.fingerprint && /^\d{4}-\d{2}$/.test(saved.draft.period) && contract.rates.some(row => row.key === saved.draft.rate_key && row.month === Number(saved.draft.period.slice(5))) && Array.isArray(saved.draft.components);
      if (valid) {form.elements.period.value = saved.draft.period; positions(); form.elements.rate_key.value = saved.draft.rate_key; renderRate(saved.draft.components);}
      form.hidden = false; root.querySelector('#pdTabs').hidden = false; tab('pdConfig');
      message.textContent = valid ? 'Setup lokal untuk Project terpilih dimuat. Periksa ulang setelah perubahan.' : `Sumber khusus ${contract.project.name} tersedia. Pilih periode dan jabatan untuk mulai setup.`;
    } catch (error) {if (error.name !== 'AbortError') {message.textContent = error.message; results.replaceChildren();}}
  }
  form.addEventListener('input', invalidate);
  form.elements.period.addEventListener('change', positions);
  form.elements.rate_key.addEventListener('change', () => renderRate());
  form.addEventListener('invalid', event => {const panel = event.target.closest('[role="tabpanel"]'); if (panel) tab(panel.id);}, true);
  form.addEventListener('submit', async event => {
    event.preventDefault(); if (!contract || !rate) return;
    const id = ++requestId; controller?.abort(); controller = new AbortController();
    root.querySelector('#pdCalculate').disabled = true; results.replaceChildren(); message.textContent = 'Memeriksa kelengkapan setup…';
    try {
      const response = await fetch(root.dataset.endpoint, {method: 'POST', signal: controller.signal, headers: {'Content-Type': 'application/json', 'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || ''}, body: JSON.stringify(read())});
      const payload = await response.json(); if (id !== requestId) return;
      if (!response.ok || !payload.ok) throw new Error(payload.reason || 'Setup gagal diperiksa.');
      const data = payload.data;
      if (data.mode !== 'PROJECT_SETUP' || data.production_authorized !== false || data.project.site_id !== contract.project.site_id) throw new Error('Konteks setup berubah. Muat ulang halaman.');
      results.append(element('h4', 'Konfigurasi setup lengkap'), element('p', data.position + ' · ' + data.period_start + ' → ' + data.period_end + ' · Hari terjadwal ' + data.scheduled_days));
      results.append(element('p', 'Tahap yang masih perlu dilengkapi:'));
      const list = document.createElement('ul'); data.pending.forEach(value => list.append(element('li', value))); results.append(list);
      tab('pdResult'); message.textContent = 'Setup selesai diperiksa. Lengkapi sumber dan persetujuan sebelum payroll run.';
    } catch (error) {if (error.name !== 'AbortError' && id === requestId) message.textContent = error.message + ' Sesuaikan setup atau coba lagi.';}
    finally {if (id === requestId) root.querySelector('#pdCalculate').disabled = !rate;}
  });
  root.querySelector('#pdSave').addEventListener('click', () => {
    if (!contract || !rate || !form.reportValidity()) return;
    try {
      const draft = read(), drafts = savedSetup()?.drafts || {};
      drafts[draft.period + ':' + draft.rate_key] = draft;
      localStorage.setItem(root.dataset.storageKey, JSON.stringify({version: contract.version, site_id: contract.project.site_id, draft, drafts}));
      message.textContent = 'Setup tersimpan di browser untuk akun, tenant, Project, periode dan jabatan ini. Belum menjadi master approved di server.';
    }
    catch (_) {message.textContent = 'Browser tidak dapat menyimpan setup. Coba lagi setelah penyimpanan tersedia.';}
  });
  root.querySelector('#pdReset').addEventListener('click', () => {if (contract && rate) {renderRate([]); tab('pdComponents'); message.textContent = 'Tarif dikembalikan ke sumber tarif. Simpan untuk memperbarui setup browser.';}});
  root.querySelector('#pdRetry').addEventListener('click', load);
  tab('pdConfig'); load();
})();
