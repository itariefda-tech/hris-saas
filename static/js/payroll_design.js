(() => {
  const root = document.getElementById('gmiDesign');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = 'true';
  const form = root.querySelector('#pdForm');
  const message = root.querySelector('#pdMessage');
  const results = root.querySelector('#pdResults');
  const tabs = [...root.querySelectorAll('[data-pd-tab]')];
  const methods = {MONTHLY_PRORATA: 'Bulanan · prorata employment', PAYABLE_DAY: 'Rate × hari dibayar', PAYABLE_SHIFT: 'Rate × shift dibayar', AMOUNT: 'Amount contoh sekali bayar'};
  const clone = value => JSON.parse(JSON.stringify(value));
  let contract, current, requestId = 0, controller;
  const element = (tag, text) => {const node = document.createElement(tag); node.textContent = text; return node;};
  const number = value => new Intl.NumberFormat('id-ID', {maximumFractionDigits: 0}).format(value);
  const preciseNumber = value => new Intl.NumberFormat('id-ID', {maximumFractionDigits: 4}).format(value);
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
      let target;
      if (event.key === 'ArrowRight') target = (index + 1) % tabs.length;
      if (event.key === 'ArrowLeft') target = (index + tabs.length - 1) % tabs.length;
      if (event.key === 'Home') target = 0;
      if (event.key === 'End') target = tabs.length - 1;
      if (target !== undefined) {event.preventDefault(); tabs[target].click(); tabs[target].focus();}
    });
  });
  function invalidate() {
    ++requestId; if (controller) controller.abort();
    root.querySelector('#pdCalculate').disabled = false;
    results.replaceChildren(element('p', 'Konfigurasi berubah; hitung ulang contoh untuk melihat hasil terbaru.'));
  }
  function render(value) {
    current = clone(value);
    for (const [key, val] of Object.entries(current)) {
      const field = form.elements.namedItem(key);
      if (field) field.value = key === 'holidays' ? val.join('\n') : val;
    }
    const earningRows = root.querySelector('#pdEarningRows'); earningRows.replaceChildren();
    for (const row of current.components) {
      const definition = contract.components.find(c => c.code === row.code);
      if (!definition) throw new Error('Draf browser tidak sesuai kamus komponen.');
      const tr = document.createElement('tr'); tr.dataset.code = row.code;
      tr.append(element('td', definition.name));
      const input = document.createElement('input'); input.type = 'number'; input.min = '0'; input.max = '1000000000000'; input.step = '0.0001'; input.value = row.value; input.required = true;
      input.setAttribute('aria-label', `Nilai ${definition.name}`); input.dataset.value = 'true';
      const amount = document.createElement('td'); amount.append(input); tr.append(amount);
      const select = document.createElement('select'); select.dataset.method = 'true'; select.setAttribute('aria-label', `Metode ${definition.name}`);
      const allowed = ['ACTUAL_OT', 'THR', 'MEDICAL', 'OTHER', 'BACKPAY_CANDIDATE'].includes(row.code) ? ['AMOUNT'] : contract.methods;
      allowed.forEach(method => {const option = element('option', methods[method]); option.value = method; select.append(option);});
      select.value = row.method;
      if (row.code === 'BASE') {select.value = current.wage_basis === 'DAILY' ? 'PAYABLE_DAY' : 'MONTHLY_PRORATA'; select.disabled = true;}
      const methodCell = document.createElement('td'); methodCell.append(select); tr.append(methodCell, element('td', definition.locator)); earningRows.append(tr);
    }
    const otherRows = root.querySelector('#pdOtherRows'); otherRows.replaceChildren();
    contract.components.filter(c => c.category !== 'EARNING').forEach(c => {
      const tr = document.createElement('tr'); tr.append(element('td', c.name), element('td', c.category), element('td', c.locator)); otherRows.append(tr);
    });
    root.querySelector('#pdComponentCount').textContent = String(contract.components.length);
    invalidate();
  }
  function read() {
    const value = clone(current);
    Object.keys(value).forEach(key => {const field = form.elements.namedItem(key); if (field) value[key] = field.value;});
    value.holidays = form.elements.holidays.value.split(/[,\n]/).map(v => v.trim()).filter(Boolean);
    value.components = [...root.querySelectorAll('#pdEarningRows tr')].map(row => ({code: row.dataset.code, value: row.querySelector('[data-value]').value, method: row.querySelector('[data-method]').value}));
    return value;
  }
  async function load() {
    form.hidden = true; message.textContent = 'Memuat rancangan contoh…';
    if (!document.getElementById('payrollWorkspace').dataset.siteId) {
      message.textContent = 'Pilih satu Project pada filter di atas untuk membuka rancangan dan simulasi.';
      return;
    }
    try {
      const response = await fetch(root.dataset.endpoint, {headers: {Accept: 'application/json'}});
      const payload = await response.json(); if (!response.ok || !payload.ok) throw new Error('Rancangan tidak dapat dimuat. Periksa akses, lalu coba lagi.');
      contract = payload.data;
      let saved;
      try {saved = JSON.parse(localStorage.getItem(root.dataset.storageKey) || 'null');} catch (_) {message.textContent = 'Penyimpanan browser belum tersedia; contoh tetap bisa digunakan.';}
      let valid = saved && saved.version === contract.version && saved.site_id === contract.project.site_id && saved.draft?.preset === contract.project.preset;
      try {render(valid ? saved.draft : contract.draft);} catch (_) {valid = false; render(contract.draft);}
      root.querySelector('#pdProjectContext').textContent = `${contract.project.name} · ${contract.project.preset === 'HEAD_OFFICE' ? 'Head Office' : 'Outsourcing'}`;
      form.hidden = false; tab('pdConfig'); message.textContent = valid ? 'Draf dari browser dimuat. Hitung ulang untuk melihat hasil.' : 'Contoh siap. Data kehadiran nyata tidak diperlukan untuk mencoba rancangan.';
    } catch (error) {message.textContent = error.message; results.replaceChildren();}
  }
  function show(data) {
    results.replaceChildren();
    data.calendars.forEach(result => {
      const panel = document.createElement('article'); panel.className = 'pd-result'; panel.dataset.scheme = result.scheme;
      panel.append(element('h4', result.scheme === 'CUTOFF_16_15' ? 'Skema 16–15' : 'Skema 1–akhir bulan'));
      panel.append(element('p', `${result.period_start} → ${result.period_end} · ${result.eligible_days}/${result.period_days} hari employment contoh`));
      panel.append(element('p', `Payday rencana ${result.planned_payday} (jadwal ${result.scheduled_payday})`));
      const dl = document.createElement('dl');
      [['Earning cash contoh', result.cash_gross], ['Potongan unpaid contoh', result.unpaid_deduction], ['Seluruh potongan contoh', result.known_deductions], ['Alokasi pembayaran sebelumnya', result.prior_payment_allocations], ['Saldo contoh sebelum pajak/BPJS', result.cash_before_statutory]].forEach(([label, value]) => dl.append(element('dt', label), element('dd', `Rp${number(value)}`)));
      panel.append(dl, element('p', 'PPh21 / BPJS / net final: belum dikonfigurasi.'));
      const wrap = document.createElement('div'); wrap.className = 'pd-table-wrap'; wrap.tabIndex = 0;
      const table = document.createElement('table'); const head = document.createElement('thead'); const header = document.createElement('tr');
      ['Komponen', 'Metode', 'Nilai × faktor', 'Amount contoh'].forEach(v => header.append(element('th', v))); head.append(header); table.append(head);
      const body = document.createElement('tbody'); result.components.forEach(line => {
        const row = document.createElement('tr'); row.dataset.code = line.code;
        const factor = line.method === 'MONTHLY_PRORATA' ? `${result.eligible_days}/${result.period_days}` : preciseNumber(line.factor);
        const name = contract.components.find(component => component.code === line.code)?.name || line.code;
        row.append(element('td', name), element('td', methods[line.method]), element('td', `Rp${preciseNumber(line.rate)} × ${factor}`), element('td', `Rp${number(line.amount)}`)); body.append(row);
      });
      table.append(body); wrap.append(table); panel.append(element('p', 'Geser tabel untuk melihat seluruh rincian.'), wrap); results.append(panel);
    });
    tab('pdResult');
  }
  form.addEventListener('input', invalidate);
  form.addEventListener('invalid', event => {
    const panel = event.target.closest('[role="tabpanel"]');
    if (panel) tab(panel.id);
  }, true);
  form.elements.wage_basis.addEventListener('change', () => {const row = root.querySelector('#pdEarningRows tr[data-code="BASE"] [data-method]'); if (row) row.value = form.elements.wage_basis.value === 'DAILY' ? 'PAYABLE_DAY' : 'MONTHLY_PRORATA';});
  form.addEventListener('submit', async event => {
    event.preventDefault(); if (!contract) return;
    const id = ++requestId; if (controller) controller.abort(); controller = new AbortController();
    root.querySelector('#pdCalculate').disabled = true; results.replaceChildren(); message.textContent = 'Menghitung contoh dua skema…';
    try {
      const response = await fetch(root.dataset.endpoint, {method: 'POST', signal: controller.signal, headers: {'Content-Type': 'application/json', 'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || ''}, body: JSON.stringify(read())});
      const payload = await response.json(); if (id !== requestId) return;
      if (!response.ok || !payload.ok) throw new Error(payload.reason || 'Contoh gagal dihitung.');
      if (payload.data.project?.site_id !== contract.project.site_id) throw new Error('Konteks Project berubah. Muat ulang rancangan.');
      if (payload.data.mode !== 'DRAFT_SYNTHETIC' || payload.data.production_authorized !== false) throw new Error('Hasil bukan simulasi draft yang sesuai.');
      show(payload.data); message.textContent = 'Dua skema selesai dihitung sebagai simulasi; hasil belum menjadi payroll resmi.';
    } catch (error) {if (error.name !== 'AbortError' && id === requestId) message.textContent = `${error.message} Sesuaikan contoh atau coba lagi.`;}
    finally {if (id === requestId) root.querySelector('#pdCalculate').disabled = false;}
  });
  root.querySelector('#pdSave').addEventListener('click', () => {
    if (!contract || !form.reportValidity()) return;
    try {localStorage.setItem(root.dataset.storageKey, JSON.stringify({version: contract.version, site_id: contract.project.site_id, draft: read()})); message.textContent = 'Draf tersimpan di browser ini untuk akun, tenant dan Project terpilih. Dapat dimuat kembali setelah reload.';} catch (_) {message.textContent = 'Browser tidak dapat menyimpan draf. Contoh tetap dapat dihitung.';}
  });
  root.querySelector('#pdReset').addEventListener('click', () => {if (contract) {render(contract.draft); tab('pdConfig'); message.textContent = 'Form kembali ke contoh awal Project terpilih. Simpan jika ingin memperbarui draf browser.';}});
  root.querySelector('#pdRetry').addEventListener('click', () => {invalidate(); load();});
  tab('pdConfig'); load();
})();
