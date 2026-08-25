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
  const csrfToken = root.dataset.csrfToken || document.querySelector('meta[name="csrf-token"]')?.content || '';
  const modal = document.querySelector('[data-employee-bulk-preview-modal]');
  const modalTitle = modal?.querySelector('[data-employee-bulk-preview-title]');
  const modalState = modal?.querySelector('[data-employee-bulk-preview-state]');
  const modalSummary = modal?.querySelector('[data-employee-bulk-preview-summary]');
  const modalList = modal?.querySelector('[data-employee-bulk-preview-list]');
  let selecting = false;
  let requestPending = false;
  let lastFocused = null;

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
    modalState.textContent = `Batas aksi ${data.limit}; hasil ini read-only dan tombol eksekusi belum tersedia pada Phase H.`;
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
      modalList.appendChild(card);
    });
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
    button.addEventListener('click', () => previewAction(button.dataset.employeeBulkAction || '', button));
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

  applyMode(false);
})();
