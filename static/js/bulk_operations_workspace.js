(function () {
  'use strict';

  const root = document.querySelector('[data-bulk-workspace]');
  if (!root) return;

  const configNode = root.querySelector('[data-bulk-config]');
  const config = JSON.parse(configNode?.textContent || '{}');
  const urls = config.urls || {};
  const limits = config.limits || { selection: 1000, cells: 5000 };
  const canManage = config.canManage !== false;
  const fields = ['shirt_size', 'pants_size', 'jacket_size', 'shoe_size', 'helmet_size'];
  const labels = { shirt_size: 'Baju', pants_size: 'Celana', jacket_size: 'Jaket', shoe_size: 'Sepatu', helmet_size: 'Helm' };
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

  const state = {
    filters: { ...(config.filters || {}) },
    rows: [],
    rowCache: new Map(),
    edits: new Map(),
    selected: new Set(),
    allFiltered: false,
    bulkCommand: null,
    page: 1,
    pages: 1,
    total: 0,
    loading: false,
    preview: null,
  };

  const rowsNode = root.querySelector('[data-bulk-rows]');
  const statusNode = root.querySelector('[data-bulk-state]');
  const modal = root.querySelector('[data-review-modal]');
  const applyButton = root.querySelector('[data-bulk-apply]');
  const reviewButton = root.querySelector('[data-bulk-review]');
  const discardButton = root.querySelector('[data-bulk-discard]');

  function setStatus(message, isError) {
    statusNode.textContent = message || '';
    statusNode.style.color = isError ? '#ef4444' : '';
  }

  function isDirty() {
    return state.edits.size > 0 || Boolean(state.bulkCommand);
  }

  function cellCount() {
    if (state.bulkCommand) return (state.allFiltered ? state.total : state.selected.size) * Object.keys(state.bulkCommand).length;
    let total = 0;
    state.edits.forEach((changes) => { total += Object.keys(changes).length; });
    return total;
  }

  function updateSummary() {
    const selectionCount = state.allFiltered ? state.total : state.selected.size;
    root.querySelector('[data-kpi-total]').textContent = String(state.total);
    root.querySelector('[data-kpi-selected]').textContent = String(selectionCount);
    root.querySelector('[data-kpi-dirty]').textContent = String(state.bulkCommand ? selectionCount : state.edits.size);
    root.querySelector('[data-kpi-cells]').textContent = String(cellCount());
    root.querySelector('[data-filtered-count]').textContent = `(${state.total})`;
    reviewButton.disabled = !canManage || !isDirty() || selectionCount === 0 || cellCount() > Number(limits.cells || 5000);
    discardButton.disabled = !isDirty();
    const pageCheckbox = root.querySelector('[data-select-page]');
    const loadedIds = state.rows.map((row) => row.employee_id);
    pageCheckbox.checked = loadedIds.length > 0 && loadedIds.every((id) => state.selected.has(id));
    pageCheckbox.indeterminate = !pageCheckbox.checked && loadedIds.some((id) => state.selected.has(id));
    root.querySelector('[data-select-filtered]').checked = state.allFiltered;
    root.querySelector('[data-page-label]').textContent = `Halaman ${state.page} dari ${state.pages}`;
    root.querySelector('[data-page-prev]').disabled = state.loading || state.page <= 1;
    root.querySelector('[data-page-next]').disabled = state.loading || state.page >= state.pages;
  }

  async function requestJson(url, options) {
    const response = await fetch(url, {
      credentials: 'same-origin',
      ...options,
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'X-CSRF-Token': csrfToken,
        ...(options?.headers || {}),
      },
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false) {
      const error = new Error(payload.message || 'Permintaan belum dapat diproses.');
      error.payload = payload;
      error.status = response.status;
      throw error;
    }
    return payload.data;
  }

  function filtersQuery() {
    const params = new URLSearchParams();
    Object.entries(state.filters).forEach(([key, value]) => {
      if (value !== '' && value != null) params.set(key, String(value));
    });
    params.set('page', String(state.page));
    params.set('per_page', '50');
    return params.toString();
  }

  function currentValue(row, field) {
    const changes = state.edits.get(row.employee_id);
    if (changes && Object.prototype.hasOwnProperty.call(changes, field)) return changes[field];
    if (state.bulkCommand && Object.prototype.hasOwnProperty.call(state.bulkCommand, field)
      && (state.allFiltered || state.selected.has(row.employee_id))) return state.bulkCommand[field];
    return row.uniform[field];
  }

  function setEdit(employeeId, field, rawValue) {
    const wasAllFiltered = state.allFiltered;
    if (state.allFiltered) {
      state.allFiltered = false;
      state.bulkCommand = null;
      setStatus('Pilihan seluruh hasil filter dilepas karena Anda mengedit satu baris.');
    }
    const row = state.rowCache.get(employeeId);
    if (!row) return;
    const value = rawValue === '' ? null : String(rawValue).trim();
    const original = row.uniform[field] == null ? null : String(row.uniform[field]);
    const changes = { ...(state.edits.get(employeeId) || {}) };
    if (value === original) delete changes[field]; else changes[field] = value;
    if (Object.keys(changes).length) {
      state.edits.set(employeeId, changes);
      state.selected.add(employeeId);
    } else {
      state.edits.delete(employeeId);
    }
    if (wasAllFiltered) {
      renderRows();
      return;
    }
    const rowNode = rowsNode.querySelector(`tr[data-employee-id="${employeeId}"]`);
    const inputNode = rowNode?.querySelector(`[data-field="${field}"]`);
    inputNode?.classList.toggle(
      'is-dirty',
      Boolean(state.edits.get(employeeId)?.hasOwnProperty(field)),
    );
    rowNode?.classList.toggle('is-dirty', state.edits.has(employeeId));
    rowNode?.classList.toggle('is-selected', state.selected.has(employeeId));
    const checkbox = rowNode?.querySelector('input[type="checkbox"]');
    if (checkbox) checkbox.checked = state.selected.has(employeeId);
    updateSummary();
  }

  function createCell(tag, text, className) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    node.textContent = text == null ? '' : String(text);
    return node;
  }

  function renderRows() {
    rowsNode.replaceChildren();
    if (!state.rows.length && !state.loading) {
      const row = document.createElement('tr');
      const cell = createCell('td', 'Tidak ada Employee dalam hasil filter.', 'bulk-empty');
      cell.colSpan = 10;
      row.appendChild(cell);
      rowsNode.appendChild(row);
      updateSummary();
      return;
    }
    state.rows.forEach((row) => {
      const tr = document.createElement('tr');
      tr.dataset.employeeId = String(row.employee_id);
      if (state.edits.has(row.employee_id) || (state.bulkCommand && (state.allFiltered || state.selected.has(row.employee_id)))) tr.classList.add('is-dirty');
      if (state.allFiltered || state.selected.has(row.employee_id)) tr.classList.add('is-selected');

      const selectCell = document.createElement('td');
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = state.allFiltered || state.selected.has(row.employee_id);
      checkbox.disabled = !canManage || state.allFiltered;
      checkbox.setAttribute('aria-label', `Pilih ${row.full_name}`);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) state.selected.add(row.employee_id); else state.selected.delete(row.employee_id);
        renderRows();
      });
      selectCell.appendChild(checkbox);
      tr.appendChild(selectCell);
      tr.appendChild(createCell('td', row.employee_number));
      const identityCell = document.createElement('td');
      const identity = document.createElement('div'); identity.className = 'bulk-identity';
      identity.appendChild(createCell('strong', row.full_name));
      identity.appendChild(createCell('small', `ID ${row.employee_id}`));
      identityCell.appendChild(identity); tr.appendChild(identityCell);
      const statusCell = document.createElement('td'); statusCell.appendChild(createCell('span', row.employment_status, 'bulk-status')); tr.appendChild(statusCell);
      tr.appendChild(createCell('td', row.assignment_label));
      fields.forEach((field) => {
        const td = document.createElement('td');
        const input = document.createElement('input');
        input.type = 'text'; input.maxLength = 50; input.className = 'bulk-cell';
        input.readOnly = !canManage;
        input.dataset.employeeId = String(row.employee_id); input.dataset.field = field;
        input.value = currentValue(row, field) == null ? '' : String(currentValue(row, field));
        input.setAttribute('aria-label', `${labels[field]} untuk ${row.full_name}`);
        if (state.edits.get(row.employee_id)?.hasOwnProperty(field)) input.classList.add('is-dirty');
        input.addEventListener('change', () => setEdit(row.employee_id, field, input.value));
        input.addEventListener('keydown', handleCellKeydown);
        input.addEventListener('paste', handlePaste);
        td.appendChild(input); tr.appendChild(td);
      });
      rowsNode.appendChild(tr);
    });
    updateSummary();
  }

  async function loadRows(options) {
    const force = Boolean(options?.force);
    const preserve = Boolean(options?.preserve);
    if (!force && !preserve && isDirty() && !window.confirm('Perubahan staging akan dibuang sebelum memuat data lain. Lanjutkan?')) return false;
    if (force || (!preserve && isDirty())) resetStaging(false);
    state.loading = true; updateSummary(); setStatus('Memuat data Employee…');
    try {
      const data = await requestJson(`${urls.rows}?${filtersQuery()}`, { method: 'GET', headers: { 'Content-Type': 'application/json' } });
      state.rows = data.items || [];
      state.rows.forEach((row) => state.rowCache.set(row.employee_id, row));
      state.page = data.pagination.page; state.pages = data.pagination.pages; state.total = data.pagination.total;
      setStatus(`${state.rows.length} baris dimuat. Edit sel atau gunakan Isi ke pilihan.`);
    } catch (error) {
      state.rows = [];
      setStatus(error.message, true);
    } finally {
      state.loading = false; renderRows();
    }
    return true;
  }

  function handleCellKeydown(event) {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    event.target.dispatchEvent(new Event('change', { bubbles: true }));
    const rowIndex = state.rows.findIndex((row) => row.employee_id === Number(event.target.dataset.employeeId));
    const nextRow = state.rows[rowIndex + 1];
    if (nextRow) rowsNode.querySelector(`[data-employee-id="${nextRow.employee_id}"][data-field="${event.target.dataset.field}"]`)?.focus();
  }

  function handlePaste(event) {
    const text = event.clipboardData?.getData('text/plain');
    if (!text || (!text.includes('\t') && !text.includes('\n'))) return;
    event.preventDefault();
    const matrix = text.replace(/\r/g, '').split('\n').filter((line, index, all) => line !== '' || index < all.length - 1).map((line) => line.split('\t'));
    const startRow = state.rows.findIndex((row) => row.employee_id === Number(event.target.dataset.employeeId));
    const startCol = fields.indexOf(event.target.dataset.field);
    matrix.forEach((values, rowOffset) => {
      const targetRow = state.rows[startRow + rowOffset];
      if (!targetRow) return;
      values.forEach((value, colOffset) => {
        const field = fields[startCol + colOffset];
        if (field) setEdit(targetRow.employee_id, field, value);
      });
    });
    setStatus(`${matrix.length} baris hasil paste masuk ke staging. Sorting atau filter akan meminta konfirmasi sebelum staging dibuang.`);
  }

  function resetStaging(render) {
    state.edits.clear(); state.selected.clear(); state.allFiltered = false; state.bulkCommand = null; state.preview = null;
    if (render !== false) renderRows(); else updateSummary();
  }

  function fillSelection(clear) {
    const field = root.querySelector('[data-fill-field]').value;
    const raw = root.querySelector('[data-fill-value]').value.trim();
    const value = clear ? null : (raw || null);
    const count = state.allFiltered ? state.total : state.selected.size;
    if (!count) { setStatus('Pilih minimal satu Employee sebelum mengisi nilai.', true); return; }
    if (!clear && value === null) { setStatus('Masukkan nilai atau gunakan Kosongkan pilihan.', true); return; }
    if (count > Number(limits.selection || 1000)) { setStatus(`Pilihan melewati batas ${limits.selection} Employee. Persempit filter.`, true); return; }
    if (state.allFiltered) {
      state.edits.clear(); state.bulkCommand = { ...(state.bulkCommand || {}), [field]: value };
    } else {
      state.bulkCommand = null;
      [...state.selected].forEach((employeeId) => {
        if (state.rowCache.has(employeeId)) setEdit(employeeId, field, value == null ? '' : value);
      });
    }
    renderRows(); setStatus(`${labels[field]} distaging untuk ${count} Employee.`);
  }

  async function createPreview() {
    const selectionMode = state.allFiltered ? 'all_filtered' : 'explicit';
    const employeeIds = state.allFiltered ? [] : [...state.edits.keys()];
    if (!state.allFiltered && !employeeIds.length) { setStatus('Belum ada perubahan untuk direview.', true); return; }
    const containsClear = state.bulkCommand
      ? Object.values(state.bulkCommand).some((value) => value === null)
      : [...state.edits.values()].some((changes) => Object.values(changes).some((value) => value === null));
    if (containsClear && !window.confirm('Nilai kosong akan menghapus ukuran yang tersimpan. Lanjutkan ke preview?')) return;
    reviewButton.disabled = true; setStatus('Membuat selection dan preview…');
    try {
      const selection = await requestJson(urls.selection, {
        method: 'POST',
        body: JSON.stringify({ mode: selectionMode, employee_ids: employeeIds, filters: state.filters }),
      });
      const request = { selection_token: selection.selection_token };
      if (state.bulkCommand) request.bulk_changes = state.bulkCommand;
      else request.patches = employeeIds.map((employeeId) => ({
        employee_id: employeeId,
        expected_version: state.rowCache.get(employeeId).row_version,
        changes: state.edits.get(employeeId),
      }));
      state.preview = await requestJson(urls.preview, { method: 'POST', body: JSON.stringify(request) });
      renderPreview(); modal.hidden = false; document.body.style.overflow = 'hidden';
      setStatus(`Preview batch ${state.preview.batch_id} siap direview.`);
    } catch (error) {
      setStatus(error.message, true);
    } finally { updateSummary(); }
  }

  function renderPreview() {
    const preview = state.preview;
    if (!preview) return;
    const summary = preview.summary || {};
    const summaryNode = root.querySelector('[data-review-summary]');
    summaryNode.replaceChildren();
    [['Dipilih', summary.selected_count], ['Direview', summary.reviewed_count], ['Employee berubah', summary.changed_employee_count], ['Sel berubah', summary.changed_cell_count]].forEach(([label, value]) => {
      const card = document.createElement('article'); card.appendChild(createCell('span', label)); card.appendChild(createCell('strong', value || 0)); summaryNode.appendChild(card);
    });
    const reviewRows = root.querySelector('[data-review-rows]'); reviewRows.replaceChildren();
    (preview.items || []).forEach((item) => {
      const tr = document.createElement('tr');
      const identity = document.createElement('td'); identity.appendChild(createCell('strong', item.full_name)); identity.appendChild(createCell('small', item.employee_number)); tr.appendChild(identity);
      const outcome = document.createElement('td'); const badge = createCell('span', item.outcome, `bulk-outcome${item.outcome === 'VALID' ? '' : item.outcome === 'UNCHANGED' ? ' is-unchanged' : ' is-blocked'}`); outcome.appendChild(badge); tr.appendChild(outcome);
      const diffCell = document.createElement('td'); const diff = document.createElement('div'); diff.className = 'bulk-diff';
      Object.entries(item.diff || {}).forEach(([field, change]) => diff.appendChild(createCell('span', `${labels[field]}: ${change.before ?? 'kosong'} → ${change.after ?? 'kosong'}`)));
      if (!Object.keys(item.diff || {}).length) diff.appendChild(createCell('span', item.message || 'Tidak ada perubahan.'));
      diffCell.appendChild(diff); tr.appendChild(diffCell); reviewRows.appendChild(tr);
    });
    applyButton.disabled = !preview.can_apply;
    root.querySelector('[data-review-message]').textContent = preview.can_apply
      ? 'Preview valid. Apply akan mengunci ulang row version dan menjalankan seluruh perubahan dalam satu transaksi.'
      : `${summary.blocked_count || 0} baris terblokir. Tutup preview, refresh data, lalu review ulang.`;
    const detail = root.querySelector('[data-batch-detail]'); detail.hidden = true;
  }

  async function applyPreview() {
    if (!state.preview?.can_apply) return;
    if (!window.confirm(`Terapkan ${state.preview.summary.changed_cell_count} perubahan secara atomik?`)) return;
    applyButton.disabled = true;
    root.querySelector('[data-review-message]').textContent = 'Menerapkan perubahan…';
    const idempotencyKey = (window.crypto?.randomUUID?.() || `bulk-${Date.now()}-${Math.random().toString(16).slice(2)}`);
    try {
      const result = await requestJson(urls.apply, {
        method: 'POST',
        headers: { 'Idempotency-Key': idempotencyKey },
        body: JSON.stringify({ preview_token: state.preview.preview_token }),
      });
      root.querySelector('[data-review-message]').textContent = `${result.applied_employee_count} Employee dan ${result.applied_cell_count} sel berhasil diperbarui.`;
      const detail = root.querySelector('[data-batch-detail]');
      detail.href = urls.batch_detail_template.replace('__BATCH_ID__', String(result.batch_id)); detail.hidden = false;
      resetStaging(false);
      setStatus(`Batch ${result.batch_id} selesai. Data sedang dimuat ulang.`);
      await loadRows({ force: true });
    } catch (error) {
      root.querySelector('[data-review-message]').textContent = error.message;
      applyButton.disabled = false;
    }
  }

  function closeModal() { modal.hidden = true; document.body.style.overflow = ''; }

  async function freezeCommandSelection() {
    const count = state.allFiltered ? state.total : state.selected.size;
    if (!count) throw new Error('Pilih minimal satu Employee pada tab Employee.');
    const selection = await requestJson(urls.selection, {
      method: 'POST',
      body: JSON.stringify({
        mode: state.allFiltered ? 'all_filtered' : 'explicit',
        employee_ids: state.allFiltered ? [] : [...state.selected],
        filters: state.filters,
      }),
    });
    return selection;
  }

  window.BulkOperationsWorkspace = {
    freezeCommandSelection,
    requestJson,
    selectedCount: () => (state.allFiltered ? state.total : state.selected.size),
    reload: () => loadRows({ force: true }),
    setStatus,
  };

  root.querySelector('[data-bulk-filter]').addEventListener('submit', (event) => {
    event.preventDefault();
    if (isDirty() && !window.confirm('Filter baru akan membuang perubahan staging. Lanjutkan?')) return;
    const form = new FormData(event.currentTarget); state.filters = {};
    form.forEach((value, key) => { if (String(value).trim()) state.filters[key] = String(value).trim(); });
    state.page = 1; resetStaging(false); loadRows({ force: true });
  });
  root.querySelector('[data-bulk-refresh]').addEventListener('click', () => loadRows());
  root.querySelector('[data-select-page]').addEventListener('change', (event) => {
    state.allFiltered = false; state.bulkCommand = null;
    state.rows.forEach((row) => event.target.checked ? state.selected.add(row.employee_id) : state.selected.delete(row.employee_id)); renderRows();
  });
  root.querySelector('[data-select-filtered]').addEventListener('change', (event) => {
    if (state.total > Number(limits.selection || 1000)) { event.target.checked = false; setStatus(`Hasil filter ${state.total} melewati batas ${limits.selection}. Persempit filter.`, true); return; }
    if (isDirty() && !window.confirm('Memilih seluruh hasil filter akan mengganti staging per baris. Lanjutkan?')) { event.target.checked = false; return; }
    resetStaging(false); state.allFiltered = event.target.checked; renderRows();
  });
  root.querySelector('[data-fill-apply]').addEventListener('click', () => fillSelection(false));
  root.querySelector('[data-fill-clear]').addEventListener('click', () => fillSelection(true));
  discardButton.addEventListener('click', () => { if (window.confirm('Buang seluruh perubahan staging?')) { resetStaging(); setStatus('Perubahan staging dibuang.'); } });
  reviewButton.addEventListener('click', createPreview);
  applyButton.addEventListener('click', applyPreview);
  root.querySelector('[data-review-close]').addEventListener('click', closeModal);
  modal.addEventListener('click', (event) => { if (event.target === modal) closeModal(); });
  root.querySelector('[data-page-prev]').addEventListener('click', () => { state.page -= 1; loadRows({ preserve: true }); });
  root.querySelector('[data-page-next]').addEventListener('click', () => { state.page += 1; loadRows({ preserve: true }); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !modal.hidden) closeModal(); });
  window.addEventListener('beforeunload', (event) => { if (isDirty()) { event.preventDefault(); event.returnValue = ''; } });

  loadRows({ force: true });
})();
