(() => {
  'use strict';

  const root = document.getElementById('gmiDesign');
  const form = document.getElementById('payrollGenerateForm');
  const button = document.getElementById('btnSaveEmployeeEarningDraft');
  const retryButton = document.getElementById('btnRetryEmployeeEarningDraft');
  const status = document.getElementById('employeeEarningDraftStatus');
  if (!root || !form || !button || button.dataset.initialized) return;
  button.dataset.initialized = 'true';

  const fields = [
    {code: 'FIX_OT', id: 'payrollFixOtEmployee', unit: 'MONTHLY'},
    {code: 'THR', id: 'payrollThrEmployee', unit: 'MONTHLY'},
    {code: 'BACKPAY_CANDIDATE', id: 'payrollLessSalaryEmployee', unit: 'MONTHLY'},
    {code: 'OVERTIME_DUTY_RATE', id: 'payrollOvertimeDutyRateEmployee', unit: 'DUTY'},
  ];
  const siteId = String(root.dataset.siteId || '');
  const periodInput = root.querySelector('#pdContextPeriod');
  const profileFields = Object.fromEntries(fields.map(field => [field.code, form.querySelector('#' + field.id)]));
  let context = {employeeId: '', period: '', effectiveFrom: '', effectiveTo: '', revisionId: '', stateRevision: 0, status: '', canSave: false, loadError: false, featureUnavailable: false};
  let requestId = 0;
  let loading = false;
  let saving = false;

  const setStatus = (message, state = 'idle') => {
    if (!status) return;
    status.textContent = message;
    status.dataset.state = state;
  };

  const setBusy = value => {
    loading = Boolean(value);
    saving = Boolean(value && saving);
    const canEditRevision = !context.revisionId || ['DRAFT', 'PENDING_APPROVAL', 'REJECTED'].includes(context.status);
    button.disabled = loading || saving || context.loadError || context.featureUnavailable || !context.employeeId || !context.canSave || !canEditRevision || root.dataset.canManage === 'false';
    if (retryButton) retryButton.disabled = loading || saving || !context.employeeId;
    fields.forEach(({id}) => {
      const input = form.querySelector('#' + id);
      if (input) {
        input.dataset.compReadonly = String(Boolean(context.featureUnavailable || (context.revisionId && !canEditRevision)));
        input.closest('[data-compensation-draft-field]')?.setAttribute('data-comp-busy', String(loading || saving));
        input.disabled = loading || saving || context.loadError || context.featureUnavailable || !context.employeeId || !context.canSave || !canEditRevision || root.dataset.canManage === 'false';
      }
    });
  };

  const clearFields = () => fields.forEach(({id}) => { const input = form.querySelector('#' + id); if (input) input.value = ''; });

  async function load(detail = {}) {
    const id = ++requestId;
    context = {employeeId: String(detail.employee_id || ''), period: String(detail.period || periodInput?.value || ''),
      effectiveFrom: '', effectiveTo: '', revisionId: '', stateRevision: 0, status: '', canSave: false, loadError: false, featureUnavailable: false};
    clearFields();
    button.hidden = detail.scope !== 'employee';
    if (retryButton) retryButton.hidden = true;
    if (status) status.hidden = detail.scope !== 'employee';
    if (detail.scope !== 'employee') return;
    fields.forEach(({id}) => { const input = form.querySelector('#' + id); if (input) input.closest('[data-compensation-draft-field]').hidden = false; });
    if (!context.employeeId || !siteId || !/^\d{4}-(0[1-9]|1[0-2])$/.test(context.period)) {
      setStatus('Pilih Employee dan periode terlebih dahulu.');
      setBusy(false);
      return;
    }
    setBusy(true);
    setStatus('Memuat Compensation draft…', 'loading');
    try {
      const url = new URL('/api/payroll/compensation/employee-rate', location.origin);
      url.searchParams.set('site_id', siteId);
      url.searchParams.set('employee_id', context.employeeId);
      url.searchParams.set('period', context.period);
      const response = await fetch(url, {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
      const body = await response.json().catch(() => ({}));
      if (id !== requestId) return;
      if (!response.ok || !body.ok) {
        if (body.reason === 'COMPENSATION_FEATURE_DISABLED') {
          context.featureUnavailable = true;
          fields.forEach(({id}) => {
            const input = form.querySelector('#' + id);
            const row = input?.closest('[data-compensation-draft-field]');
            if (row) row.hidden = id !== 'payrollOvertimeDutyRateEmployee';
          });
          button.hidden = true;
          setStatus('Compensation belum aktif. Field Employee ini tidak dapat disimpan.', 'warning');
          return;
        }
        throw new Error(body.reason || 'Gagal memuat Compensation.');
      }
      const data = body.data || {};
      context.canSave = Boolean(data.can_save);
      context.effectiveFrom = data.effective_from || '';
      context.effectiveTo = data.effective_to || '';
      const rate = data.rate;
      if (rate) {
        context.revisionId = String(rate.revision_id || '');
        context.stateRevision = Number(rate.state_revision || 0);
        context.status = String(rate.status || '');
        (rate.lines || []).forEach(line => {
          const input = profileFields[line.code];
          if (input) input.value = line.value ?? '';
        });
        setStatus(`Compensation ${context.status} · revisi #${context.revisionId}`, context.status === 'DRAFT' ? 'saved' : 'warning');
      } else {
        setStatus('Belum ada Compensation draft untuk Employee/periode ini.');
      }
    } catch (error) {
      if (id === requestId) {
        context.loadError = true;
        if (retryButton) retryButton.hidden = false;
        setStatus(error.message || 'Gagal memuat Compensation draft.', 'error');
      }
    } finally {
      if (id === requestId) setBusy(false);
    }
  }

  async function save() {
    if (!context.employeeId || !context.effectiveFrom || !context.effectiveTo || !context.canSave || loading || saving) return;
    if (context.revisionId && !['DRAFT', 'PENDING_APPROVAL', 'REJECTED'].includes(context.status)) {
      setStatus(`Revisi ${context.status} tidak dapat ditimpa dari form ini.`, 'warning');
      return;
    }
    const lines = [];
    for (const {code, id, unit} of fields) {
      const input = form.querySelector('#' + id);
      const raw = String(input?.value || '').trim();
      if (!raw) continue;
      const value = Number(raw);
      if (!Number.isFinite(value) || value <= 0 || value > 1000000000000) {
        input?.focus();
        input?.reportValidity();
        setStatus(`Nominal ${code} harus lebih dari 0 dan tidak melebihi batas.`, 'error');
        return;
      }
      lines.push({component_code: code, value_decimal: raw, currency: 'IDR', unit});
    }
    if (!lines.length) {
      setStatus('Isi minimal satu komponen Compensation untuk membuat draft.', 'error');
      return;
    }
    const employee = context.employeeId;
    const revisionId = context.revisionId;
    saving = true;
    setBusy(true);
    setStatus('Menyimpan Compensation DRAFT…', 'saving');
    const replacement = {record_type: 'EMPLOYEE_RATE', site_id: Number(siteId), employee_id: Number(employee),
      position_id: null, effective_from: context.effectiveFrom, effective_to: context.effectiveTo,
      policy_version: 'EMPLOYEE_COMPENSATION_SETUP_V1', reason: 'Komponen Compensation Employee dari Profil & Generate Payroll Existing',
      source_references: [{kind: 'MANUAL_EMPLOYEE_COMPENSATION_SETUP', site_id: Number(siteId), employee_id: Number(employee), period: context.period}],
      lines};
    try {
      const endpoint = revisionId ? `/api/payroll/compensation/${encodeURIComponent(revisionId)}/revise` : '/api/payroll/compensation';
      const payload = revisionId ? {expected_domain_revision: context.stateRevision, replacement} : replacement;
      const response = await fetch(endpoint, {method: 'POST', credentials: 'same-origin', headers: {
        'Content-Type': 'application/json', Accept: 'application/json',
        'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || '',
        'Idempotency-Key': `employee-earning:${crypto.randomUUID()}`,
      }, body: JSON.stringify(payload)});
      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok) throw new Error(body.reason || 'Gagal menyimpan Compensation.');
      context.revisionId = String(body.data.revision_id);
      context.stateRevision = Number(body.data.state_revision || 0);
      context.status = String(body.data.status || 'DRAFT');
      setStatus(`Compensation ${context.status} · revisi #${context.revisionId}. Generate Existing tetap memakai Saved Profile.`, 'saved');
    } catch (error) {
      setStatus(error.message || 'Gagal menyimpan Compensation.', 'error');
    } finally {
      saving = false;
      setBusy(false);
    }
  }

  button.addEventListener('click', save);
  retryButton?.addEventListener('click', () => load({...context, scope: 'employee'}));
  form.addEventListener('input', event => {
    if (fields.some(({id}) => event.target?.id === id) && context.employeeId) setStatus('Perubahan Compensation belum disimpan.', 'dirty');
  });
  window.addEventListener('payroll-profile-employee-change', event => load(event.detail || {}));
  window.addEventListener('payroll-context-period-change', event => {
    if (context.employeeId) load({...context, scope: 'employee', period: event.detail?.period || periodInput?.value || ''});
  });
  window.addEventListener('payroll-policy-scope-change', event => {
    if (event.detail?.scope !== 'employee') {
      button.hidden = true;
      if (retryButton) retryButton.hidden = true;
      if (status) status.hidden = true;
    }
  });
})();
