(() => {

  'use strict';

  const root = document.getElementById('gmiDesign');

  if (!root || root.dataset.policyInitialized) return;

  root.dataset.policyInitialized = '1';

  const form = root.querySelector('#pdProjectPolicyForm');

  const policyDraftFields = root.querySelector('#pdPolicyDraftFields');

  const contextPeriod = root.querySelector('#pdContextPeriod');

  const status = root.querySelector('#pdPolicyMessage');

  const version = root.querySelector('#pdPolicyVersion');

  function setVersionBadge(label) {

    if (!version) return;

    version.textContent = label;

    if (label.includes('Log Saved')) {

      version.dataset.state = 'saved';

    } else if (label.includes('Save nonaktif') || label.includes('gagal') || label.includes('Belum ada')) {

      version.dataset.state = 'warning';

    } else {

      version.dataset.state = 'idle';

    }

  }

  const loadLatestButton = root.querySelector('#pdPolicyLoadLatest');

  const siteId = String(root.dataset.siteId || document.getElementById('payrollWorkspace')?.dataset.siteId || '').trim();

  if (!siteId) { if (status) status.textContent = 'Pilih satu Project pada filter di atas.'; return; }

  const calculationScheme = root.querySelector('#payrollProjectCalculationScheme');
  if (calculationScheme && ['PRORATED_ATTENDANCE','FULL_MONTHLY_DEDUCTION'].includes(root.dataset.payrollCalculationScheme)) {
    calculationScheme.value = root.dataset.payrollCalculationScheme;
  }

  if (version) setVersionBadge(version.textContent.trim() || 'Belum tersimpan');

  form.elements.period.value = root.querySelector('#pdContextPeriod')?.value || form.elements.period.value;

  const policyFields = ['project_schedule_days','project_schedule_status','corp_rate_formula','corp_rate_status',

    'daily_treatment','daily_status','external_overtime_treatment','external_overtime_status','source_reference'];

  const settingsFields = ['pay_date','tax_period','bpjs_period','rounding','absence_method','tax_method',

    'tax_rule_reference','bpjs_rule_reference'];

  let current = null;

  let generation = 0;

  let loading = false;

  let saving = false;

  let isDirty = false;

  let lastLoadedPeriod = '';

  let scopeTarget = {scope: 'project', employeeId: '', mode: 'single', employeeIds: []};

  const policyFallbacks = {

    corp: 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE',

    daily: 'UNRESOLVED',

    'external-ot': 'SEPARATE_EARNING',

    rounding: 'HALF_UP_IDR',

    absence: 'BASE_FIX_OT_DIVISOR',

  };

  const policyFieldNames = {

    corp: 'corp_rate_formula', daily: 'daily_treatment', 'external-ot': 'external_overtime_treatment',

    rounding: 'rounding', absence: 'absence_method',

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

    const strongEl = row.querySelector('strong');
    toggle.setAttribute('aria-label', `${open ? 'Tutup' : 'Buka'} penyesuaian khusus ${strongEl ? strongEl.textContent : ''}`);
    const statusEl = toggle.querySelector('.pd-policy-note-state__status');
    if (statusEl) statusEl.textContent = open ? 'ON' : 'OFF';

    editor.hidden = !open;

    if (note) note.hidden = open;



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

      setPolicyCustomOpen(key, value !== '' && value !== 'UNRESOLVED' && value !== policyFallbacks[key]);

    });

  });



  const url = (target = scopeTarget, period = form.elements.period.value) => {

    const value = new URL(root.dataset.policyEndpoint, location.origin);

    value.searchParams.set('period', period);

    value.searchParams.set('scope', target.scope);

    value.searchParams.delete('employee_id');

    value.searchParams.delete('bulk');

    if (target.scope === 'employee') {

      value.searchParams.set('site_id', siteId);

      if (target.mode === 'bulk') {

        value.searchParams.set('bulk', '1');

      } else if (target.employeeId) {

        value.searchParams.set('employee_id', target.employeeId);

      }

    }

    return value;

  };

  const show = (message, error = false) => {
    if (status) {
      status.hidden = false;
      status.textContent = message;
      status.setAttribute('role', error ? 'alert' : 'status');
    }
  };

  const versionLabel = (saved, scope, target = scopeTarget) => {

    if (scope === 'employee' && target.mode === 'bulk') {

      const count = target.employeeIds?.length || 0;

      return `Mode Bulk · ${count} Employee dipilih`;

    }

    if (!saved) return scope === 'employee' ? 'Belum ada data tersimpan' : 'Belum tersimpan';

    const savedAt = new Date(saved.created_at);

    const time = Number.isNaN(savedAt.getTime()) ? '' :

      ` · terakhir disimpan ${new Intl.DateTimeFormat('id-ID', {dateStyle:'medium', timeStyle:'short', timeZone:'Asia/Jakarta'}).format(savedAt)}`;

    return `Versi ${scope === 'employee' ? 'Employee ' : ''}v${saved.version_no} · Log Saved${scope === 'employee' ? time : ''}`;

  };

  const element = (tag, label, attrs = {}) => {

    const node = document.createElement(tag);

    if (label != null) node.textContent = label;

    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));

    return node;

  };

  const option = (value, label) => element('option', label, {value});



  function renderComponents(catalogue, saved, bpjsRuleVersion, taxRuleVersion) {
    const body = document.getElementById('pdPolicyComponents');
    if (!body) return;
    body.replaceChildren();
    catalogue.forEach(item => {
      const prior = item.source === 'bpjs' ? {mode:'CANONICAL', reference:bpjsRuleVersion}
        : item.source === 'tax' ? {mode:'CANONICAL', reference:taxRuleVersion}
        : saved.find(row => row.code === item.code) || {mode:'UNRESOLVED', reference:''};
      const fixed = ['bpjs','tax'].includes(item.source) || ['ACTUAL_OT','UNPAID_ABSENCE','WORKBOOK_TOTALS'].includes(item.code);
      const statutory = ['bpjs','tax'].includes(item.source);
      const mode = element('select', null, {class:'input','data-policy-component':item.code,'aria-label':`Penggunaan ${item.name}`});
      if (item.code === 'WORKBOOK_TOTALS') mode.append(option('REFERENCE','Referensi saja'));
      else {
        if (!fixed) mode.append(option('UNRESOLVED','Open'));
        mode.append(option('CANONICAL',item.source === 'bpjs' ? 'Aturan BPJS resmi 2026' : item.source === 'tax' ? 'Aturan PPh21 resmi 2026' : 'Sumber diusulkan / canonical'));
        if (!fixed && !statutory) mode.append(option('INACTIVE','Tidak dipakai periode ini'));
      }
      mode.value = prior.mode; mode.disabled = fixed;
      const row = element('tr');
      row.dataset.componentCode = item.code;
      row.dataset.reference = prior.reference || '';
      row.append(element('td', item.name));
      const modeCell = element('td'); modeCell.append(mode); row.append(modeCell);
      body.append(row);
    });
  }
  function readComponents() {
    const container = document.getElementById('pdPolicyComponents');
    if (!container) return current?.components || [];
    return [...container.querySelectorAll('[data-policy-component]')].map(mode => ({
      code:mode.dataset.policyComponent, mode:mode.value,
      reference:(mode.closest('tr')?.dataset?.reference || '').trim()}));
  }
  function renderForm(data) {

    if (calculationScheme) {
      if (['PRORATED_ATTENDANCE','FULL_MONTHLY_DEDUCTION'].includes(data.payroll_calculation_scheme)) {
        calculationScheme.value = data.payroll_calculation_scheme;
      }
      calculationScheme.disabled = !data.can_save;
    }

    for (const key of policyFields) form.elements[key].value = data.project_policy[key] || '';

    const projectDaily = data.project_policy?.daily_treatment;
    if (form.elements['daily_treatment']) {
      if (projectDaily && projectDaily !== '') {
        form.elements['daily_treatment'].value = (projectDaily === 'UNRESOLVED' && !data.saved)
          ? 'ATTENDANCE_DUTY_BASED'
          : projectDaily;
      } else {
        form.elements['daily_treatment'].value = 'ATTENDANCE_DUTY_BASED';
      }
    }

    for (const key of settingsFields) form.elements[key].value = data.settings[key] || '';

    if (form.elements['corp_rate_formula'] && (!form.elements['corp_rate_formula'].value || form.elements['corp_rate_formula'].value === 'UNRESOLVED')) {
      form.elements['corp_rate_formula'].value = 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE';
    }
    if (form.elements['external_overtime_treatment'] && (!form.elements['external_overtime_treatment'].value || form.elements['external_overtime_treatment'].value === 'UNRESOLVED')) {
      form.elements['external_overtime_treatment'].value = 'SEPARATE_EARNING';
    }
    if (form.elements['rounding'] && (!form.elements['rounding'].value || form.elements['rounding'].value === 'UNRESOLVED')) {
      form.elements['rounding'].value = 'HALF_UP_IDR';
    }
    if (form.elements['absence_method'] && (!form.elements['absence_method'].value || form.elements['absence_method'].value === 'UNRESOLVED')) {
      form.elements['absence_method'].value = 'BASE_FIX_OT_DIVISOR';
    }

    if (!form.elements.tax_method.value) form.elements.tax_method.value = 'UNRESOLVED';

    if (form.elements.reason) form.elements.reason.value = (form.elements.reason.type === 'hidden') ? (form.elements.reason.value || 'Pembaruan policy payroll') : '';

    renderPolicyNoteStates();

    window.PayrollBpjsSetup.render(data, scopeTarget);
    window.PayrollPph21Setup.render(data, scopeTarget);

    renderComponents(data.component_catalogue, data.components, data.bpjs.rule_version, data.pph21.rule_version);

    const saveBtn = form.querySelector('#pdPolicySave');
    if (saveBtn) {
      if (scopeTarget.scope === 'employee' && scopeTarget.mode === 'bulk') {
        const count = scopeTarget.employeeIds?.length || 0;
        saveBtn.textContent = `Simpan Setup Massal (${count} Employee)`;
      } else {
        saveBtn.textContent = 'Simpan Setup';
      }
    }

    policyDraftFields.hidden = false;

  }

  async function load() {

    const seq = ++generation;

    const period = form.elements.period.value;

    const target = {...scopeTarget};

    if (target.scope === 'employee') {
      if (target.mode === 'bulk') {
        if (!target.employeeIds || target.employeeIds.length === 0) {
          current = null;
          policyDraftFields.hidden = true;
          loadLatestButton.disabled = true;
          show('Pilih minimal satu Employee pada daftar di atas untuk mengonfigurasi policy secara massal.');
          return;
        }
      } else if (!target.employeeId) {
        current = null;
        policyDraftFields.hidden = true;
        loadLatestButton.disabled = true;
        show('Pilih Employee untuk memuat policy pada scope Employee.');
        return;
      }
    }

    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) { policyDraftFields.hidden = true; show('Pilih bulan periode yang valid.', true); return; }

    loading = true;

    current = null;

    loadLatestButton.disabled = true;

    policyDraftFields.hidden = true;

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

      setVersionBadge(versionLabel(current.saved, target.scope, target));

      status.textContent = '';

      status.hidden = true;

    } catch (error) {

      if (seq === generation) {

        current = null;

        let fallbackDisplayed = false;

        if (target.scope === 'employee' && error.message.includes('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED')) {

          try {

            const fallbackResponse = await fetch(url({scope:'project',employeeId:''}, period),

              {headers:{Accept:'application/json'}, cache:'no-store'});

            const fallback = await fallbackResponse.json();

            if (seq === generation && fallbackResponse.ok && fallback.ok) {

              renderForm(fallback.data);

              form.querySelector('#pdPolicySave').disabled = true;

              fallbackDisplayed = true;

              setVersionBadge('Draft Employee belum dimuat · Save nonaktif');

            }

          } catch (_) { /* The original Employee load error remains visible. */ }

        }

        let msg = error.message;

        if (msg.includes('SETUP_STORAGE_UNAVAILABLE') || msg.includes('no such table')) {

          msg = 'Penyimpanan setup policy belum terpasang di database server (migrasi schema diperlukan).';

        } else if (msg.includes('403') || msg.includes('forbidden')) {

          msg = 'Akses ditolak atau Employee tidak termasuk Assignment pada Project dan periode terpilih.';

        } else if (msg.includes('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED')) {

          msg = 'Policy Employee belum tersedia dari server.';

        }

        if (fallbackDisplayed) { status.textContent = ''; status.hidden = true; }

        else show(`Gagal memuat policy: ${msg}`, true);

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



  window.addEventListener('payroll-policy-scope-change', event => {

    if (saving) { event.preventDefault(); return; }

    if (isDirty && !window.confirm('Perubahan policy belum disimpan. Ganti scope atau Employee dan buang perubahan?')) {

      event.preventDefault();

      return;

    }

    if (isDirty) isDirty = false;

    const mode = event.detail?.mode === 'bulk' ? 'bulk' : 'single';
    const employeeIds = Array.isArray(event.detail?.employee_ids) ? event.detail.employee_ids.map(String) : [];
    scopeTarget = {
      scope: event.detail?.scope === 'employee' ? 'employee' : 'project',
      employeeId: String(event.detail?.employee_id || ''),
      mode: mode,
      employeeIds: employeeIds,
    };

    if (scopeTarget.scope === 'employee') {
      if (scopeTarget.mode === 'bulk') {
        if (scopeTarget.employeeIds.length === 0) {
          ++generation;
          current = null;
          policyDraftFields.hidden = true;
          loadLatestButton.disabled = true;
          show('Pilih minimal satu Employee pada daftar di atas untuk mengonfigurasi policy secara massal.');
          return;
        }
      } else if (!scopeTarget.employeeId) {
        ++generation;
        current = null;
        policyDraftFields.hidden = true;
        loadLatestButton.disabled = true;
        show('Pilih Employee untuk memuat policy pada scope Employee.');
        return;
      }
    }

    load();

  });



  window.addEventListener('payroll-policy-binder-change', event => {

    if (saving) { event.preventDefault(); return; }

    if (event.detail?.binder !== 'policy' && isDirty && !window.confirm('Perubahan policy belum disimpan. Buka panel lain dan buang perubahan?')) {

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

      ++generation;current=null;policyDraftFields.hidden=true;loadLatestButton.disabled=true;

      show('Memeriksa Employee pada Project dan periode terpilih…');

      return;

    }

    load();

  });



  form.addEventListener('input', () => { isDirty = true; });

  form.addEventListener('change', () => { isDirty = true; });

  calculationScheme?.addEventListener('change', () => { isDirty = true; });

  // Treatment components table in guide modal is an orphan reference tool and does not dirty the main policy form
  document.getElementById('payrollProjectSelect')?.addEventListener('change', event => {

    if (saving || (isDirty && !window.confirm('Perubahan policy belum disimpan. Ganti Project dan buang perubahan?'))) {event.preventDefault();event.stopImmediatePropagation();}

  },true);



  form.addEventListener('submit', async event => {

    event.preventDefault();

    if (saving || loading || !current?.can_save) return;

    const period = form.elements.period.value;

    const target = {...scopeTarget};

    if (target.scope === 'employee') {
      if (target.mode === 'bulk') {
        if (!target.employeeIds || target.employeeIds.length === 0) {
          show('Pilih minimal satu Employee sebelum menyimpan policy.', true);
          return;
        }
      } else if (!target.employeeId) {
        show('Pilih Employee sebelum menyimpan policy.', true);
        return;
      }
    }

    const requestUrl = url(target, period);

    // Sync status fields with policy value dropdowns to satisfy backend validator
    ['daily_treatment', 'corp_rate_formula', 'external_overtime_treatment'].forEach(fieldKey => {
      const statusKey = policyStatusNames[fieldKey === 'daily_treatment' ? 'daily' : (fieldKey === 'corp_rate_formula' ? 'corp' : 'external-ot')];
      if (form.elements[fieldKey] && form.elements[statusKey]) {
        const val = form.elements[fieldKey].value.trim();
        if (val === 'UNRESOLVED' || !val) {
          form.elements[statusKey].value = 'UNRESOLVED';
        } else if (!form.elements[statusKey].value || form.elements[statusKey].value.trim() === '') {
          form.elements[statusKey].value = 'UNRESOLVED';
        }
      }
    });

    if (form.elements['rounding'] && (!form.elements['rounding'].value.trim() || form.elements['rounding'].value.trim() === 'UNRESOLVED')) {
      form.elements['rounding'].value = 'HALF_UP_IDR';
    }
    if (form.elements['absence_method'] && (!form.elements['absence_method'].value.trim() || form.elements['absence_method'].value.trim() === 'UNRESOLVED')) {
      form.elements['absence_method'].value = 'BASE_FIX_OT_DIVISOR';
    }

    const payload = {
      period, expected_version: current.saved?.version_no || 0,
      project_policy: {...Object.fromEntries(policyFields.map(key => [key, form.elements[key].value.trim()])),
        evidence: current.project_policy.evidence},
      payroll_calculation_scheme: calculationScheme?.value || 'PRORATED_ATTENDANCE',
      settings: {...Object.fromEntries(settingsFields.map(key => [key, form.elements[key].value.trim()])),
        bpjs_programs:current.settings.bpjs_programs, bpjs_policy:window.PayrollBpjsSetup.read(), pph21_policy:window.PayrollPph21Setup.read()},
      components:readComponents(),
      reason: (form.elements.reason?.value || '').trim() || 'Pembaruan policy payroll',
    };

    if (target.scope === 'employee') {
      payload.expected_project_version = current.project_default_version || 0;
      if (target.mode === 'bulk') {
        payload.employee_ids = target.employeeIds.map(Number);
      }
    }

    if (!payload.reason) { payload.reason = 'Pembaruan policy payroll'; }

    const key = crypto.randomUUID();

    saving = true;
    window.PayrollBpjsSetup.setBusy(true);
    window.PayrollPph21Setup.setBusy(true);

    contextPeriod.disabled = true;

    form.querySelector('#pdPolicySave').disabled = true;

    loadLatestButton.disabled = true;

    show('Menyimpan konfigurasi policy…');

    try {

      const response = await fetch(requestUrl, {method:'POST', headers:{'Content-Type':'application/json',

        'X-CSRF-Token':document.querySelector('meta[name="csrf-token"]')?.content || '',

        'Idempotency-Key':key}, body:JSON.stringify(payload)});

      const body = await response.json();

      if (!response.ok || !body.ok) throw new Error(body.reason || 'Konfigurasi policy gagal disimpan.');

      if (form.elements.period.value !== period) return;

      current = body.data;

      if (target.scope === 'employee' && target.mode === 'bulk') {
        const count = body.data?.bulk_saved_count || target.employeeIds.length;
        show(`Konfigurasi policy massal berhasil tersimpan untuk ${count} Employee. Policy resmi masuk kalkulasi Payroll.`);
        setVersionBadge(`Bulk Saved · ${count} Employee`);
        isDirty = false;
        return;
      }

      window.PayrollBpjsSetup.render(current, target);
      window.PayrollPph21Setup.render(current, target);

      if (calculationScheme && current.payroll_calculation_scheme) calculationScheme.value = current.payroll_calculation_scheme;

      isDirty = false;

      if (form.elements.reason) form.elements.reason.value = (form.elements.reason.type === 'hidden') ? (form.elements.reason.value || 'Pembaruan policy payroll') : '';

      renderPolicyNoteStates();

      setVersionBadge(versionLabel(current.saved, target.scope, target));

      const targetLabel = target.scope === 'employee'

        ? `Employee ${current.employee?.name || `ID ${target.employeeId}`}`

        : 'Project terpilih';

      show(`Konfigurasi policy tersimpan untuk ${targetLabel}. Metode perhitungan langsung aktif dan siap digunakan mesin Payroll.`);

      root.querySelector('#pdReviewReload')?.click();

      window.dispatchEvent(new CustomEvent('payroll-policy-saved', { detail: { period, version: current.saved.version_no } }));

    } catch (error) {

      let msg = error.message;

      if (msg.includes('SETUP_STALE_VERSION') || msg.includes('SETUP_STALE_PROJECT_DEFAULT')) {

        msg = 'Konflik versi: konfigurasi telah diperbarui oleh operator lain. Muat ulang setup sebelum menyimpan.';

      }

      show(`Gagal menyimpan policy: ${msg}`, true);

    }

    finally { saving = false; window.PayrollBpjsSetup.setBusy(false); window.PayrollPph21Setup.setBusy(false); contextPeriod.disabled = false; form.querySelector('#pdPolicySave').disabled = !current?.can_save; loadLatestButton.disabled = loading; }

  });

  load();

})();

