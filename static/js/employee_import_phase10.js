(() => {
  const root = document.querySelector('[data-employee-import-root]');
  if (!root || root.dataset.initialized === 'true') return;
  root.dataset.initialized = 'true';

  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const form = root.querySelector('[data-import-upload-form]');
  const fileInput = root.querySelector('[data-import-file]');
  const uploadButton = root.querySelector('[data-import-upload-button]');
  const retryUpload = root.querySelector('[data-import-retry-upload]');
  const statusBox = root.querySelector('[data-import-status]');
  const errorSummary = root.querySelector('[data-import-error-summary]');
  const mutationsEnabled = root.dataset.mutationsEnabled === 'true';
  const discardConfirmation = [
    'Yakin ingin menghapus Review Buffer batch ini?',
    '',
    'Seluruh kandidat yang belum diimport, hasil validasi, dan file privat batch akan dihapus permanen. Employee yang sudah tersimpan tidak akan dihapus.',
    '',
    'Tindakan ini tidak dapat dibatalkan.',
  ].join('\n');
  const state = {
    batch: null,
    issuePage: 1,
    bufferPage: 1,
    bufferItems: [],
    bufferBatchId: null,
    bufferSummary: {},
    selected: new Map(),
    pendingSelectionIds: new Set(),
    busy: false,
    approvalKey: null,
    view: 'upload',
  };

  const escapeHtml = (value) => String(value ?? '').replace(/[&<>'"]/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;',
  })[char]);
  const setHidden = (selector, hidden) => root.querySelector(selector)?.toggleAttribute('hidden', hidden);
  const showError = (title, message) => {
    if (!errorSummary) return;
    errorSummary.hidden = false;
    errorSummary.querySelector('[data-import-error-title]').textContent = title;
    errorSummary.querySelector('[data-import-error-message]').textContent = message;
    errorSummary.focus({ preventScroll: false });
  };
  const clearError = () => { if (errorSummary) errorSummary.hidden = true; };
  const setBusy = (busy) => {
    state.busy = busy;
    if (uploadButton) uploadButton.disabled = busy;
    const refreshButton = root.querySelector('[data-buffer-refresh]');
    if (refreshButton) refreshButton.disabled = busy;
    root.querySelectorAll('[data-buffer-approve],[data-buffer-reject],[data-buffer-discard]').forEach((button) => {
      if (busy) button.disabled = true;
    });
    root.setAttribute('aria-busy', busy ? 'true' : 'false');
  };
  const setStatus = (kind, title, message) => {
    if (!statusBox) return;
    statusBox.className = `employee-import-status is-${kind}`;
    statusBox.querySelector('.employee-import-status__mark').textContent = ({
      empty: '○', loading: '◌', ready: '✓', success: '✓', invalid: '!', failed: '×', expired: '⌛',
    })[kind] || '•';
    statusBox.querySelector('strong').textContent = title;
    statusBox.querySelector('p').textContent = message;
  };
  const api = async (url, options = {}) => {
    const headers = new Headers(options.headers || {});
    if (options.method && options.method !== 'GET') headers.set('X-CSRF-Token', csrf);
    const response = await fetch(url, { credentials: 'same-origin', ...options, headers });
    let body = {};
    try { body = await response.json(); } catch (_error) { body = {}; }
    if (!response.ok) {
      const error = new Error(body.message || `Request gagal (${response.status}).`);
      error.status = response.status;
      error.body = body;
      throw error;
    }
    return body;
  };
  const batchUrl = (batchId) => `/dashboard/admin/employees/import/batches/${encodeURIComponent(batchId)}`;
  const updateUrl = (mode = 'replace') => {
    const url = new URL(window.location.href);
    if (root.dataset.embeddedModal === 'true') url.searchParams.set('import', '1');
    if (state.batch?.batch_id) url.searchParams.set('batch_id', state.batch.batch_id);
    else url.searchParams.delete('batch_id');
    if (state.view === 'buffer') url.searchParams.set('view', 'buffer');
    else url.searchParams.delete('view');
    const selected = [...state.selected.keys()].slice(0, 50);
    if (selected.length) url.searchParams.set('selected', selected.join(','));
    else url.searchParams.delete('selected');
    history[`${mode}State`]({ batchId: state.batch?.batch_id || '', view: state.view }, '', url);
  };
  const switchView = (view, { updateHistory = true } = {}) => {
    state.view = view === 'buffer' ? 'buffer' : 'upload';
    root.querySelectorAll('[data-import-view-tab]').forEach((tab) => {
      const active = tab.dataset.importViewTab === state.view;
      tab.classList.toggle('active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    root.querySelectorAll('[data-import-view-panel]').forEach((panel) => {
      panel.hidden = panel.dataset.importViewPanel !== state.view;
    });
    if (updateHistory) updateUrl('push');
    if (state.view === 'buffer') loadBuffer().catch((error) => showError('Buffer gagal dimuat', error.message));
  };
  const activateStep = (key) => {
    const order = ['upload', 'validate', 'review', 'result'];
    const activeIndex = order.indexOf(key);
    root.querySelectorAll('[data-import-step]').forEach((step) => {
      const index = order.indexOf(step.dataset.importStep);
      step.classList.toggle('is-active', index === activeIndex);
      step.classList.toggle('is-complete', index < activeIndex);
    });
  };

  const renderMetrics = (batch) => {
    const metrics = root.querySelector('[data-import-metrics]');
    if (!metrics) return;
    metrics.hidden = false;
    metrics.querySelectorAll('[data-import-metric]').forEach((node) => {
      const key = node.dataset.importMetric;
      const raw = batch[key];
      node.textContent = key.endsWith('_duration_ms')
        ? (raw == null ? '-' : `${Number(raw).toFixed(1)} ms`)
        : String(raw ?? '-');
    });
    const expiry = root.querySelector('[data-import-expiry]');
    if (expiry) {
      expiry.hidden = !batch.buffer_expires_at;
      expiry.textContent = batch.buffer_expires_at ? `Buffer disimpan sampai ${batch.buffer_expires_at}.` : '';
    }
  };
  const renderValidationSummary = (batch) => {
    const summary = root.querySelector('[data-import-validation-summary]');
    if (!summary) return;
    summary.hidden = false;
    const values = {
      errors: Number(batch.error_count || 0),
      warnings: Number(batch.operator_warning_count ?? batch.warning_count ?? 0),
      normalizations: Number(batch.parser_normalization_count || 0),
    };
    summary.querySelectorAll('[data-import-summary]').forEach((node) => {
      node.textContent = String(values[node.dataset.importSummary] ?? 0);
    });
  };
  const renderNormalizationNotice = (batch) => {
    const notice = root.querySelector('[data-import-normalization-notice]');
    const message = root.querySelector('[data-import-normalization-message]');
    const summary = batch.normalization_summary || {};
    const count = Number(summary.count ?? batch.parser_normalization_count ?? 0);
    if (!notice || !message) return;
    notice.hidden = !count;
    message.textContent = summary.message || `${count} normalisasi teknis aman diterapkan; nilai data bisnis tidak diubah.`;
  };
  const renderPreview = (batch) => {
    const panel = root.querySelector('[data-import-preview-panel]');
    const body = root.querySelector('[data-import-preview-body]');
    const empty = root.querySelector('[data-import-preview-empty]');
    const rows = Array.isArray(batch.preview) ? batch.preview : [];
    if (!panel || !body || !empty) return;
    panel.hidden = false;
    empty.hidden = rows.length > 0;
    body.innerHTML = rows.map((row) => `<tr><td>${escapeHtml(row._row)}</td><td>${escapeHtml(row.employee_number)}</td><td>${escapeHtml(row.full_name)}</td><td>${escapeHtml(row.work_email || '-')}</td><td>Review Buffer</td></tr>`).join('');
  };
  const renderIssues = async () => {
    const batch = state.batch;
    const operatorIssueCount = Number(batch?.operator_issue_count ?? batch?.issue_count ?? 0);
    if (!batch || !operatorIssueCount) { setHidden('[data-import-issues-panel]', true); return; }
    const severity = root.querySelector('[data-import-issue-severity]')?.value || '';
    const sheet = root.querySelector('[data-import-issue-sheet]')?.value.trim() || '';
    const code = root.querySelector('[data-import-issue-code]')?.value.trim() || '';
    const perPage = Number(root.querySelector('[data-import-issue-page-size]')?.value || 10);
    const params = new URLSearchParams({ page: String(state.issuePage), per_page: String(perPage) });
    if (severity) params.set('severity', severity);
    if (sheet) params.set('sheet', sheet);
    if (code) params.set('code', code);
    const result = await api(`${batch.issues_url}?${params}`);
    const body = root.querySelector('[data-import-issues-body]');
    body.innerHTML = result.items.map((item) => {
      const location = [item.sheet || 'Workbook', item.row ? `baris ${item.row}` : '', item.column || ''].filter(Boolean).join(' · ');
      return `<tr><td><span class="employee-status-badge is-${escapeHtml(item.severity)}">${escapeHtml(item.severity)}</span></td><td>${escapeHtml(location)}</td><td>${escapeHtml(item.field_label || 'Struktur workbook')}</td><td>${escapeHtml(item.code)}</td><td>${escapeHtml(item.message)}</td><td>${escapeHtml(item.recommended_action || '-')}</td></tr>`;
    }).join('') || '<tr><td colspan="6" class="muted">Tidak ada issue pada filter ini.</td></tr>';
    root.querySelector('[data-import-issues-panel]').hidden = false;
    const reportQuery = new URLSearchParams();
    if (severity) reportQuery.set('severity', severity);
    if (sheet) reportQuery.set('sheet', sheet);
    if (code) reportQuery.set('code', code);
    const suffix = reportQuery.size ? `?${reportQuery}` : '';
    root.querySelector('[data-import-error-workbook]').href = `${batch.error_workbook_url}${suffix}`;
    root.querySelector('[data-import-error-csv]').href = `${batch.error_csv_url}${suffix}`;
    const freshTemplate = root.querySelector('[data-import-download-fresh]');
    freshTemplate.hidden = !batch.template_refresh_recommended;
    freshTemplate.href = root.dataset.templateUrl;
    const acknowledgement = root.querySelector('[data-import-warning-ack]');
    const acknowledgementInput = root.querySelector('[data-import-warning-ack-input]');
    acknowledgement.hidden = !Number(batch.operator_warning_count ?? batch.warning_count ?? 0);
    acknowledgementInput.checked = Boolean(batch.warnings_acknowledged);
    acknowledgementInput.disabled = Boolean(batch.warnings_acknowledged);
    root.querySelector('[data-import-issue-summary]').textContent = `${result.total} issue · page ${result.page}`;
    root.querySelector('[data-import-issues-prev]').disabled = result.page <= 1;
    root.querySelector('[data-import-issues-next]').disabled = result.page * result.per_page >= result.total;
  };
  const applyBatch = async (batch, { updateHistory = true } = {}) => {
    state.batch = batch;
    clearError();
    renderMetrics(batch);
    renderValidationSummary(batch);
    renderNormalizationNotice(batch);
    renderPreview(batch);
    await renderIssues();
    const counts = batch.review_summary || {};
    const readyCount = Number(counts.NEEDS_REVIEW || 0);
    if (batch.review_status === 'STAGED' || batch.review_status === 'REVIEWING') {
      activateStep('review');
      setStatus(batch.status === 'INVALID' ? 'invalid' : 'ready', 'Kandidat masuk review buffer', `${readyCount} kandidat dapat direview. Tidak ada Employee yang dibuat saat upload.`);
    } else if (batch.review_status === 'DISCARDED') {
      activateStep('upload');
      setStatus('empty', 'Review buffer telah dihapus', 'Perbaiki workbook lalu upload ulang untuk membuat batch baru.');
    } else if (batch.status === 'EXPIRED') {
      activateStep('validate');
      setStatus('expired', 'Batch kedaluwarsa', 'Upload ulang workbook untuk membuat buffer baru.');
    } else {
      activateStep('validate');
      setStatus('invalid', 'Workbook belum dapat distaging', `${batch.error_count || 0} error ditemukan.`);
    }
    updateDiscardAction();
    if (updateHistory) updateUrl('push');
  };
  const loadBatch = async (batchId) => {
    if (!batchId) return;
    setBusy(true);
    setStatus('loading', 'Memuat batch', 'Mengambil status terbaru dari server.');
    try { await applyBatch(await api(batchUrl(batchId)), { updateHistory: false }); }
    catch (error) { setStatus('failed', 'Batch tidak dapat dibuka', 'Batch tidak ditemukan pada akun bisnis/actor aktif.'); showError('Akses batch ditolak', error.message); }
    finally { setBusy(false); }
  };
  const upload = async () => {
    if (!fileInput?.files?.length) { showError('File wajib dipilih', 'Pilih template `.xlsx` yang sudah diisi.'); fileInput?.focus(); return; }
    clearError(); setBusy(true); activateStep('validate');
    setStatus('loading', 'Upload dan validasi', 'Memeriksa signature, struktur, reference, dan data domain.');
    retryUpload.hidden = true;
    const data = new FormData(); data.append('csrf_token', csrf); data.append('file', fileInput.files[0]);
    try { await applyBatch(await api(root.dataset.uploadUrl, { method: 'POST', body: data })); }
    catch (error) { activateStep('upload'); setStatus('failed', 'Upload gagal', 'File belum berhasil divalidasi.'); showError('Upload ditolak', error.message); retryUpload.hidden = false; }
    finally { setBusy(false); }
  };

  const bufferParams = () => {
    const params = new URLSearchParams({ page: String(state.bufferPage), per_page: '50' });
    if (state.batch?.batch_id) params.set('batch_id', state.batch.batch_id);
    const formData = new FormData(root.querySelector('[data-buffer-filter-form]'));
    for (const [key, value] of formData.entries()) if (String(value).trim()) params.set(key, String(value).trim());
    return params;
  };
  const statusLabel = (status) => ({
    NEEDS_REVIEW: 'Menunggu Review', BLOCKED: 'Blocked', SUPERSEDED: 'Duplikat Lama',
    REJECTED: 'Ditolak', IMPORTED: 'Sudah Masuk', FAILED: 'Gagal', APPROVING: 'Diproses',
  })[status] || status;
  const updateDiscardAction = () => {
    const button = root.querySelector('[data-buffer-discard]');
    const guidance = root.querySelector('[data-buffer-discard-guidance]');
    if (!button) return;
    const counts = state.batch?.review_summary || state.bufferSummary || {};
    const batchId = state.batch?.batch_id || state.bufferBatchId;
    const hasCandidates = Object.values(counts).some((value) => Number(value) > 0);
    const importedCount = Number(counts.IMPORTED || 0);
    const approvingCount = Number(counts.APPROVING || 0);
    const unsafe = importedCount > 0 || approvingCount > 0;
    const canDiscard = Boolean(batchId) && hasCandidates && !unsafe
      && state.batch?.review_status !== 'DISCARDED';
    button.disabled = state.busy || !canDiscard;
    button.title = canDiscard
      ? 'Hapus seluruh hasil Review Buffer untuk batch yang sedang dibuka.'
      : (unsafe ? 'Batch yang sedang diproses atau sudah menghasilkan Employee tidak dapat dihapus.' : 'Buka satu batch Review Buffer yang belum diimport.');
    if (!guidance) return;
    guidance.hidden = !unsafe;
    if (importedCount > 0) {
      guidance.textContent = `${importedCount} kandidat sudah menjadi Employee Draft. Riwayat batch dipertahankan untuk audit dan tidak dapat dihapus dari Review Buffer.`;
    } else if (approvingCount > 0) {
      guidance.textContent = `${approvingCount} kandidat sedang diproses. Tunggu proses selesai sebelum melakukan tindakan lain pada batch.`;
    } else {
      guidance.textContent = '';
    }
  };
  const updateBulkActions = () => {
    const count = state.selected.size;
    root.querySelector('[data-buffer-selected-count]').textContent = String(count);
    root.querySelector('[data-buffer-approve]').disabled = state.busy || count === 0;
    root.querySelector('[data-buffer-reject]').disabled = state.busy || count === 0;
    const visibleReady = state.bufferItems.filter((item) => item.status === 'NEEDS_REVIEW' && !item.expired);
    const selectVisible = root.querySelector('[data-buffer-select-visible]');
    selectVisible.checked = visibleReady.length > 0 && visibleReady.every((item) => state.selected.has(item.candidate_id));
    selectVisible.indeterminate = visibleReady.some((item) => state.selected.has(item.candidate_id)) && !selectVisible.checked;
  };
  const renderBuffer = (result) => {
    state.bufferItems = result.items || [];
    state.bufferSummary = result.summary || {};
    const batchIds = Array.isArray(result.batch_ids) ? result.batch_ids : [];
    state.bufferBatchId = batchIds.length === 1 ? batchIds[0] : null;
    if (state.batch) state.batch.review_summary = result.summary || {};
    state.bufferItems.filter((item) => state.pendingSelectionIds.has(item.candidate_id) && item.status === 'NEEDS_REVIEW' && !item.expired)
      .forEach((item) => state.selected.set(item.candidate_id, item));
    state.pendingSelectionIds.clear();
    Object.entries(result.summary || {}).forEach(([status, total]) => {
      const node = root.querySelector(`[data-buffer-summary="${status}"]`);
      if (node) node.textContent = String(total);
    });
    root.querySelectorAll('[data-buffer-summary]').forEach((node) => {
      if (!(node.dataset.bufferSummary in (result.summary || {}))) node.textContent = '0';
    });
    const body = root.querySelector('[data-buffer-body]');
    body.innerHTML = state.bufferItems.map((item) => {
      const selectable = item.status === 'NEEDS_REVIEW' && !item.expired;
      const issues = `${Number(item.error_count || 0)} error · ${Number(item.warning_count || 0)} warning`;
      const failure = item.failure_message ? `<div class="employee-import-candidate-error">${escapeHtml(item.failure_message)}</div>` : '';
      const label = item.expired ? 'Kedaluwarsa' : statusLabel(item.status);
      return `<tr data-buffer-row="${escapeHtml(item.candidate_id)}"><td class="employee-import-check-column"><input type="checkbox" data-buffer-select="${escapeHtml(item.candidate_id)}" ${selectable ? '' : 'disabled'} ${state.selected.has(item.candidate_id) ? 'checked' : ''} aria-label="Pilih ${escapeHtml(item.employee_number)}" /></td><td>${escapeHtml(item.source_row_number)}</td><td>${escapeHtml(item.employee_number)}</td><td>${escapeHtml(item.display_name || item.normalized_full_name)}</td><td>${escapeHtml(item.join_date || '-')}</td><td>${escapeHtml(issues)}${failure}</td><td><span class="employee-import-candidate-status is-${escapeHtml(item.expired ? 'expired' : item.status.toLowerCase())}">${escapeHtml(label)}</span></td></tr>`;
    }).join('');
    root.querySelector('[data-buffer-empty]').hidden = state.bufferItems.length > 0;
    root.querySelector('[data-buffer-page-summary]').textContent = `${result.total} kandidat · page ${result.page}`;
    const paginationActions = root.querySelector('[data-buffer-pagination-actions]');
    paginationActions.hidden = Number(result.total) <= Number(result.per_page);
    root.querySelector('[data-buffer-prev]').disabled = result.page <= 1;
    root.querySelector('[data-buffer-next]').disabled = result.page * result.per_page >= result.total;
    body.querySelectorAll('[data-buffer-select]').forEach((checkbox) => checkbox.addEventListener('change', () => {
      const item = state.bufferItems.find((candidate) => candidate.candidate_id === checkbox.dataset.bufferSelect);
      if (!item) return;
      const selectedBatch = [...state.selected.values()][0]?.batch_id;
      if (checkbox.checked && selectedBatch && selectedBatch !== item.batch_id) {
        checkbox.checked = false;
        showError('Pilih satu batch', 'Bulk approval hanya dapat memproses kandidat dari batch yang sama.');
        return;
      }
      if (checkbox.checked) state.selected.set(item.candidate_id, item); else state.selected.delete(item.candidate_id);
      state.approvalKey = null;
      updateUrl('replace');
      updateBulkActions();
    }));
    updateBulkActions();
    updateDiscardAction();
  };
  const loadBuffer = async () => {
    setBusy(true);
    try { renderBuffer(await api(`${root.dataset.candidatesUrl}?${bufferParams()}`)); }
    catch (error) { showError('Review buffer gagal dimuat', error.message); }
    finally { setBusy(false); updateBulkActions(); updateDiscardAction(); }
  };
  const showOperationResult = (message, kind = 'info') => {
    const node = root.querySelector('[data-buffer-operation-result]');
    node.hidden = false;
    node.className = `alert ${kind}`;
    node.textContent = message;
  };
  const approveSelected = async () => {
    const items = [...state.selected.values()];
    if (!items.length || state.busy) return;
    const batchId = items[0].batch_id;
    if (items.some((item) => item.batch_id !== batchId)) { showError('Pilih satu batch', 'Bulk approval hanya dapat memproses satu batch.'); return; }
    if (!state.approvalKey) state.approvalKey = `buffer-${globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`}`;
    root.querySelector('[data-buffer-approve-dialog]')?.close();
    setBusy(true);
    try {
      const result = await api(root.dataset.approveUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': state.approvalKey },
        body: JSON.stringify({ batch_id: batchId, candidate_ids: items.map((item) => item.candidate_id) }),
      });
      showOperationResult(`${result.imported_count} kandidat menjadi Employee Draft · ${result.failed_count} gagal.`, result.failed_count ? 'info' : 'success');
      state.selected.clear(); state.approvalKey = null;
      activateStep('result');
      await loadBuffer();
      if (state.batch?.batch_id === batchId) await loadBatch(batchId);
    } catch (error) { showError('Approval tidak selesai', error.message); }
    finally { setBusy(false); updateBulkActions(); }
  };
  const rejectSelected = async () => {
    const ids = [...state.selected.keys()];
    const reason = root.querySelector('[data-buffer-reject-reason]')?.value.trim() || '';
    if (reason.length < 3) { showError('Alasan wajib diisi', 'Masukkan alasan penolakan minimal 3 karakter.'); return; }
    root.querySelector('[data-buffer-reject-dialog]')?.close();
    setBusy(true);
    try {
      const result = await api(root.dataset.rejectUrl, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ candidate_ids: ids, reason }),
      });
      showOperationResult(`${result.rejected_count} kandidat ditolak dan tetap tercatat pada audit.`, 'success');
      state.selected.clear();
      await loadBuffer();
    } catch (error) { showError('Penolakan tidak selesai', error.message); }
    finally { setBusy(false); updateBulkActions(); }
  };
  const discardBatch = async () => {
    const batchId = state.batch?.batch_id || state.bufferBatchId;
    if (!batchId || state.busy) return;
    setBusy(true);
    try {
      const endpoint = root.dataset.discardUrlTemplate.replace('__BATCH_ID__', encodeURIComponent(batchId));
      const result = await api(endpoint, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
      });
      state.selected.clear(); state.approvalKey = null;
      await applyBatch(await api(batchUrl(batchId)), { updateHistory: false });
      updateUrl('replace');
      await loadBuffer();
      const cleanup = result.file_deleted ? '' : ' File privat tidak lagi direferensikan dan menunggu cleanup.';
      showOperationResult(`${result.discarded_count} kandidat dan hasil validasi batch telah dihapus.${cleanup}`, result.file_deleted ? 'success' : 'info');
    } catch (error) { showError('Review buffer tidak dapat dihapus', error.message); }
    finally { setBusy(false); updateBulkActions(); updateDiscardAction(); }
  };
  const resetWorkspace = ({ updateHistory = true } = {}) => {
    state.batch = null; state.issuePage = 1; state.selected.clear(); state.pendingSelectionIds.clear(); state.bufferBatchId = null;
    state.bufferSummary = {}; clearError(); form?.reset();
    root.querySelector('[data-import-file-name]').textContent = 'Belum ada file dipilih';
    ['[data-import-preview-panel]', '[data-import-issues-panel]', '[data-import-metrics]', '[data-import-expiry]', '[data-import-validation-summary]', '[data-import-normalization-notice]'].forEach((selector) => setHidden(selector, true));
    retryUpload.hidden = true;
    setStatus('empty', mutationsEnabled ? 'Belum ada batch' : 'Import dinonaktifkan', mutationsEnabled ? 'Pilih template yang sudah diisi untuk memulai.' : 'Buffer lama tetap dapat dibuka read-only.');
    activateStep('upload');
    updateDiscardAction();
    if (updateHistory) updateUrl('push');
  };

  form?.addEventListener('submit', (event) => { event.preventDefault(); upload(); });
  retryUpload?.addEventListener('click', upload);
  root.querySelector('[data-import-reset]')?.addEventListener('click', resetWorkspace);
  fileInput?.addEventListener('change', () => { root.querySelector('[data-import-file-name]').textContent = fileInput.files?.[0]?.name || 'Belum ada file dipilih'; clearError(); });
  const dropzone = root.querySelector('[data-import-dropzone]');
  ['dragenter', 'dragover'].forEach((name) => dropzone?.addEventListener(name, (event) => { event.preventDefault(); dropzone.classList.add('is-dragover'); }));
  ['dragleave', 'drop'].forEach((name) => dropzone?.addEventListener(name, () => dropzone.classList.remove('is-dragover')));
  dropzone?.addEventListener('drop', (event) => {
    event.preventDefault();
    if (!event.dataTransfer?.files?.length || !fileInput) return;
    fileInput.files = event.dataTransfer.files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
  });
  root.querySelectorAll('[data-import-view-tab]').forEach((tab) => tab.addEventListener('click', () => switchView(tab.dataset.importViewTab)));
  root.querySelector('[data-import-issue-severity]')?.addEventListener('change', () => { state.issuePage = 1; renderIssues().catch((error) => showError('Issue gagal dimuat', error.message)); });
  ['[data-import-issue-sheet]', '[data-import-issue-code]'].forEach((selector) => root.querySelector(selector)?.addEventListener('change', () => { state.issuePage = 1; renderIssues().catch((error) => showError('Issue gagal dimuat', error.message)); }));
  root.querySelector('[data-import-issue-page-size]')?.addEventListener('change', () => { state.issuePage = 1; renderIssues().catch((error) => showError('Issue gagal dimuat', error.message)); });
  root.querySelector('[data-import-warning-ack-input]')?.addEventListener('change', async (event) => {
    if (!event.target.checked || !state.batch?.batch_id) return;
    try {
      state.batch = await api(`/dashboard/admin/employees/import/batches/${encodeURIComponent(state.batch.batch_id)}/warnings/acknowledgement`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
      });
      await renderIssues();
    } catch (error) {
      event.target.checked = false;
      showError('Acknowledgement gagal disimpan', error.message);
    }
  });
  root.querySelector('[data-import-issues-prev]')?.addEventListener('click', () => { state.issuePage = Math.max(1, state.issuePage - 1); renderIssues(); });
  root.querySelector('[data-import-issues-next]')?.addEventListener('click', () => { state.issuePage += 1; renderIssues(); });
  root.querySelector('[data-buffer-filter-form]')?.addEventListener('submit', (event) => { event.preventDefault(); state.bufferPage = 1; state.selected.clear(); loadBuffer(); });
  root.querySelector('[data-buffer-filter-reset]')?.addEventListener('click', () => { setTimeout(() => { state.bufferPage = 1; state.selected.clear(); loadBuffer(); }, 0); });
  root.querySelector('[data-buffer-refresh]')?.addEventListener('click', loadBuffer);
  root.querySelector('[data-buffer-prev]')?.addEventListener('click', () => { state.bufferPage = Math.max(1, state.bufferPage - 1); loadBuffer(); });
  root.querySelector('[data-buffer-next]')?.addEventListener('click', () => { state.bufferPage += 1; loadBuffer(); });
  root.querySelector('[data-buffer-select-visible]')?.addEventListener('change', (event) => {
    const ready = state.bufferItems.filter((item) => item.status === 'NEEDS_REVIEW' && !item.expired);
    if (event.target.checked) {
      const batchId = ready[0]?.batch_id;
      ready.filter((item) => item.batch_id === batchId).forEach((item) => state.selected.set(item.candidate_id, item));
    } else ready.forEach((item) => state.selected.delete(item.candidate_id));
    state.approvalKey = null;
    updateUrl('replace');
    root.querySelectorAll('[data-buffer-select]').forEach((checkbox) => {
      checkbox.checked = state.selected.has(checkbox.dataset.bufferSelect);
    });
    updateBulkActions();
  });
  const approveDialog = root.querySelector('[data-buffer-approve-dialog]');
  const approveConfirm = root.querySelector('[data-buffer-approve-confirm]');
  const approveSubmit = root.querySelector('[data-buffer-approve-submit]');
  root.querySelector('[data-buffer-approve]')?.addEventListener('click', () => { approveConfirm.checked = false; approveSubmit.disabled = true; approveDialog?.showModal(); approveConfirm?.focus(); });
  approveConfirm?.addEventListener('change', () => { approveSubmit.disabled = !approveConfirm.checked; });
  approveSubmit?.addEventListener('click', approveSelected);
  const rejectDialog = root.querySelector('[data-buffer-reject-dialog]');
  root.querySelector('[data-buffer-reject]')?.addEventListener('click', () => { root.querySelector('[data-buffer-reject-reason]').value = ''; rejectDialog?.showModal(); root.querySelector('[data-buffer-reject-reason]')?.focus(); });
  root.querySelector('[data-buffer-reject-submit]')?.addEventListener('click', rejectSelected);
  root.querySelector('[data-buffer-discard]')?.addEventListener('click', () => {
    if (!(state.batch?.batch_id || state.bufferBatchId)) return;
    if (!window.confirm(discardConfirmation)) return;
    discardBatch();
  });
  window.addEventListener('popstate', async () => {
    const url = new URL(window.location.href);
    const batchId = url.searchParams.get('batch_id') || '';
    state.selected.clear();
    state.pendingSelectionIds = new Set((url.searchParams.get('selected') || '').split(',').filter((value) => /^[A-Za-z0-9_-]{1,128}$/.test(value)));
    if (batchId) await loadBatch(batchId);
    else resetWorkspace({ updateHistory: false });
    switchView(url.searchParams.get('view') === 'buffer' ? 'buffer' : 'upload', { updateHistory: false });
  });
  window.addEventListener('beforeunload', (event) => { if (!state.busy) return; event.preventDefault(); event.returnValue = ''; });

  const initialUrl = new URL(window.location.href);
  state.pendingSelectionIds = new Set((initialUrl.searchParams.get('selected') || '').split(',').filter((value) => /^[A-Za-z0-9_-]{1,128}$/.test(value)));
  const initialBatch = root.dataset.initialBatchId || initialUrl.searchParams.get('batch_id') || '';
  if (initialBatch) loadBatch(initialBatch);
  else resetWorkspace({ updateHistory: false });
  switchView(initialUrl.searchParams.get('view') === 'buffer' ? 'buffer' : 'upload', { updateHistory: false });
})();
