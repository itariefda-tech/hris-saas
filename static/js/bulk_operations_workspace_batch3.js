(function () {
  'use strict';

  const root = document.querySelector('[data-bulk-workspace]');
  const workspace = window.BulkOperationsWorkspace;
  if (!root || !workspace || root.dataset.rosterInitialized) return;
  root.dataset.rosterInitialized = 'true';

  const config = JSON.parse(root.querySelector('[data-bulk-config]')?.textContent || '{}');
  const urls = config.urls || {};
  const form = root.querySelector('[data-roster-command]');
  const stateNode = root.querySelector('[data-roster-state]');
  const modal = root.querySelector('[data-roster-review-modal]');
  const summaryNode = root.querySelector('[data-roster-review-summary]');
  const rowsNode = root.querySelector('[data-roster-review-rows]');
  const messageNode = root.querySelector('[data-roster-review-message]');
  const applyButton = root.querySelector('[data-roster-apply]');
  const detailLink = root.querySelector('[data-roster-batch-detail]');
  const closeButton = root.querySelector('[data-roster-review-close]');
  const siteSelect = form?.elements.site_id;
  const shiftSelect = form?.elements.shift_id;
  const submitButton = form?.querySelector('[type="submit"]');
  let preview = null;
  let busy = false;

  function node(tag, text, className) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    element.textContent = text == null ? '' : String(text);
    return element;
  }

  function setStatus(message, error) {
    if (!stateNode) return;
    stateNode.textContent = message || '';
    stateNode.classList.toggle('is-error', Boolean(error));
  }

  function syncShiftOptions() {
    if (!siteSelect || !shiftSelect) return;
    const siteId = siteSelect.value;
    const clientId = siteSelect.selectedOptions[0]?.dataset.clientId || '';
    let visible = 0;
    Array.from(shiftSelect.options).slice(1).forEach((option) => {
      const matches = Boolean(siteId) && (
        (option.dataset.scopeType === 'SITE' && option.dataset.siteId === siteId)
        || (option.dataset.scopeType === 'CLIENT' && option.dataset.clientId === clientId)
      );
      option.hidden = !matches;
      option.disabled = !matches;
      if (matches) visible += 1;
    });
    if (shiftSelect.selectedOptions[0]?.disabled) shiftSelect.value = '';
    shiftSelect.disabled = !visible;
    shiftSelect.options[0].textContent = !siteId
      ? 'Pilih Site terlebih dahulu'
      : visible ? 'Pilih Shift' : 'Belum ada Shift bersama aktif';
  }

  function openModal() {
    workspace.openDialog(modal);
  }

  function closeModal() {
    if (busy) return;
    workspace.closeDialog(modal);
    submitButton?.focus();
  }

  function renderPreview(data) {
    preview = data;
    summaryNode.replaceChildren();
    [
      ['Dipilih', data.selected_count],
      ['Akan dibuat', data.eligible_count],
      ['Dipertahankan', data.warning_count],
      ['Terblokir', data.blocked_count],
    ].forEach(([label, value]) => {
      const card = document.createElement('article');
      card.append(node('span', label), node('strong', value || 0));
      summaryNode.appendChild(card);
    });
    rowsNode.replaceChildren();
    (data.items || []).forEach((item) => {
      const row = document.createElement('tr');
      const identity = document.createElement('td');
      identity.append(node('strong', item.full_name || `Employee ${item.employee_id}`), node('small', `ID ${item.employee_id}`));
      row.append(identity, node('td', item.roster_date));
      const outcomeCell = document.createElement('td');
      const outcome = String(item.outcome || 'INVALID').toUpperCase();
      outcomeCell.appendChild(node('span', outcome, `bulk-outcome${outcome === 'VALID' ? '' : outcome === 'WARNING' || outcome === 'UNCHANGED' ? ' is-unchanged' : ' is-blocked'}`));
      row.append(outcomeCell, node('td', item.message || `${item.shift_name || '-'} · ${item.site_name || '-'}`));
      rowsNode.appendChild(row);
    });
    applyButton.disabled = !data.execute_available;
    messageNode.textContent = data.execute_available
      ? 'Apply akan mengecek ulang Assignment, scope Shift, Work Mode, existing Roster, Final/publication, dan Attendance dalam satu transaksi.'
      : data.blocked_count
        ? `${data.blocked_count} hasil terblokir. Perbaiki scope atau referensi lalu buat preview baru.`
        : 'Tidak ada roster baru untuk diterapkan. Existing roster dipertahankan.';
    messageNode.classList.toggle('is-error', Boolean(data.blocked_count));
    detailLink.hidden = true;
    openModal();
  }

  async function createPreview(event) {
    event.preventDefault();
    if (busy || !form.reportValidity()) return;
    const selectedCount = workspace.selectedCount();
    if (!selectedCount) {
      setStatus('Pilih minimal satu Employee pada matriks.', true);
      return;
    }
    if (selectedCount > 100) {
      setStatus(`Command Roster dibatasi maksimal 100 Employee; selection saat ini ${selectedCount}.`, true);
      return;
    }
    busy = true;
    submitButton.disabled = true;
    setStatus('Membekukan selection dan memvalidasi Roster…');
    try {
      const selection = await workspace.freezeCommandSelection();
      const values = Object.fromEntries(new FormData(form).entries());
      const data = await workspace.requestJson(urls.roster_preview, {
        method: 'POST',
        body: JSON.stringify({
          selection_token: selection.selection_token,
          command: {
            site_id: values.site_id,
            roster_date: values.roster_date,
            shift_id: values.shift_id,
            work_mode_policy_id: values.work_mode_policy_id,
            notes: String(values.notes || '').trim(),
          },
        }),
      });
      renderPreview(data);
      setStatus(`Preview Roster ${data.batch_key} siap direview.`);
    } catch (error) {
      setStatus(error.message, true);
    } finally {
      busy = false;
      submitButton.disabled = !config.canRoster || !config.canManage;
    }
  }

  async function applyRoster() {
    if (busy || !preview?.execute_available) return;
    if (!window.confirm(`Buat ${preview.eligible_count} roster secara atomik?`)) return;
    busy = true;
    applyButton.disabled = true;
    messageNode.textContent = 'Menerapkan Roster…';
    messageNode.classList.remove('is-error');
    try {
      const result = await workspace.requestJson(urls.roster_apply, {
        method: 'POST',
        body: JSON.stringify({ batch_key: preview.batch_key, preview_digest: preview.preview_digest }),
      });
      messageNode.textContent = `${result.processed} roster berhasil dibuat. Existing roster tetap dipertahankan.`;
      messageNode.classList.remove('is-error');
      detailLink.href = urls.roster_batch_detail_template.replace('__BATCH_KEY__', encodeURIComponent(result.batch_key));
      detailLink.hidden = false;
      applyButton.disabled = true;
      preview.execute_available = false;
      setStatus(`Batch Roster ${result.batch_key} selesai.`);
      await workspace.reload();
    } catch (error) {
      messageNode.textContent = error.message;
      messageNode.classList.add('is-error');
      applyButton.disabled = false;
    } finally {
      busy = false;
    }
  }

  siteSelect?.addEventListener('change', syncShiftOptions);
  form?.addEventListener('submit', createPreview);
  applyButton?.addEventListener('click', applyRoster);
  closeButton?.addEventListener('click', closeModal);
  modal?.addEventListener('click', (event) => { if (event.target === modal) closeModal(); });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && modal && !modal.hidden) closeModal();
  });

  if (form?.elements.roster_date && !form.elements.roster_date.value) {
    const now = new Date();
    form.elements.roster_date.value = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  }
  syncShiftOptions();
  if (new URL(window.location.href).searchParams.get('domain') === 'roster') {
    root.querySelectorAll('[data-bulk-domain]').forEach((button) => {
      const active = button.dataset.bulkDomain === 'roster';
      button.classList.toggle('active', active);
      if (active) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
    });
    root.querySelectorAll('[data-domain-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.domainPanel !== 'roster';
    });
  }
})();
