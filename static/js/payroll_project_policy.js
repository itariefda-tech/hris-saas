(() => {
  'use strict';
  const root = document.getElementById('gmiDesign');
  if (!root || root.dataset.policyInitialized) return;
  root.dataset.policyInitialized = '1';
  const form = root.querySelector('#pdProjectPolicyForm');
  const contextPeriod = root.querySelector('#pdContextPeriod');
  const status = root.querySelector('#pdPolicyMessage');
  const retryButton = root.querySelector('#pdPolicyRetry');
  const version = root.querySelector('#pdPolicyVersion');
  const loadLatestButton = root.querySelector('#pdPolicyLoadLatest');
  const modeToggle = root.querySelector('#pdPolicyModeToggle');
  const modeBadge = root.querySelector('#pdPolicyModeBadge');
  const modeStatus = root.querySelector('#pdPolicyModeStatus');
  const headerSubtitle = root.querySelector('#pdPolicyHeaderSubtitle');
  const setDisplayMode = mode => {
    const productionPreview = mode === 'production-preview';
    root.dataset.policyMode = productionPreview ? 'production-preview' : 'uat';
    modeToggle.dataset.state = productionPreview ? 'off' : 'on';
    modeToggle.setAttribute('aria-pressed', String(!productionPreview));
    modeToggle.setAttribute('aria-label', productionPreview
      ? 'Pratinjau produksi aktif. Beralih ke mode UAT.'
      : 'Mode UAT aktif. Beralih ke pratinjau tampilan produksi.');
    modeToggle.title = productionPreview
      ? 'Pratinjau tampilan produksi aktif; klik untuk kembali ke alat UAT'
      : 'Alat UAT aktif; klik untuk melihat pratinjau tampilan produksi';
    modeBadge.textContent = productionPreview ? 'PROD' : 'UAT';
    modeStatus.textContent = productionPreview ? 'OFF' : 'ON';
    headerSubtitle.textContent = productionPreview
      ? 'Parameter, referensi dan penyimpanan policy untuk periode aktif.'
      : 'Tentukan parameter dan formula untuk periode aktif. Nilai observed/open memerlukan verifikasi sebelum persetujuan atau Payroll run.';
  };
  let displayMode = 'production-preview';
  setDisplayMode(displayMode);
  modeToggle.addEventListener('click', () => {
    displayMode = displayMode === 'uat' ? 'production-preview' : 'uat';
    setDisplayMode(displayMode);
  });
  const siteId = String(root.dataset.siteId || document.getElementById('payrollWorkspace')?.dataset.siteId || '').trim();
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
  let loading = false;
  let saving = false;
  let isDirty = false;
  let lastLoadedPeriod = '';
  let scopeTarget = {scope: 'project', employeeId: ''};
  const policyFallbacks = {
    corp: 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE',
    daily: 'UNRESOLVED',
    'external-ot': 'SEPARATE_EARNING',
    rounding: 'HALF_UP_IDR',
    absence: 'BASE_FIX_OT_DIVISOR',
    tax: 'GROSS',
  };
  const policyFieldNames = {
    corp: 'corp_rate_formula', daily: 'daily_treatment', 'external-ot': 'external_overtime_treatment',
    rounding: 'rounding', absence: 'absence_method', tax: 'tax_method',
  };
  const policyStatusNames = {corp: 'corp_rate_status', daily: 'daily_status', 'external-ot': 'external_overtime_status'};

  function setPolicyCustomOpen(key, open) {
    const row = root.querySelector(`[data-policy-note-status="${key}"]`);
    const toggle = row?.querySelector('[data-policy-custom-toggle]');
    const editor = row?.querySelector('[data-policy-custom-editor]');
    if (!toggle || !editor) return;
    const note = row.querySelector('p');
    toggle.dataset.state = open ? 'on' : 'off';
    toggle.setAttribute('aria-pressed', String(open));
    toggle.setAttribute('aria-label', `${open ? 'Tutup' : 'Buka'} penyesuaian khusus ${row.querySelector('strong').textContent}`);
    toggle.querySelector('.pd-policy-note-state__status').textContent = open ? 'ON' : 'OFF';
    editor.hidden = !open;
    if (note) note.hidden = open;
    if (key === 'tax') {
      const override = editor.querySelector('select');
      const value = form.elements[policyFieldNames.tax].value;
      if (override) override.value = value === 'NET' || value === 'GROSS_UP' ? value : '';
    }
  }

  function renderPolicyNoteStates() {
    Object.entries(policyFieldNames).forEach(([key, field]) => {
      const value = String(form.elements[field].value || '').trim();
      const hasOverride = value !== '' && value !== 'UNRESOLVED' && value !== policyFallbacks[key];
      setPolicyCustomOpen(key, hasOverride);
    });
  }

  root.querySelectorAll('[data-policy-custom-toggle]').forEach(toggle => {
    toggle.addEventListener('click', () => {
      const key = toggle.dataset.policyCustomToggle;
      const open = toggle.dataset.state !== 'on';
      if (!open) {
        const field = form.elements[policyFieldNames[key]];
        const statusField = policyStatusNames[key];
        const changed = field.value !== policyFallbacks[key] || (statusField && form.elements[statusField].value !== 'UNRESOLVED');
        field.value = policyFallbacks[key];
        if (statusField) form.elements[statusField].value = 'UNRESOLVED';
        if (changed) isDirty = true;
      }
      setPolicyCustomOpen(key, open);
    });
  });
  root.querySelectorAll('[data-policy-custom-editor] select').forEach(select => {
    select.addEventListener('change', () => {
      const key = select.closest('[data-policy-note-status]').dataset.policyNoteStatus;
      const statusField = policyStatusNames[key];
      if (statusField) form.elements[statusField].value = 'UNRESOLVED';
      const value = String(select.value || '').trim();
      if (key === 'tax') form.elements[policyFieldNames.tax].value = value;
      setPolicyCustomOpen(key, value !== '' && value !== 'UNRESOLVED' && value !== policyFallbacks[key]);
    });
  });

  const url = (target = scopeTarget, period = form.elements.period.value) => {
    const value = new URL(root.dataset.policyEndpoint, location.origin);
    value.searchParams.set('period', period);
    value.searchParams.set('scope', target.scope);
    value.searchParams.delete('employee_id');
    if (target.scope === 'employee' && target.employeeId) {
      value.searchParams.set('site_id', siteId);
      value.searchParams.set('employee_id', target.employeeId);
    }
    return value;
  };
  const show = (message, error = false) => { status.textContent = message; status.setAttribute('role', error ? 'alert' : 'status'); };
  const element = (tag, label, attrs = {}) => {
    const node = document.createElement(tag);
    if (label != null) node.textContent = label;
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  };
  const option = (value, label) => element('option', label, {value});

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
      row.append(element('td',item.source_locator, {'data-policy-uat-only':''})); body.append(row);
    });
  }
  function readComponents() {
    return [...root.querySelectorAll('#pdPolicyComponents [data-policy-component]')].map(mode => ({
      code:mode.dataset.policyComponent, mode:mode.value,
      reference:root.querySelector(`#pdPolicyComponents [data-policy-reference="${mode.dataset.policyComponent}"]`).value.trim()}));
  }
  function renderForm(data) {
    for (const key of policyFields) form.elements[key].value = data.project_policy[key] || '';
    for (const key of settingsFields) form.elements[key].value = data.settings[key] || '';
    renderPolicyNoteStates();
    renderPrograms(data.settings.bpjs_programs);
    renderComponents(data.component_catalogue, data.components);
    form.hidden = false;
  }
  async function load() {
    const seq = ++generation;
    const period = form.elements.period.value;
    const target = {...scopeTarget};
    if (target.scope === 'employee' && !target.employeeId) {
      current = null;
      retryButton.hidden = true;
      form.hidden = true;
      loadLatestButton.disabled = true;
      show('Pilih Employee untuk memuat policy pada scope Employee.');
      return;
    }
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) { form.hidden = true; show('Pilih bulan periode yang valid.', true); return; }
    loading = true;
    current = null;
    retryButton.hidden = true;
    loadLatestButton.disabled = true;
    form.hidden = true;
    show(`Memuat policy ${target.scope === 'employee' ? 'Employee' : 'Project'} untuk periode aktif…`);
    try {
      const response = await fetch(url(target, period), {headers:{Accept:'application/json'}, cache:'no-store'});
      const body = await response.json();
      if (!response.ok || !body.ok) {
        const errReason = body.reason || 'Policy tidak dapat dimuat.';
        throw new Error(errReason);
      }
      if (seq !== generation) return;
      current = body.data;
      lastLoadedPeriod = period;
      isDirty = false;
      renderForm(current);
      form.querySelector('#pdPolicySave').disabled = !current.can_save;
      version.textContent = current.saved ? `Versi ${target.scope === 'employee' ? 'Employee ' : ''}v${current.saved.version_no} · DRAFT` :
        target.scope === 'employee' && current.project_default_version
          ? `Default Project v${current.project_default_version} · belum ada override Employee`
          : 'Belum tersimpan';
      status.textContent = '';
    } catch (error) {
      if (seq === generation) {
        current = null;
        retryButton.hidden = false;
        if (target.scope === 'employee' && error.message.includes('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED')) {
          try {
            const fallbackResponse = await fetch(url({scope:'project',employeeId:''}, period),
              {headers:{Accept:'application/json'}, cache:'no-store'});
            const fallback = await fallbackResponse.json();
            if (seq === generation && fallbackResponse.ok && fallback.ok) {
              renderForm(fallback.data);
              form.querySelector('#pdPolicySave').disabled = true;
              version.textContent = fallback.data.saved
                ? `Default Project v${fallback.data.saved.version_no} · Employee belum dapat dimuat`
                : 'Default Project belum tersimpan · Employee belum dapat dimuat';
            }
          } catch (_) { /* The original Employee load error remains visible. */ }
        }
        let msg = error.message;
        if (msg.includes('SETUP_STORAGE_UNAVAILABLE') || msg.includes('no such table')) {
          msg = 'Penyimpanan setup policy belum terpasang di database server (migrasi schema diperlukan).';
        } else if (msg.includes('403') || msg.includes('forbidden')) {
          msg = 'Akses ditolak atau Employee tidak termasuk Assignment pada Project dan periode terpilih.';
        } else if (msg.includes('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED')) {
          msg = 'Policy Employee belum tersedia dari server. Nilai Project ditampilkan untuk referensi; klik Muat ulang policy untuk mencoba lagi.';
        }
        show(`Gagal memuat policy: ${msg}`, true);
      }
    } finally {
      if (seq === generation) {
        loading = false;
        loadLatestButton.disabled = saving;
      }
    }
  }

  loadLatestButton.addEventListener('click', () => {
    if (loading || saving) return;
    if (isDirty && !window.confirm('Perubahan policy belum disimpan. Muat simpanan terakhir dan buang perubahan?')) return;
    load();
  });
  retryButton.addEventListener('click', () => {
    if (!loading && !saving) load();
  });

  window.addEventListener('payroll-policy-scope-change', event => {
    if (saving) { event.preventDefault(); return; }
    if (isDirty && !window.confirm('Perubahan policy belum disimpan. Ganti scope atau Employee dan buang perubahan?')) {
      event.preventDefault();
      return;
    }
    if (isDirty) isDirty = false;
    scopeTarget = {
      scope: event.detail?.scope === 'employee' ? 'employee' : 'project',
      employeeId: String(event.detail?.employee_id || ''),
    };
    if (scopeTarget.scope === 'employee' && !scopeTarget.employeeId) {
      ++generation;
      current = null;
      retryButton.hidden = true;
      form.hidden = true;
      loadLatestButton.disabled = true;
      show('Pilih Employee untuk memuat policy pada scope Employee.');
      return;
    }
    load();
  });

  window.addEventListener('payroll-policy-binder-change', event => {
    if (saving) { event.preventDefault(); return; }
    if (event.detail?.binder !== 'policy' && isDirty && !window.confirm('Perubahan policy belum disimpan. Buka Review & Riwayat dan buang perubahan?')) {
      event.preventDefault();
      return;
    }
    if (isDirty) isDirty = false;
  });

  window.addEventListener('payroll-context-period-change',event=>{
    const period=event.detail?.period;if(!period)return;
    if(saving){contextPeriod.value=lastLoadedPeriod||form.elements.period.value;window.dispatchEvent(new CustomEvent('payroll-context-period-reverted',{detail:{period:contextPeriod.value}}));return;}
    if(isDirty&&lastLoadedPeriod&&lastLoadedPeriod!==period&&!window.confirm('Perubahan policy belum disimpan. Ganti periode dan buang perubahan?')){
      contextPeriod.value=lastLoadedPeriod;
      window.dispatchEvent(new CustomEvent('payroll-context-period-reverted',{detail:{period:lastLoadedPeriod}}));return;
    }
    if(isDirty) isDirty=false;
    form.elements.period.value=period;
    if(scopeTarget.scope==='employee'){
      ++generation;current=null;form.hidden=true;loadLatestButton.disabled=true;retryButton.hidden=true;
      show('Memeriksa Employee pada Project dan periode terpilih…');
      return;
    }
    load();
  });

  form.addEventListener('input', () => { isDirty = true; });
  form.addEventListener('change', () => { isDirty = true; });
  document.getElementById('payrollProjectSelect')?.addEventListener('change', event => {
    if (saving || (isDirty && !window.confirm('Perubahan policy belum disimpan. Ganti Project dan buang perubahan?'))) {event.preventDefault();event.stopImmediatePropagation();}
  },true);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving || loading || !current?.can_save) return;
    const period = form.elements.period.value;
    const target = {...scopeTarget};
    if (target.scope === 'employee' && !target.employeeId) {
      show('Pilih Employee sebelum menyimpan policy.', true);
      return;
    }
    const requestUrl = url(target, period);
    const payload = {
      period, expected_version: current.saved?.version_no || 0,
      project_policy: Object.fromEntries(policyFields.map(key => [key, form.elements[key].value.trim()])),
      settings: {...Object.fromEntries(settingsFields.map(key => [key, form.elements[key].value.trim()])),
        bpjs_programs:readPrograms()},
      components:readComponents(),
      reason: form.elements.reason.value.trim(),
    };
    if (target.scope === 'employee') payload.expected_project_version = current.project_default_version || 0;
    if (!payload.reason) { show('Alasan revisi wajib diisi.', true); form.elements.reason.focus(); return; }
    const key = crypto.randomUUID();
    saving = true;
    contextPeriod.disabled = true;
    form.querySelector('#pdPolicySave').disabled = true;
    loadLatestButton.disabled = true;
    show('Menyimpan versi draft policy…');
    try {
      const response = await fetch(requestUrl, {method:'POST', headers:{'Content-Type':'application/json',
        'X-CSRF-Token':document.querySelector('meta[name="csrf-token"]')?.content || '',
        'Idempotency-Key':key}, body:JSON.stringify(payload)});
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.reason || 'Draft policy gagal disimpan.');
      if (form.elements.period.value !== period) return;
      current = body.data;
      isDirty = false;
      renderPolicyNoteStates();
      version.textContent = `Versi ${target.scope === 'employee' ? 'Employee ' : ''}v${current.saved.version_no} · DRAFT`;
      const targetLabel = target.scope === 'employee'
        ? `Employee ${current.employee?.name || `ID ${target.employeeId}`}`
        : 'Project terpilih';
      show(`Draft policy tersimpan untuk ${targetLabel}. Status observed/open tetap memerlukan verifikasi dan belum mengaktifkan Payroll run.`);
      root.querySelector('#pdReviewReload')?.click();
      window.dispatchEvent(new CustomEvent('payroll-policy-saved', { detail: { period, version: current.saved.version_no } }));
    } catch (error) {
      let msg = error.message;
      if (msg.includes('SETUP_STALE_VERSION') || msg.includes('SETUP_STALE_PROJECT_DEFAULT')) {
        msg = 'Konflik versi: konfigurasi telah diperbarui oleh operator lain. Muat ulang setup sebelum menyimpan.';
      }
      show(`Gagal menyimpan policy: ${msg}`, true);
    }
    finally { saving = false; contextPeriod.disabled = false; form.querySelector('#pdPolicySave').disabled = !current?.can_save; loadLatestButton.disabled = loading; }
  });
  load();
})();
