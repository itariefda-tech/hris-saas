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
  const dialog = root.querySelector('[data-import-confirm-dialog]');
  const finalConfirm = root.querySelector('[data-import-final-confirm]');
  const confirmCommit = root.querySelector('[data-import-confirm-commit]');
  const mutationsEnabled = root.dataset.mutationsEnabled === 'true';
  const state = { batch: null, issuePage: 1, busy: false, pollTimer: null };

  const escapeHtml = (value) => String(value ?? '').replace(/[&<>'"]/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;',
  })[char]);
  const setHidden = (selector, hidden) => root.querySelector(selector)?.toggleAttribute('hidden', hidden);
  const setBusy = (busy) => {
    state.busy = busy;
    if (uploadButton) uploadButton.disabled = busy;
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
  const showError = (title, message) => {
    if (!errorSummary) return;
    errorSummary.hidden = false;
    errorSummary.querySelector('[data-import-error-title]').textContent = title;
    errorSummary.querySelector('[data-import-error-message]').textContent = message;
    errorSummary.focus({ preventScroll: false });
  };
  const clearError = () => { if (errorSummary) errorSummary.hidden = true; };
  const api = async (url, options = {}) => {
    const headers = new Headers(options.headers || {});
    if (options.method && options.method !== 'GET') headers.set('X-CSRF-Token', csrf);
    const response = await fetch(url, { credentials: 'same-origin', ...options, headers });
    let body = {};
    try { body = await response.json(); } catch (_error) { body = {}; }
    if (!response.ok) {
      const error = new Error(body.message || `Request gagal (${response.status}).`);
      error.status = response.status; error.body = body;
      throw error;
    }
    return body;
  };
  const batchUrl = (batchId, suffix = '') => `/dashboard/admin/employees/import/batches/${encodeURIComponent(batchId)}${suffix}`;
  const updateUrl = (batchId, mode = 'push') => {
    const url = new URL(window.location.href);
    if (batchId) url.searchParams.set('batch_id', batchId); else url.searchParams.delete('batch_id');
    history[`${mode}State`]({ batchId: batchId || '' }, '', url);
  };
  const activateStep = (key) => {
    const order = ['upload', 'validate', 'commit', 'result'];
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
        : String(raw ?? 0);
    });
    const expiry = root.querySelector('[data-import-expiry]');
    if (expiry) {
      expiry.hidden = !batch.expires_at;
      expiry.textContent = batch.file_cleaned_at
        ? `Staging dibersihkan ${batch.file_cleaned_at}.`
        : `Staging berakhir ${batch.expires_at || '-'}.`;
    }
  };
  const renderPreview = (batch) => {
    const panel = root.querySelector('[data-import-preview-panel]');
    const body = root.querySelector('[data-import-preview-body]');
    const empty = root.querySelector('[data-import-preview-empty]');
    const rows = Array.isArray(batch.preview) ? batch.preview : [];
    if (!panel || !body) return;
    panel.hidden = false; empty.hidden = rows.length > 0;
    body.innerHTML = rows.map((row) => `<tr><td>${escapeHtml(row._row)}</td><td>${escapeHtml(row.employee_number)}</td><td>${escapeHtml(row.full_name)}</td><td>${escapeHtml(row.work_email || '-')}</td><td>Draft</td></tr>`).join('');
  };
  const renderIssues = async () => {
    const batch = state.batch;
    if (!batch || !batch.issue_count) { setHidden('[data-import-issues-panel]', true); return; }
    const severity = root.querySelector('[data-import-issue-severity]')?.value || '';
    const perPage = Number(root.querySelector('[data-import-issue-page-size]')?.value || 10);
    const params = new URLSearchParams({ page: String(state.issuePage), per_page: String(perPage) });
    if (severity) params.set('severity', severity);
    const result = await api(`${batch.issues_url}?${params}`);
    const body = root.querySelector('[data-import-issues-body]');
    body.innerHTML = result.items.map((item) => `<tr><td><span class="employee-status-badge is-${escapeHtml(item.severity)}">${escapeHtml(item.severity)}</span></td><td>${escapeHtml(item.code)}</td><td>${escapeHtml(item.sheet || '-')}</td><td>${escapeHtml(item.row || '-')}</td><td>${escapeHtml(item.column || '-')}</td><td>${escapeHtml(item.message)}</td></tr>`).join('') || '<tr><td colspan="6" class="muted">Tidak ada issue pada filter ini.</td></tr>';
    root.querySelector('[data-import-issues-panel]').hidden = false;
    root.querySelector('[data-import-error-workbook]').href = batch.error_workbook_url;
    root.querySelector('[data-import-issue-summary]').textContent = `${result.total} issue · page ${result.page}`;
    root.querySelector('[data-import-issues-prev]').disabled = result.page <= 1;
    root.querySelector('[data-import-issues-next]').disabled = result.page * result.per_page >= result.total;
  };
  const childrenCount = (row) => ['family_count', 'emergency_count', 'contract_count', 'education_count', 'work_experience_count', 'certification_count', 'bank_account_count', 'payroll_finance_count', 'legal_compliance_count', 'additional_profile_count', 'medical_notes_count', 'skill_count', 'language_count'].reduce((sum, key) => sum + Number(row[key] || 0), 0);
  const renderResult = (result) => {
    activateStep('result'); setStatus('success', 'Commit berhasil', `${result.created_count} Employee draft dibuat.`);
    setHidden('[data-import-commit-panel]', true); setHidden('[data-import-result-panel]', false);
    root.querySelector('[data-import-result-summary]').textContent = `${result.created_count} Employee dibuat atomik${result.replay ? ' (hasil idempotent/replay).' : '.'}`;
    root.querySelector('[data-import-result-body]').innerHTML = result.created_records.map((row) => `<tr><td>${escapeHtml(row.employee_number)}</td><td>Draft / inactive</td><td>${childrenCount(row)}</td><td><a class="btn secondary" href="/dashboard/admin/employees/${encodeURIComponent(row.employee_id)}">Detail</a></td></tr>`).join('');
  };
  const loadResult = async (batch) => {
    try { renderResult(await api(batch.result_url)); }
    catch (error) { showError('Hasil belum tersedia', error.message); }
  };
  const pollCommitting = (batchId, attempts = 0) => {
    clearTimeout(state.pollTimer);
    if (attempts >= 12) { setStatus('loading', 'Commit masih diproses', 'Muat ulang beberapa saat lagi; commit tidak akan direplay.'); return; }
    state.pollTimer = setTimeout(async () => {
      try {
        const latest = await api(batchUrl(batchId));
        await applyBatch(latest, { updateHistory: false, pollAttempts: attempts + 1 });
      } catch (error) { showError('Status tidak dapat dimuat', error.message); }
    }, 1000);
  };
  async function applyBatch(batch, options = {}) {
    state.batch = batch; clearError(); renderMetrics(batch); renderPreview(batch);
    if (options.updateHistory !== false) updateUrl(batch.batch_id, options.replaceHistory ? 'replace' : 'push');
    await renderIssues();
    const commitStatus = String(batch.commit_status || 'NOT_STARTED');
    if (commitStatus === 'COMMITTED') { await loadResult(batch); return; }
    if (commitStatus === 'COMMITTING') { activateStep('commit'); setStatus('loading', 'Commit sedang diproses', 'Menunggu hasil transaksi atomic.'); setHidden('[data-import-commit-panel]', true); pollCommitting(batch.batch_id, options.pollAttempts || 0); return; }
    if (batch.status === 'EXPIRED') { activateStep('validate'); setStatus('expired', 'Batch kedaluwarsa', 'Pilih file dan upload ulang untuk membuat batch baru.'); setHidden('[data-import-commit-panel]', true); showError('Batch expired', 'Staging batch ini sudah dibersihkan dan tidak dapat di-commit.'); return; }
    if (batch.status === 'INVALID') { activateStep('validate'); setStatus('invalid', 'Validasi menemukan blocker', `${batch.error_count} error dan ${batch.warning_count} warning.`); setHidden('[data-import-commit-panel]', true); showError('Perbaiki workbook', 'Unduh error workbook atau lihat issue, perbaiki file, lalu upload ulang.'); return; }
    if (commitStatus === 'FAILED_FINAL' || commitStatus === 'FAILED_RETRYABLE') { activateStep('commit'); setStatus('failed', 'Commit gagal', commitStatus === 'FAILED_RETRYABLE' && mutationsEnabled ? 'Batch dapat dicoba kembali dengan idempotency key yang sama.' : 'Batch memerlukan file baru atau review operator.'); setHidden('[data-import-commit-panel]', commitStatus !== 'FAILED_RETRYABLE' || !mutationsEnabled); showError('Commit tidak selesai', batch.commit_error_code || commitStatus); return; }
    if (!mutationsEnabled) { activateStep('commit'); setStatus('empty', 'Rollout dinonaktifkan', 'Batch tetap tersedia read-only; commit baru ditutup oleh kill switch.'); setHidden('[data-import-commit-panel]', true); return; }
    activateStep('commit'); setStatus('ready', 'Batch siap di-commit', `${batch.employee_count} Employee lolos validasi.`); setHidden('[data-import-commit-panel]', false);
    const ackWrap = root.querySelector('[data-import-warning-ack-wrap]');
    ackWrap.hidden = !batch.warning_count;
    if (!batch.warning_count) root.querySelector('[data-import-warning-ack]').checked = true;
  }
  const loadBatch = async (batchId, options = {}) => {
    if (!batchId) return resetWorkspace(false);
    setBusy(true); setStatus('loading', 'Memuat batch', 'Mengambil status terbaru dari server.');
    try { await applyBatch(await api(batchUrl(batchId)), { updateHistory: false, ...options }); }
    catch (error) { setStatus('failed', 'Batch tidak dapat dibuka', 'Batch tidak ditemukan atau tidak berada dalam tenant/actor aktif.'); showError('Akses batch ditolak', error.message); }
    finally { setBusy(false); }
  };
  const upload = async () => {
    if (!fileInput?.files?.length) { showError('File wajib dipilih', 'Pilih template `.xlsx` yang sudah diisi.'); fileInput?.focus(); return; }
    clearError(); setBusy(true); activateStep('validate'); setStatus('loading', 'Upload dan validasi', 'Memeriksa signature, struktur, reference, dan data domain.'); retryUpload.hidden = true;
    const data = new FormData(); data.append('csrf_token', csrf); data.append('file', fileInput.files[0]);
    try { await applyBatch(await api(root.dataset.uploadUrl, { method: 'POST', body: data })); }
    catch (error) { activateStep('upload'); setStatus('failed', 'Upload gagal', 'File belum berhasil divalidasi.'); showError(error.status ? 'Upload ditolak' : 'Gangguan jaringan', error.message); retryUpload.hidden = false; }
    finally { setBusy(false); }
  };
  const resetWorkspace = (push = true) => {
    clearTimeout(state.pollTimer); state.batch = null; state.issuePage = 1; clearError(); form?.reset();
    root.querySelector('[data-import-file-name]').textContent = 'Belum ada file dipilih';
    ['[data-import-preview-panel]', '[data-import-issues-panel]', '[data-import-commit-panel]', '[data-import-result-panel]', '[data-import-metrics]', '[data-import-expiry]'].forEach((selector) => setHidden(selector, true));
    retryUpload.hidden = true; setStatus('empty', mutationsEnabled ? 'Belum ada batch' : 'Rollout dinonaktifkan', mutationsEnabled ? 'Pilih template yang sudah diisi untuk memulai.' : 'Batch history tetap dapat dibuka read-only.'); activateStep('upload');
    if (push) updateUrl('', 'push');
  };
  const performCommit = async () => {
    const batch = state.batch; if (!batch || state.busy) return;
    const warningAck = root.querySelector('[data-import-warning-ack]')?.checked === true;
    if (batch.warning_count && !warningAck) { dialog?.close(); showError('Warning belum diakui', 'Centang acknowledgement warning sebelum commit.'); return; }
    const storageKey = `employee-import-idempotency:${batch.batch_id}`;
    let key = sessionStorage.getItem(storageKey);
    if (!key) { key = `browser-${globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`}`; sessionStorage.setItem(storageKey, key); }
    dialog?.close(); setBusy(true); activateStep('commit'); setStatus('loading', 'Commit sedang diproses', 'Jangan tutup halaman sampai status server diterima.');
    try {
      const result = await api(batchUrl(batch.batch_id, '/commit'), { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: JSON.stringify({ confirmed: true, warnings_acknowledged: warningAck }) });
      renderResult(result);
      const latest = await api(batchUrl(batch.batch_id)); state.batch = latest; renderMetrics(latest);
    } catch (error) {
      if (error.status === 409) { pollCommitting(batch.batch_id); }
      else { setStatus('failed', 'Commit gagal', 'Tidak ada partial write; periksa status batch sebelum retry.'); showError('Commit tidak selesai', error.message); }
    } finally { setBusy(false); }
  };

  form?.addEventListener('submit', (event) => { event.preventDefault(); upload(); });
  retryUpload?.addEventListener('click', upload);
  root.querySelector('[data-import-reset]')?.addEventListener('click', () => resetWorkspace(true));
  fileInput?.addEventListener('change', () => { root.querySelector('[data-import-file-name]').textContent = fileInput.files?.[0]?.name || 'Belum ada file dipilih'; clearError(); });
  const dropzone = root.querySelector('[data-import-dropzone]');
  ['dragenter', 'dragover'].forEach((name) => dropzone?.addEventListener(name, (event) => { event.preventDefault(); dropzone.classList.add('is-dragover'); }));
  ['dragleave', 'drop'].forEach((name) => dropzone?.addEventListener(name, () => dropzone.classList.remove('is-dragover')));
  dropzone?.addEventListener('drop', (event) => {
    event.preventDefault();
    const files = event.dataTransfer?.files;
    if (!files?.length || !fileInput) return;
    fileInput.files = files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
  });
  root.querySelector('[data-import-issue-severity]')?.addEventListener('change', () => { state.issuePage = 1; renderIssues().catch((error) => showError('Issue gagal dimuat', error.message)); });
  root.querySelector('[data-import-issue-page-size]')?.addEventListener('change', () => { state.issuePage = 1; renderIssues().catch((error) => showError('Issue gagal dimuat', error.message)); });
  root.querySelector('[data-import-issues-prev]')?.addEventListener('click', () => { state.issuePage = Math.max(1, state.issuePage - 1); renderIssues(); });
  root.querySelector('[data-import-issues-next]')?.addEventListener('click', () => { state.issuePage += 1; renderIssues(); });
  root.querySelector('[data-import-open-confirm]')?.addEventListener('click', () => { finalConfirm.checked = false; confirmCommit.disabled = true; dialog?.showModal(); finalConfirm?.focus(); });
  finalConfirm?.addEventListener('change', () => { confirmCommit.disabled = !finalConfirm.checked; });
  confirmCommit?.addEventListener('click', performCommit);
  window.addEventListener('popstate', () => loadBatch(new URL(window.location.href).searchParams.get('batch_id') || ''));
  window.addEventListener('beforeunload', (event) => { if (!state.busy) return; event.preventDefault(); event.returnValue = ''; });

  const initial = root.dataset.initialBatchId || new URL(window.location.href).searchParams.get('batch_id') || '';
  if (initial) loadBatch(initial, { replaceHistory: true }); else resetWorkspace(false);
})();
