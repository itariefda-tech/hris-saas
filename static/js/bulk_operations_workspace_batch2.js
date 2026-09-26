(function () {
  'use strict';

  const root = document.querySelector('[data-bulk-workspace]');
  const workspace = window.BulkOperationsWorkspace;
  if (!root || !workspace || root.dataset.commandsInitialized) return;
  root.dataset.commandsInitialized = 'true';

  const config = JSON.parse(root.querySelector('[data-bulk-config]')?.textContent || '{}');
  const urls = config.urls || {};
  const modal = root.querySelector('[data-command-review-modal]');
  const modalTitle = root.querySelector('[data-command-review-title]');
  const modalSummary = root.querySelector('[data-command-review-summary]');
  const modalRows = root.querySelector('[data-command-review-rows]');
  const modalMessage = root.querySelector('[data-command-review-message]');
  const applyButton = root.querySelector('[data-command-apply]');
  const detailLink = root.querySelector('[data-command-batch-detail]');
  const commandState = { domain: null, preview: null };
  let busy = false;

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    element.textContent = text == null ? '' : String(text);
    return element;
  }

  function switchDomain(domain, updateUrl) {
    workspace.setDomain(domain);
    root.querySelectorAll('[data-bulk-domain]').forEach((button) => {
      const active = button.dataset.bulkDomain === domain;
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
    });
    root.querySelectorAll('[data-domain-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.domainPanel !== domain;
    });
    if (updateUrl) {
      const location = new URL(window.location.href);
      location.searchParams.set('domain', domain);
      window.history.replaceState({}, '', location);
    }
  }

  function formObject(form) {
    const data = new FormData(form);
    return Object.fromEntries([...data.entries()].map(([key, value]) => [key, String(value).trim()]));
  }

  function setCommandStatus(domain, message, error) {
    const target = root.querySelector(`[data-${domain}-state]`);
    if (!target) return;
    target.textContent = message || '';
    target.classList.toggle('is-error', Boolean(error));
  }

  function outcomeText(item) {
    if (item.message) return item.message;
    const blockers = item.blockers || [];
    if (blockers.length) return blockers.map((entry) => entry.message || entry.code).join('; ');
    if (item.diff?.before || item.diff?.after) {
      const before = item.diff.before || {};
      const after = item.diff.after || {};
      return `Site ${before.site_id || 'belum ada'} → ${after.site_id || '-'} · Position ${before.position_id || 'belum ada'} → ${after.position_id || 'tidak diubah'}`;
    }
    const movementItems = item.movement_preview?.items || [];
    return movementItems.length
      ? movementItems.map((entry) => `${entry.field_name}: ${entry.before_display || entry.before_value || '-'} → ${entry.after_display || entry.after_value || '-'}`).join('; ')
      : 'Siap diproses.';
  }

  function showPreview(domain, preview) {
    commandState.domain = domain;
    commandState.preview = preview;
    commandState.idempotencyKey = window.crypto?.randomUUID?.() || `command-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    const assignment = domain === 'assignment';
    const eligible = Number(preview.eligible_count || 0);
    const blocked = Number(preview.blocked_count || 0);
    modalTitle.textContent = assignment ? 'Review Assignment' : `Review Movement Draft ${domain === 'position' ? 'Position' : 'Employment'}`;
    modalSummary.replaceChildren();
    [['Dipilih', preview.selected_count], ['Siap', eligible], ['Terblokir', blocked], ['Mode', assignment ? 'Atomic Assignment' : 'Movement Draft']].forEach(([label, value]) => {
      const card = document.createElement('article');
      card.appendChild(node('span', label)); card.appendChild(node('strong', value == null ? 0 : value)); modalSummary.appendChild(card);
    });
    modalRows.replaceChildren();
    (preview.items || []).forEach((item) => {
      const tr = document.createElement('tr');
      const identity = document.createElement('td');
      identity.appendChild(node('strong', item.full_name || `Employee ${item.employee_id}`));
      identity.appendChild(node('small', item.employee_number || `ID ${item.employee_id}`));
      tr.appendChild(identity);
      const status = String(item.outcome || '').toUpperCase();
      const result = document.createElement('td');
      result.appendChild(node('span', status, `bulk-outcome${['VALID', 'WARNING', 'ELIGIBLE'].includes(status) ? (status === 'WARNING' ? ' is-unchanged' : '') : ' is-blocked'}`));
      tr.appendChild(result);
      tr.appendChild(node('td', outcomeText(item)));
      modalRows.appendChild(tr);
    });
    applyButton.textContent = assignment ? 'Apply Assignment atomik' : 'Buat semua Movement Draft';
    applyButton.disabled = !preview.execute_available;
    modalMessage.textContent = preview.execute_available
      ? (assignment
        ? 'Apply akan mengecek ulang Employee, Assignment, Site, Client, Position, dan versi preview dalam satu transaksi.'
        : 'Execute hanya membuat Movement Draft. Submit, approval, effective-date apply, dan downstream tetap terpisah.')
      : `${blocked} Employee terblokir. Perbaiki blocker lalu buat preview baru.`;
    detailLink.hidden = true;
    workspace.openDialog(modal);
  }

  async function previewAssignment(event) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    const form = event.currentTarget;
    const command = formObject(form);
    command.replace_existing = form.elements.replace_existing.checked;
    setCommandStatus('assignment', 'Membekukan selection dan memvalidasi Assignment…');
    try {
      const selection = await workspace.freezeCommandSelection();
      const preview = await workspace.requestJson(urls.assignment_preview, {
        method: 'POST',
        body: JSON.stringify({ selection_token: selection.selection_token, command }),
      });
      showPreview('assignment', preview);
      setCommandStatus('assignment', `Preview batch ${preview.batch_id} siap direview.`);
    } catch (error) {
      setCommandStatus('assignment', error.message, true);
    } finally { busy = false; }
  }

  async function previewMovement(event, domain) {
    event.preventDefault();
    if (busy) return;
    busy = true;
    const values = formObject(event.currentTarget);
    const items = [];
    let movementType = 'EMPLOYMENT_STATUS_CHANGE';
    if (domain === 'position') {
      movementType = values.movement_type;
      if (values.department_id) items.push({ field_name: 'department_id', after_value: values.department_id, value_type: 'integer' });
      items.push({ field_name: 'position_id', after_value: values.position_id, value_type: 'integer' });
    } else {
      items.push({ field_name: 'employment_status', after_value: values.employment_status, value_type: 'text' });
    }
    setCommandStatus(domain, 'Membekukan selection dan menjalankan preview Movement…');
    try {
      const selection = await workspace.freezeCommandSelection();
      const preview = await workspace.requestJson(urls.movement_preview, {
        method: 'POST',
        body: JSON.stringify({
          selection_token: selection.selection_token,
          domain,
          movement: {
            movement_type: movementType,
            effective_date: values.effective_date,
            reason: values.reason,
            notes: `Dibuat dari Bulk Operations · ${domain}`,
            items,
          },
        }),
      });
      showPreview(domain, preview);
      setCommandStatus(domain, `Preview batch ${preview.batch_id} siap direview.`);
    } catch (error) {
      setCommandStatus(domain, error.message, true);
    } finally { busy = false; }
  }

  async function applyCommand() {
    const preview = commandState.preview;
    if (busy || !preview?.execute_available) return;
    const assignment = commandState.domain === 'assignment';
    const message = assignment
      ? `Buat atau ganti ${preview.eligible_count} Assignment secara atomik?`
      : `Buat ${preview.eligible_count} Movement Draft? Workflow belum akan disubmit atau diaplikasikan.`;
    if (!window.confirm(message)) return;
    busy = true; applyButton.disabled = true;
    modalMessage.textContent = assignment ? 'Menerapkan Assignment…' : 'Membuat Movement Draft…';
    const idempotencyKey = commandState.idempotencyKey;
    try {
      const result = await workspace.requestJson(assignment ? urls.assignment_apply : urls.movement_apply, {
        method: 'POST',
        headers: { 'Idempotency-Key': idempotencyKey },
        body: JSON.stringify({
          preview_token: preview.preview_token,
          preview_digest: preview.preview_digest,
        }),
      });
      const count = result.created_count;
      preview.execute_available = false;
      modalMessage.textContent = assignment
        ? `${count} Assignment tersimpan. Projection Employee akan dimuat ulang.`
        : `${count} Movement Draft dibuat. Lanjutkan review, Submit, dan Approval di Movement & Status.`;
      const template = assignment ? urls.assignment_batch_detail_template : urls.movement_batch_detail_template;
      detailLink.href = template.replace('__BATCH_ID__', String(result.batch_id));
      detailLink.hidden = false;
      await workspace.reload();
    } catch (error) {
      modalMessage.textContent = error.message;
      applyButton.disabled = false;
    } finally { busy = false; }
  }

  function closeModal() { if (!busy) workspace.closeDialog(modal); }

  function dependentOptions(form, parentName, childName, dataKey) {
    const parent = form.elements[parentName], child = form.elements[childName];
    const sync = () => {
      [...child.options].slice(1).forEach((option) => {
        const matches = !parent.value || option.dataset[dataKey] === parent.value;
        option.hidden = !matches; option.disabled = !matches;
      });
      if (child.selectedOptions[0]?.disabled) child.value = '';
    };
    parent.addEventListener('change', sync); sync();
  }
  dependentOptions(root.querySelector('[data-assignment-command]'), 'client_id', 'site_id', 'clientId');
  dependentOptions(root.querySelector('[data-position-command]'), 'department_id', 'position_id', 'departmentId');

  root.querySelectorAll('[data-bulk-domain]').forEach((button) => button.addEventListener('click', () => switchDomain(button.dataset.bulkDomain, true)));
  root.querySelector('[data-assignment-command]')?.addEventListener('submit', previewAssignment);
  root.querySelector('[data-position-command]')?.addEventListener('submit', (event) => previewMovement(event, 'position'));
  root.querySelector('[data-employment-command]')?.addEventListener('submit', (event) => previewMovement(event, 'employment'));
  applyButton?.addEventListener('click', applyCommand);
  root.querySelector('[data-command-review-close]')?.addEventListener('click', closeModal);
  modal?.addEventListener('click', (event) => { if (event.target === modal) closeModal(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !modal.hidden) closeModal(); });

  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  root.querySelectorAll('[name="effective_date"]').forEach((input) => { if (!input.value) input.value = today; });
  const initial = new URL(window.location.href).searchParams.get('domain');
  switchDomain(['employee', 'assignment', 'position', 'employment', 'roster'].includes(initial) ? initial : 'employee', false);
})();
