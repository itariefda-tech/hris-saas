(() => {
  const root = document.querySelector('[data-coordinator-workspace]');
  if (!root) return;

  const list = root.querySelector('[data-coordinator-list]');
  const detail = root.querySelector('[data-coordinator-detail]');
  const toast = root.querySelector('[data-coordinator-toast]');
  let selected;
  let loadVersion = 0;

  const escapeHtml = value => String(value ?? '').replace(/[&<>'"]/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
  }[char]));

  async function api(path, options = {}) {
    const response = await fetch(path, {
      headers: {
        Accept: 'application/json',
        ...(options.body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': root.dataset.csrfToken } : {}),
        ...(options.headers || {})
      },
      ...options
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false) {
      const error = new Error(payload.message || 'Permintaan gagal.');
      error.code = payload.code;
      throw error;
    }
    return payload.data;
  }

  function notify(message, error = false) {
    toast.textContent = message;
    toast.hidden = false;
    toast.classList.toggle('is-error', error);
    window.setTimeout(() => { toast.hidden = true; }, 5000);
  }

  function renderRetry(message) {
    detail.innerHTML = `<div class="supervisor-state" role="alert"><strong>Data task telah berubah</strong><p>${escapeHtml(message)}</p><div class="supervisor-detail__actions"><button class="btn" type="button" data-coordinator-retry>Muat ulang task</button></div></div>`;
    detail.querySelector('[data-coordinator-retry]').addEventListener('click', () => open(selected.link.link_key));
  }

  function render(task, candidates) {
    const link = task.link;
    const candidateOptions = (candidates?.candidates || []).map(item => `<option value="${escapeHtml(item.candidate_key)}" data-freshness="${escapeHtml(item.freshness_token)}">${escapeHtml(item.display?.name || 'Kandidat')} · ${escapeHtml(item.display?.assignment || '')}</option>`).join('');
    detail.innerHTML = `<h2>Penggantian ${escapeHtml(link.duty_date)}</h2><p>Status: ${escapeHtml(link.status)} · Case: ${escapeHtml(link.case_key || 'Tidak diperlukan')}</p>${link.status === 'PENDING_COORDINATOR' ? `<form data-coordinator-form><input type="hidden" name="link_revision" value="${escapeHtml(link.revision)}"><input type="hidden" name="routing_revision" value="${escapeHtml(link.routing_revision)}"><label>Aksi<select name="action"><option value="APPROVE_WITH_REPLACEMENT">Setujui dengan pengganti</option><option value="ESCALATE_WITHOUT_REPLACEMENT">Eskalasi tanpa pengganti</option><option value="REJECT">Tolak izin</option></select></label><label data-candidate-wrap>Pengganti canonical<select name="candidate_key"><option value="">Pilih kandidat</option>${candidateOptions}</select></label><label data-consent-wrap>Metode consent<select name="consent_method"><option value="phone">Telepon</option><option value="in_person">Tatap muka</option><option value="chat">Chat</option></select></label><label data-consent-wrap>Catatan consent<textarea name="consent_note" maxlength="500"></textarea></label><label data-reason-wrap hidden>Reason code<input name="reason_code" pattern="[A-Z][A-Z0-9_]{2,63}" maxlength="64"></label><label data-reason-wrap hidden>Catatan alasan<textarea name="reason_note" maxlength="500"></textarea></label><div class="supervisor-detail__actions"><button class="btn" type="submit">Simpan keputusan</button></div></form>` : '<div class="supervisor-state"><strong>Task tidak lagi actionable</strong></div>'}`;
    const form = detail.querySelector('[data-coordinator-form]');
    if (!form) return;
    const action = form.elements.action;
    const sync = () => {
      const replacement = action.value === 'APPROVE_WITH_REPLACEMENT';
      form.querySelectorAll('[data-candidate-wrap],[data-consent-wrap]').forEach(node => { node.hidden = !replacement; });
      form.querySelectorAll('[data-reason-wrap]').forEach(node => { node.hidden = replacement; });
    };
    action.addEventListener('change', sync);
    sync();
    form.addEventListener('submit', event => submit(event, form));
  }

  async function open(linkKey) {
    try {
      selected = await api(`${root.dataset.apiBase}/${encodeURIComponent(linkKey)}`);
      const candidates = selected.link.duty_coverage_case_id
        ? await api(`${root.dataset.apiBase}/${encodeURIComponent(linkKey)}/candidates?q=`)
        : null;
      render(selected, candidates);
    } catch (error) {
      notify(error.message, true);
    }
  }

  async function submit(event, form) {
    event.preventDefault();
    const data = new FormData(form);
    const action = data.get('action');
    const payload = {
      action,
      expected_link_revision: Number(data.get('link_revision')),
      expected_routing_revision: Number(data.get('routing_revision')),
      request_key: `coordinator-ui:${selected.link.link_key}:${Date.now()}`
    };
    if (action === 'APPROVE_WITH_REPLACEMENT') {
      const option = form.querySelector('[name="candidate_key"] option:checked');
      payload.candidate_key = data.get('candidate_key');
      payload.freshness_token = option?.dataset.freshness;
      payload.consent_method = data.get('consent_method');
      payload.consent_note = data.get('consent_note');
      if (!payload.candidate_key || !payload.consent_note) {
        notify('Kandidat dan consent wajib diisi.', true);
        return;
      }
    } else {
      payload.reason_code = data.get('reason_code');
      payload.reason_note = data.get('reason_note');
      if (!payload.reason_code || !payload.reason_note) {
        notify('Reason code dan catatan wajib diisi.', true);
        return;
      }
    }
    try {
      await api(`${root.dataset.apiBase}/${encodeURIComponent(selected.link.link_key)}/decision`, {
        method: 'POST', body: JSON.stringify(payload)
      });
      notify('Keputusan Kepala Regu berhasil dicatat.');
      await load();
      detail.innerHTML = '<div class="supervisor-state"><strong>Task diperbarui</strong><p>Pilih task lain untuk melanjutkan.</p></div>';
    } catch (error) {
      if (error.code === 'approval_stale_revision') {
        renderRetry(error.message);
        return;
      }
      notify(error.message, true);
    }
  }

  function renderList(tasks) {
    if (!tasks.length) {
      list.innerHTML = '<div class="supervisor-state"><strong>Belum ada tugas</strong><p>Tidak ada task Kepala Regu yang efektif untuk Anda.</p></div>';
      return;
    }
    list.innerHTML = tasks.map(task => `<button class="supervisor-task" type="button" data-coordinator-task="${escapeHtml(task.link_key)}"><strong>Penggantian</strong><span>${escapeHtml(task.duty_date)} · ${escapeHtml(task.status)}</span></button>`).join('');
    list.querySelectorAll('[data-coordinator-task]').forEach(button => button.addEventListener('click', () => open(button.dataset.coordinatorTask)));
  }

  async function load() {
    const version = ++loadVersion;
    try {
      const tasks = (await api(root.dataset.apiBase)).tasks || [];
      if (version === loadVersion) renderList(tasks);
    } catch (error) {
      if (version === loadVersion) notify(error.message, true);
    }
  }

  load();
})();
