(function () {
  'use strict';
  const form = document.querySelector('[data-daily-roster-shift-setup]');
  if (!form || form.dataset.bound) return;
  form.dataset.bound = 'true';
  const q = selector => form.querySelector(selector);
  const rows = q('[data-daily-shift-setup-rows]');
  const toggle = q('[data-daily-shift-setup-toggle]');
  const content = q('[data-daily-shift-setup-content]');
  const add = q('[data-daily-shift-add]');
  const save = q('[data-daily-shift-setup-save]');
  const message = q('[data-daily-shift-setup-message]');
  const actions = q('.daily-shift-setup-actions');
  const requestKey = crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), value => value.toString(16).padStart(2, '0')).join('');
  let token = null, busy = false, rowCount = 1;
  const element = (tag, text, className) => { const item = document.createElement(tag); if (text) item.textContent = text; if (className) item.className = className; return item; };
  const input = (type, value = '') => { const item = element('input', '', 'input'); item.type = type; item.value = value; return item; };
  const field = (parent, label, control) => { const wrap = element('div', '', 'form-row'); const title = element('label', label, 'label'); wrap.append(title, control); parent.append(wrap); return control; };
  const notify = (text, error = false) => { message.hidden = false; message.textContent = text; message.className = 'alert ' + (error ? 'error' : 'info'); };
  const entries = () => Array.from(rows.children).map((row, index) => ({
    key: 'setup-' + index,
    name: row.querySelector('[data-setup-shift-name]').value.trim(),
    start_time: row.querySelector('[data-setup-shift-start]').value,
    end_time: row.querySelector('[data-setup-shift-end]').value,
    grace_minutes: row.querySelector('[data-setup-shift-grace]').value,
    minimum_work_minutes: row.querySelector('[data-setup-shift-minimum]').value,
    is_off_day: row.querySelector('[data-setup-shift-kind]').getAttribute('aria-checked') === 'true',
  }));
  // Live validation must not steal focus from the field being edited.  Calling
  // reportValidity() here focuses the first other invalid control (Mulai) as
  // soon as Nama Shift receives its first character.
  const invalidate = () => { token = null; save.disabled = !form.checkValidity(); };
  function renderRows(saved = entries()) {
    const total = Math.max(1, Math.min(20, rowCount));
    rows.replaceChildren(); rows.hidden = false;
    for (let index = 0; index < total; index++) {
      const prior = saved[index] || {}, row = element('div', '', 'daily-shift-setup-row');
      const kind = element('button', '', 'rotation-setup-shift-kind'); kind.type = 'button'; kind.dataset.setupShiftKind = ''; kind.setAttribute('role', 'switch');
      kind.append(element('span', 'Work', 'rotation-setup-shift-kind-work'), element('span', 'Off', 'rotation-setup-shift-kind-off'));
      const name = input('text', prior.name || ''); name.required = true; name.maxLength = 120; name.placeholder = 'Nama Shift'; name.dataset.setupShiftName = '';
      const start = input('time', prior.start_time || ''); start.required = true; start.dataset.setupShiftStart = '';
      const end = input('time', prior.end_time || ''); end.required = true; end.dataset.setupShiftEnd = '';
      const grace = input('number', prior.grace_minutes === undefined || prior.grace_minutes === '' ? 10 : prior.grace_minutes); grace.min = 0; grace.max = 1440; grace.dataset.setupShiftGrace = '';
      const minimum = input('number', prior.minimum_work_minutes || 0); minimum.min = 0; minimum.max = 1440; minimum.dataset.setupShiftMinimum = '';
      const applyKind = isOff => {
        kind.setAttribute('aria-checked', isOff ? 'true' : 'false'); kind.setAttribute('aria-label', 'Jenis Shift: ' + (isOff ? 'Off' : 'Work'));
        [start, end, grace, minimum].forEach(control => { control.disabled = isOff; });
      };
      kind.addEventListener('click', () => { applyKind(kind.getAttribute('aria-checked') !== 'true'); invalidate(); });
      applyKind(Boolean(prior.is_off_day));
      [field(row, 'Jenis', kind), field(row, 'Nama Shift', name), field(row, 'Mulai', start), field(row, 'Selesai', end), field(row, 'Grace (mnt)', grace), field(row, 'Minimum Work (mnt)', minimum)].forEach(control => control.closest('.form-row').querySelector('.label').classList.toggle('sr-only', index > 0));
      const rowActions = element('div', '', 'daily-shift-setup-row__actions');
      if (index === total - 1) {
        add.className = 'btn secondary daily-shift-setup-add';
        save.className = 'btn primary daily-shift-setup-save';
        rowActions.append(add, save);
      } else {
        const remove = element('button', '', 'btn secondary daily-shift-setup-remove');
        remove.type = 'button'; remove.setAttribute('aria-label', `Hapus Shift ${index + 1}`); remove.title = `Hapus Shift ${index + 1}`;
        remove.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" focusable="false"><path d="M5 7h14M10 11v5M14 11v5M9 7V4h6v3m-8 0 1 13h8l1-13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        remove.addEventListener('click', () => {
          const next = entries(); next.splice(index, 1);
          rowCount = Math.max(1, next.length); renderRows(next);
        });
        rowActions.append(remove);
      }
      row.append(rowActions);
      rows.append(row);
    }
    if (actions) actions.hidden = true;
    invalidate();
  }
  const payload = () => ({ request_key: requestKey, site_id: Number(q('[data-daily-shift-setup-site]').value), month: q('[data-daily-shift-setup-month]').value, setup_shifts: entries() });
  async function submit(isSave) {
    if (busy || !form.reportValidity()) return;
    busy = true; save.disabled = true; save.classList.add('is-saving'); form.setAttribute('aria-busy', 'true'); notify('Menyimpan Setup Shift…');
    try {
      const projectSiteId = document.querySelector('[data-roster-ui]')?.dataset.projectSiteId || '';
      const response = await fetch(form.dataset.saveUrl, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': q('[name="csrf_token"]').value }, body: JSON.stringify({ setup: payload(), roster_page: form.dataset.rosterPage, roster_mode: document.getElementById('roster-mode')?.value || 'per_employee', project_site_id: projectSiteId }) });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.message || 'Setup Shift gagal.');
      window.location.assign(result.redirect_url); return;
    } catch (error) { notify(error.message || 'Koneksi terputus. Coba kembali.', true); message.focus(); }
    finally { busy = false; save.disabled = false; save.classList.remove('is-saving'); form.removeAttribute('aria-busy'); }
  }
  form.addEventListener('submit', event => { event.preventDefault(); submit(true); });
  form.addEventListener('input', invalidate); form.addEventListener('change', invalidate);
  toggle?.addEventListener('click', () => {
    const expanded = toggle.getAttribute('aria-expanded') === 'true';
    toggle.setAttribute('aria-expanded', expanded ? 'false' : 'true');
    if (content) content.hidden = expanded;
  });
  add.addEventListener('click', () => {
    if (busy || rowCount >= 20) return;
    const saved = entries(); rowCount += 1; renderRows(saved);
    rows.lastElementChild?.querySelector('[data-setup-shift-name]')?.focus();
  });
  save.addEventListener('click', () => submit(true));
  renderRows();
})();
