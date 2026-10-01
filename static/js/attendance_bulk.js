(() => {
  const root = document.querySelector('[data-bulk-root]');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = '1';
  const qs = (s) => root.querySelector(s);
  const review = root.dataset.review === '1';
  const status = qs('[data-bulk-status]');
  const labels = {PENDING:'Menunggu approval', APPROVED:'Disetujui', REJECTED:'Ditolak', CANCELLED:'Dibatalkan', PARTIAL:'Keputusan berbeda per hari', DRAFT:'Draft'};
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const message = (text, error=false) => {status.textContent = text; status.dataset.error = String(error);};
  async function api(url, body) {
    const headers = {'X-CSRF-Token':document.querySelector('meta[name="csrf-token"]')?.content || ''};
    if (body instanceof FormData) body.set('csrf_token', headers['X-CSRF-Token']);
    if (body && !(body instanceof FormData)) headers['Content-Type'] = 'application/json';
    const response = await fetch(url, {method:body ? 'POST':'GET', credentials:'same-origin', cache:'no-store', headers, body:body instanceof FormData ? body : body ? JSON.stringify(body) : undefined});
    let result;
    try {result = await response.json();} catch {throw new Error('Respons tidak dapat dibaca. Periksa koneksi atau login kembali.');}
    if (!response.ok || !result.ok) {
      const error = new Error(result.message || 'Permintaan gagal. Silakan coba kembali.');
      error.status = response.status;
      throw error;
    }
    return result;
  }
  function tab(key) {
    root.querySelectorAll('[data-bulk-panel]').forEach((panel) => panel.hidden = panel.dataset.bulkPanel !== key);
    root.querySelectorAll('[data-bulk-tab]').forEach((button) => {const active=button.dataset.bulkTab===key;button.setAttribute('aria-pressed', String(active));button.classList.toggle('primary',active);});
  }
  root.querySelectorAll('[data-bulk-tab]').forEach((button) => button.addEventListener('click', () => tab(button.dataset.bulkTab)));
  let preview = null;
  let requestKey = crypto.randomUUID();
  const form = qs('[data-bulk-form]');
  function invalidate() {preview=null;if(form){qs('[data-bulk-submit]').disabled=true;qs('[data-bulk-days]').replaceChildren();}}
  form?.querySelectorAll('[name=date_from],[name=date_to],[name=kind]').forEach((input) => input.addEventListener('change', invalidate));
  qs('[data-bulk-preview]')?.addEventListener('click', async (event) => {
    const button=event.currentTarget;button.disabled=true;invalidate();message('Memeriksa roster, konflik, dan periode…');
    try {
      const data=Object.fromEntries(new FormData(form));
      preview=(await api('/api/attendance/bulk/preview',{date_from:data.date_from,date_to:data.date_to,kind:data.kind})).data;
      qs('[data-bulk-days]').innerHTML=`<h3>${preview.days.length} hari kerja</h3><p>Jam awal diisi dari roster. Sesuaikan dengan kehadiran sebenarnya sebelum mengirim.</p>`+preview.days.map((day) => `<div class="bulk-day" data-date="${esc(day.work_date)}"><strong>${esc(day.work_date)} · ${esc(day.site_name)}${day.overnight?' · Shift lintas hari':''}</strong><label>Jam masuk<input class="input" type="time" data-checkin value="${esc(day.checkin)}" required></label>${day.checkout?`<label>Jam pulang<input class="input" type="time" data-checkout value="${esc(day.checkout)}" required></label>`:''}</div>`).join('');
      qs('[data-bulk-submit]').disabled=false;
      message(preview.skipped_dates.length ? `Hari OFF dilewati: ${preview.skipped_dates.join(', ')}.` : 'Rincian siap diperiksa.');
    } catch(error){message(error.message,true);} finally {button.disabled=false;}
  });
  form?.addEventListener('submit',async (event) => {
    event.preventDefault();if(!preview)return;
    const button=qs('[data-bulk-submit]');button.disabled=true;message('Mengirim seluruh tanggal…');
    try {
      const body=new FormData(form);body.set('request_key',requestKey);body.set('preview_token',preview.preview_token);
      body.set('days',JSON.stringify(Array.from(qs('[data-bulk-days]').querySelectorAll('[data-date]')).map((row) => ({work_date:row.dataset.date,checkin:row.querySelector('[data-checkin]').value,checkout:row.querySelector('[data-checkout]')?.value||''}))));
      const result=await api('/api/attendance/bulk',body);form.reset();invalidate();requestKey=crypto.randomUUID();message(result.message);tab('history');await history();
    }catch(error){message(error.message,true);}finally{button.disabled=!preview;}
  });
  qs('[data-bulk-sick]')?.addEventListener('submit',async (event) => {
    event.preventDefault();const sick=event.currentTarget;const button=sick.querySelector('button');button.disabled=true;
    try {const result=await api('/api/leave/request',new FormData(sick));sick.reset();message(result.message);tab('history');await history();}catch(error){message(error.message,true);}finally{button.disabled=false;}
  });
  const recentToggle = qs('[data-recent-bulk-toggle]');
  const recentSelectAll = qs('[data-recent-select-all]');
  let recentRows = [];
  let recentSelecting = false;
  let recentBusy = false;
  const recentKey = (row) => `${row.request_kind}:${row.id}`;
  const recentBoxes = () => Array.from(root.querySelectorAll('[data-recent-select-row]'));
  const selectedRecentRows = () => {
    const selected = new Set(recentBoxes().filter((box) => box.checked).map((box) => box.value));
    return recentRows.filter((row) => selected.has(recentKey(row)));
  };
  function syncRecentSelection() {
    if (!review) return;
    const boxes = recentBoxes();
    const selected = boxes.filter((box) => box.checked).length;
    recentToggle.disabled = recentBusy || !boxes.length;
    recentToggle.setAttribute('aria-pressed', String(recentSelecting));
    recentToggle.querySelector('[data-recent-bulk-toggle-label]').textContent = recentSelecting ? 'Bulk aktif' : 'Bulk';
    qs('[data-recent-selection-toolbar]').hidden = !recentSelecting;
    qs('[data-recent-action-heading]').hidden = recentSelecting;
    qs('[data-recent-select-all-wrap]').hidden = !recentSelecting;
    boxes.forEach((box) => { box.hidden = !recentSelecting; box.disabled = recentBusy; });
    root.querySelectorAll('[data-recent-row-actions]').forEach((actions) => {
      actions.hidden = recentSelecting;
      actions.querySelectorAll('button').forEach((button) => { button.disabled = recentBusy; });
    });
    recentSelectAll.disabled = recentBusy || !boxes.length;
    recentSelectAll.checked = Boolean(boxes.length && selected === boxes.length);
    recentSelectAll.indeterminate = selected > 0 && selected < boxes.length;
    qs('[data-recent-selection-count]').textContent = `${selected} pengajuan dipilih`;
    qs('[data-recent-approve-selected]').disabled = recentBusy || selected === 0;
    qs('[data-recent-reject-selected]').disabled = recentBusy || selected === 0;
    qs('[data-bulk-refresh]').disabled = recentBusy;
  }
  async function decideRecentRows(rows, action, note) {
    if (recentBusy || !rows.length) return;
    recentBusy = true;
    syncRecentSelection();
    let succeeded = 0;
    const failures = [];
    const endpoint = action === 'approve' ? '/api/attendance/approve' : '/api/attendance/reject';
    for (const row of rows) {
      message(`Memproses ${succeeded + failures.length + 1} dari ${rows.length} pengajuan…`);
      try {
        await api(endpoint, {id: row.id, request_kind: row.request_kind, action, note: note || null});
        succeeded += 1;
      } catch (error) {
        failures.push({key: recentKey(row), reason: error.message});
        if (error.status === 401 || error.status === 403) {
          failures.push(...rows.slice(succeeded + failures.length).map((remaining) => ({key: recentKey(remaining), reason: 'Belum diproses karena izin ditolak.'})));
          break;
        }
      }
    }
    try {
      await history(new Set(failures.map((failure) => failure.key)));
      const summary = `${succeeded} berhasil, ${failures.length} gagal dari ${rows.length} pengajuan.`;
      message(failures.length ? `${summary} ${failures[0].reason}` : summary, Boolean(failures.length));
    } finally {
      recentBusy = false;
      syncRecentSelection();
    }
  }
  function renderRecentApprovals(rows, selectedKeys) {
    const list = qs('[data-recent-approvals]');
    if (!list) return;
    const keep = selectedKeys instanceof Set ? selectedKeys : new Set(recentBoxes().filter((box) => box.checked).map((box) => box.value));
    recentRows = rows;
    list.replaceChildren();
    if (!rows.length) {
      recentSelecting = false;
      list.innerHTML = '<tr><td colspan="8" class="muted">Tidak ada approval Attendance dari semua Project dalam 5 hari kalender terakhir.</td></tr>';
      syncRecentSelection();
      return;
    }
    rows.forEach((row) => {
      const tr = document.createElement('tr');
      tr.innerHTML = `<td><strong>${esc(row.project_name)}</strong></td>
        <td><strong title="${esc(row.employee_email)}">${esc(row.employee_name || row.employee_email)}</strong></td>
        <td>${esc(row.created_at)}</td><td>${esc(row.date)}</td>
        <td>${esc(row.action || row.correction_type)}${row.time ? `<br><small>${esc(row.time)}</small>` : ''}</td>
        <td>${esc(row.reason || '-')}</td>
        <td>${row.has_attachment && row.attachment_url ? `<a target="_blank" rel="noopener" href="${esc(row.attachment_url)}">Lihat bukti</a>` : '-'}</td>`;
      const actionCell = document.createElement('td');
      actionCell.dataset.recentActionCell = '';
      const box = document.createElement('input');
      box.type = 'checkbox';
      box.value = recentKey(row);
      box.dataset.recentSelectRow = '';
      box.setAttribute('aria-label', `Pilih pengajuan ${row.employee_name || row.employee_email} ${row.date}`);
      box.checked = keep.has(box.value);
      box.addEventListener('change', syncRecentSelection);
      actionCell.append(box);
      const actions = document.createElement('div');
      actions.className = 'bulk-review-actions';
      actions.dataset.recentRowActions = '';
      for (const action of ['approve', 'reject']) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = action === 'approve' ? 'btn primary' : 'btn danger';
        button.textContent = action === 'approve' ? 'Setujui' : 'Tolak';
        button.addEventListener('click', async () => {
          const note = window.prompt(action === 'reject' ? 'Alasan penolakan (wajib):' : 'Catatan approval (opsional):', '');
          if (note === null) return;
          if (action === 'reject' && !note.trim()) {message('Alasan penolakan wajib diisi.', true);return;}
          await decideRecentRows([row], action, note.trim());
        });
        actions.append(button);
      }
      actionCell.append(actions);
      tr.append(actionCell);
      list.append(tr);
    });
    syncRecentSelection();
  }
  recentToggle?.addEventListener('click', () => {
    recentSelecting = !recentSelecting;
    if (!recentSelecting) recentBoxes().forEach((box) => { box.checked = false; });
    syncRecentSelection();
  });
  recentSelectAll?.addEventListener('change', () => {
    recentBoxes().forEach((box) => { box.checked = recentSelectAll.checked; });
    syncRecentSelection();
  });
  for (const action of ['approve', 'reject']) {
    qs(`[data-recent-${action}-selected]`)?.addEventListener('click', async () => {
      const chosen = selectedRecentRows();
      if (!chosen.length || recentBusy) return;
      const note = window.prompt(action === 'reject' ? 'Alasan penolakan untuk semua pengajuan terpilih (wajib):' : 'Catatan approval untuk semua pengajuan terpilih (opsional):', '');
      if (note === null) return;
      if (action === 'reject' && !note.trim()) {message('Alasan penolakan wajib diisi.', true);return;}
      if (!window.confirm(`${action === 'approve' ? 'Setujui' : 'Tolak'} ${chosen.length} pengajuan terpilih?`)) return;
      await decideRecentRows(chosen, action, note.trim());
    });
  }
  async function history(selectedKeys) {
    if (review) {
      try {
        renderRecentApprovals((await api('/api/attendance/approvals/recent')).data || [], selectedKeys);
      } catch (error) {
        recentRows = [];
        qs('[data-recent-approvals]').innerHTML = '<tr><td colspan="8">Gagal memuat approval semua Project. Gunakan Refresh untuk mencoba kembali.</td></tr>';
        syncRecentSelection();
        message(error.message, true);
      }
    }
    try {
      const result=await api('/api/attendance/bulk'+(review?'?review=1':''));
      const list=qs('[data-bulk-history]');list.replaceChildren();
      if(!result.data.length)list.textContent='Belum ada pengajuan presensi beberapa hari.';
      result.data.forEach((batch) => {
        const card=document.createElement('article');card.className='bulk-request';
        card.innerHTML=`<h3>${esc(batch.days[0].work_date)} – ${esc(batch.days.at(-1).work_date)} · ${batch.days.length} hari</h3><p>${esc(labels[batch.status]||batch.status)}${review?' · '+esc(batch.employee):''}</p><p>${esc(batch.reason)}</p><a class="btn secondary" target="_blank" rel="noopener" href="${esc(batch.evidence_url)}">Lihat bukti foto</a><details><summary>Rincian tanggal dan keputusan</summary>${batch.days.map((day) => `<p>${esc(day.work_date)} · ${esc(day.checkin)}${day.checkout?' – '+esc(day.checkout):''} · ${esc(labels[day.status]||day.status)}${day.note?' · '+esc(day.note):''}</p>`).join('')}</details>`;
        const revisions = Object.fromEntries(batch.days.map((day) => [String(day.id), day.revision]));
        const pending = batch.days.filter((day) => day.status === 'PENDING');
        if (review && pending.length) {
          const decision = document.createElement('form');
          const target = pending.length === batch.days.length ? 'seluruh hari' : `${pending.length} hari menunggu`;
          decision.innerHTML = `<label>Catatan keputusan<textarea class="input" name="note" rows="2" maxlength="2000"></textarea></label><div class="actions"><button class="btn primary" type="submit" value="APPROVE">Setujui ${target}</button><button class="btn danger" type="submit" value="REJECT">Tolak ${target}</button></div>`;
          decision.addEventListener('submit', async (event) => {
            event.preventDefault();
            const action = event.submitter.value;
            const note = decision.elements.note.value.trim();
            if (action === 'REJECT' && !note) {
              message('Alasan penolakan wajib diisi.', true);
              return;
            }
            decision.querySelectorAll('button').forEach((button) => button.disabled = true);
            try {
              const result = await api(`/api/attendance/bulk/${encodeURIComponent(batch.key)}/decision`, {
                action, note, revisions,
                routing_revisions: Object.fromEntries(batch.days.map((day) => [String(day.id), day.routing_revision]))
              });
              message(result.message);
              await history();
            } catch (error) {
              message(error.message, true);
            } finally {
              decision.querySelectorAll('button').forEach((button) => button.disabled = false);
            }
          });
          card.append(decision);
        }
        if (!review && pending.length) {
          const cancel = document.createElement('button');
          cancel.type = 'button';
          cancel.className = 'btn secondary';
          cancel.textContent = `Batalkan ${pending.length} hari menunggu`;
          cancel.addEventListener('click', async () => {
            cancel.disabled = true;
            try {
              const result = await api(`/api/attendance/bulk/${encodeURIComponent(batch.key)}/cancel`, {revisions});
              message(result.message);
              await history();
            } catch (error) {
              message(error.message, true);
            } finally {
              cancel.disabled = false;
            }
          });
          card.append(cancel);
        }
        list.append(card);
      });
      if(!review){const leaves=await api('/api/leave/my');qs('[data-bulk-leaves]').innerHTML=leaves.data.length?leaves.data.map((leave)=>`<article class="bulk-request"><strong>${esc(leave.date_from)} – ${esc(leave.date_to)}</strong><p>${esc(labels[String(leave.status).toUpperCase()]||leave.status)} · ${esc(leave.reason)}</p></article>`).join(''):'Belum ada pengajuan izin.';}
    }catch(error){message(error.message,true);qs('[data-bulk-history]').textContent='Gagal memuat pengajuan. Gunakan Refresh untuk mencoba kembali.';}
  }
  qs('[data-bulk-refresh]').addEventListener('click', () => history());
  history();
})();
