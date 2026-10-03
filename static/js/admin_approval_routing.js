(() => {
  const root = document.querySelector('[data-routing-admin]'); if (!root) return;
  const toast = root.querySelector('[data-routing-toast]');
  const routes = {
    leave_absence: [['coordinator_or_admin', 'DANRU, fallback pusat otomatis'], ['coordinator_primary', 'DANRU wajib tersedia'], ['admin_direct', 'Pusat langsung'], ['supervisor_primary', 'Supervisor langsung'], ['coordinator_then_supervisor', 'Kepala Regu lalu Supervisor']],
    duty_coverage_planned: [['admin_direct', 'Admin langsung'], ['supervisor_primary', 'Supervisor langsung'], ['supervisor_then_admin', 'Supervisor lalu Admin'], ['coordinator_then_admin', 'Kepala Regu lalu Admin'], ['coordinator_then_supervisor', 'Kepala Regu lalu Supervisor'], ['coordinator_then_supervisor_then_admin', 'Kepala Regu, Supervisor, lalu Admin']],
    shift_swap: [['coordinator_or_admin', 'DANRU, fallback pusat otomatis']],
  };
  const api = async (path = '', options = {}) => { const response = await fetch(`${root.dataset.apiBase}${path}`, { headers: { Accept: 'application/json', ...(options.body ? { 'Content-Type': 'application/json', 'X-CSRF-Token': root.dataset.csrfToken } : {}) }, ...options }); const payload = await response.json().catch(() => ({})); if (!response.ok || payload.ok === false) { const error = new Error(payload.message || 'Permintaan gagal.'); error.code = payload.code; throw error; } return payload.data; };
  const notify = (message, error = false) => { toast.textContent = message; toast.hidden = false; toast.classList.toggle('is-error', error); window.setTimeout(() => { toast.hidden = true; }, 5000); };
  const values = form => Object.fromEntries(new FormData(form).entries());
  const escapeHtml = value => String(value ?? '').replace(/[&<>'"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[char]));
  const policyForm = root.querySelector('[data-routing-policy-form]');
  function syncRouteOptions() { const type = policyForm.elements.approval_type.value; const select = policyForm.querySelector('[data-routing-route]'); select.innerHTML = routes[type].map(([value, label]) => `<option value="${value}">${label}</option>`).join(''); }
  function renderResponsibilities(data) {
    const target = root.querySelector('[data-routing-responsibilities]');
    if (!target) return;
    target.innerHTML = (data.responsibilities || []).map(item => `<div class="supervisor-state"><strong>Employee #${item.employee_id} · ${item.scope_type} #${item.scope_id}</strong><p>${item.status} · ${item.effective_from} s.d. ${item.effective_to || 'seterusnya'}</p>${item.status === 'ACTIVE' ? `<label>Alasan revoke <input data-revoke-reason value="DANRU tidak tersedia untuk tugas approval."></label><button class="btn secondary" data-revoke="${item.responsibility_key}">Revoke mandat</button>` : ''}</div>`).join('') || '<div class="supervisor-state"><strong>Belum ada mandat DANRU</strong></div>';
    target.querySelectorAll('[data-revoke]').forEach(button => button.addEventListener('click', async () => {
      const card = button.closest('.supervisor-state');
      try {
        await api(`/responsibilities/${encodeURIComponent(button.dataset.revoke)}/revoke`, { method: 'POST', body: JSON.stringify({ reason: card.querySelector('[data-revoke-reason]').value }) });
        notify('Mandat DANRU direvoke. Pengajuan baru mengikuti fallback pusat.');
        load();
      } catch (error) { notify(error.message, true); }
    }));
  }
  function renderFieldCases(data) {
    const target = root.querySelector('[data-routing-field-cases]');
    if (!target) return;
    target.innerHTML = (data.field_cases || []).map(item => `<div class="supervisor-state"><strong>${escapeHtml(item.duty_date)} · ${escapeHtml(item.status)}</strong><p>${escapeHtml(item.task_key)} · ${escapeHtml(item.duty_coverage_status || 'tanpa coverage')}</p><button class="btn secondary" data-open-field-case="${escapeHtml(item.link_key)}">Tangani kasus</button><div data-field-case-detail></div></div>`).join('') || '<div class="supervisor-state"><strong>Tidak ada kasus takeover aktif</strong></div>';
    target.querySelectorAll('[data-open-field-case]').forEach(button => button.addEventListener('click', async () => {
      const panel = button.closest('.supervisor-state').querySelector('[data-field-case-detail]');
      try {
        const detail = await api(`/field-cases/${encodeURIComponent(button.dataset.openFieldCase)}`);
        const link = detail.link;
        const options = (detail.candidates?.candidates || []).map(item => `<option value="${escapeHtml(item.candidate_key)}" data-freshness="${escapeHtml(item.freshness_token)}">${escapeHtml(item.display?.name || 'Kandidat')} · ${escapeHtml(item.display?.assignment || '')}</option>`).join('');
        panel.innerHTML = `<form data-field-case-form><label>Aksi<select name="action"><option value="APPROVE_WITH_REPLACEMENT">Setujui dengan pengganti</option><option value="APPROVE_NO_COVERAGE">Setujui tanpa pengganti</option><option value="ESCALATE_WITHOUT_REPLACEMENT">Eskalasi tanpa pengganti</option><option value="REJECT">Tolak izin</option></select></label><label>Pengganti<select name="candidate_key"><option value="">Pilih kandidat</option>${options}</select></label><label>Metode consent<select name="consent_method"><option value="phone">Telepon</option><option value="chat">Chat</option><option value="in_person">Tatap muka</option></select></label><label>Catatan consent<textarea name="consent_note" maxlength="500"></textarea></label><label>Reason code<input name="reason_code" value="CENTRAL_TAKEOVER"></label><label>Catatan alasan<textarea name="reason_note" maxlength="500"></textarea></label><button class="btn" type="submit">Simpan keputusan pusat</button></form>`;
        panel.querySelector('form').addEventListener('submit', async event => {
          event.preventDefault();
          const form = event.currentTarget; const formData = new FormData(form); const action = formData.get('action');
          const selected = form.querySelector('[name="candidate_key"] option:checked');
          const payload = { action, expected_link_revision: Number(link.revision), expected_routing_revision: Number(link.routing_revision), request_key: `central-takeover:${link.link_key}:${Date.now()}`, reason_code: formData.get('reason_code'), reason_note: formData.get('reason_note') };
          if (action === 'APPROVE_WITH_REPLACEMENT') Object.assign(payload, { candidate_key: formData.get('candidate_key'), freshness_token: selected?.dataset.freshness, consent_method: formData.get('consent_method'), consent_note: formData.get('consent_note') });
          try { await api(`/field-cases/${encodeURIComponent(link.link_key)}/decision`, { method: 'POST', body: JSON.stringify(payload) }); notify('Keputusan takeover pusat tersimpan.'); load(); } catch (error) { notify(error.message, true); }
        });
      } catch (error) { notify(error.message, true); }
    }));
  }
  function renderShiftSwaps(data) {
    const target = root.querySelector('[data-routing-shift-swaps]');
    if (!target) return;
    target.innerHTML = (data.shift_swaps || []).map(item => `<div class="supervisor-state"><strong>${escapeHtml(item.first_duty_date)} ↔ ${escapeHtml(item.second_duty_date)}</strong><p>${escapeHtml(item.reason_note)} · revisi ${escapeHtml(item.revision)}</p><button class="btn" data-swap-decision="APPROVE" data-swap-key="${escapeHtml(item.swap_key)}" data-domain-revision="${escapeHtml(item.revision)}" data-routing-revision="${escapeHtml(item.approval?.revision)}">Setujui dan Apply</button><button class="btn secondary" data-swap-decision="REJECT" data-swap-key="${escapeHtml(item.swap_key)}" data-domain-revision="${escapeHtml(item.revision)}" data-routing-revision="${escapeHtml(item.approval?.revision)}">Tolak</button></div>`).join('') || '<div class="supervisor-state"><strong>Tidak ada tukar tugas fallback yang menunggu keputusan</strong></div>';
    target.querySelectorAll('[data-swap-decision]').forEach(button => button.addEventListener('click', async () => {
      const decision = button.dataset.swapDecision;
      const payload = { decision, expected_domain_revision: Number(button.dataset.domainRevision), expected_routing_revision: Number(button.dataset.routingRevision), request_key: `central-swap:${button.dataset.swapKey}:${Date.now()}` };
      if (decision === 'REJECT') payload.reason_code = 'CENTRAL_REJECTED_SWAP';
      try { await api(`/shift-swaps/${encodeURIComponent(button.dataset.swapKey)}/decision`, { method: 'POST', body: JSON.stringify(payload) }); notify('Keputusan tukar tugas pusat tersimpan.'); load(); } catch (error) { notify(error.message, true); }
    }));
  }
  function renderReports(report) {
    const target = root.querySelector('[data-routing-reports]');
    if (!target) return;
    target.innerHTML = (report.rows || []).map(item => {
      const reference = item.link_key || item.case_key;
      return `<div class="supervisor-state"><strong>${escapeHtml(item.duty_date)} · ${escapeHtml(item.classification)}</strong><p>${escapeHtml(item.state)} · Site #${escapeHtml(item.site_id || '-')} · Leave ${escapeHtml(item.leave_status || 'tidak ada')} · Coverage ${escapeHtml(item.coverage_status || 'tidak ada')}</p><p>${escapeHtml(item.timeline_event_count)} event audit</p>${reference ? `<button class="btn secondary" data-report-timeline="${escapeHtml(reference)}">Lihat timeline</button>` : ''}<div data-report-timeline-result></div></div>`;
    }).join('') || '<div class="supervisor-state"><strong>Belum ada laporan kasus</strong></div>';
    target.querySelectorAll('[data-report-timeline]').forEach(button => button.addEventListener('click', async () => {
      const result = button.closest('.supervisor-state').querySelector('[data-report-timeline-result]');
      try {
        const timeline = await api(`/field-reports/${encodeURIComponent(button.dataset.reportTimeline)}/timeline`);
        result.innerHTML = `<ol>${(timeline.events || []).map(event => `<li>${escapeHtml(event.created_at)} · ${escapeHtml(event.source)} · ${escapeHtml(event.event_type)}${event.reason_code ? ` · ${escapeHtml(event.reason_code)}` : ''}</li>`).join('')}</ol>`;
      } catch (error) { notify(error.message, true); }
    }));
  }
  function renderPreview(preview) { const target = root.querySelector('[data-routing-preview]'); const steps = (preview.target_steps || []).map(step => `<li>${step.step_type}: ${step.status}${step.user_id ? ` · User #${step.user_id}` : ''}${step.backup_count ? ` · backup ${step.backup_count}` : ''}</li>`).join(''); const issues = (preview.issues || []).map(issue => `<li>${issue.step_type}: ${issue.message}</li>`).join(''); target.innerHTML = `<div class="supervisor-state"><strong>${preview.ready ? 'Siap untuk review aktivasi' : 'Belum siap diaktifkan'}</strong><p>${preview.policy.approval_type} · ${preview.policy.route_key} · ${preview.route_context === 'direct' ? 'langsung tanpa Kepala Regu' : 'melewati Kepala Regu'}</p><ul>${steps || '<li>Tidak ada target step.</li>'}</ul>${issues ? `<p>Gap:</p><ul>${issues}</ul>` : ''}<p>${preview.activation_effect}</p></div>`; }
  function render(data) { const policies = root.querySelector('[data-routing-policies]'); policies.innerHTML = (data.policies || []).map(policy => `<div class="supervisor-state"><strong>${policy.approval_type} · ${policy.route_key}</strong><p>${policy.scope_type} #${policy.scope_id || '-'} · ${policy.status} · v${policy.version}</p>${policy.status === 'DRAFT' ? `<button class="btn secondary" data-preview-policy="${policy.policy_key}">Preview kesiapan</button><button class="btn secondary" data-activate-policy="${policy.policy_key}">Aktifkan draft</button>` : ''}</div>`).join('') || '<div class="supervisor-state"><strong>Belum ada policy</strong></div>'; policies.querySelectorAll('[data-preview-policy]').forEach(button => button.addEventListener('click', async () => { try { renderPreview(await api(`/policies/${encodeURIComponent(button.dataset.previewPolicy)}/preview`)); } catch (error) { notify(error.message, true); } })); policies.querySelectorAll('[data-activate-policy]').forEach(button => button.addEventListener('click', async () => { try { await api(`/policies/${encodeURIComponent(button.dataset.activatePolicy)}/activate`, { method: 'POST', body: '{}' }); notify('Policy aktif dan assignment tervalidasi.'); load(); } catch (error) { notify(error.message, true); } })); const takeovers = root.querySelector('[data-routing-takeovers]'); takeovers.innerHTML = (data.takeovers || []).map(task => `<div class="supervisor-state"><strong>${task.task_key}</strong><p>${task.routing_status} · revisi ${task.revision} · takeover ${task.takeover_after_at || 'tidak tersedia'}</p><label>Alasan <input data-takeover-code value="SLA_BREACH"></label><label>Catatan <input data-takeover-note value="Takeover operasional setelah SLA."></label><button class="btn secondary" data-takeover="${task.task_key}" data-revision="${task.revision}">Takeover</button></div>`).join('') || '<div class="supervisor-state"><strong>Tidak ada task takeover</strong></div>'; takeovers.querySelectorAll('[data-takeover]').forEach(button => button.addEventListener('click', async () => { const card = button.closest('.supervisor-state'); try { await api(`/tasks/${encodeURIComponent(button.dataset.takeover)}/takeover`, { method: 'POST', body: JSON.stringify({ expected_routing_revision: Number(button.dataset.revision), reason_code: card.querySelector('[data-takeover-code]').value, note: card.querySelector('[data-takeover-note]').value }) }); notify('Takeover tercatat pada audit routing.'); load(); } catch (error) { notify(error.message, true); } })); }
  async function load() { try { const data = await api(); renderResponsibilities(data); renderFieldCases(data); renderShiftSwaps(data); render(data); renderReports(await api('/field-reports')); } catch (error) { notify(error.message, true); } }
  policyForm.querySelector('[data-routing-type]').addEventListener('change', syncRouteOptions); syncRouteOptions();
  [['[data-routing-policy-form]', '/policies'], ['[data-routing-assignment-form]', '/assignments'], ['[data-routing-responsibility-form]', '/responsibilities']].forEach(([selector, path]) => { root.querySelector(selector).addEventListener('submit', async event => { event.preventDefault(); const form = event.currentTarget; try { const payload = values(form); payload.takeover_after_sla = form.elements.takeover_after_sla?.checked || false; await api(path, { method: 'POST', body: JSON.stringify(payload) }); notify('Data routing disimpan sebagai perubahan teraudit.'); form.reset(); if (form === policyForm) syncRouteOptions(); load(); } catch (error) { notify(error.message, true); } }); });
  window.addEventListener('approval-routing:changed', load);
  load();
})();
