(() => {
  'use strict';

  const root = document.querySelector('[data-employee-bulk-root]');
  if (!root) return;

  const toolbar = root.querySelector('[data-employee-bulk-toolbar]');
  const toggle = root.querySelector('[data-employee-bulk-toggle]');
  if (!toolbar || !toggle) return;

  const checkboxes = Array.from(root.querySelectorAll('[data-employee-bulk-checkbox]'));
  const selectAll = root.querySelector('[data-employee-bulk-select-all]');
  const count = root.querySelector('[data-employee-bulk-count]');
  const menuToggle = root.querySelector('[data-employee-bulk-menu-toggle]');
  const menu = root.querySelector('[data-employee-bulk-menu]');
  const previewUrl = root.dataset.previewUrl || '';
  const movementPreviewUrl = root.dataset.movementPreviewUrl || '';
  const movementExecuteUrl = root.dataset.movementExecuteUrl || '';
  const movementBatchDetailTemplate = root.dataset.movementBatchDetailTemplate || '';
  const lifecyclePreviewUrl = root.dataset.lifecyclePreviewUrl || '';
  const lifecycleExecuteUrl = root.dataset.lifecycleExecuteUrl || '';
  const lifecycleBatchDetailTemplate = root.dataset.lifecycleBatchDetailTemplate || '';
  const accountPreviewUrl = root.dataset.accountPreviewUrl || '';
  const accountExecuteUrl = root.dataset.accountExecuteUrl || '';
  const accountBulkReissueUrl = root.dataset.accountBulkReissueUrl || '';
  const accountBatchDetailTemplate = root.dataset.accountBatchDetailTemplate || '';
  const accountReissueTemplate = root.dataset.accountReissueTemplate || '';
  const csrfToken = root.dataset.csrfToken || document.querySelector('meta[name="csrf-token"]')?.content || '';
  const modal = document.querySelector('[data-employee-bulk-preview-modal]');
  const modalTitle = modal?.querySelector('[data-employee-bulk-preview-title]');
  const modalState = modal?.querySelector('[data-employee-bulk-preview-state]');
  const modalSummary = modal?.querySelector('[data-employee-bulk-preview-summary]');
  const modalList = modal?.querySelector('[data-employee-bulk-preview-list]');
  const phaseNote = modal?.querySelector('[data-employee-bulk-phase-note]');
  const movementExecutePanel = modal?.querySelector('[data-employee-bulk-movement-execute-panel]');
  const movementAck = modal?.querySelector('[data-employee-bulk-movement-ack]');
  const movementExecute = modal?.querySelector('[data-employee-bulk-movement-execute]');
  const movementRefresh = modal?.querySelector('[data-employee-bulk-movement-refresh]');
  const movementModal = document.querySelector('[data-employee-bulk-movement-modal]');
  const movementForm = movementModal?.querySelector('[data-employee-bulk-movement-form]');
  const movementType = movementForm?.querySelector('[data-bulk-movement-type]');
  const movementTargets = movementForm?.querySelector('[data-bulk-movement-targets]');
  const movementFormState = movementForm?.querySelector('[data-bulk-movement-form-state]');
  const lifecycleModal = document.querySelector('[data-employee-bulk-lifecycle-modal]');
  const lifecycleForm = lifecycleModal?.querySelector('[data-employee-bulk-lifecycle-form]');
  const lifecycleTitle = lifecycleModal?.querySelector('[data-employee-bulk-lifecycle-title]');
  const lifecycleNote = lifecycleModal?.querySelector('[data-employee-bulk-lifecycle-note]');
  const lifecycleAction = lifecycleModal?.querySelector('[data-employee-bulk-lifecycle-action]');
  const lifecycleState = lifecycleModal?.querySelector('[data-employee-bulk-lifecycle-state]');
  const resignFields = lifecycleModal?.querySelector('[data-employee-bulk-resign-fields]');
  const archiveFields = lifecycleModal?.querySelector('[data-employee-bulk-archive-fields]');
  const financialBody = lifecycleModal?.querySelector('[data-employee-bulk-financial-body]');
  const lifecycleExecutePanel = modal?.querySelector('[data-employee-bulk-lifecycle-execute-panel]');
  const lifecycleConfirmLabel = modal?.querySelector('[data-employee-bulk-lifecycle-confirm-label]');
  const lifecycleConfirm = modal?.querySelector('[data-employee-bulk-lifecycle-confirm]');
  const lifecycleExecute = modal?.querySelector('[data-employee-bulk-lifecycle-execute]');
  const lifecycleRefresh = modal?.querySelector('[data-employee-bulk-lifecycle-refresh]');
  const accountModal = document.querySelector('[data-employee-account-modal]');
  const accountForm = accountModal?.querySelector('[data-employee-account-form]');
  const accountFormState = accountModal?.querySelector('[data-employee-account-form-state]');
  const accountBulkReissueModal = document.querySelector('[data-employee-account-bulk-reissue-modal]');
  const accountBulkReissueForm = accountBulkReissueModal?.querySelector('[data-employee-account-bulk-reissue-form]');
  const accountBulkReissueState = accountBulkReissueModal?.querySelector('[data-employee-account-bulk-reissue-state]');
  const accountExecutePanel = modal?.querySelector('[data-employee-account-execute-panel]');
  const accountExecute = modal?.querySelector('[data-employee-account-execute]');
  const accountRefresh = modal?.querySelector('[data-employee-account-refresh]');
  let selecting = false;
  let requestPending = false;
  let lastFocused = null;
  let currentMovementBatch = null;
  let currentLifecycleBatch = null;
  let currentAccountBatch = null;
  let oneTimeCredentials = [];

  const selectedIds = () => checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => Number(checkbox.value));
  const selectedRows = () => Array.from(root.querySelectorAll('[data-employee-bulk-row]')).filter((row) => row.querySelector('[data-employee-bulk-checkbox]')?.checked);

  const closeMenu = () => {
    if (!menu || !menuToggle) return;
    menu.hidden = true;
    menuToggle.setAttribute('aria-expanded', 'false');
  };

  const syncSelection = () => {
    const selected = selectedIds().length;
    if (count) count.textContent = `${selected} dipilih`;
    if (menuToggle) {
      menuToggle.disabled = selected === 0 || requestPending;
      menuToggle.setAttribute('aria-label', `Aksi untuk ${selected} Employee terpilih`);
    }
    if (selectAll) {
      selectAll.checked = checkboxes.length > 0 && selected === checkboxes.length;
      selectAll.indeterminate = selected > 0 && selected < checkboxes.length;
    }
    root.querySelectorAll('[data-employee-bulk-row]').forEach((row) => {
      const checkbox = row.querySelector('[data-employee-bulk-checkbox]');
      row.classList.toggle('is-selected', Boolean(checkbox?.checked));
    });
    if (selected === 0) closeMenu();
  };

  const BULK_SELECT_ICON = '<svg data-employee-bulk-icon="off" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="4" stroke="currentColor" stroke-width="2"></rect><polyline points="7.5 12 10.5 15.5 16.5 8.5" stroke="#10b981" style="stroke: #10b981 !important;" stroke-width="2.5"></polyline></svg>';
  const BULK_CANCEL_ICON = '<svg data-employee-bulk-icon="on" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="4" stroke="currentColor" stroke-width="2"></rect><line x1="8" y1="8" x2="16" y2="16" stroke="#ef4444" style="stroke: #ef4444 !important;" stroke-width="2.5"></line><line x1="16" y1="8" x2="8" y2="16" stroke="#ef4444" style="stroke: #ef4444 !important;" stroke-width="2.5"></line></svg>';

  const applyMode = (enabled) => {
    selecting = enabled;
    toolbar.classList.toggle('is-selecting', enabled);
    const bulkIconOff = toggle.querySelector('[data-employee-bulk-icon="off"]');
    const bulkIconOn = toggle.querySelector('[data-employee-bulk-icon="on"]');
    if (bulkIconOff && bulkIconOn) {
      bulkIconOff.hidden = enabled;
      bulkIconOn.hidden = !enabled;
    } else {
      toggle.innerHTML = enabled ? BULK_CANCEL_ICON : BULK_SELECT_ICON;
    }
    toggle.title = enabled ? 'Batal pilih' : 'Pilih banyak (Bulk select)';
    toggle.setAttribute('aria-label', enabled ? 'Batal pilih' : 'Pilih banyak');
    toggle.setAttribute('aria-pressed', enabled ? 'true' : 'false');
    root.querySelectorAll('[data-employee-bulk-normal]').forEach((node) => {
      node.hidden = enabled;
    });
    root.querySelectorAll('[data-employee-bulk-hidden]').forEach((node) => {
      node.hidden = !enabled;
    });
    if (!enabled) {
      checkboxes.forEach((checkbox) => { checkbox.checked = false; });
      if (selectAll) {
        selectAll.checked = false;
        selectAll.indeterminate = false;
      }
      closeMenu();
    }
    syncSelection();
    if (enabled) checkboxes[0]?.focus();
  };

  const leaveSelection = () => {
    const selected = selectedIds().length;
    if (selected > 0 && !window.confirm(`Batalkan mode pilih dan kosongkan ${selected} Employee yang sudah dipilih?`)) {
      return false;
    }
    applyMode(false);
    return true;
  };

  const setModalOpen = (open) => {
    if (!modal) return;
    modal.hidden = !open;
    modal.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) {
      modal.querySelector('[data-employee-bulk-preview-close]')?.focus();
    } else {
      oneTimeCredentials = [];
      modalList?.replaceChildren();
      lastFocused?.focus?.();
    }
  };

  const setMovementModalOpen = (open) => {
    if (!movementModal) return;
    movementModal.hidden = !open;
    movementModal.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.style.overflow = open ? 'hidden' : '';
    if (open) {
      const dateInput = movementForm?.querySelector('[name="effective_date"]');
      if (dateInput && !dateInput.value) dateInput.value = new Date().toISOString().slice(0, 10);
      movementType?.focus();
    } else {
      lastFocused?.focus?.();
    }
  };

  const financialInput = (employeeId, field) => {
    const input = document.createElement('input');
    input.className = 'input';
    input.type = 'number';
    input.min = '0';
    input.step = '0.01';
    input.value = '0';
    input.dataset.employeeId = String(employeeId);
    input.dataset.financialField = field;
    return input;
  };

  const refreshFinancialTotal = (row) => {
    const value = (field) => Math.max(Number(row.querySelector(`[data-financial-field="${field}"]`)?.value || 0), 0);
    const total = value('merit_pay') + value('severance') + value('compensation_pay') + (value('time_off_compensation') * value('amount_per_day'));
    const target = row.querySelector('[data-financial-total]');
    if (target) target.textContent = new Intl.NumberFormat('id-ID').format(total);
  };

  const renderFinancialRows = () => {
    if (!financialBody) return;
    financialBody.replaceChildren();
    selectedRows().forEach((employeeRow) => {
      const employeeId = Number(employeeRow.dataset.employeeId);
      const row = document.createElement('tr');
      row.dataset.financialEmployee = String(employeeId);
      const identity = document.createElement('td');
      appendText(identity, 'strong', employeeRow.dataset.employeeName || '-');
      appendText(identity, 'small', employeeRow.dataset.employeeNumber || '-');
      row.appendChild(identity);
      ['merit_pay', 'severance', 'compensation_pay', 'time_off_compensation', 'amount_per_day'].forEach((field) => {
        const cell = document.createElement('td');
        const input = financialInput(employeeId, field);
        input.addEventListener('input', () => refreshFinancialTotal(row));
        cell.appendChild(input);
        row.appendChild(cell);
      });
      const total = document.createElement('td');
      total.dataset.financialTotal = '';
      total.textContent = '0';
      row.appendChild(total);
      financialBody.appendChild(row);
    });
  };

  const setLifecycleModalOpen = (open, action = '') => {
    if (!lifecycleModal || !lifecycleForm) return;
    lifecycleModal.hidden = !open;
    lifecycleModal.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.style.overflow = open ? 'hidden' : '';
    if (!open) {
      lastFocused?.focus?.();
      return;
    }
    lifecycleForm.reset();
    if (lifecycleAction) lifecycleAction.value = action;
    if (resignFields) resignFields.hidden = action !== 'resign';
    if (archiveFields) archiveFields.hidden = action !== 'archive';
    if (lifecycleTitle) lifecycleTitle.textContent = action === 'resign' ? 'Siapkan Employee Exit terpilih' : 'Siapkan Nonaktifkan / Arsipkan';
    if (lifecycleNote) lifecycleNote.textContent = action === 'resign'
      ? 'Employee Exit akan menutup Assignment aktif, menonaktifkan akun, memperbarui lifecycle sesuai klasifikasi, dan menyimpan nilai finansial berbeda untuk setiap Employee.'
      : 'Archive adalah soft archive untuk Draft/inactive tanpa dependency. Hard delete tidak digunakan.';
    if (action === 'resign') {
      const dateInput = lifecycleForm.querySelector('[name="exit_date"]');
      if (dateInput) dateInput.value = new Date().toISOString().slice(0, 10);
      renderFinancialRows();
      dateInput?.focus();
    } else {
      lifecycleForm.querySelector('[name="archive_reason"]')?.focus();
    }
    if (lifecycleState) lifecycleState.textContent = '';
  };

  const setAccountModalOpen = (open) => {
    if (!accountModal || !accountForm) return;
    accountModal.hidden = !open;
    accountModal.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.style.overflow = open ? 'hidden' : '';
    if (!open) {
      lastFocused?.focus?.();
      return;
    }
    accountForm.reset();
    if (accountFormState) accountFormState.textContent = '';
    accountForm.querySelector('[name="private_delivery_acknowledged"]')?.focus();
  };

  const setAccountBulkReissueModalOpen = (open) => {
    if (!accountBulkReissueModal || !accountBulkReissueForm) return;
    accountBulkReissueModal.hidden = !open;
    accountBulkReissueModal.setAttribute('aria-hidden', open ? 'false' : 'true');
    document.body.style.overflow = open ? 'hidden' : '';
    if (!open) {
      lastFocused?.focus?.();
      return;
    }
    accountBulkReissueForm.reset();
    if (accountBulkReissueState) accountBulkReissueState.textContent = '';
    accountBulkReissueForm.querySelector('[name="private_delivery_acknowledged"]')?.focus();
  };

  const targetKeysForType = (type) => ({
    PROMOTION: ['position', 'job-level'],
    DEMOTION: ['position', 'job-level'],
    MUTATION: ['department', 'position'],
    ROTATION: ['department', 'position'],
    EMPLOYMENT_STATUS_CHANGE: ['employment-status'],
  }[type] || []);

  const syncMovementTargets = () => {
    if (!movementTargets) return;
    const visible = new Set(targetKeysForType(movementType?.value || ''));
    movementTargets.hidden = visible.size === 0;
    movementTargets.querySelectorAll('[data-movement-target]').forEach((field) => {
      const enabled = visible.has(field.dataset.movementTarget || '');
      field.hidden = !enabled;
      field.querySelectorAll('select,input').forEach((input) => {
        input.disabled = !enabled;
        if (!enabled) input.value = '';
      });
    });
  };

  const selectedOptionItem = (fieldName, selector) => {
    const input = movementForm?.querySelector(selector);
    if (!input?.value) return null;
    const option = input.options?.[input.selectedIndex];
    return {
      field_name: fieldName,
      after_value: input.value,
      after_display: option?.textContent?.trim() || input.value,
      value_type: 'integer',
    };
  };

  const buildMovementItems = (type) => {
    if (['PROMOTION', 'DEMOTION'].includes(type)) {
      return [
        selectedOptionItem('position_id', '[name="position_id"]'),
        selectedOptionItem('job_level_id', '[name="job_level_id"]'),
      ].filter(Boolean);
    }
    if (['MUTATION', 'ROTATION'].includes(type)) {
      return [
        selectedOptionItem('department_id', '[name="department_id"]'),
        selectedOptionItem('position_id', '[name="position_id"]'),
      ].filter(Boolean);
    }
    if (type === 'EMPLOYMENT_STATUS_CHANGE') {
      const input = movementForm?.querySelector('[name="employment_status"]');
      return input?.value ? [{ field_name: 'employment_status', after_value: input.value, after_display: input.options[input.selectedIndex]?.textContent?.trim() || input.value, value_type: 'text' }] : [];
    }
    return [];
  };

  const statusLabel = (outcome) => ({
    eligible: 'Dapat dilanjutkan',
    blocked: 'Diblokir',
    unchanged: 'Tidak berubah',
  }[outcome] || outcome || '-');

  const appendText = (parent, tag, value, className) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.textContent = value;
    parent.appendChild(node);
    return node;
  };

  const renderPreview = (data) => {
    if (!modal || !modalList || !modalSummary || !modalState) return;
    if (modalTitle) modalTitle.textContent = `Preview ${data.action_label || 'aksi kolektif'}`;
    const isMovementPhaseI = data.phase === 'I' && data.action === 'movement';
    const isLifecyclePhaseJ = data.phase === 'J' && ['resign', 'archive'].includes(data.action);
    const isAccountPhaseK = data.phase === 'K' && data.action === 'account_provision';
    if (isMovementPhaseI) {
      modalState.textContent = `Preview tersimpan sebagai batch ${data.batch_id} dan berlaku sampai ${data.preview_expires_at}. Draft hanya dapat dibuat bila seluruh baris eligible.`;
      if (phaseNote) phaseNote.textContent = 'Preview Phase I menyimpan metadata batch/audit, tetapi belum mengubah Employee atau membuat Movement. Execute hanya membuat Draft; workflow Submit, Approve, dan Apply tetap terpisah.';
      currentMovementBatch = {
        batchId: data.batch_id,
        previewToken: data.preview_token,
        previewDigest: data.preview_digest,
        idempotencyKey: null,
      };
      currentLifecycleBatch = null;
      currentAccountBatch = null;
    } else if (isLifecyclePhaseJ) {
      modalState.textContent = `Preview lifecycle tersimpan sebagai batch ${data.batch_id} dan berlaku sampai ${data.preview_expires_at}. Seluruh baris harus eligible agar transaksi dapat dijalankan.`;
      if (phaseNote) phaseNote.textContent = data.action === 'resign'
        ? 'Phase J: Employee Exit akan mengubah lifecycle sesuai klasifikasi, menutup Assignment aktif, dan menonaktifkan akun secara atomic. Nilai finansial berasal dari grid per Employee.'
        : 'Phase J: Archive memakai soft archive dan mempertahankan seluruh riwayat. Hard delete tidak tersedia.';
      currentLifecycleBatch = {
        batchId: data.batch_id,
        action: data.action,
        previewToken: data.preview_token,
        previewDigest: data.preview_digest,
        typedConfirmation: data.typed_confirmation,
        idempotencyKey: null,
      };
      currentMovementBatch = null;
      currentAccountBatch = null;
    } else if (isAccountPhaseK) {
      modalState.textContent = `Preview provisioning tersimpan sebagai batch ${data.batch_id} dan berlaku sampai ${data.preview_expires_at}. Password hanya tersedia sekali setelah execute berhasil.`;
      if (phaseNote) phaseNote.textContent = 'Akun baru berstatus Registered - Setup pending dengan password unik yang berlaku maksimal 72 jam. Employee menyelesaikan foto referensi dan mengganti password saat login pertama sebelum dapat membuka dashboard. Employee, Assignment, PKWT, Attendance, dan Payroll tidak diubah.';
      currentAccountBatch = {
        batchId: data.batch_id,
        previewToken: data.preview_token,
        previewDigest: data.preview_digest,
        idempotencyKey: null,
      };
      currentMovementBatch = null;
      currentLifecycleBatch = null;
    } else {
      modalState.textContent = `Batas aksi ${data.limit}; hasil ini read-only dan tombol eksekusi belum tersedia pada Phase H.`;
      if (phaseNote) phaseNote.textContent = 'Preview Phase H hanya membaca kesiapan data dan tidak mengubah Employee, akun, Assignment, Attendance, atau Payroll.';
      currentMovementBatch = null;
      currentLifecycleBatch = null;
      currentAccountBatch = null;
    }
    modalSummary.hidden = false;
    const counts = {
      selected: data.selected_count,
      eligible: data.eligible_count,
      blocked: data.blocked_count,
      unchanged: data.unchanged_count,
    };
    Object.entries(counts).forEach(([key, value]) => {
      const target = modalSummary.querySelector(`[data-preview-count="${key}"]`);
      if (target) target.textContent = String(value ?? 0);
    });
    modalList.replaceChildren();
    (data.items || []).forEach((item) => {
      const card = document.createElement('article');
      card.className = 'employee-bulk-preview-item';

      const identity = document.createElement('div');
      appendText(identity, 'strong', item.full_name || '-');
      appendText(identity, 'small', `${item.employee_number || '-'} · ${item.work_email || 'email belum tersedia'}`);
      appendText(identity, 'small', `Status: ${item.employment_status || '-'} · Akun: ${(item.account_state || '-').replaceAll('_', ' ')}`);
      card.appendChild(identity);

      appendText(card, 'span', statusLabel(item.outcome), `employee-bulk-outcome is-${item.outcome || 'unknown'}`);

      const reasons = document.createElement('div');
      reasons.className = 'employee-bulk-reasons';
      const issues = [...(item.blockers || []), ...(item.warnings || [])];
      if (!issues.length) {
        appendText(reasons, 'p', 'Tidak ada blocker yang terdeteksi pada preview ini.');
      } else {
        issues.forEach((issue) => appendText(reasons, 'p', `• ${issue.message || issue.code || 'Perlu ditinjau'}`));
      }
      card.appendChild(reasons);
      const movementItems = item.movement_preview?.items || [];
      if (movementItems.length) {
        appendText(
          reasons,
          'p',
          `Target: ${movementItems.map((movementItem) => `${movementItem.field_name}: ${movementItem.before_display || '-'} → ${movementItem.after_display || movementItem.after_value || '-'}`).join('; ')}`
        );
      }
      const lifecyclePreview = item.preview || {};
      if (isLifecyclePhaseJ && data.action === 'resign') {
        const impact = lifecyclePreview.impact || {};
        appendText(reasons, 'p', `Total finansial: Rp ${new Intl.NumberFormat('id-ID').format(lifecyclePreview.total_amount || 0)}.`);
        appendText(reasons, 'p', `Dampak: ${impact.active_assignments_to_end || 0} Assignment ditutup; akun ${impact.account_will_disable ? 'dinonaktifkan' : 'tidak aktif/tidak tersedia'}; ${impact.payroll_records_for_review || 0} record Payroll ditandai untuk review.`);
      }
      if (isLifecyclePhaseJ && data.action === 'archive') {
        appendText(reasons, 'p', 'Soft archive: root Employee disembunyikan tanpa menghapus child/history.');
      }
      modalList.appendChild(card);
    });
    if (movementExecutePanel) movementExecutePanel.hidden = !isMovementPhaseI || !data.execute_available;
    if (movementAck) {
      movementAck.checked = false;
      movementAck.closest('label').hidden = false;
    }
    if (movementExecute) {
      movementExecute.disabled = true;
      movementExecute.hidden = false;
    }
    if (movementRefresh) movementRefresh.hidden = true;
    if (lifecycleExecutePanel) lifecycleExecutePanel.hidden = !isLifecyclePhaseJ || !data.execute_available;
    if (lifecycleConfirm) {
      lifecycleConfirm.value = '';
      lifecycleConfirm.placeholder = data.typed_confirmation || '';
      lifecycleConfirm.closest('label').hidden = false;
    }
    if (lifecycleConfirmLabel) lifecycleConfirmLabel.textContent = `Ketik persis: ${data.typed_confirmation || '-'}`;
    if (lifecycleExecute) {
      lifecycleExecute.disabled = true;
      lifecycleExecute.hidden = false;
      lifecycleExecute.textContent = data.action === 'archive' ? 'Arsipkan seluruh Employee' : 'Proses seluruh Employee Exit';
    }
    if (lifecycleRefresh) lifecycleRefresh.hidden = true;
    if (accountExecutePanel) accountExecutePanel.hidden = !isAccountPhaseK || !data.execute_available;
    if (accountExecute) {
      accountExecute.disabled = !isAccountPhaseK || !data.execute_available;
      accountExecute.hidden = false;
      accountExecute.textContent = `Daftarkan ${data.eligible_count || 0} akun eligible`;
    }
    if (accountRefresh) accountRefresh.hidden = true;
  };

  const previewAction = async (action, trigger) => {
    const employeeIds = selectedIds();
    if (!employeeIds.length || requestPending || !previewUrl) return;
    requestPending = true;
    syncSelection();
    closeMenu();
    lastFocused = trigger;
    if (modalTitle) modalTitle.textContent = 'Memeriksa Employee terpilih';
    if (modalState) modalState.textContent = 'Memuat preview eligibility…';
    if (modalSummary) modalSummary.hidden = true;
    if (movementExecutePanel) movementExecutePanel.hidden = true;
    if (lifecycleExecutePanel) lifecycleExecutePanel.hidden = true;
    if (accountExecutePanel) accountExecutePanel.hidden = true;
    currentMovementBatch = null;
    currentLifecycleBatch = null;
    currentAccountBatch = null;
    modalList?.replaceChildren();
    setModalOpen(true);
    try {
      const response = await fetch(previewUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
        },
        body: JSON.stringify({ action, employee_ids: employeeIds }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) {
        throw new Error(payload.message || 'Preview tidak dapat dimuat.');
      }
      renderPreview(payload.data || {});
    } catch (error) {
      if (modalTitle) modalTitle.textContent = 'Preview tidak tersedia';
      if (modalState) modalState.textContent = error?.message || 'Terjadi gangguan saat memuat preview.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const previewMovement = async (movement) => {
    const employeeIds = selectedIds();
    if (!employeeIds.length || requestPending || !movementPreviewUrl) return;
    requestPending = true;
    syncSelection();
    if (movementFormState) movementFormState.textContent = 'Memeriksa Movement untuk seluruh Employee terpilih…';
    try {
      const response = await fetch(movementPreviewUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
        },
        body: JSON.stringify({ employee_ids: employeeIds, movement }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Preview Movement tidak dapat dibuat.');
      setMovementModalOpen(false);
      lastFocused = movementForm?.querySelector('button[type="submit"]') || lastFocused;
      renderPreview(payload.data || {});
      setModalOpen(true);
    } catch (error) {
      if (movementFormState) movementFormState.textContent = error?.message || 'Preview Movement gagal.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const financialPayload = () => {
    const result = {};
    financialBody?.querySelectorAll('[data-financial-employee]').forEach((row) => {
      const values = {};
      row.querySelectorAll('[data-financial-field]').forEach((input) => {
        values[input.dataset.financialField] = input.value || '0';
      });
      result[row.dataset.financialEmployee] = values;
    });
    return result;
  };

  const previewLifecycle = async (action, request) => {
    const employeeIds = selectedIds();
    if (!employeeIds.length || requestPending || !lifecyclePreviewUrl) return;
    requestPending = true;
    syncSelection();
    if (lifecycleState) lifecycleState.textContent = 'Memeriksa eligibility, dependency, dan versi data seluruh Employee…';
    try {
      const response = await fetch(lifecyclePreviewUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken },
        body: JSON.stringify({ action, employee_ids: employeeIds, request }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Preview lifecycle tidak dapat dibuat.');
      setLifecycleModalOpen(false);
      renderPreview(payload.data || {});
      setModalOpen(true);
    } catch (error) {
      if (lifecycleState) lifecycleState.textContent = error?.message || 'Preview lifecycle gagal.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const previewAccount = async () => {
    const employeeIds = selectedIds();
    const acknowledged = accountForm?.querySelector('[name="private_delivery_acknowledged"]')?.checked === true;
    if (!employeeIds.length || requestPending || !accountPreviewUrl) return;
    if (!acknowledged) {
      if (accountFormState) accountFormState.textContent = 'Konfirmasi penyampaian kredensial melalui jalur privat wajib dicentang.';
      return;
    }
    requestPending = true;
    syncSelection();
    if (accountFormState) accountFormState.textContent = 'Memeriksa email, lifecycle, akun bisnis, dan status akun Employee terpilih…';
    try {
      const response = await fetch(accountPreviewUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken },
        body: JSON.stringify({ employee_ids: employeeIds, private_delivery_acknowledged: true }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Preview provisioning akun tidak dapat dibuat.');
      setAccountModalOpen(false);
      renderPreview(payload.data || {});
      setModalOpen(true);
    } catch (error) {
      if (accountFormState) accountFormState.textContent = error?.message || 'Preview provisioning akun gagal.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const renderCredentialCards = (credentials, heading) => {
    if (!modalList) return;
    oneTimeCredentials = Array.isArray(credentials) ? credentials.map((item) => ({ ...item })) : [];
    modalList.replaceChildren();
    oneTimeCredentials.forEach((item, index) => {
      const card = document.createElement('article');
      card.className = 'employee-account-credential';
      appendText(card, 'strong', item.full_name || item.employee_number || `Employee ${item.employee_id}`);
      appendText(card, 'small', `${item.employee_number || '-'} · ${item.work_email || '-'}`);
      appendText(card, 'small', `Berlaku sampai ${item.credential_expires_at || '-'} · akses masih Setup pending`);
      const secret = document.createElement('code');
      secret.hidden = true;
      secret.setAttribute('aria-live', 'polite');
      card.appendChild(secret);
      const reveal = document.createElement('button');
      reveal.className = 'btn secondary';
      reveal.type = 'button';
      reveal.textContent = 'Tampilkan & salin';
      reveal.addEventListener('click', async () => {
        const password = oneTimeCredentials[index]?.temporary_password || '';
        if (!password) {
          reveal.textContent = 'Password tidak tersedia — buat ulang';
          reveal.disabled = true;
          return;
        }
        secret.textContent = password;
        secret.hidden = false;
        try {
          await navigator.clipboard.writeText(password);
          reveal.textContent = 'Tersalin — tetap tampil di sesi ini';
        } catch (_error) {
          reveal.textContent = 'Ditampilkan — salin manual';
        }
      });
      card.appendChild(reveal);
      modalList.appendChild(card);
    });
    if (!oneTimeCredentials.length) {
      appendText(modalList, 'p', 'Tidak ada password baru pada response ini. Jika response sebelumnya hilang, gunakan Reset password per Employee.');
    }
    if (modalTitle) modalTitle.textContent = heading;
  };

  const renderAccountExecution = (data) => {
    if (!modalState) return;
    const credentials = data.credentials || [];
    modalState.textContent = `${data.created_count || credentials.length} akun dibuat sebagai Registered - Setup pending. Password tidak disimpan dan hanya tersedia pada response sukses ini.`;
    if (phaseNote) phaseNote.textContent = 'Sampaikan satu per satu melalui jalur privat. Akses dashboard tersedia setelah Employee menyelesaikan foto referensi dan penggantian password saat login pertama.';
    renderCredentialCards(credentials, 'Akun berhasil didaftarkan');
    if (modalSummary) modalSummary.hidden = true;
    if (accountExecutePanel) accountExecutePanel.hidden = false;
    if (accountExecute) accountExecute.hidden = true;
    if (accountRefresh) accountRefresh.hidden = false;
  };

  const executeAccount = async () => {
    if (!currentAccountBatch || requestPending || !accountExecuteUrl) return;
    if (!window.confirm('Daftarkan seluruh akun eligible sekarang? Setiap password bersifat unik, berlaku maksimal 72 jam, dan harus disampaikan melalui jalur privat.')) return;
    requestPending = true;
    if (accountExecute) accountExecute.disabled = true;
    currentAccountBatch.idempotencyKey ||= globalThis.crypto?.randomUUID?.() || `account-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    if (modalState) modalState.textContent = 'Mendaftarkan akun secara atomic…';
    try {
      const response = await fetch(accountExecuteUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
          'Idempotency-Key': currentAccountBatch.idempotencyKey,
        },
        body: JSON.stringify({ preview_token: currentAccountBatch.previewToken, preview_digest: currentAccountBatch.previewDigest }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Provisioning akun tidak dapat dijalankan.');
      renderAccountExecution(payload.data || {});
    } catch (error) {
      if (modalState) modalState.textContent = error?.message || 'Provisioning gagal; tidak ada akun parsial.';
      if (accountExecute) accountExecute.disabled = false;
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const reissueAccount = async (button) => {
    if (requestPending || !accountReissueTemplate) return;
    const employeeId = Number(button.dataset.employeeId || 0);
    if (!employeeId) return;
    const name = button.dataset.employeeName || button.dataset.employeeNumber || 'Employee ini';
    if (!window.confirm(`Reset password untuk ${name}? Password sebelumnya langsung tidak berlaku dan seluruh sesi aktif akun tersebut akan dicabut.`)) return;
    requestPending = true;
    lastFocused = button;
    oneTimeCredentials = [];
    if (modalTitle) modalTitle.textContent = 'Membuat ulang password sementara';
    if (modalState) modalState.textContent = 'Memproses dan mencabut password sebelumnya…';
    if (modalSummary) modalSummary.hidden = true;
    if (movementExecutePanel) movementExecutePanel.hidden = true;
    if (lifecycleExecutePanel) lifecycleExecutePanel.hidden = true;
    if (accountExecutePanel) accountExecutePanel.hidden = true;
    modalList?.replaceChildren();
    setModalOpen(true);
    const url = accountReissueTemplate.replace('__EMPLOYEE_ID__', String(employeeId));
    const idempotencyKey = globalThis.crypto?.randomUUID?.() || `reissue-${employeeId}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    try {
      const response = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
          'Idempotency-Key': idempotencyKey,
        },
        body: '{}',
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Password sementara tidak dapat dibuat ulang.');
      const result = payload.data || {};
      if (modalState) modalState.textContent = 'Password sebelumnya dan sesi aktif telah dicabut. Password baru hanya tersedia pada response ini.';
      if (phaseNote) phaseNote.textContent = 'Sampaikan password sementara melalui jalur privat; email tidak dikirim. Employee kembali berstatus Setup pending dan wajib mengganti password saat login berikutnya. Foto referensi yang sudah ada tetap digunakan.';
      renderCredentialCards([result], 'Password sementara berhasil dibuat ulang');
    } catch (error) {
      if (modalTitle) modalTitle.textContent = 'Buat ulang password gagal';
      if (modalState) modalState.textContent = error?.message || 'Password sementara tidak dapat dibuat ulang.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const reissueSelectedAccounts = async () => {
    const employeeIds = selectedIds();
    const acknowledged = accountBulkReissueForm?.querySelector('[name="private_delivery_acknowledged"]')?.checked === true;
    if (!employeeIds.length || requestPending || !accountBulkReissueUrl) return;
    if (!acknowledged) {
      if (accountBulkReissueState) accountBulkReissueState.textContent = 'Konfirmasi penyampaian kredensial melalui jalur privat wajib dicentang.';
      return;
    }
    if (!window.confirm(`Reset password untuk ${employeeIds.length} Employee terpilih? Password sebelumnya langsung tidak berlaku dan seluruh sesi aktif akan dicabut.`)) return;
    requestPending = true;
    syncSelection();
    if (accountBulkReissueState) accountBulkReissueState.textContent = 'Memeriksa seluruh akun dan mereset password secara atomic…';
    try {
      const response = await fetch(accountBulkReissueUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
          'Idempotency-Key': globalThis.crypto?.randomUUID?.() || `bulk-reissue-${Date.now()}-${Math.random().toString(16).slice(2)}`,
        },
        body: JSON.stringify({ employee_ids: employeeIds, private_delivery_acknowledged: true }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Reset password bulk tidak dapat dijalankan.');
      const result = payload.data || {};
      setAccountBulkReissueModalOpen(false);
      if (modalTitle) modalTitle.textContent = 'Password sementara berhasil dibuat ulang';
      if (modalState) modalState.textContent = `${result.reset_count || 0} password berhasil direset secara atomic. Password lama dan sesi aktif telah dicabut; password baru hanya tersedia pada response ini.`;
      if (modalSummary) modalSummary.hidden = true;
      if (phaseNote) phaseNote.textContent = 'Sampaikan setiap password sementara melalui jalur privat. Employee kembali berstatus Setup pending dan wajib mengganti password saat login berikutnya.';
      if (movementExecutePanel) movementExecutePanel.hidden = true;
      if (lifecycleExecutePanel) lifecycleExecutePanel.hidden = true;
      if (accountExecutePanel) accountExecutePanel.hidden = true;
      setModalOpen(true);
      renderCredentialCards(result.credentials || [], 'Password sementara berhasil dibuat ulang');
    } catch (error) {
      if (accountBulkReissueState) accountBulkReissueState.textContent = error?.message || 'Reset password bulk gagal; tidak ada akun yang berubah parsial.';
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const renderLifecycleExecution = (data) => {
    if (!modalList || !modalState) return;
    modalState.textContent = `${data.completed_count || 0} Employee selesai diproses secara atomic dalam batch ${data.batch_id}. Hard delete tidak digunakan.`;
    if (modalTitle) modalTitle.textContent = data.action === 'archive' ? 'Employee berhasil diarsipkan' : 'Employee Exit berhasil diproses';
    if (phaseNote) phaseNote.textContent = data.action === 'archive'
      ? 'Seluruh Employee diproses dengan soft archive; data dan history tetap dipertahankan.'
      : 'Lifecycle, Assignment aktif, akun, employment period, history, dan Employee Exit record telah diperbarui dalam satu transaksi.';
    modalList.replaceChildren();
    (data.results || []).forEach((item) => {
      const card = document.createElement('article');
      card.className = 'employee-bulk-preview-item';
      const identity = document.createElement('div');
      appendText(identity, 'strong', item.employee_number || `Employee ${item.employee_id}`);
      appendText(identity, 'small', `Employee ID ${item.employee_id}`);
      card.appendChild(identity);
      appendText(card, 'span', data.action === 'archive' ? 'ARCHIVED' : 'RESIGNED', 'employee-bulk-outcome');
      const details = document.createElement('div');
      details.className = 'employee-bulk-reasons';
      appendText(details, 'p', data.action === 'archive'
        ? `Soft archive event ${item.lifecycle_event_id || '-'}.`
        : `Employee Exit ${item.resignation_id || '-'} · Total Rp ${new Intl.NumberFormat('id-ID').format(item.total_amount || 0)}.`);
      card.appendChild(details);
      modalList.appendChild(card);
    });
    if (modalSummary) modalSummary.hidden = true;
    if (lifecycleExecutePanel) lifecycleExecutePanel.hidden = false;
    if (lifecycleConfirm) lifecycleConfirm.closest('label').hidden = true;
    if (lifecycleExecute) lifecycleExecute.hidden = true;
    if (lifecycleRefresh) lifecycleRefresh.hidden = false;
  };

  const executeLifecycle = async () => {
    if (!currentLifecycleBatch || requestPending || !lifecycleExecuteUrl) return;
    if (lifecycleConfirm?.value.trim() !== currentLifecycleBatch.typedConfirmation) return;
    if (!window.confirm('Jalankan seluruh perubahan lifecycle secara atomic? Perubahan akan dibatalkan seluruhnya bila satu Employee gagal.')) return;
    requestPending = true;
    if (lifecycleExecute) lifecycleExecute.disabled = true;
    currentLifecycleBatch.idempotencyKey ||= globalThis.crypto?.randomUUID?.() || `lifecycle-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    if (modalState) modalState.textContent = 'Menjalankan transaksi lifecycle atomic…';
    try {
      const response = await fetch(lifecycleExecuteUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
          'Idempotency-Key': currentLifecycleBatch.idempotencyKey,
        },
        body: JSON.stringify({
          preview_token: currentLifecycleBatch.previewToken,
          preview_digest: currentLifecycleBatch.previewDigest,
          typed_confirmation: lifecycleConfirm.value.trim(),
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Aksi lifecycle tidak dapat dijalankan.');
      renderLifecycleExecution(payload.data || {});
    } catch (error) {
      if (modalState) modalState.textContent = error?.message || 'Transaksi gagal; tidak ada hasil parsial.';
      if (lifecycleExecute) lifecycleExecute.disabled = false;
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const refreshLifecycleBatch = () => window.location.reload();

  const renderMovementExecution = (data) => {
    if (!modalList || !modalState) return;
    modalState.textContent = `${data.created_count || 0} Movement Draft berhasil dibuat dalam batch ${data.batch_id}. Tidak ada request yang di-submit, approve, atau apply otomatis.`;
    if (modalTitle) modalTitle.textContent = 'Movement Draft berhasil dibuat';
    if (phaseNote) phaseNote.textContent = 'Phase I selesai untuk batch ini. Setiap hasil tetap berstatus Draft dan dapat ditinjau pada workspace Movement & Status.';
    modalList.replaceChildren();
    (data.requests || []).forEach((item) => {
      const card = document.createElement('article');
      card.className = 'employee-bulk-preview-item';
      const identity = document.createElement('div');
      appendText(identity, 'strong', item.movement_number || `Movement ${item.movement_request_id}`);
      appendText(identity, 'small', `Employee ID ${item.employee_id}`);
      card.appendChild(identity);
      appendText(card, 'span', item.request_status || 'DRAFT', 'employee-bulk-outcome');
      const details = document.createElement('div');
      details.className = 'employee-bulk-reasons';
      appendText(details, 'p', 'Draft menunggu review dan Submit melalui workflow Movement.');
      card.appendChild(details);
      modalList.appendChild(card);
    });
    if (modalSummary) modalSummary.hidden = true;
    if (movementExecutePanel) movementExecutePanel.hidden = false;
    if (movementAck) movementAck.closest('label').hidden = true;
    if (movementExecute) movementExecute.hidden = true;
    if (movementRefresh) movementRefresh.hidden = false;
  };

  const executeMovement = async () => {
    if (!currentMovementBatch || requestPending || !movementExecuteUrl || !movementAck?.checked) return;
    if (!window.confirm('Buat seluruh Movement sebagai Draft? Submit, Approve, dan Apply tidak dijalankan otomatis.')) return;
    requestPending = true;
    if (movementExecute) movementExecute.disabled = true;
    if (modalState) modalState.textContent = 'Membuat Movement Draft secara atomic…';
    currentMovementBatch.idempotencyKey ||= (
      globalThis.crypto?.randomUUID?.()
      || `movement-${Date.now()}-${Math.random().toString(16).slice(2)}`
    );
    try {
      const response = await fetch(movementExecuteUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfToken,
          'Idempotency-Key': currentMovementBatch.idempotencyKey,
        },
        body: JSON.stringify({
          preview_token: currentMovementBatch.previewToken,
          preview_digest: currentMovementBatch.previewDigest,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Movement Draft tidak dapat dibuat.');
      renderMovementExecution(payload.data || {});
    } catch (error) {
      if (modalState) modalState.textContent = error?.message || 'Pembuatan Movement Draft gagal; tidak ada Draft parsial.';
      if (movementExecute) movementExecute.disabled = false;
    } finally {
      requestPending = false;
      syncSelection();
    }
  };

  const refreshMovementBatch = async () => {
    if (!currentMovementBatch?.batchId || !movementBatchDetailTemplate) return;
    const url = movementBatchDetailTemplate.replace('__BATCH_ID__', String(currentMovementBatch.batchId));
    try {
      const response = await fetch(url, { credentials: 'same-origin' });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || 'Status batch tidak dapat dimuat.');
      const data = payload.data || {};
      if (modalState) modalState.textContent = `Status batch ${data.batch_id}: ${data.batch_status}. Event audit: ${(data.events || []).length}.`;
    } catch (error) {
      if (modalState) modalState.textContent = error?.message || 'Status batch tidak dapat dimuat.';
    }
  };

  toggle.addEventListener('click', () => {
    if (selecting) {
      leaveSelection();
      return;
    }
    applyMode(true);
  });

  checkboxes.forEach((checkbox) => checkbox.addEventListener('change', syncSelection));
  selectAll?.addEventListener('change', () => {
    checkboxes.forEach((checkbox) => { checkbox.checked = selectAll.checked; });
    syncSelection();
  });

  menuToggle?.addEventListener('click', () => {
    if (menuToggle.disabled || !menu) return;
    menu.hidden = !menu.hidden;
    menuToggle.setAttribute('aria-expanded', menu.hidden ? 'false' : 'true');
    if (!menu.hidden) menu.querySelector('button')?.focus();
  });
  menu?.querySelectorAll('[data-employee-bulk-action]').forEach((button) => {
    button.addEventListener('click', () => {
      const action = button.dataset.employeeBulkAction || '';
      if (action === 'movement') {
        closeMenu();
        lastFocused = button;
        if (movementFormState) movementFormState.textContent = '';
        setMovementModalOpen(true);
        return;
      }
      if (['resign', 'archive'].includes(action)) {
        closeMenu();
        lastFocused = button;
        setLifecycleModalOpen(true, action);
        return;
      }
      if (action === 'account_provision') {
        closeMenu();
        lastFocused = button;
        setAccountModalOpen(true);
        return;
      }
      if (action === 'account_reissue') {
        closeMenu();
        lastFocused = button;
        setAccountBulkReissueModalOpen(true);
        return;
      }
      previewAction(action, button);
    });
  });

  movementType?.addEventListener('change', syncMovementTargets);
  movementForm?.addEventListener('submit', (event) => {
    event.preventDefault();
    if (!movementForm.reportValidity()) return;
    const data = new FormData(movementForm);
    const type = String(data.get('movement_type') || '');
    const items = buildMovementItems(type);
    if (!items.length) {
      if (movementFormState) movementFormState.textContent = 'Pilih minimal satu target perubahan yang sesuai dengan Movement type.';
      return;
    }
    previewMovement({
      movement_type: type,
      effective_date: data.get('effective_date'),
      reason: data.get('reason'),
      notes: data.get('notes'),
      items,
    });
  });
  document.querySelectorAll('[data-employee-bulk-movement-close]').forEach((button) => {
    button.addEventListener('click', () => setMovementModalOpen(false));
  });
  movementModal?.addEventListener('click', (event) => {
    if (event.target === movementModal) setMovementModalOpen(false);
  });
  movementAck?.addEventListener('change', () => {
    if (movementExecute) movementExecute.disabled = !movementAck.checked || requestPending;
  });
  movementExecute?.addEventListener('click', executeMovement);
  movementRefresh?.addEventListener('click', refreshMovementBatch);

  lifecycleForm?.addEventListener('submit', (event) => {
    event.preventDefault();
    const data = new FormData(lifecycleForm);
    const action = String(data.get('action') || '');
    if (action === 'resign') {
      if (!data.get('exit_date') || !data.get('exit_type') || !data.get('reason')) {
        if (lifecycleState) lifecycleState.textContent = 'Exit Date, Klasifikasi Keluar, dan Keterangan wajib diisi.';
        return;
      }
      previewLifecycle(action, {
        exit_date: data.get('exit_date'),
        exit_type: data.get('exit_type'),
        reason: data.get('reason'),
        notes: data.get('notes'),
        financial_by_employee: financialPayload(),
      });
      return;
    }
    const reason = String(data.get('archive_reason') || '').trim();
    if (reason.length < 5) {
      if (lifecycleState) lifecycleState.textContent = 'Alasan archive minimal 5 karakter.';
      return;
    }
    previewLifecycle('archive', { reason });
  });
  document.querySelectorAll('[data-employee-bulk-lifecycle-close]').forEach((button) => {
    button.addEventListener('click', () => setLifecycleModalOpen(false));
  });
  lifecycleModal?.addEventListener('click', (event) => {
    if (event.target === lifecycleModal) setLifecycleModalOpen(false);
  });
  lifecycleConfirm?.addEventListener('input', () => {
    if (lifecycleExecute) lifecycleExecute.disabled = lifecycleConfirm.value.trim() !== currentLifecycleBatch?.typedConfirmation || requestPending;
  });
  lifecycleExecute?.addEventListener('click', executeLifecycle);
  lifecycleRefresh?.addEventListener('click', refreshLifecycleBatch);

  accountForm?.addEventListener('submit', (event) => {
    event.preventDefault();
    previewAccount();
  });
  document.querySelectorAll('[data-employee-account-close]').forEach((button) => {
    button.addEventListener('click', () => setAccountModalOpen(false));
  });
  accountModal?.addEventListener('click', (event) => {
    if (event.target === accountModal) setAccountModalOpen(false);
  });
  accountBulkReissueForm?.addEventListener('submit', (event) => {
    event.preventDefault();
    reissueSelectedAccounts();
  });
  document.querySelectorAll('[data-employee-account-bulk-reissue-close]').forEach((button) => {
    button.addEventListener('click', () => setAccountBulkReissueModalOpen(false));
  });
  accountBulkReissueModal?.addEventListener('click', (event) => {
    if (event.target === accountBulkReissueModal) setAccountBulkReissueModalOpen(false);
  });
  accountExecute?.addEventListener('click', executeAccount);
  accountRefresh?.addEventListener('click', () => window.location.reload());
  root.querySelectorAll('[data-employee-account-reissue]').forEach((button) => {
    button.addEventListener('click', () => reissueAccount(button));
  });

  document.querySelectorAll('[data-employee-bulk-preview-close]').forEach((button) => {
    button.addEventListener('click', () => setModalOpen(false));
  });
  modal?.addEventListener('click', (event) => {
    if (event.target === modal) setModalOpen(false);
  });
  document.addEventListener('click', (event) => {
    if (!menu || menu.hidden || toolbar.contains(event.target)) return;
    closeMenu();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    if (movementModal && !movementModal.hidden) {
      setMovementModalOpen(false);
      return;
    }
    if (lifecycleModal && !lifecycleModal.hidden) {
      setLifecycleModalOpen(false);
      return;
    }
    if (accountModal && !accountModal.hidden) {
      setAccountModalOpen(false);
      return;
    }
    if (accountBulkReissueModal && !accountBulkReissueModal.hidden) {
      setAccountBulkReissueModalOpen(false);
      return;
    }
    if (modal && !modal.hidden) {
      setModalOpen(false);
      return;
    }
    if (menu && !menu.hidden) {
      closeMenu();
      menuToggle?.focus();
    }
  });

  root.querySelectorAll('form[method="get"], .employee-pagination a').forEach((target) => {
    const eventName = target.tagName === 'FORM' ? 'submit' : 'click';
    target.addEventListener(eventName, (event) => {
      if (!selecting || selectedIds().length === 0) return;
      if (!window.confirm('Pilihan Employee akan dikosongkan saat filter, pencarian, atau halaman berubah. Lanjutkan?')) {
        event.preventDefault();
      }
    });
  });

  window.addEventListener('beforeunload', (event) => {
    if (!selecting || selectedIds().length === 0) return;
    event.preventDefault();
    event.returnValue = '';
  });

  syncMovementTargets();
  applyMode(false);
})();
