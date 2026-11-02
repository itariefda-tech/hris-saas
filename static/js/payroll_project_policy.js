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

  if (!siteId) { status.textContent = 'Pilih satu Project pada filter di atas.'; return; }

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

  const bpjsFields = ['employer_rate_percent','employee_rate_percent','wage_basis','minimum_base',

    'cap_mode','maximum_base','risk_class','rule_reference'];

  const evidenceRows = [...form.querySelectorAll('[data-policy-evidence-rule]')];
  const readEvidence = () => Object.fromEntries(evidenceRows.map(row => [row.dataset.policyEvidenceRule,
    Object.fromEntries([...row.querySelectorAll('[data-policy-evidence-field]')]
      .map(input => [input.dataset.policyEvidenceField, input.value.trim()]))]));
  const renderEvidence = evidence => evidenceRows.forEach(row => {
    const item = evidence?.[row.dataset.policyEvidenceRule] || {};
    row.querySelectorAll('[data-policy-evidence-field]').forEach(input => {
      input.value = item[input.dataset.policyEvidenceField] || (input.dataset.policyEvidenceField === 'classification' ? 'UNRESOLVED' : '');
    });
  });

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

    toggle.setAttribute('aria-label', `${open ? 'Tutup' : 'Buka'} penyesuaian khusus ${row.querySelector('strong').textContent}`);

    toggle.querySelector('.pd-policy-note-state__status').textContent = open ? 'ON' : 'OFF';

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

    if (target.scope === 'employee' && target.employeeId) {

      value.searchParams.set('site_id', siteId);

      value.searchParams.set('employee_id', target.employeeId);

    }

    return value;

  };

  const show = (message, error = false) => { status.hidden = false; status.textContent = message; status.setAttribute('role', error ? 'alert' : 'status'); };

  const versionLabel = (saved, scope) => {

    if (!saved) return scope === 'employee' ? 'Belum ada draft Employee' : 'Belum tersimpan';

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
    const body = document.getElementById('pdPolicyComponents');
    if (!body) return;
    body.replaceChildren();
    catalogue.forEach(item => {
      const prior = saved.find(row => row.code === item.code) || {mode:'UNRESOLVED', reference:''};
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

    renderEvidence(data.project_policy.evidence);

    for (const key of settingsFields) form.elements[key].value = data.settings[key] || '';

    if (!form.elements.tax_method.value) form.elements.tax_method.value = 'GROSS';

    if (form.elements.reason) form.elements.reason.value = (form.elements.reason.type === 'hidden') ? (form.elements.reason.value || 'Pembaruan policy payroll') : '';

    renderPolicyNoteStates();

    renderPrograms(data.settings.bpjs_programs);

    renderComponents(data.component_catalogue, data.components);

    policyDraftFields.hidden = false;

  }

  async function load() {

    const seq = ++generation;

    const period = form.elements.period.value;

    const target = {...scopeTarget};

    if (target.scope === 'employee' && !target.employeeId) {

      current = null;

      policyDraftFields.hidden = true;

      loadLatestButton.disabled = true;

      show('Pilih Employee untuk memuat policy pada scope Employee.');

      return;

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

      setVersionBadge(versionLabel(current.saved, target.scope));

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

    scopeTarget = {

      scope: event.detail?.scope === 'employee' ? 'employee' : 'project',

      employeeId: String(event.detail?.employee_id || ''),

    };

    if (scopeTarget.scope === 'employee' && !scopeTarget.employeeId) {

      ++generation;

      current = null;

      policyDraftFields.hidden = true;

      loadLatestButton.disabled = true;

      show('Pilih Employee untuk memuat policy pada scope Employee.');

      return;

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

    if (target.scope === 'employee' && !target.employeeId) {

      show('Pilih Employee sebelum menyimpan policy.', true);

      return;

    }

    const requestUrl = url(target, period);

    const payload = {

      period, expected_version: current.saved?.version_no || 0,

      project_policy: {...Object.fromEntries(policyFields.map(key => [key, form.elements[key].value.trim()])),
        evidence: readEvidence()},

      payroll_calculation_scheme: calculationScheme?.value || 'PRORATED_ATTENDANCE',

      settings: {...Object.fromEntries(settingsFields.map(key => [key, form.elements[key].value.trim()])),

        bpjs_programs:readPrograms()},

      components:readComponents(),

      reason: (form.elements.reason?.value || '').trim() || 'Pembaruan policy payroll',

    };

    if (target.scope === 'employee') payload.expected_project_version = current.project_default_version || 0;

    if (!payload.reason) { payload.reason = 'Pembaruan policy payroll'; }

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

      if (calculationScheme && current.payroll_calculation_scheme) calculationScheme.value = current.payroll_calculation_scheme;

      isDirty = false;

      if (form.elements.reason) form.elements.reason.value = (form.elements.reason.type === 'hidden') ? (form.elements.reason.value || 'Pembaruan policy payroll') : '';

      renderPolicyNoteStates();

      setVersionBadge(versionLabel(current.saved, target.scope));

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

