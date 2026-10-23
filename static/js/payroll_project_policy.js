(() => {
  'use strict';
  const root = document.getElementById('gmiDesign');
  if (!root || root.dataset.policyInitialized) return;
  root.dataset.policyInitialized = '1';
  const form = root.querySelector('#pdProjectPolicyForm');
  const status = root.querySelector('#pdPolicyMessage');
  const version = root.querySelector('#pdPolicyVersion');
  const siteId = document.getElementById('payrollWorkspace')?.dataset.siteId;
  if (!siteId) { status.textContent = 'Pilih satu Project pada filter di atas.'; return; }
  form.elements.period.value = root.querySelector('#pdContextPeriod')?.value || form.elements.period.value;
  const policyFields = ['project_schedule_days','project_schedule_status','corp_rate_formula','corp_rate_status',
    'daily_treatment','daily_status','external_overtime_treatment','external_overtime_status','source_reference'];
  const settingsFields = ['pay_date','tax_period','bpjs_period','rounding','absence_method','tax_method',
    'tax_rule_reference','bpjs_rule_reference'];
  const bpjsFields = ['employer_rate_percent','employee_rate_percent','wage_basis','minimum_base',
    'cap_mode','maximum_base','risk_class','rule_reference'];
  let current = null;
  let generation = 0;
  let saving = false;
  let isDirty = false;
  let lastLoadedPeriod = '';

  const url = () => { const value = new URL(root.dataset.policyEndpoint, location.origin); value.searchParams.set('period', form.elements.period.value); return value; };
  const show = (message, error = false) => { status.textContent = message; status.setAttribute('role', error ? 'alert' : 'status'); };
  const bounds = period => {
    const [year, month] = period.split('-').map(Number);
    const first = new Date(Date.UTC(year, month - 1, 1));
    const prior = new Date(Date.UTC(year, month - 2, 16));
    return `${prior.toISOString().slice(0, 10)} — ${first.toISOString().slice(0, 7)}-15`;
  };
  const element = (tag, label, attrs = {}) => {
    const node = document.createElement(tag);
    if (label != null) node.textContent = label;
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  };
  const option = (value, label) => element('option', label, {value});

  function updateKpis(data, periodStr) {
    const kpiPeriod = root.querySelector('#pdKpiPeriod');
    const kpiRange = root.querySelector('#pdKpiRange');
    const kpiStatus = root.querySelector('#pdKpiStatus');
    const kpiStatusHint = root.querySelector('#pdKpiStatusHint');
    if (kpiPeriod) kpiPeriod.textContent = (data?.project?.payroll_cutoff_scheme || 'MONTH_END') === 'MID_MONTH' ? '16–15' : '1–Akhir';
    if (kpiRange) kpiRange.textContent = bounds(periodStr);
    const openPolicy = Object.entries(data?.project_policy || {}).filter(([key,value])=>key.endsWith('_status')&&value==='UNRESOLVED').length;
    const openComponents = (data?.components || []).filter(row=>row.mode==='UNRESOLVED').length;
    const openBpjs = (data?.settings?.bpjs_programs || []).filter(row=>row.status==='OPEN').length;
    if (kpiStatus) kpiStatus.textContent = data?.saved ? `v${data.saved.version_no} · DRAFT` : 'Belum disimpan';
    if (kpiStatusHint) kpiStatusHint.textContent = `${openPolicy} policy · ${openComponents} komponen · ${openBpjs} BPJS terbuka`;
  }

  function renderPrograms(programs) {
    const body = root.querySelector('#pdPolicyBpjsPrograms'); body.replaceChildren();
    programs.forEach(program => {
      const row = element('tr'); row.append(element('td', program.program === 'HEALTH' ? 'Kesehatan' : program.program));
      bpjsFields.forEach(field => {
        const select = field === 'wage_basis' || field === 'cap_mode';
        const input = element(select ? 'select' : 'input', null,
          {class:'input', 'data-policy-program':program.program, 'data-policy-program-field':field,
            'aria-label':`${program.program} ${field}`});
        if (field === 'wage_basis') input.append(option('UNRESOLVED','Open'),option('EMPLOYEE_MEMBERSHIP_WAGE','Upah kepesertaan employee'),option('COMPONENT_RULE','Aturan basis komponen'));
        else if (field === 'cap_mode') input.append(option('UNRESOLVED','Open'),option('NONE','Tanpa cap'),option('AMOUNT','Nominal cap'));
        else if (['employer_rate_percent','employee_rate_percent','minimum_base','maximum_base'].includes(field)) {
          input.type = 'number'; input.min = '0'; input.step = 'any';
          input.max = field.includes('percent') ? '100' : '1000000000000';
        } else { input.type = 'text'; input.maxLength = 500; }
        input.value = program[field];
        const cell = element('td'); cell.append(input); row.append(cell);
      });
      body.append(row);
      const cap = row.querySelector('[data-policy-program-field="cap_mode"]');
      const amount = row.querySelector('[data-policy-program-field="maximum_base"]');
      const update = () => { amount.disabled = cap.value !== 'AMOUNT'; if (amount.disabled) amount.value = ''; };
      cap.addEventListener('change', update); update();
    });
  }
  function readPrograms() {
    return [...root.querySelectorAll('#pdPolicyBpjsPrograms tr')].map(row => ({
      program:row.querySelector('[data-policy-program]').dataset.policyProgram,
      ...Object.fromEntries([...row.querySelectorAll('[data-policy-program-field]')]
        .map(input => [input.dataset.policyProgramField, input.value.trim()]))}));
  }
  function renderComponents(catalogue, saved) {
    const body = root.querySelector('#pdPolicyComponents'); body.replaceChildren();
    catalogue.forEach(item => {
      const prior = saved.find(row => row.code === item.code);
      const fixed = ['ACTUAL_OT','UNPAID_ABSENCE','WORKBOOK_TOTALS'].includes(item.code);
      const statutory = ['bpjs','tax'].includes(item.source);
      const mode = element('select', null, {class:'input','data-policy-component':item.code,'aria-label':`Penggunaan ${item.name}`});
      if (item.code === 'WORKBOOK_TOTALS') mode.append(option('REFERENCE','Referensi saja'));
      else {
        if (!fixed) mode.append(option('UNRESOLVED','Open'));
        mode.append(option('CANONICAL','Sumber diusulkan / canonical'));
        if (!fixed && !statutory) mode.append(option('INACTIVE','Tidak dipakai periode ini'));
      }
      mode.value = prior.mode; mode.disabled = fixed;
      const reference = element('input', null, {class:'input','data-policy-reference':item.code,
        maxlength:'500','aria-label':`Referensi ${item.name}`}); reference.value = prior.reference;
      const row = element('tr');
      row.append(element('td',item.name),element('td',`${item.category} / ${item.source}`));
      const modeCell = element('td'); modeCell.append(mode); row.append(modeCell);
      const refCell = element('td'); refCell.append(reference); row.append(refCell);
      row.append(element('td',item.source_locator)); body.append(row);
    });
  }
  function readComponents() {
    return [...root.querySelectorAll('#pdPolicyComponents [data-policy-component]')].map(mode => ({
      code:mode.dataset.policyComponent, mode:mode.value,
      reference:root.querySelector(`#pdPolicyComponents [data-policy-reference="${mode.dataset.policyComponent}"]`).value.trim()}));
  }
  async function load() {
    const seq = ++generation;
    const period = form.elements.period.value;
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) { form.hidden = true; show('Pilih bulan periode yang valid.', true); return; }
    form.hidden = true;
    show('Memuat policy Project dan periode…');
    try {
      const response = await fetch(url(), {headers:{Accept:'application/json'}, cache:'no-store'});
      const body = await response.json();
      if (!response.ok || !body.ok) {
        const errReason = body.reason || 'Policy tidak dapat dimuat.';
        throw new Error(errReason);
      }
      if (seq !== generation) return;
      current = body.data;
      lastLoadedPeriod = period;
      isDirty = false;
      root.querySelector('#pdPolicyProject').textContent = current.project.name;
      root.querySelector('#pdPolicyEffective').textContent = bounds(period);
      for (const key of policyFields) form.elements[key].value = current.project_policy[key] || '';
      for (const key of settingsFields) form.elements[key].value = current.settings[key] || '';
      renderPrograms(current.settings.bpjs_programs);
      renderComponents(current.component_catalogue, current.components);
      form.elements.reason.value = '';
      form.querySelector('#pdPolicySave').disabled = !current.can_save;
      version.textContent = current.saved ? `Versi v${current.saved.version_no} · DRAFT` : 'Belum tersimpan';
      form.hidden = false;
      updateKpis(current, period);
      show(current.saved ? 'Draft policy tersimpan. Tinjau status dan bukti sebelum merevisi.' : 'Belum ada draft policy untuk periode ini. Isi nilai yang sudah diketahui; sisanya biarkan Open.');
    } catch (error) {
      if (seq === generation) {
        current = null;
        let msg = error.message;
        if (msg.includes('SETUP_STORAGE_UNAVAILABLE') || msg.includes('no such table')) {
          msg = 'Penyimpanan setup policy belum terpasang di database server (migrasi schema diperlukan).';
        } else if (msg.includes('403') || msg.includes('forbidden')) {
          msg = 'Akses ditolak: role Anda tidak memiliki izin untuk mengelola setup policy Project ini.';
        }
        show(`Gagal memuat policy: ${msg}`, true);
      }
    }
  }

  window.addEventListener('payroll-context-period-change',event=>{
    const period=event.detail?.period;if(!period)return;
    if(isDirty&&lastLoadedPeriod&&lastLoadedPeriod!==period&&!window.confirm('Perubahan policy belum disimpan. Ganti periode dan buang perubahan?')){
      root.querySelector('#pdContextPeriod').value=lastLoadedPeriod;
      window.dispatchEvent(new CustomEvent('payroll-context-period-reverted',{detail:{period:lastLoadedPeriod}}));return;
    }
    form.elements.period.value=period;load();
  });

  form.addEventListener('input', () => { isDirty = true; });
  form.addEventListener('change', () => { isDirty = true; });
  document.getElementById('payrollProjectSelect')?.addEventListener('change', event => {
    if (isDirty && !window.confirm('Perubahan policy Project belum disimpan. Ganti Project dan buang perubahan?')) {event.preventDefault();event.stopImmediatePropagation();}
  },true);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving || !current?.can_save) return;
    const period = form.elements.period.value;
    const payload = {
      period, expected_version: current.saved?.version_no || 0,
      project_policy: Object.fromEntries(policyFields.map(key => [key, form.elements[key].value.trim()])),
      settings: {...Object.fromEntries(settingsFields.map(key => [key, form.elements[key].value.trim()])),
        bpjs_programs:readPrograms()},
      components:readComponents(),
      reason: form.elements.reason.value.trim(),
    };
    if (!payload.reason) { show('Alasan revisi wajib diisi.', true); form.elements.reason.focus(); return; }
    const key = crypto.randomUUID();
    saving = true;
    form.querySelector('#pdPolicySave').disabled = true;
    show('Menyimpan versi draft policy…');
    try {
      const response = await fetch(url(), {method:'POST', headers:{'Content-Type':'application/json',
        'X-CSRF-Token':document.querySelector('meta[name="csrf-token"]')?.content || '',
        'Idempotency-Key':key}, body:JSON.stringify(payload)});
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.reason || 'Draft policy gagal disimpan.');
      if (form.elements.period.value !== period) return;
      current = body.data;
      isDirty = false;
      version.textContent = `Versi v${current.saved.version_no} · DRAFT`;
      form.elements.reason.value = '';
      updateKpis(current, period);
      show('Versi draft policy tersimpan. Status observed/open tetap memerlukan verifikasi dan belum mengaktifkan Payroll run.');
      root.querySelector('#pdReviewReload')?.click();
      window.dispatchEvent(new CustomEvent('payroll-policy-saved', { detail: { period, version: current.saved.version_no } }));
    } catch (error) {
      let msg = error.message;
      if (msg.includes('SETUP_STALE_VERSION')) {
        msg = 'Konflik versi: konfigurasi telah diperbarui oleh operator lain. Muat ulang setup sebelum menyimpan.';
      }
      show(`Gagal menyimpan policy: ${msg}`, true);
    }
    finally { saving = false; form.querySelector('#pdPolicySave').disabled = !current?.can_save; }
  });
  load();
})();
