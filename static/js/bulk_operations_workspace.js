(function () {
  'use strict';

  const root = document.querySelector('[data-bulk-workspace]');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = 'true';

  const configNode = root.querySelector('[data-bulk-config]');
  const config = JSON.parse(configNode?.textContent || '{}');
  const urls = config.urls || {};
  const limits = config.limits || { selection: 1000, cells: 5000 };
  const canManage = config.canManage !== false;
  const canSelect = canManage || Boolean(config.canMovement);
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
    perPage: 50,
    domain: 'employee',
    pages: 1,
    total: 0,
    loading: false,
    preview: null,
    busy: false,
    loadError: false,
  };
  let loadController = null;

  const rowsNode = root.querySelector('[data-bulk-rows]');
  const statusNode = root.querySelector('[data-bulk-state]');
  const modal = root.querySelector('[data-review-modal]');
  const applyButton = root.querySelector('[data-bulk-apply]');
  const reviewButton = root.querySelector('[data-bulk-review]');
  const discardButton = root.querySelector('[data-bulk-discard]');

  function setStatus(message, isError) {
    statusNode.textContent = message || '';
    statusNode.classList.toggle('is-error', Boolean(isError));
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
    root.querySelector('[data-selection-label]').textContent = `${selectionCount} Employee dipilih${state.allFiltered ? ' · seluruh hasil filter' : ''}`;
    reviewButton.disabled = state.loading || state.busy || state.loadError || !canManage || !isDirty() || selectionCount === 0 || cellCount() > Number(limits.cells || 5000);
    discardButton.disabled = state.busy || !isDirty();
    const pageCheckbox = root.querySelector('[data-select-page]');
    const loadedIds = state.rows.map((row) => row.employee_id);
    pageCheckbox.checked = loadedIds.length > 0 && (state.allFiltered || loadedIds.every((id) => state.selected.has(id)));
    pageCheckbox.indeterminate = !pageCheckbox.checked && loadedIds.some((id) => state.selected.has(id));
    root.querySelector('[data-select-filtered]').checked = state.allFiltered;
    pageCheckbox.disabled = !canSelect || state.loading || state.busy || state.loadError || !loadedIds.length;
    root.querySelector('[data-select-filtered]').disabled = !canSelect || state.loading || state.busy || state.loadError || !state.total;
    root.querySelectorAll('[data-bulk-domain], [data-bulk-refresh], [data-page-size], [data-bulk-filter-toggle], [data-bulk-search] input, [data-bulk-search] button, [data-bulk-filter] input, [data-bulk-filter] select, [data-bulk-filter] button').forEach((control) => { control.disabled = state.busy; });
    root.querySelectorAll('[data-fill-apply], [data-fill-clear]').forEach((button) => {
      button.disabled = !canManage || state.loading || state.busy || state.loadError || !selectionCount;
    });
    root.querySelector('[data-matrix-scroll]').setAttribute('aria-busy', String(state.loading));
    const start = state.total ? (state.page - 1) * state.perPage + 1 : 0;
    root.querySelector('[data-page-label]').textContent = `${start}–${Math.min(state.page * state.perPage, state.total)} dari ${state.total} · Halaman ${state.page} dari ${state.pages}`;
    root.querySelector('[data-page-prev]').disabled = state.loading || state.busy || state.page <= 1;
    root.querySelector('[data-page-next]').disabled = state.loading || state.busy || state.page >= state.pages;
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
    params.set('per_page', String(state.perPage));
    return params.toString();
  }

  function currentValue(row, field) {
    const changes = state.edits.get(row.employee_id);
    if (changes && Object.prototype.hasOwnProperty.call(changes, field)) return changes[field];
    if (state.bulkCommand && Object.prototype.hasOwnProperty.call(state.bulkCommand, field)
      && (state.allFiltered || state.selected.has(row.employee_id))) return state.bulkCommand[field];
    return row.uniform[field];
  }

  function setEdit(employeeId, field, rawValue, deferRender) {
    if (!canManage || state.loading || state.busy || state.domain !== 'employee') return;
    if (state.allFiltered && state.bulkCommand) {
      setStatus('Gunakan Isi ke pilihan untuk seluruh hasil filter, atau buang perubahan sebelum mengedit satu sel.', true);
      return;
    }
    const wasAllFiltered = state.allFiltered;
    if (state.allFiltered) {
      state.allFiltered = false;
      state.bulkCommand = null;
      setStatus('Pilihan seluruh hasil filter dilepas karena Anda mengedit satu baris.');
    }
    const row = state.rowCache.get(employeeId);
    if (!row) return;
    const value = String(rawValue).trim() || null;
    const original = row.uniform[field] == null ? null : String(row.uniform[field]);
    const changes = { ...(state.edits.get(employeeId) || {}) };
    if (value === original) delete changes[field]; else changes[field] = value;
    if (Object.keys(changes).length) {
      state.edits.set(employeeId, changes);
      state.selected.add(employeeId);
    } else {
      state.edits.delete(employeeId);
    }
    state.preview = null;
    if (deferRender) return;
    if (wasAllFiltered) {
      renderRows();
      return;
    }
    const rowNode = rowsNode.querySelector(`tr[data-employee-id="${employeeId}"]`);
    const inputNode = rowNode?.querySelector(`[data-field="${field}"]`);
    if (inputNode) inputNode.size = Math.max(8, inputNode.value.length + 1);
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
      const cell = createCell('td', state.loadError ? 'Data belum tersedia. Gunakan Refresh untuk mencoba kembali.' : 'Tidak ada Employee dalam hasil filter.', 'bulk-empty');
      cell.colSpan = state.domain === 'employee' ? 12 : 7;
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

      const selectCell = createCell('td', '', 'bulk-freeze bulk-freeze-select');
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = state.allFiltered || state.selected.has(row.employee_id);
      checkbox.disabled = !canSelect || state.allFiltered || state.loading || state.busy;
      checkbox.setAttribute('aria-label', `Pilih ${row.full_name}`);
      checkbox.addEventListener('change', () => {
        if (checkbox.checked) state.selected.add(row.employee_id);
        else {
          if (state.edits.has(row.employee_id) && !window.confirm('Lepas pilihan dan buang perubahan Employee ini?')) { checkbox.checked = true; return; }
          state.selected.delete(row.employee_id);
          state.edits.delete(row.employee_id);
        }
        state.preview = null;
        renderRows();
      });
      selectCell.appendChild(checkbox);
      tr.appendChild(selectCell);
      const identityCell = createCell('td', '', 'bulk-freeze bulk-freeze-name');
      const identity = document.createElement('div'); identity.className = 'bulk-identity';
      identity.appendChild(createCell('strong', row.full_name));
      identityCell.appendChild(identity); tr.appendChild(identityCell);
      tr.appendChild(createCell('td', row.employee_number, 'bulk-employee-number'));
      const statusClass = ['inactive', 'resigned', 'terminated', 'blacklisted'].includes(row.employment_status) ? ' is-inactive' : ['suspended', 'probation'].includes(row.employment_status) ? ' is-warning' : '';
      const statusCell = document.createElement('td'); statusCell.appendChild(createCell('span', row.employment_status, `bulk-status${statusClass}`)); tr.appendChild(statusCell);
      tr.appendChild(createCell('td', row.department_name || '-'));
      tr.appendChild(createCell('td', row.position_name || '-'));
      tr.appendChild(createCell('td', row.assignment_label));
      fields.forEach((field) => {
        const td = document.createElement('td');
        td.dataset.uniformColumn = '';
        td.hidden = state.domain !== 'employee';
        const input = document.createElement('input');
        input.type = 'text'; input.maxLength = 50; input.className = 'bulk-cell';
        input.readOnly = !canManage || state.loading || state.busy || Boolean(state.allFiltered && state.bulkCommand);
        input.dataset.employeeId = String(row.employee_id); input.dataset.field = field;
        input.value = currentValue(row, field) == null ? '' : String(currentValue(row, field));
        input.size = Math.max(8, input.value.length + 1);
        input.setAttribute('aria-label', `${labels[field]} untuk ${row.full_name}`);
        if (state.edits.get(row.employee_id)?.hasOwnProperty(field) || (state.bulkCommand?.hasOwnProperty(field) && (state.allFiltered || state.selected.has(row.employee_id)))) input.classList.add('is-dirty');
        input.addEventListener('input', () => setEdit(row.employee_id, field, input.value));
        input.addEventListener('change', () => setEdit(row.employee_id, field, input.value));
        input.addEventListener('keydown', handleCellKeydown);
        input.addEventListener('paste', handlePaste);
        td.appendChild(input); tr.appendChild(td);
      });
      rowsNode.appendChild(tr);
    });
    updateSummary();
    syncFrozenColumns();
  }

  function syncFrozenColumns() {
    const table = root.querySelector('.bulk-matrix');
    table.style.setProperty('--bulk-select-width', `${table.querySelector('th.bulk-freeze-select').getBoundingClientRect().width}px`);
  }
  if (window.ResizeObserver) new ResizeObserver(syncFrozenColumns).observe(root.querySelector('.bulk-matrix'));

  const matrixScroller = root.querySelector('[data-matrix-scroll]');
  let shiftHeld = false;
  let matrixPan = null;
  function finishMatrixPan(keepReady) {
    if (!matrixPan) return;
    if (matrixScroller.hasPointerCapture(matrixPan.pointerId)) matrixScroller.releasePointerCapture(matrixPan.pointerId);
    matrixPan = null;
    matrixScroller.classList.remove('is-panning');
    matrixScroller.classList.toggle('is-pan-ready', Boolean(keepReady));
  }
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Shift') return;
    shiftHeld = true;
    if (!matrixPan) matrixScroller.classList.add('is-pan-ready');
  });
  document.addEventListener('keyup', (event) => {
    if (event.key !== 'Shift') return;
    shiftHeld = false;
    if (!matrixPan) matrixScroller.classList.remove('is-pan-ready');
  });
  matrixScroller.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || !event.shiftKey) return;
    event.preventDefault();
    matrixPan = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, left: matrixScroller.scrollLeft, top: matrixScroller.scrollTop };
    matrixScroller.setPointerCapture(event.pointerId);
    matrixScroller.classList.remove('is-pan-ready');
    matrixScroller.classList.add('is-panning');
  });
  matrixScroller.addEventListener('pointermove', (event) => {
    if (!matrixPan || event.pointerId !== matrixPan.pointerId) return;
    matrixScroller.scrollLeft = matrixPan.left - (event.clientX - matrixPan.x);
    matrixScroller.scrollTop = matrixPan.top - (event.clientY - matrixPan.y);
  });
  matrixScroller.addEventListener('pointerup', (event) => {
    if (matrixPan?.pointerId === event.pointerId) finishMatrixPan(event.shiftKey);
  });
  matrixScroller.addEventListener('pointercancel', () => finishMatrixPan(shiftHeld));
  window.addEventListener('blur', () => { shiftHeld = false; finishMatrixPan(false); });

  async function loadRows(options) {
    const force = Boolean(options?.force);
    const preserve = Boolean(options?.preserve);
    if (state.busy && !force) return false;
    if (!force && !preserve && isDirty() && !window.confirm('Perubahan staging akan dibuang sebelum memuat data lain. Lanjutkan?')) return false;
    if (!preserve) { resetStaging(false); state.rowCache.clear(); }
    loadController?.abort();
    const controller = new AbortController(); loadController = controller;
    state.loading = true; state.loadError = false; renderRows(); setStatus('Memuat data Employee…');
    try {
      const data = await requestJson(`${urls.rows}?${filtersQuery()}`, { method: 'GET', signal: controller.signal });
      if (loadController !== controller) return false;
      state.rows = data.items || [];
      // Preserve the version against which an unsaved edit was made across pages.
      state.rows.forEach((row) => { if (!state.edits.has(row.employee_id)) state.rowCache.set(row.employee_id, row); });
      state.page = data.pagination.page; state.pages = data.pagination.pages; state.total = data.pagination.total;
      setStatus('');
    } catch (error) {
      if (controller.signal.aborted) return false;
      state.rows = [];
      state.loadError = true;
      setStatus(error.message, true);
    } finally {
      if (loadController === controller) { state.loading = false; renderRows(); }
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
    if (!canManage || state.loading || state.busy || event.target.readOnly) { event.preventDefault(); return; }
    const text = event.clipboardData?.getData('text/plain');
    if (!text || (!text.includes('\t') && !text.includes('\n'))) return;
    event.preventDefault();
    const matrix = text.replace(/\r/g, '').split('\n').filter((line, index, all) => line !== '' || index < all.length - 1).map((line) => line.split('\t'));
    const startRow = state.rows.findIndex((row) => row.employee_id === Number(event.target.dataset.employeeId));
    const startCol = fields.indexOf(event.target.dataset.field);
    if (matrix.length + startRow > state.rows.length || matrix.some((values) => values.length + startCol > fields.length || values.some((value) => value.trim().length > 50))) {
      setStatus('Paste dibatalkan: data melewati baris halaman, kolom ukuran, atau batas 50 karakter per sel. Sesuaikan rentang lalu ulangi.', true);
      return;
    }
    matrix.forEach((values, rowOffset) => {
      const targetRow = state.rows[startRow + rowOffset];
      if (!targetRow) return;
      values.forEach((value, colOffset) => {
        const field = fields[startCol + colOffset];
        if (field) setEdit(targetRow.employee_id, field, value, true);
      });
    });
    renderRows();
    setStatus(`${matrix.length} baris hasil paste masuk ke staging. Sorting atau filter akan meminta konfirmasi sebelum staging dibuang.`);
  }

  function resetStaging(render) {
    state.edits.clear(); state.selected.clear(); state.allFiltered = false; state.bulkCommand = null; state.preview = null;
    if (render !== false) renderRows(); else updateSummary();
  }

  function fillSelection(clear) {
    if (!canManage || state.loading || state.busy || state.loadError) return;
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
    renderRows(); setStatus(`${labels[field]} distaging untuk ${count} Employee.${state.allFiltered ? ' Gunakan Isi ke pilihan untuk kolom lain, atau buang perubahan untuk kembali mengedit per sel.' : ''}`);
  }

  async function createPreview() {
    if (state.busy || state.loading || state.loadError || !canManage) return;
    const selectionMode = state.allFiltered ? 'all_filtered' : 'explicit';
    const employeeIds = state.allFiltered ? [] : [...state.edits.keys()].filter((id) => state.selected.has(id));
    if (!state.allFiltered && !employeeIds.length) { setStatus('Belum ada perubahan untuk direview.', true); return; }
    const containsClear = state.bulkCommand
      ? Object.values(state.bulkCommand).some((value) => value === null)
      : [...state.edits.values()].some((changes) => Object.values(changes).some((value) => value === null));
    if (containsClear && !window.confirm('Nilai kosong akan menghapus ukuran yang tersimpan. Lanjutkan ke preview?')) return;
    state.busy = true; renderRows(); setStatus('Membuat selection dan preview…');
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
      state.preview.idempotencyKey = window.crypto?.randomUUID?.() || `bulk-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      renderPreview(); openDialog(modal);
      setStatus(`Preview batch ${state.preview.batch_id} siap direview.`);
    } catch (error) {
      setStatus(error.message, true);
    } finally { state.busy = false; renderRows(); }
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
    if (state.busy || !state.preview?.can_apply) return;
    if (!window.confirm(`Terapkan ${state.preview.summary.changed_cell_count} perubahan secara atomik?`)) return;
    state.busy = true; applyButton.disabled = true;
    root.querySelector('[data-review-message]').textContent = 'Menerapkan perubahan…';
    const idempotencyKey = state.preview.idempotencyKey;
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
    } finally { state.busy = false; renderRows(); }
  }

  let dialogTrigger = null;
  function openDialog(dialog) {
    dialogTrigger = document.activeElement;
    dialog.hidden = false; document.body.style.overflow = 'hidden';
    dialog.querySelector('[role="dialog"]')?.focus();
  }
  function closeDialog(dialog) {
    dialog.hidden = true; document.body.style.overflow = '';
    dialogTrigger?.focus();
  }
  function closeModal() { if (!state.busy) closeDialog(modal); }

  async function freezeCommandSelection() {
    if (state.loading || state.loadError) throw new Error('Muat ulang matriks Employee sebelum menjalankan command.');
    if (isDirty()) throw new Error('Review dan Apply atau buang perubahan ukuran pada tab Employee sebelum menjalankan command lain.');
    const count = state.allFiltered ? state.total : state.selected.size;
    if (!count) throw new Error('Pilih minimal satu Employee pada matriks.');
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
    openDialog,
    closeDialog,
    setDomain(domain) {
      state.domain = domain;
      root.querySelectorAll('[data-uniform-controls], [data-uniform-column]').forEach((node) => { node.hidden = domain !== 'employee'; });
      const limit = { assignment: 100, position: 50, employment: 50, roster: 100 }[domain];
      root.querySelector('[data-matrix-hint]').textContent = domain === 'employee'
        ? 'Ukuran perlengkapan Employee: edit sel atau tempel dari spreadsheet, lalu review perubahan.'
        : `Pilih Employee untuk ${domain === 'employment' ? 'Employment / Status' : domain}. Maksimal ${limit} Employee per command. Atur perubahan di bawah matriks.`;
      if (!state.loading && !state.loadError) setStatus('');
      renderRows();
    },
  };

  const filterForm = root.querySelector('[data-bulk-filter]');
  const searchForm = root.querySelector('[data-bulk-search]');
  const searchInput = searchForm.elements.q;
  const filterToggle = root.querySelector('[data-bulk-filter-toggle]');
  const filterShell = root.querySelector('[data-bulk-filter-shell]');
  const filterDefaults = { sort: 'name', direction: 'asc' };
  const filterLabels = { q: 'Pencarian', status: 'Status', site_id: 'Site', department_id: 'Department', position_id: 'Position', job_level_id: 'Level', certificate_type_id: 'Sertifikasi', assignment_id: 'Assignment', join_from: 'Bergabung sejak', join_to: 'Bergabung sampai', profile_completeness: 'Kelengkapan profil', account_registration: 'Akun', contract_expiry_days: 'Kontrak berakhir (hari)', compliance_expiry_days: 'Kepatuhan berakhir (hari)', sort: 'Urutkan', direction: 'Arah' };
  const filterControls = [...filterForm.elements].filter((input) => input.name);

  function syncFilterDraft() {
    let count = 0;
    filterControls.forEach((control) => {
      const hasValue = Boolean(control.value) && control.value !== filterDefaults[control.name];
      if (hasValue) count += 1;
      control.closest('.employee-filter-field')?.classList.toggle('has-value', hasValue);
    });
    [root.querySelector('[data-bulk-filter-count]'), filterForm.querySelector('[data-efp-badge]')].forEach((badge) => {
      badge.hidden = count === 0; badge.textContent = String(count);
    });
    filterToggle.classList.toggle('has-active-filters', count > 0);
    filterToggle.setAttribute('aria-label', count ? `Buka filter matriks, ${count} filter dipilih` : 'Buka filter matriks');
    const inherited = filterForm.querySelector('[data-inherited-filters]');
    inherited.replaceChildren();
    filterControls.filter((control) => control.type === 'hidden' && control.value).forEach((control) => {
      const remove = createCell('button', `${filterLabels[control.name] || control.name}: ${control.value} ×`);
      remove.type = 'button';
      remove.setAttribute('aria-label', `Lepas filter bawaan ${filterLabels[control.name] || control.name}`);
      remove.addEventListener('click', () => { control.value = ''; syncFilterDraft(); });
      inherited.appendChild(remove);
    });
    inherited.hidden = !inherited.children.length;
  }

  function positionFilterPanel(resize = false) {
    if (filterForm.hidden) return;
    const trigger = filterToggle.getBoundingClientRect();
    const mobile = window.matchMedia('(max-width: 760px)').matches;
    const anchorTop = mobile ? trigger.bottom + 8 : trigger.top;
    // Keep the opening height while scrolling; only opening/viewport resize resizes the body.
    if (resize) {
      const availableTop = Math.max(12, Math.min(anchorTop, window.innerHeight - 180));
      filterForm.style.maxHeight = `${Math.max(0, window.innerHeight - availableTop - 12)}px`;
    }
    const { width, height } = filterForm.getBoundingClientRect();
    const top = Math.max(12, Math.min(anchorTop, window.innerHeight - height - 12));
    const left = Math.max(12, Math.min(mobile ? trigger.right - width : trigger.left - width - 10, window.innerWidth - width - 12));
    filterForm.style.left = `${left}px`;
    filterForm.style.top = `${top}px`;
  }
  function closeFilterPanel(restoreFocus) {
    filterForm.hidden = true; filterToggle.setAttribute('aria-expanded', 'false');
    if (restoreFocus) filterToggle.focus();
  }
  filterToggle.addEventListener('click', () => {
    if (!filterForm.hidden) { closeFilterPanel(true); return; }
    filterToggle.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (window.innerHeight - filterToggle.getBoundingClientRect().bottom < 280) filterToggle.scrollIntoView({ block: 'center', inline: 'nearest' });
    filterForm.hidden = false; filterToggle.setAttribute('aria-expanded', 'true');
    positionFilterPanel(true); filterForm.focus({ preventScroll: true });
  });
  filterForm.querySelector('[data-employee-filter-close]').addEventListener('click', () => closeFilterPanel(true));
  filterForm.querySelector('[data-employee-filter-reset]').addEventListener('click', () => {
    filterControls.forEach((control) => { control.value = filterDefaults[control.name] || ''; });
    syncFilterDraft();
  });
  filterForm.addEventListener('input', syncFilterDraft);
  filterForm.addEventListener('change', syncFilterDraft);
  document.addEventListener('click', (event) => {
    if (!filterForm.hidden && !filterShell.contains(event.target)) closeFilterPanel(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !filterForm.hidden) { event.preventDefault(); closeFilterPanel(true); }
  });
  window.addEventListener('resize', () => positionFilterPanel(true));
  window.addEventListener('scroll', () => positionFilterPanel(), true);

  function applyFilters(filters, preserveDraft) {
    if (state.busy) return false;
    if (isDirty() && !window.confirm('Filter baru akan membuang perubahan staging. Lanjutkan?')) return false;
    state.filters = filters; state.page = 1;
    searchInput.value = filters.q || '';
    if (!preserveDraft) {
      filterControls.forEach((input) => { input.value = filters[input.name] ?? filterDefaults[input.name] ?? ''; });
      syncFilterDraft();
    }
    const location = new URL(window.location.href);
    location.search = '';
    location.searchParams.set('domain', state.domain);
    Object.entries(filters).forEach(([key, value]) => location.searchParams.set(key, value));
    window.history.replaceState({}, '', location);
    renderScope(); loadRows({ force: true });
    return true;
  }
  function renderScope() {
    const summary = root.querySelector('[data-scope-summary]');
    summary.replaceChildren();
    Object.entries(state.filters).filter(([key, value]) => value !== '' && !['sort', 'direction'].includes(key)).forEach(([key, value]) => {
      const control = filterForm.elements.namedItem(key);
      const display = control?.tagName === 'SELECT' ? [...control.options].find((option) => option.value === String(value))?.textContent || value : value;
      const button = createCell('button', `${filterLabels[key] || key}: ${display} ×`);
      button.type = 'button'; button.setAttribute('aria-label', `Hapus filter ${filterLabels[key] || key}`);
      button.addEventListener('click', () => { const filters = { ...state.filters }; delete filters[key]; applyFilters(filters); });
      summary.appendChild(button);
    });
  }
  filterForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const filters = {};
    new FormData(filterForm).forEach((value, key) => { if (String(value).trim()) filters[key] = String(value).trim(); });
    if (searchInput.value.trim()) filters.q = searchInput.value.trim();
    if (applyFilters(filters)) closeFilterPanel(true);
  });
  searchForm.addEventListener('submit', (event) => {
    event.preventDefault();
    const filters = { ...state.filters };
    if (searchInput.value.trim()) filters.q = searchInput.value.trim(); else delete filters.q;
    applyFilters(filters, true);
  });
  root.querySelector('[data-bulk-refresh]').addEventListener('click', () => loadRows());
  root.querySelector('[data-select-page]').addEventListener('change', (event) => {
    const checked = event.target.checked;
    if (isDirty() && (state.allFiltered || !checked) && !window.confirm('Perubahan pada pilihan yang dilepas akan dibuang. Lanjutkan?')) { updateSummary(); return; }
    state.allFiltered = false; state.bulkCommand = null;
    state.rows.forEach((row) => {
      if (checked) state.selected.add(row.employee_id);
      else { state.selected.delete(row.employee_id); state.edits.delete(row.employee_id); }
    });
    state.preview = null; renderRows();
  });
  root.querySelector('[data-select-filtered]').addEventListener('change', (event) => {
    const checked = event.target.checked;
    if (state.total > Number(limits.selection || 1000)) { event.target.checked = false; setStatus(`Hasil filter ${state.total} melewati batas ${limits.selection}. Persempit filter.`, true); return; }
    if (isDirty() && !window.confirm('Mengubah pilihan seluruh hasil filter akan mengganti staging. Lanjutkan?')) { updateSummary(); return; }
    resetStaging(false); state.allFiltered = checked; renderRows();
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
  root.querySelector('[data-page-size]').addEventListener('change', (event) => { state.perPage = Number(event.target.value); state.page = 1; loadRows({ preserve: true }); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !modal.hidden) closeModal(); });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Tab') return;
    const dialog = root.querySelector('.bulk-modal:not([hidden])');
    if (!dialog) return;
    const focusable = [...dialog.querySelectorAll('button:not(:disabled), a[href], input, select, [tabindex="0"]')].filter((node) => node.getClientRects().length);
    const first = focusable[0], last = focusable[focusable.length - 1];
    if (event.shiftKey && (document.activeElement === first || document.activeElement.matches('[role="dialog"]'))) { event.preventDefault(); last?.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
  });
  window.addEventListener('beforeunload', (event) => { if (isDirty()) { event.preventDefault(); event.returnValue = ''; } });

  syncFilterDraft(); renderScope(); loadRows({ force: true });
})();
