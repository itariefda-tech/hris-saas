(() => {
  const root = document.querySelector('[data-field-supervisor-diagnostic]');
  if (!root) return;
  const form = root.querySelector('[data-field-supervisor-form]');
  const site = form.elements.site_id;
  const date = form.elements.date;
  const employee = form.elements.employee_id;
  const result = root.querySelector('[data-field-supervisor-result]');
  const adminRoot = root.closest('[data-routing-admin]');
  let generation = 0;

  function state(message) {
    result.replaceChildren();
    const box = document.createElement('div');
    box.className = 'supervisor-state';
    box.textContent = message;
    result.append(box);
  }
  function option(value, label) {
    const item = document.createElement('option');
    item.value = String(value);
    item.textContent = label;
    return item;
  }
  async function get(url, params) {
    const target = new URL(url, location.origin);
    Object.entries(params).forEach(([key, value]) => { if (value) target.searchParams.set(key, value); });
    const response = await fetch(target, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
    const body = await response.json();
    if (!response.ok || !body.ok) throw new Error(body.message || 'Diagnostik gagal dimuat.');
    return body.data;
  }
  async function post(url, payload) {
    const response = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        'X-CSRF-Token': adminRoot?.dataset.csrfToken || '',
      },
      body: JSON.stringify(payload),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok || !body.ok) throw new Error(body.message || 'Mandat DANRU gagal disimpan.');
    return body.data;
  }
  async function loadOptions() {
    const current = ++generation;
    const siteId = site.value;
    const employeeId = employee.value;
    employee.replaceChildren(option('', 'Pilih Employee'));
    employee.disabled = true;
    if (!date.value) return;
    try {
      const data = await get(root.dataset.optionsUrl, { site_id: siteId, date: date.value });
      if (current !== generation) return;
      const selectedSite = site.value || siteId;
      site.replaceChildren(option('', 'Pilih Site'));
      data.sites.forEach(item => site.append(option(item.id, `${item.name} (#${item.id})`)));
      site.value = selectedSite;
      data.employees.forEach(item => employee.append(option(item.id, `${item.name} (#${item.id})`)));
      employee.disabled = !site.value;
      employee.value = employeeId;
    } catch (error) {
      if (current === generation) state(error.message);
    }
  }
  function row(label, value) {
    const element = document.createElement('div');
    const title = document.createElement('small');
    title.textContent = label;
    const detail = document.createElement('strong');
    detail.textContent = value || '—';
    element.append(title, detail);
    return element;
  }
  function period(from, to) { return `${from || '?'} s.d. ${to || 'terbuka'}`; }
  const routeLabels = {
    DANRU: 'DANRU regu',
    ADMIN_FALLBACK: 'Fallback ke Superadmin / Manager Ops Area yang ditugaskan',
    ADMIN_REVIEW: 'Perlu pemeriksaan Admin',
  };
  const fallbackLabels = {
    NO_EFFECTIVE_CREW: 'Employee belum terikat Crew efektif.',
    NO_EFFECTIVE_DANRU: 'Crew tidak memiliki DANRU efektif.',
    DANRU_UNAVAILABLE: 'Akun atau Assignment DANRU tidak tersedia.',
    SELF_REQUEST: 'Pengajuan DANRU sendiri ditangani pengelola pusat.',
  };
  function render(data) {
    result.replaceChildren();
    const summary = document.createElement('div');
    summary.className = 'supervisor-state';
    const heading = document.createElement('strong');
    heading.textContent = `${data.status} · ${data.date}`;
    const note = document.createElement('p');
    note.textContent = data.candidate_route === 'DANRU'
      ? 'Reports To dan Roster Group sesuai. Mandat DANRU dapat ditetapkan untuk Site ini.'
      : 'Hubungan belum dapat dipakai sebagai mandat DANRU.';
    summary.append(heading, note);
    result.append(summary);
    const details = document.createElement('div');
    details.className = 'supervisor-detail__meta';
    details.append(
      row('Site', data.site && `${data.site.name} (#${data.site.id})`),
      row('Employee', data.employee && `${data.employee.name} (#${data.employee.id})`),
      row('Assignment', data.assignment && `#${data.assignment.id} · ${period(data.assignment.start_date, data.assignment.end_date)} · Position #${data.assignment.position_id || '?'}`),
      row('Roster Group / Crew', data.crew && `${data.crew.crew_name} (#${data.crew.crew_id}) · ${period(data.crew.crew_from, data.crew.crew_to)} · Membership #${data.crew.membership_id} ${period(data.crew.member_from, data.crew.member_to)}`),
      row('DANRU', data.danru && `${data.danru.name} · Employee #${data.danru.employee_id} · User #${data.danru.user_id || '?'} · Membership #${data.danru.membership_id} ${period(data.danru.effective_from, data.danru.effective_to)}`),
      row('Usulan jalur approval', routeLabels[data.candidate_route]),
      row('Alasan fallback', fallbackLabels[data.fallback_reason]),
      row('Reports To Position', data.reports_to_chain.map(item => `${item.name} (#${item.position_id})`).join(' → '))
    );
    result.append(details);
    if (data.issues.length) {
      const list = document.createElement('ul');
      list.className = 'field-supervisor-issues';
      data.issues.forEach(item => {
        const entry = document.createElement('li');
        entry.textContent = `${item.status} · ${item.source}: ${item.message}`;
        list.append(entry);
      });
      result.append(list);
    }
    if (data.status === 'READY' && data.candidate_route === 'DANRU') {
      const actions = document.createElement('div');
      actions.className = 'supervisor-detail__actions';
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn';
      button.textContent = 'Tetapkan mandat DANRU';
      button.addEventListener('click', async () => {
        button.disabled = true;
        button.textContent = 'Menyimpan…';
        try {
          await post(root.dataset.mandateUrl, {
            site_id: data.site.id,
            employee_id: data.employee.id,
            effective_from: data.date,
          });
          button.textContent = 'Mandat DANRU aktif';
          window.dispatchEvent(new CustomEvent('approval-routing:changed'));
        } catch (error) {
          button.disabled = false;
          button.textContent = 'Tetapkan mandat DANRU';
          state(error.message);
        }
      });
      actions.append(button);
      result.append(actions);
    }
  }
  site.addEventListener('change', () => { state('Pilih Employee untuk meninjau hubungan.'); loadOptions(); });
  date.addEventListener('change', () => { state('Tanggal berubah. Pilih Employee untuk meninjau hubungan.'); loadOptions(); });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const current = ++generation;
    state('Memuat diagnostik…');
    try {
      const data = await get(root.dataset.previewUrl, { site_id: site.value, employee_id: employee.value, date: date.value });
      if (current === generation) render(data);
    } catch (error) { if (current === generation) state(error.message); }
  });
  employee.addEventListener('change', () => { ++generation; state('Employee berubah. Tinjau hubungan untuk memperbarui hasil.'); });
  loadOptions();
})();
