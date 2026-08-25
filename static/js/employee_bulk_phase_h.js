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
  let selecting = false;
  let requestPending = false;
  let lastFocused = null;
  let currentMovementBatch = null;

  const selectedIds = () => checkboxes.filter((checkbox) => checkbox.checked).map((checkbox) => Number(checkbox.value));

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

  const applyMode = (enabled) => {
    selecting = enabled;
    toolbar.classList.toggle('is-selecting', enabled);
    toggle.textContent = enabled ? 'Batal pilih' : 'Pilih';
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
    if (isMovementPhaseI) {
      modalState.textContent = `Preview tersimpan sebagai batch ${data.batch_id} dan berlaku sampai ${data.preview_expires_at}. Draft hanya dapat dibuat bila seluruh baris eligible.`;
      if (phaseNote) phaseNote.textContent = 'Preview Phase I menyimpan metadata batch/audit, tetapi belum mengubah Employee atau membuat Movement. Execute hanya membuat Draft; workflow Submit, Approve, dan Apply tetap terpisah.';
      currentMovementBatch = {
        batchId: data.batch_id,
        previewToken: data.preview_token,
        previewDigest: data.preview_digest,
        idempotencyKey: null,
      };
    } else {
      modalState.textContent = `Batas aksi ${data.limit}; hasil ini read-only dan tombol eksekusi belum tersedia pada Phase H.`;
      if (phaseNote) phaseNote.textContent = 'Preview Phase H hanya membaca kesiapan data dan tidak mengubah Employee, akun, Assignment, Attendance, atau Payroll.';
      currentMovementBatch = null;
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
    currentMovementBatch = null;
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
