(() => {
  'use strict';

  const root = document.getElementById('gmiDesign');
  const form = document.getElementById('payrollGenerateForm');
  const button = document.getElementById('btnSaveEmployeeEarningDraft');
  const retryButton = document.getElementById('btnRetryEmployeeEarningDraft');
  const status = document.getElementById('employeeEarningDraftStatus');
  const submitButton = document.getElementById('btnSubmitEmployeeEarningDraft');
  if (!root || !form || !button || button.dataset.initialized) return;
  button.dataset.initialized = 'true';

  const fields = [
    {code: 'BASE', id: 'payrollBaseCompensationEmployee', unit: 'MONTHLY'},
    {code: 'FIX_OT', id: 'payrollFixOtEmployee', unit: 'MONTHLY'},
    {code: 'DAILY_ALLOWANCE', id: 'payrollDailyAllowanceEmployee', unit: 'MONTHLY'},
    {code: 'SHIFT_ALLOWANCE', id: 'payrollShiftAllowanceEmployee', unit: 'MONTHLY'},
    {code: 'TRANSPORT', id: 'payrollTransportEmployee', unit: 'MONTHLY'},
    {code: 'OTHER', id: 'payrollOtherEmployee', unit: 'MONTHLY'},
    {code: 'THR', id: 'payrollThrEmployee', unit: 'MONTHLY'},
    {code: 'BACKPAY_CANDIDATE', id: 'payrollLessSalaryEmployee', unit: 'MONTHLY'},
    {code: 'OVERTIME_DUTY_RATE', id: 'payrollOvertimeDutyRateEmployee', unit: 'DUTY'},
  ];
  const siteId = String(root.dataset.siteId || '');
  const periodInput = root.querySelector('#pdContextPeriod');
  const profileFields = Object.fromEntries(fields.map(field => [field.code, form.querySelector('#' + field.id)]));
  const baseTemplateButton = form.querySelector('#btnUsePositionBaseTemplate');
  const baseTemplateStatus = form.querySelector('#employeeBaseTemplateStatus');
  let context = {employeeId: '', period: '', effectiveFrom: '', effectiveTo: '', positionId: null, revisionId: '', stateRevision: 0, status: '', canSave: false, loadError: false, featureUnavailable: false};
  let baselineReference = null;
  let requestId = 0;
  let loading = false;
  let saving = false;
  let draftDirty = false;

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
    if (submitButton) submitButton.disabled = loading || saving || context.loadError || context.featureUnavailable ||
      !context.revisionId || context.status !== 'DRAFT' || !context.canSave || draftDirty || !profileFields.BASE?.value || root.dataset.canManage === 'false';
    if (retryButton) retryButton.disabled = loading || saving || !context.employeeId;
    if (baseTemplateButton) baseTemplateButton.disabled = loading || saving || !context.positionId || !context.canSave || context.loadError || context.featureUnavailable || !canEditRevision;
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
      effectiveFrom: '', effectiveTo: '', positionId: null, revisionId: '', stateRevision: 0, status: '', canSave: false, loadError: false, featureUnavailable: false};
    baselineReference = null;
    draftDirty = false;
    if (baseTemplateStatus) baseTemplateStatus.textContent = 'Nilai kontrak individual; tidak mengubah Saved Profile atau Generate Existing.';
    clearFields();
    button.hidden = detail.scope !== 'employee' || detail.mode === 'bulk';
    if (submitButton) submitButton.hidden = detail.scope !== 'employee' || detail.mode === 'bulk';
    if (retryButton) retryButton.hidden = true;
    if (status) status.hidden = detail.scope !== 'employee' || detail.mode === 'bulk';
    if (detail.scope !== 'employee') return;
    fields.forEach(({id}) => { const input = form.querySelector('#' + id); if (input) input.closest('[data-compensation-draft-field]').hidden = false; });
    const bulkPersonalOnlyIds = new Set([
      'payrollBaseCompensationEmployee',
      'payrollDailyAllowanceEmployee',
      'payrollTransportEmployee',
      'payrollOtherEmployee',
      'payrollThrEmployee',
      'payrollLessSalaryEmployee',
      'payrollOvertimeDutyRateEmployee',
    ]);
    if (detail.mode === 'bulk') {
      fields.forEach(({id}) => {
        const input = form.querySelector('#' + id);
        if (input && bulkPersonalOnlyIds.has(id)) {
          input.disabled = true;
          input.value = '';
          input.classList.add('pd-input-personal-disabled');
          input.dataset.originalPlaceholder = input.dataset.originalPlaceholder ?? input.placeholder;
          input.placeholder = 'Pilih tepat 1 Employee untuk melihat atau menginput field ini';
        }
      });
      if (baseTemplateButton) baseTemplateButton.disabled = true;
      return;
    }
    fields.forEach(({id}) => {
      const input = form.querySelector('#' + id);
      if (input) {
        input.classList.remove('pd-input-personal-disabled');
        if (input.dataset.originalPlaceholder !== undefined) {
          input.placeholder = input.dataset.originalPlaceholder;
        }
      }
    });
    if (!context.employeeId || !siteId || !/^\d{4}-(0[1-9]|1[0-2])$/.test(context.period)) {
      setStatus('Pilih Employee dan periode terlebih dahulu.');
      setBusy(false);
      return;
    }
    setBusy(true);
    setStatus('Memuat kompensasi…', 'loading');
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
          if (submitButton) submitButton.hidden = true;
          setStatus('Compensation belum aktif. Field Employee ini tidak dapat disimpan.', 'warning');
          return;
        }
        throw new Error(body.reason || 'Gagal memuat Compensation.');
      }
      const data = body.data || {};
      context.canSave = Boolean(data.can_save);
      context.effectiveFrom = data.effective_from || '';
      context.effectiveTo = data.effective_to || '';
      context.positionId = data.position_id || null;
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
        setStatus('Belum ada kompensasi tersimpan untuk Employee/periode ini.');
      }
    } catch (error) {
      if (id === requestId) {
        context.loadError = true;
        if (retryButton) retryButton.hidden = false;
        setStatus(error.message || 'Gagal memuat kompensasi.', 'error');
      }
    } finally {
      if (id === requestId) setBusy(false);
    }
  }

  async function usePositionBaseTemplate() {
    if (!context.positionId || !context.employeeId || loading || saving) return;
    const id = requestId;
    baseTemplateButton.disabled = true;
    if (baseTemplateStatus) baseTemplateStatus.textContent = 'Memuat default Jabatan…';
    try {
      const url = new URL('/api/payroll/compensation/project-rates', location.origin);
      url.searchParams.set('site_id', siteId);
      url.searchParams.set('period', context.period);
      const response = await fetch(url, {credentials: 'same-origin', cache: 'no-store', headers: {Accept: 'application/json'}});
      const body = await response.json().catch(() => ({}));
      if (id !== requestId) return;
      if (!response.ok || !body.ok) throw new Error(body.reason || 'Default Jabatan tidak dapat dimuat.');
      const candidates = (body.data?.rates || []).filter(rate => Number(rate.position_id) === Number(context.positionId)
        && rate.effective_from <= context.effectiveFrom && (!rate.effective_to || rate.effective_to >= context.effectiveTo)
        && (rate.lines || []).some(line => line.code === 'BASE'));
      if (candidates.length !== 1) throw new Error('Default BASE Jabatan untuk seluruh periode tidak tunggal. Isi kontrak Employee secara manual.');
      const rate = candidates[0];
      const base = rate.lines.find(line => line.code === 'BASE');
      profileFields.BASE.value = String(base.value);
      draftDirty = true;
      baselineReference = {kind: 'EXPLICIT_POSITION_BASE_TEMPLATE', site_id: Number(siteId),
        position_id: Number(context.positionId), compensation_revision_id: Number(rate.revision_id),
        compensation_status: rate.status, period: context.period};
      if (baseTemplateStatus) baseTemplateStatus.textContent = `Default Jabatan revisi #${rate.revision_id} (${rate.status}) disalin ke draft Employee; periksa kontrak sebelum Save.`;
      setStatus('BASE dari default Jabatan belum disimpan sebagai kontrak Employee.', 'dirty');
    } catch (error) {
      if (id === requestId && baseTemplateStatus) baseTemplateStatus.textContent = error.message || 'Default Jabatan tidak tersedia.';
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
      setStatus('Isi minimal satu komponen Compensation untuk menyimpan kompensasi.', 'error');
      return;
    }
    const employee = context.employeeId;
    const revisionId = context.revisionId;
    saving = true;
    setBusy(true);
    setStatus('Menyimpan kompensasi…', 'saving');
    const replacement = {record_type: 'EMPLOYEE_RATE', site_id: Number(siteId), employee_id: Number(employee),
      position_id: null, effective_from: context.effectiveFrom, effective_to: context.effectiveTo,
      policy_version: 'EMPLOYEE_COMPENSATION_SETUP_V1', reason: 'Komponen Compensation Employee dari Profil & Generate Payroll Existing',
      source_references: [{kind: 'MANUAL_EMPLOYEE_COMPENSATION_SETUP', site_id: Number(siteId), employee_id: Number(employee), period: context.period},
        ...(baselineReference ? [baselineReference] : [])],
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
      draftDirty = false;
      setStatus(`Compensation ${context.status} · revisi #${context.revisionId}. Generate Existing tetap memakai Saved Profile.`, 'saved');
    } catch (error) {
      setStatus(error.message || 'Gagal menyimpan Compensation.', 'error');
    } finally {
      saving = false;
      setBusy(false);
    }
  }

  async function submit() {
    if (!context.revisionId || context.status !== 'DRAFT' || !context.canSave || loading || saving) return;
    if (!profileFields.BASE?.value) {
      setStatus('Lengkapi BASE kontrak Employee sebelum mengajukan Compensation.', 'error');
      return;
    }
    saving = true;
    setBusy(true);
    setStatus('Mengajukan Compensation untuk persetujuan…', 'saving');
    try {
      const response = await fetch(`/api/payroll/compensation/${encodeURIComponent(context.revisionId)}/submit`, {
        method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json',
          Accept: 'application/json', 'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || '',
          'Idempotency-Key': `employee-earning-submit:${crypto.randomUUID()}`},
        body: JSON.stringify({expected_domain_revision: context.stateRevision}),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok) throw new Error(body.reason || 'Pengajuan Compensation gagal.');
      context.status = String(body.data.status || 'PENDING_APPROVAL');
      context.stateRevision = Number(body.data.state_revision || context.stateRevision);
      setStatus(`Compensation ${context.status} · revisi #${context.revisionId}. Menunggu approver berwenang.`, 'saved');
    } catch (error) {
      setStatus(error.message || 'Pengajuan Compensation gagal.', 'error');
    } finally {
      saving = false;
      setBusy(false);
    }
  }

  button.addEventListener('click', save);
  submitButton?.addEventListener('click', submit);
  baseTemplateButton?.addEventListener('click', usePositionBaseTemplate);
  retryButton?.addEventListener('click', () => load({...context, scope: 'employee'}));
  const confirmDiscard = event => {
    if (saving) { event.preventDefault(); return; }
    if (draftDirty && !window.confirm('Perubahan Compensation Employee belum disimpan. Buang perubahan?')) {
      event.preventDefault();
    }
  };
  window.addEventListener('payroll-policy-scope-change', event => {
    if (event.detail?.scope !== 'employee' || String(event.detail?.employee_id || '') !== context.employeeId) confirmDiscard(event);
  });
  window.addEventListener('payroll-compensation-period-change', event => {
    if (event.detail?.period !== context.period) confirmDiscard(event);
  });
  window.addEventListener('beforeunload', event => {
    if (draftDirty) { event.preventDefault(); event.returnValue = ''; }
  });
  form.addEventListener('input', event => {
    if (event.target?.id === 'payrollBaseCompensationEmployee') baselineReference = null;
    if (fields.some(({id}) => event.target?.id === id)) {
      draftDirty = true;
      if (context.employeeId) setStatus('Perubahan Compensation belum disimpan.', 'dirty');
      setBusy(false);
    }
  });
  window.addEventListener('payroll-profile-employee-change', event => load(event.detail || {}));
  window.addEventListener('payroll-context-period-change', event => {
    if (context.employeeId) load({...context, scope: 'employee', period: event.detail?.period || periodInput?.value || ''});
  });
  window.addEventListener('payroll-policy-scope-change', event => {
    if (event.detail?.scope !== 'employee') {
      button.hidden = true;
      if (submitButton) submitButton.hidden = true;
      if (retryButton) retryButton.hidden = true;
      if (status) status.hidden = true;
    }
  });
})();
