(function () {
  'use strict';
  const form = document.querySelector('[data-roster-group-setup]');
  if (!form || form.dataset.bound) return;
  form.dataset.bound = 'true';
  const data = JSON.parse(document.querySelector('[data-setup-data]').textContent);
  const q = (selector) => form.querySelector(selector);
  const setupPanel = form.closest('.rotation-setup');
  const site = q('#setup-site'), start = q('#setup-start');
  const crewsBox = q('[data-setup-crews]'), setupShiftsBox = q('[data-setup-shifts]');
  const shiftSetupToggle = setupPanel?.querySelector('[data-group-shift-setup-toggle]');
  const shiftSetupContent = q('[data-group-shift-setup-content]');
  const preview = q('[data-setup-preview]'), save = q('[data-setup-save]'), message = q('[data-setup-message]');
  const previewModal = q('[data-setup-preview-modal]');
  const requestKey = crypto.randomUUID ? crypto.randomUUID() : Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join('');
  let token = null, busy = false, serial = 0, revision = 0;
  const savedShiftIds = new Map();
  const elem = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
  const input = (type, value) => { const e = elem('input', '', 'input'); e.type = type; e.value = value || ''; return e; };
  const field = (parent, label, control) => { const id = 'setup-field-' + (++serial); control.id = id; const wrap = elem('div', '', 'form-row'); const l = elem('label', label, 'label'); l.htmlFor = id; wrap.append(l, control); parent.append(wrap); return control; };
  const button = (label, action) => { const b = elem('button', label, 'btn secondary'); b.type = 'button'; b.addEventListener('click', action); return b; };
  const option = (value, label) => { const o = elem('option', label); o.value = value; return o; };
  const notify = (text, error=false) => { message.hidden = false; message.textContent = text; message.className = 'alert ' + (error ? 'error' : 'info'); };
  const addShift = elem('button', '+', 'btn secondary daily-shift-setup-add');
  addShift.type = 'button'; addShift.dataset.setupShiftAdd = ''; addShift.setAttribute('aria-label', 'Tambah Shift'); addShift.title = 'Tambah Shift';
  const setShiftSetupExpanded = (expanded) => {
    if (!shiftSetupToggle || !shiftSetupContent) return;
    shiftSetupToggle.setAttribute('aria-expanded', String(expanded));
    shiftSetupContent.hidden = !expanded;
  };
  function closePreview() {
    previewModal.classList.remove('show');
    previewModal.setAttribute('aria-hidden', 'true');
    preview.focus();
  }
  function invalidate() {
    revision++; token = null; save.disabled = true; q('[data-setup-result]').hidden = true;
    previewModal.classList.remove('show'); previewModal.setAttribute('aria-hidden', 'true');
  }
  function shifts() {
    const id = Number(site.value), client = Number(site.selectedOptions[0]?.dataset.clientId);
    const local = data.shifts.filter(s => s.scope_type === 'SITE' && s.site_id === id);
    const created = setupShiftEntries().filter(entry => entry.name && (entry.is_off_day || (entry.start_time && entry.end_time)))
      .map(entry => ({id: entry.key, name: entry.name, is_off_day: entry.is_off_day, scope_type: 'SITE', site_id: id}));
    return id ? (local.length || created.length ? [...local, ...created] : data.shifts.filter(s => s.scope_type === 'CLIENT' && s.client_id === client)) : [];
  }
  function setupShiftEntries() {
    return Array.from(setupShiftsBox.children).map((row, index) => ({
      key: 'setup-' + index,
      existing_id: row.querySelector('[data-existing-shift]').value,
      name: row.querySelector('[data-setup-shift-name]').value.trim(),
      start_time: row.querySelector('[data-setup-shift-start]').value,
      end_time: row.querySelector('[data-setup-shift-end]').value,
      grace_minutes: row.querySelector('[data-setup-shift-grace]').value,
      minimum_work_minutes: row.querySelector('[data-setup-shift-minimum]').value,
      is_off_day: row.querySelector('[data-setup-shift-kind]').getAttribute('aria-checked') === 'true',
      duration_days: row.querySelector('[data-setup-shift-duration]').value,
    }));
  }
  function syncSetupShifts() {
    const count = Number(setupShiftsBox.dataset.count || setupShiftsBox.children.length || 1);
    if (!Number.isInteger(count) || count < 1 || count > 20) return;
    const saved = setupShiftEntries();
    setupShiftsBox.replaceChildren();
    setupShiftsBox.hidden = false;
    for (let index = 0; index < count; index++) {
      const row = elem('div', '', 'daily-shift-setup-row');
      const item = saved[index] || {};
      const existing = elem('select', '', 'input'); existing.dataset.existingShift = '';
      existing.append(option('', 'Buat Shift baru'));
      shifts().filter(shift => typeof shift.id === 'number').forEach(shift =>
        existing.append(option(shift.id, shift.name + (shift.is_off_day ? ' · Off' : ''))));
      existing.value = item.existing_id || '';
      const kind = elem('button', '', 'rotation-setup-shift-kind'); kind.type = 'button'; kind.dataset.setupShiftKind = ''; kind.setAttribute('role', 'switch');
      kind.append(elem('span', 'Work', 'rotation-setup-shift-kind-work'), elem('span', 'Off', 'rotation-setup-shift-kind-off'));
      const name = input('text', item.name || ''); name.required = true; name.maxLength = 120; name.placeholder = 'Nama Shift'; name.dataset.setupShiftName = '';
      const startTime = input('time', item.start_time || ''); startTime.required = true; startTime.dataset.setupShiftStart = '';
      const endTime = input('time', item.end_time || ''); endTime.required = true; endTime.dataset.setupShiftEnd = '';
      const grace = input('number', item.grace_minutes || 0); grace.min = 0; grace.max = 1440; grace.dataset.setupShiftGrace = '';
      const minimum = input('number', item.minimum_work_minutes || 0); minimum.min = 0; minimum.max = 1440; minimum.dataset.setupShiftMinimum = '';
      const duration = input('number', item.duration_days || 1); duration.min = 1; duration.max = 366; duration.required = true; duration.dataset.setupShiftDuration = '';
      const applyKind = (isOff) => {
        kind.setAttribute('aria-checked', isOff ? 'true' : 'false'); kind.setAttribute('aria-label', 'Jenis Shift: ' + (isOff ? 'Off' : 'Work'));
        [startTime, endTime, grace, minimum].forEach(control => { control.disabled = isOff; });
      };
      kind.addEventListener('click', () => { applyKind(kind.getAttribute('aria-checked') !== 'true'); refreshSiteContext(); invalidate(); });
      applyKind(Boolean(item.is_off_day));
      field(row, 'Shift tersimpan', existing);
      const newShiftFields = [
        field(row, 'Jenis', kind), field(row, 'Nama Shift', name), field(row, 'Mulai', startTime), field(row, 'Selesai', endTime),
        field(row, 'Grace (mnt)', grace), field(row, 'Minimum Work (mnt)', minimum),
      ];
      field(row, 'Durasi (hari)', duration);
      const applyExisting = () => {
        const selected = Boolean(existing.value);
        row.classList.toggle('is-existing', selected);
        newShiftFields.forEach(control => { control.closest('.form-row').hidden = selected; control.disabled = selected; });
        if (selected) { savedShiftIds.delete(index); }
        const saveButton = row.querySelector('.daily-shift-setup-save');
        if (saveButton) saveButton.disabled = selected || !site.value || savedShiftIds.has(index);
        refreshSiteContext(); invalidate();
      };
      existing.addEventListener('change', applyExisting);
      newShiftFields.forEach(control => control.closest('.form-row').querySelector('.label').classList.toggle('sr-only', index > 0));
      applyExisting();
      const rowActions = elem('div', '', 'daily-shift-setup-row__actions');
      if (index === count - 1) {
        rowActions.append(addShift);
        const shiftSave = elem('button', '', 'btn primary daily-shift-setup-save');
        shiftSave.type = 'button'; shiftSave.disabled = !site.value || savedShiftIds.has(index) || Boolean(existing.value);
        shiftSave.setAttribute('aria-label', 'Simpan Shift'); shiftSave.title = 'Simpan Shift';
        shiftSave.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" focusable="false"><path d="M5 4h11l3 3v13H5zM8 4v6h8V4M8 20v-6h8v6"/></svg>';
        shiftSave.addEventListener('click', () => saveShift(index, shiftSave));
        rowActions.append(shiftSave);
      } else {
        const remove = elem('button', '', 'btn secondary daily-shift-setup-remove');
        remove.type = 'button'; remove.setAttribute('aria-label', `Hapus Shift ${index + 1}`); remove.title = `Hapus Shift ${index + 1}`;
        remove.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" focusable="false"><path d="M5 7h14M10 11v5M14 11v5M9 7V4h6v3m-8 0 1 13h8l1-13" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
        remove.addEventListener('click', () => {
          const next = setupShiftEntries(); next.splice(index, 1);
          const shiftedIds = new Map();
          savedShiftIds.forEach((id, key) => { if (key < index) shiftedIds.set(key, id); else if (key > index) shiftedIds.set(key - 1, id); });
          savedShiftIds.clear(); shiftedIds.forEach((id, key) => savedShiftIds.set(key, id));
          setupShiftsBox.children[index]?.remove();
          setupShiftsBox.dataset.count = String(Math.max(1, next.length)); syncSetupShifts();
        });
        rowActions.append(remove);
      }
      row.append(rowActions);
      setupShiftsBox.append(row);
    }
    setupShiftsBox.dataset.count = String(count);
    refreshSiteContext(); invalidate();
  }
  function pattern() {
    let newIndex = 0;
    return setupShiftEntries().map((entry, index) => ({
      shift_id: entry.existing_id || savedShiftIds.get(index) || 'setup-' + newIndex++,
      days: Number(entry.duration_days),
    }));
  }
  function updateCycle() {
    const days = [];
    pattern().forEach(part => { if (part.days > 0 && part.days <= 366) for (let i=0; i<part.days && days.length<367; i++) days.push({id: part.shift_id, day: i+1}); });
    q('[data-setup-cycle]').textContent = 'Total siklus: ' + days.length + ' hari';
    crewsBox.querySelectorAll('[data-phase]').forEach(select => {
      const old = select.value; select.replaceChildren(option('', 'Pilih jadwal awal'));
      days.forEach((d, i) => select.append(option(i, (shifts().find(s => String(s.id) === String(d.id))?.name || 'Pilih Shift') + ' · hari ' + d.day + ' (posisi ' + (i+1) + ')')));
      select.value = old;
    });
  }
  function updateLeader(card) {
    const selected = Array.from(card.querySelectorAll('[data-member]:checked'));
    const leader = card.querySelector('[data-leader]'), old = leader.value;
    leader.replaceChildren(option('', 'Belum ditentukan'));
    selected.forEach(box => leader.append(option(box.dataset.employeeId, box.dataset.employeeName)));
    leader.value = old;
    const names = selected.map(box => box.dataset.employeeName).filter(Boolean);
    const summary = card.querySelector('[data-member-count]');
    summary.replaceChildren(
      elem('strong', selected.length + ' anggota'),
      ...(names.length ? [elem('span', '· ' + names.join(', '), 'rotation-setup-member-names')] : [])
    );
  }
  function syncMemberCrossSelection() {
    const selectedByCrew = new Map();
    Array.from(crewsBox.children).forEach(c => {
      const crewName = c.querySelector('[data-crew-name]')?.value || 'Regu lain';
      c.querySelectorAll('[data-member]:checked').forEach(box => {
        selectedByCrew.set(box.dataset.employeeId, crewName);
      });
    });
    Array.from(crewsBox.children).forEach(c => {
      c.querySelectorAll('[data-member]').forEach(box => {
        const empId = box.dataset.employeeId;
        const otherCrew = selectedByCrew.get(empId);
        const row = box.closest('[data-member-row]');
        let badge = row.querySelector('.member-crew-badge');
        if (otherCrew && !box.checked) {
          box.disabled = true;
          if (!badge) {
            badge = elem('span', ` (Sudah di ${otherCrew})`, 'muted member-crew-badge');
            badge.style.fontSize = '11px';
            badge.style.opacity = '0.8';
            row.querySelector('.rotation-setup-member-label')?.append(badge);
          } else {
            badge.textContent = ` (Sudah di ${otherCrew})`;
            badge.hidden = false;
          }
        } else if (!box.checked) {
          box.disabled = false;
          if (badge) badge.hidden = true;
        }
      });
    });
  }
  function populateMembers(card) {
    const list = card.querySelector('[data-member-list]');
    const kept = new Map(Array.from(list.querySelectorAll('[data-member]:checked')).map(box => [box.value, {start: box.closest('[data-member-row]').querySelector('[data-member-start]').value, end: box.closest('[data-member-row]').querySelector('[data-member-end]').value}]));
    list.replaceChildren();
    const periodEnd = (() => {
      if (!start.value) return '';
      const [year, month, day] = start.value.split('-').map(Number);
      const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
      const end = new Date(Date.UTC(year, month, Math.min(day, lastDay) - 1));
      return end.toISOString().slice(0, 10);
    })();
    const candidates = data.assignments.filter(a => a.site_id === Number(site.value) && start.value && a.start_date <= periodEnd && (!a.end_date || a.end_date >= start.value));
    for (const a of candidates) {
      const row = elem('div', '', 'rotation-setup-member'); row.dataset.memberRow = ''; row.dataset.search = (a.employee_name + ' ' + (a.employee_nik || '')).toLowerCase();
      const box = input('checkbox'); box.className=''; box.value=a.assignment_id; box.dataset.member=''; box.dataset.employeeId=a.employee_id; box.dataset.employeeName=a.employee_name;
      box.checked=kept.has(box.value);
      const memberStart = a.start_date > start.value ? a.start_date : start.value;
      const label = elem('label', '', 'rotation-setup-member-label'); label.append(box, elem('span', a.employee_name + (memberStart > start.value ? ' · mulai ' + memberStart : ''))); row.append(label);
      const from = input('date', memberStart); from.dataset.memberStart=''; from.min=start.value;
      const to = input('date', a.end_date || ''); to.dataset.memberEnd=''; to.min=memberStart;
      from.hidden = true; to.hidden = true; row.append(from, to);
      box.addEventListener('change', () => { updateLeader(card); syncMemberCrossSelection(); }); list.append(row);
    }
    if (!start.value) {
      list.append(elem('p', 'Pilih Tanggal Mulai terlebih dahulu untuk memuat personil regu.', 'muted'));
    } else if (!candidates.length) {
      list.append(elem('p', 'Tidak ada Assignment sesuai Site dan periode terpilih.', 'muted'));
    }
    updateLeader(card);
    syncMemberCrossSelection();
  }
  function syncCrews() {
    const n = Number(q('#setup-count').value);
    if (!Number.isInteger(n) || n<1 || n>100) return;
    if(n < crewsBox.children.length && Array.from(crewsBox.children).slice(n).some(c => c.querySelector('[data-member]:checked')) && !window.confirm('Kurangi jumlah regu? Pilihan anggota pada regu yang dihapus akan dilepas.')) { q('#setup-count').value=crewsBox.children.length; return; }
    while(crewsBox.children.length>n) crewsBox.lastElementChild.remove();
    while(crewsBox.children.length<n) {
      const i = crewsBox.children.length, card=elem('section', '', 'card rotation-setup-crew');
      const fields=elem('div', '', 'rotation-setup-crew-fields');
      const name=input('text', 'Regu ' + (i<26 ? String.fromCharCode(65+i) : i+1)); name.required=true; name.maxLength=120; name.dataset.crewName=''; field(fields, 'Nama regu', name);
      name.addEventListener('input', syncMemberCrossSelection);
      const phase=elem('select', '', 'input'); phase.required=true; phase.dataset.phase=''; field(fields, 'Jadwal pada tanggal mulai', phase);
      const search=input('search'); field(fields, 'Cari anggota', search);
      const leader=elem('select', '', 'input'); leader.dataset.leader=''; field(fields, 'Danru / Leader (opsional)', leader);
      card.append(fields);
      const list=elem('div', '', 'rotation-setup-member-list'); list.dataset.memberList=''; card.append(list);
      const count=elem('output', '', 'rotation-setup-member-summary'); count.dataset.memberCount=''; card.append(count);
      search.addEventListener('input', () => list.querySelectorAll('[data-member-row]').forEach(r => { r.hidden=!r.dataset.search.includes(search.value.toLowerCase()); }));
      crewsBox.append(card); populateMembers(card);
    }
    updateCycle(); syncMemberCrossSelection(); invalidate();
  }
  function payload() {
    return {request_key: requestKey, site_id:Number(site.value),
      effective_from:start.value, work_mode_policy_id:Number(q('#setup-mode').value), pattern:pattern(),
      setup_shifts:setupShiftEntries().filter((entry, index) => !entry.existing_id && !savedShiftIds.has(index))
        .map((entry, index) => ({...entry, key:'setup-' + index})),
      crews:Array.from(crewsBox.children).map(card => ({name:card.querySelector('[data-crew-name]').value, phase_offset_days:Number(card.querySelector('[data-phase]').value), leader_employee_id:card.querySelector('[data-leader]').value ? Number(card.querySelector('[data-leader]').value) : null,
        members:Array.from(card.querySelectorAll('[data-member]:checked')).map(box => { const row=box.closest('[data-member-row]'); return {employee_id:Number(box.dataset.employeeId), assignment_id:Number(box.value), effective_from:row.querySelector('[data-member-start]').value, effective_to:row.querySelector('[data-member-end]').value}; })}))};
  }
  async function saveShift(index, button) {
    if (busy || savedShiftIds.has(index) || setupShiftEntries()[index]?.existing_id) return;
    const entry = setupShiftEntries()[index];
    if (!entry || !site.value) return;
    const row = setupShiftsBox.children[index];
    if (!Array.from(row.querySelectorAll('input')).every(control => control.disabled || control.checkValidity())) {
      notify('Lengkapi field Setup Shift terlebih dahulu.', true); return;
    }
    button.disabled = true; button.classList.add('is-saving');
    try {
      const response = await fetch(form.dataset.shiftSaveUrl, {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json','X-CSRF-Token':q('[name="csrf_token"]').value}, body:JSON.stringify({setup:{request_key:requestKey,site_id:Number(site.value),month:start.value.slice(0,7) || new Date().toISOString().slice(0,7),setup_shifts:[{...entry,key:'setup-0'}]},project_site_id:site.value})});
      const result = await response.json(); if (!response.ok || !result.ok) throw new Error(result.message || 'Shift gagal disimpan.');
      savedShiftIds.set(index, result.shifts[0].id); refreshSiteContext(); notify('Shift berhasil disimpan.');
    } catch (error) { notify(error.message || 'Shift gagal disimpan.', true); button.disabled = false; }
    finally { button.classList.remove('is-saving'); }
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
    const body=elem('tbody'); result.matrix.forEach(day => {const row=elem('tr'); row.append(elem('td',day.date)); day.shifts.forEach(s=>row.append(elem('td',s))); body.append(row);}); table.append(body); wrap.append(table); container.append(wrap);
    const rosterPreview=result.roster_preview||{}, summary=rosterPreview.summary||{};
    container.append(elem('h4','Output Daftar Roster'));
    container.append(elem('p', `${rosterPreview.date_from || '-'} - ${rosterPreview.date_to || '-'} · ${summary.would_create || 0} roster akan dibuat · ${(summary.existing_preserved || 0) + (summary.unchanged || 0)} existing dipertahankan · ${summary.error || 0} error`, summary.error ? 'alert error' : 'alert info'));
    if ((rosterPreview.rows||[]).length) {
      const outputWrap=elem('div','','table-wrap'), outputTable=elem('table','','table table-wide'); outputTable.setAttribute('aria-label','Preview output roster group');
      const outputHead=elem('thead'), outputHeadRow=elem('tr'); ['Employee','Regu','Tanggal','Shift','Hasil'].forEach(label=>outputHeadRow.append(elem('th',label))); outputHead.append(outputHeadRow); outputTable.append(outputHead);
      const outputBody=elem('tbody'); (rosterPreview.rows||[]).slice(0,200).forEach(item=>{const row=elem('tr'); row.append(elem('td',item.employee_name||'-'),elem('td',item.crew_name||'-'),elem('td',item.roster_date||'-'),elem('td',item.shift_name||'-'),elem('td',item.message||item.action||'-')); outputBody.append(row);}); outputTable.append(outputBody); outputWrap.append(outputTable); container.append(outputWrap);
      if (rosterPreview.rows.length > 200) container.append(elem('p',`Menampilkan 200 dari ${rosterPreview.rows.length} hasil preview.`,'muted'));
    }
    container.hidden=false; previewModal.classList.add('show'); previewModal.setAttribute('aria-hidden','false'); previewModal.querySelector('[role="dialog"]')?.focus();
  }
  async function submit(isSave) {
    if(busy || !form.reportValidity() || (isSave && !token)) return;
    const projectSiteId=document.querySelector('[data-roster-ui]')?.dataset.projectSiteId||'';
    const body=JSON.stringify({setup:payload(),preview_token:token,project_site_id:projectSiteId});
    form.querySelectorAll('fieldset').forEach(f=>{f.disabled=true;});
    busy=true; const atRevision=revision; preview.disabled=true; save.disabled=true; save.classList.toggle('is-saving', isSave); form.setAttribute('aria-busy','true'); notify(isSave?'Menerapkan roster…':'Memeriksa roster…');
    try {
      const response=await fetch(isSave?form.dataset.saveUrl:form.dataset.previewUrl, {method:'POST', credentials:'same-origin', headers:{'Content-Type':'application/json','X-CSRF-Token':q('[name="csrf_token"]').value}, body:body});
      if(!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sesi atau akses tidak tersedia. Muat ulang halaman dan masuk kembali bila perlu.');
      const result=await response.json(); if(!response.ok || !result.ok) throw new Error(result.message || 'Setup gagal. Coba kembali.');
      if(isSave) { notify('Roster Group berhasil diterapkan. Membuka Daftar Roster…'); window.location.assign(result.redirect_url); return; }
      if(revision !== atRevision) { notify('Susunan berubah saat diperiksa. Jalankan Preview kembali.'); return; }
      token=result.preview_token; showResult(result);
      if (result.roster_preview?.status === 'dry_run_completed') notify('Roster valid. Periksa preview lalu konfirmasi penerapan.');
      else notify('Preview memiliki blocker. Kembali Edit dan perbaiki susunan sebelum diterapkan.', true);
    } catch(error) { notify(error.message || 'Koneksi terputus. Coba kembali.',true); message.focus(); }
    finally {form.querySelectorAll('fieldset').forEach(f=>{f.disabled=false;});busy=false; preview.disabled=false; save.disabled=!token; save.classList.remove('is-saving'); form.removeAttribute('aria-busy');}
  }
  form.addEventListener('submit', e => {
    e.preventDefault();
    const shiftFieldsValid = Array.from(setupShiftsBox.querySelectorAll('input')).every(control => control.disabled || control.checkValidity());
    if (shiftSetupContent?.hidden && !shiftFieldsValid) setShiftSetupExpanded(true);
    submit(false);
  });
  form.addEventListener('input', invalidate);
  form.addEventListener('change', invalidate);
  save.addEventListener('click',()=>submit(true));
  previewModal.querySelectorAll('[data-setup-preview-close]').forEach(button=>button.addEventListener('click',closePreview));
  previewModal.addEventListener('click',event=>{if(event.target===previewModal) closePreview();});
  document.addEventListener('keydown',event=>{if(event.key==='Escape'&&previewModal.classList.contains('show')) closePreview();});
  q('#setup-count').addEventListener('change',syncCrews);
  shiftSetupToggle?.addEventListener('click', () => setShiftSetupExpanded(shiftSetupToggle.getAttribute('aria-expanded') !== 'true'));
  addShift.addEventListener('click', () => {
    setupShiftsBox.dataset.count = String(Number(setupShiftsBox.dataset.count || setupShiftsBox.children.length || 1) + 1);
    syncSetupShifts();
  });
  setupShiftsBox.addEventListener('input', refreshSiteContext);
  setupShiftsBox.addEventListener('change', refreshSiteContext);
  function refreshSiteContext() {
    updateCycle();
     if(site.value && !shifts().length) notify('Belum ada Shift aktif untuk Site ini. Lengkapi Shift sebelum menyusun pola.',true);
  }
  site.addEventListener('change',()=>{Array.from(crewsBox.children).forEach(populateMembers); refreshSiteContext();});
  start.addEventListener('change',()=>{Array.from(crewsBox.children).forEach(populateMembers);});
  syncSetupShifts(); syncCrews(); updateCycle();
  setShiftSetupExpanded(true);
})();
