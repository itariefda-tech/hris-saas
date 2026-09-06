(function () {
  'use strict';
  const form = document.querySelector('[data-roster-group-setup]');
  if (!form || form.dataset.bound) return;
  form.dataset.bound = 'true';
  const data = JSON.parse(document.querySelector('[data-setup-data]').textContent);
  const q = (selector) => form.querySelector(selector);
  const client = q('#setup-client'), site = q('#setup-site'), start = q('#setup-start'), end = q('#setup-end');
  const patternBox = q('[data-setup-pattern]'), crewsBox = q('[data-setup-crews]');
  const preview = q('[data-setup-preview]'), save = q('[data-setup-save]'), message = q('[data-setup-message]');
  const requestKey = crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join('');
  let token = null, busy = false, serial = 0, revision = 0;
  const elem = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
  const input = (type, value) => { const e = elem('input', '', 'input'); e.type = type; e.value = value || ''; return e; };
  const field = (parent, label, control) => { const id = 'setup-field-' + (++serial); control.id = id; const wrap = elem('div', '', 'form-row'); const l = elem('label', label); l.htmlFor = id; wrap.append(l, control); parent.append(wrap); return control; };
  const button = (label, action) => { const b = elem('button', label, 'btn secondary'); b.type = 'button'; b.addEventListener('click', action); return b; };
  const option = (value, label) => { const o = elem('option', label); o.value = value; return o; };
  const notify = (text, error=false) => { message.hidden = false; message.textContent = text; message.className = 'alert ' + (error ? 'error' : 'info'); };
  function invalidate() { revision++; token = null; save.disabled = true; q('[data-setup-result]').hidden = true; }
  function shifts() {
    const id = Number(site.value), client = Number(site.selectedOptions[0]?.dataset.clientId);
    const local = data.shifts.filter(s => s.scope_type === 'SITE' && s.site_id === id);
    return id ? (local.length ? local : data.shifts.filter(s => s.scope_type === 'CLIENT' && s.client_id === client)) : [];
  }
  function pattern() {
    return Array.from(patternBox.children).map(row => ({shift_id: Number(row.querySelector('select').value), days: Number(row.querySelector('input').value)}));
  }
  function updateCycle() {
    const days = [];
    pattern().forEach(part => { if (part.days > 0 && part.days <= 366) for (let i=0; i<part.days && days.length<367; i++) days.push({id: part.shift_id, day: i+1}); });
    q('[data-setup-cycle]').textContent = 'Total siklus: ' + days.length + ' hari';
    crewsBox.querySelectorAll('[data-phase]').forEach(select => {
      const old = select.value; select.replaceChildren(option('', 'Pilih jadwal awal'));
      days.forEach((d, i) => select.append(option(i, (shifts().find(s => s.id === d.id)?.name || 'Pilih Shift') + ' · hari ' + d.day + ' (posisi ' + (i+1) + ')')));
      select.value = old;
    });
  }
  function addPattern() {
    const row = elem('div', '', 'rotation-setup-pattern-row');
    const select = elem('select', '', 'input'); select.required = true; select.append(option('', 'Pilih Shift / Libur')); shifts().forEach(s => select.append(option(s.id, s.name + (s.is_off_day ? ' · Libur' : ''))));
    field(row, 'Shift / Libur', select);
    const days = input('number', 1); days.min=1; days.max=366; days.required=true; field(row, 'Durasi (hari)', days);
    row.append(button('Naik', () => { if (row.previousElementSibling) patternBox.insertBefore(row, row.previousElementSibling); updateCycle(); invalidate(); }), button('Turun', () => { if (row.nextElementSibling) patternBox.insertBefore(row.nextElementSibling, row); updateCycle(); invalidate(); }), button('Hapus bagian', () => { row.remove(); updateCycle(); invalidate(); }));
    patternBox.append(row); updateCycle(); invalidate();
  }
  function updateLeader(card) {
    const selected = Array.from(card.querySelectorAll('[data-member]:checked'));
    const leader = card.querySelector('[data-leader]'), old = leader.value;
    leader.replaceChildren(option('', 'Belum ditentukan'));
    selected.forEach(box => leader.append(option(box.dataset.employeeId, box.dataset.employeeName)));
    leader.value = old;
    card.querySelector('[data-member-count]').textContent = selected.length + ' anggota';
  }
  function populateMembers(card) {
    const list = card.querySelector('[data-member-list]');
    const kept = new Map(Array.from(list.querySelectorAll('[data-member]:checked')).map(box => [box.value, {start: box.closest('[data-member-row]').querySelector('[data-member-start]').value, end: box.closest('[data-member-row]').querySelector('[data-member-end]').value}]));
    list.replaceChildren();
    const candidates = data.assignments.filter(a => a.site_id === Number(site.value) && start.value && (!end.value || a.start_date <= end.value) && (!a.end_date || a.end_date >= start.value));
    for (const a of candidates) {
      const row = elem('div', '', 'rotation-setup-member'); row.dataset.memberRow = ''; row.dataset.search = (a.employee_name + ' ' + (a.employee_nik || '')).toLowerCase();
      const box = input('checkbox'); box.className=''; box.value=a.assignment_id; box.dataset.member=''; box.dataset.employeeId=a.employee_id; box.dataset.employeeName=a.employee_name;
      box.checked=kept.has(box.value);
      const label = elem('label', '', 'rotation-setup-member-label'); label.append(box, elem('span', a.employee_name + ' · ' + (a.employee_nik || ''))); row.append(label);
      const details = elem('details'); details.append(elem('summary', 'Periode anggota · Assignment ' + a.start_date + ' – ' + (a.end_date || 'tanpa akhir')));
      const from = input('date', kept.get(box.value)?.start); from.dataset.memberStart=''; from.min=start.value; if(end.value) from.max=end.value;
      const to = input('date', kept.get(box.value)?.end); to.dataset.memberEnd=''; to.min=start.value; if(end.value) to.max=end.value;
      field(details, 'Mulai anggota (kosong: mengikuti setup)', from); field(details, 'Selesai anggota (kosong: mengikuti setup)', to); row.append(details);
      box.addEventListener('change', () => updateLeader(card)); list.append(row);
    }
    if (!candidates.length) list.append(elem('p', 'Tidak ada Assignment sesuai Site dan periode terpilih.', 'muted'));
    updateLeader(card);
  }
  function syncCrews() {
    const n = Number(q('#setup-count').value);
    if (!Number.isInteger(n) || n<1 || n>100) return;
    if(n < crewsBox.children.length && Array.from(crewsBox.children).slice(n).some(c => c.querySelector('[data-member]:checked')) && !window.confirm('Kurangi jumlah regu? Pilihan anggota pada regu yang dihapus akan dilepas.')) { q('#setup-count').value=crewsBox.children.length; return; }
    while(crewsBox.children.length>n) crewsBox.lastElementChild.remove();
    while(crewsBox.children.length<n) {
      const i = crewsBox.children.length, card=elem('section', '', 'card rotation-setup-crew');
      const name=input('text', 'Regu ' + (i<26 ? String.fromCharCode(65+i) : i+1)); name.required=true; name.maxLength=120; name.dataset.crewName=''; field(card, 'Nama regu', name);
      const phase=elem('select', '', 'input'); phase.required=true; phase.dataset.phase=''; field(card, 'Jadwal pada tanggal mulai', phase);
      const search=input('search'); field(card, 'Cari anggota', search);
      const list=elem('div', '', 'rotation-setup-member-list'); list.dataset.memberList=''; card.append(list);
      const leader=elem('select', '', 'input'); leader.dataset.leader=''; field(card, 'Danru / Leader', leader);
      const count=elem('output'); count.dataset.memberCount=''; card.append(count);
      search.addEventListener('input', () => list.querySelectorAll('[data-member-row]').forEach(r => { r.hidden=!r.dataset.search.includes(search.value.toLowerCase()); }));
      crewsBox.append(card); populateMembers(card);
    }
    updateCycle(); invalidate();
  }
  function payload() {
    return {request_key: requestKey, site_id:Number(site.value), name:q('#setup-name').value,
      effective_from:start.value, effective_to:end.value, work_mode_policy_id:Number(q('#setup-mode').value), pattern:pattern(),
      crews:Array.from(crewsBox.children).map(card => ({name:card.querySelector('[data-crew-name]').value, phase_offset_days:Number(card.querySelector('[data-phase]').value), leader_employee_id:Number(card.querySelector('[data-leader]').value),
        members:Array.from(card.querySelectorAll('[data-member]:checked')).map(box => { const row=box.closest('[data-member-row]'); return {employee_id:Number(box.dataset.employeeId), assignment_id:Number(box.value), effective_from:row.querySelector('[data-member-start]').value, effective_to:row.querySelector('[data-member-end]').value}; })}))};
  }
  function showResult(result) {
    const container=q('[data-setup-result]'); container.replaceChildren(elem('h4', result.name), elem('p', result.site_name + ' · ' + result.effective_from + ' – ' + (result.effective_to || 'tanpa akhir') + ' · Siklus ' + result.cycle_days + ' hari · ' + result.member_count + ' anggota'));
    result.crews.forEach(crew => {
      const details=elem('details'), list=elem('ul'); details.append(elem('summary',crew.name+' · '+crew.members+' anggota'));
      crew.member_details.forEach(member=>list.append(elem('li',member.name+(member.leader?' · Danru':' · Anggota')+' · '+member.effective_from+' – '+(member.effective_to || 'tanpa akhir'))));
      details.append(list); container.append(details);
    });
    const wrap=elem('div', '', 'table-wrap'), table=elem('table', '', 'table table-wide'); table.setAttribute('aria-label','Preview tanggal dan regu');
    const head=elem('thead'), hr=elem('tr'); hr.append(elem('th','Tanggal')); result.crews.forEach(c => hr.append(elem('th',c.name + ' · ' + c.members + ' anggota'))); head.append(hr); table.append(head);
    const body=elem('tbody'); result.matrix.forEach(day => {const row=elem('tr'); row.append(elem('td',day.date)); day.shifts.forEach(s=>row.append(elem('td',s))); body.append(row);}); table.append(body); wrap.append(table); container.append(wrap); container.hidden=false;
  }
  async function submit(isSave) {
    if(busy || !form.reportValidity() || (isSave && !token)) return;
    const body=JSON.stringify({setup:payload(),preview_token:token});
    form.querySelectorAll('fieldset').forEach(f=>{f.disabled=true;});
    busy=true; const atRevision=revision; preview.disabled=true; save.disabled=true; form.setAttribute('aria-busy','true'); notify(isSave?'Menyimpan setup…':'Memeriksa susunan…');
    try {
      const response=await fetch(isSave?form.dataset.saveUrl:form.dataset.previewUrl, {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json','X-CSRF-Token':q('[name="csrf_token"]').value}, body:body});
      if(!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sesi atau akses tidak tersedia. Muat ulang halaman dan masuk kembali bila perlu.');
      const result=await response.json(); if(!response.ok || !result.ok) throw new Error(result.message || 'Setup gagal. Coba kembali.');
      if(isSave) { notify('Setup berhasil disimpan. Membuka Generate Roster…'); window.location.assign(result.redirect_url); return; }
      if(revision !== atRevision) { notify('Susunan berubah saat diperiksa. Jalankan Preview Susunan kembali.'); return; }
      token=result.preview_token; showResult(result); notify('Susunan valid. Periksa matriks lalu Simpan Setup.');
    } catch(error) { notify(error.message || 'Koneksi terputus. Coba kembali.',true); message.focus(); }
    finally {form.querySelectorAll('fieldset').forEach(f=>{f.disabled=false;});busy=false; preview.disabled=false; save.disabled=!token; form.removeAttribute('aria-busy');}
  }
  form.addEventListener('submit', e => {e.preventDefault(); submit(false);});
  form.addEventListener('input', invalidate);
  form.addEventListener('change', invalidate);
  patternBox.addEventListener('input',updateCycle); patternBox.addEventListener('change',updateCycle);
  q('[data-setup-add-pattern]').addEventListener('click',addPattern); save.addEventListener('click',()=>submit(true));
  q('#setup-count').addEventListener('change',syncCrews);
  function syncSites() {
    const clientId = client.value;
    Array.from(site.options).forEach((option, index) => {
      if (!index) return;
      const matches = Boolean(clientId) && option.dataset.clientId === clientId;
      option.hidden = !matches;
      option.disabled = !matches;
      option.style.display = matches ? '' : 'none';
    });
    if (!site.value || site.selectedOptions[0]?.disabled) site.value = '';
    site.disabled = !clientId;
  }
  function refreshSiteContext() {
    const selected=site.selectedOptions[0]; q('#setup-name').value=selected?.dataset.siteName ? selected.dataset.siteName+' — Rotasi' : '';
    patternBox.querySelectorAll('select').forEach(select=>{select.replaceChildren(option('','Pilih Shift / Libur'));shifts().forEach(s=>select.append(option(s.id,s.name+(s.is_off_day?' · Libur':''))));});
    crewsBox.querySelectorAll('[data-member]:checked').forEach(box=>{box.checked=false;});
    Array.from(crewsBox.children).forEach(populateMembers); updateCycle();
     if(!shifts().length) notify('Belum ada Shift aktif untuk Site ini. Lengkapi Shift sebelum menyusun pola.',true);
  }
  client.addEventListener('change',()=>{ syncSites(); refreshSiteContext(); });
  site.addEventListener('change',refreshSiteContext);
  [start,end].forEach(control=>control.addEventListener('change',()=>{end.min=start.value;Array.from(crewsBox.children).forEach(populateMembers);}));
  syncSites(); syncCrews(); addPattern();
})();
