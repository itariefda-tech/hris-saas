(() => {

  'use strict';

  const root = document.getElementById('gmiDesign');

  const card = root?.querySelector('#pdProjectRatesCard');

  if (!card || card.dataset.initialized) return;

  card.dataset.initialized = '1';



  const siteId = String(root.dataset.siteId || '');

  const periodInput = root.querySelector('#pdContextPeriod');

  const periodLabel = card.querySelector('#pdProjectRatesPeriod');

  const genericTemplate = root.querySelector('#pdProjectGenericRowTemplate');

  const positionOptionsBadge = root.querySelector('#payrollSetupPositionBadge');

  const positionReloadButton = root.querySelector('#pdProjectRateReload');

  let projectPositionOptions = [];

  let projectPositionsLoaded = false;

  let projectPositionOptionsPromise;



  const COMPONENTS = [

    { code: 'BASE', cardId: 'pdProjectRatesCard', rowsId: 'pdProjectRateRows', templateId: 'pdProjectRateRowTemplate', label: 'Base Salary' },

    { code: 'FIX_OT', cardId: 'pdProjectFixOtCard', rowsId: 'pdProjectFixOtRows', templateId: 'pdProjectFixOtRowTemplate', label: 'FIX OT' },

    { code: 'POSITION_ALLOWANCE', cardId: 'pdProjectPosAllowanceCard', rowsId: 'pdProjectPosAllowanceRows', label: 'Tunjangan Jabatan' },

    { code: 'DAILY_ALLOWANCE', cardId: 'pdProjectDailyAllowanceCard', rowsId: 'pdProjectDailyAllowanceRows', label: 'Tunjangan Harian (Daily)' },

    { code: 'SHIFT_ALLOWANCE', cardId: 'pdProjectShiftAllowanceCard', rowsId: 'pdProjectShiftAllowanceRows', label: 'Tunjangan Shift' },

    { code: 'TRANSPORT', cardId: 'pdProjectTransportCard', rowsId: 'pdProjectTransportRows', label: 'Transport' },

    { code: 'OTHER', cardId: 'pdProjectOtherCard', rowsId: 'pdProjectOtherRows', label: 'Lain-lain' },

    { code: 'THR', cardId: 'pdProjectThrCard', rowsId: 'pdProjectThrRows', label: 'THR' },

    { code: 'OTHER_DEDUCTION', cardId: 'pdProjectLateDeductionCard', rowsId: 'pdProjectLateDeductionRows', label: 'Late Deduction Rate' },

    { code: 'UNPAID_ABSENCE', cardId: 'pdProjectAbsentDeductionCard', rowsId: 'pdProjectAbsentDeductionRows', label: 'Absent Deduction Rate' },

    { code: 'OVERTIME_HOURLY_RATE', cardId: 'pdProjectOvertimeHourlyCard', rowsId: 'pdProjectOvertimeHourlyRows', label: 'Overtime Rate / Jam', unit: 'HOUR' },

    { code: 'OVERTIME_DUTY_RATE', cardId: 'pdProjectOvertimeDutyCard', rowsId: 'pdProjectOvertimeDutyRows', label: 'Overtime Rate / Duty', unit: 'DUTY' },

  ];



  let contract = null;

  let loadedPeriod = '';

  let generation = 0;

  let controller;

  let saving = false;



  async function loadProjectPositionOptions() {

    projectPositionsLoaded = false;

    if (positionReloadButton) positionReloadButton.hidden = true;

    if (!siteId) {
      if (positionOptionsBadge) {
        positionOptionsBadge.textContent = 'Pilih Project';
        positionOptionsBadge.hidden = false;
      }
      return false;
    }

    if (positionOptionsBadge) {
      positionOptionsBadge.textContent = 'Memuat Jabatan…';
      positionOptionsBadge.hidden = false;
    }

    try {
      const url = new URL(root.dataset.projectPositionOptionsEndpoint, location.origin);
      url.searchParams.set('site_id', siteId);
      const response = await fetch(url, {headers:{Accept:'application/json'}, credentials:'same-origin', cache:'no-store'});
      const body = await response.json().catch(() => ({}));
      if (!response.ok || !body.ok || Number(body.data?.site_id) !== Number(siteId) || !Array.isArray(body.data?.positions)) {
        throw new Error(body.reason || 'Daftar Position Project tidak dapat dimuat.');
      }
      projectPositionOptions = body.data.positions.filter(position => Number.isInteger(Number(position.id)) && Number(position.id) > 0 && String(position.name || '').trim());
      projectPositionsLoaded = true;
      [...root.querySelectorAll('template')]
        .flatMap(template => [...template.content.querySelectorAll('select[data-project-rate-position]')])
        .forEach(select => {
        const placeholder = new Option(projectPositionOptions.length ? 'Pilih Jabatan' : 'Belum ada Jabatan aktif di Project', '');
        select.replaceChildren(placeholder, ...projectPositionOptions.map(position => new Option(position.name, String(position.id))));
        select.disabled = projectPositionOptions.length === 0;
      });
      if (positionOptionsBadge) {
        positionOptionsBadge.textContent = `${projectPositionOptions.length} jabatan aktif`;
        positionOptionsBadge.dataset.state = projectPositionOptions.length ? 'info' : 'empty';
        positionOptionsBadge.hidden = false;
      }
      return true;
    } catch (error) {
      projectPositionOptions = [];
      if (positionOptionsBadge) {
        positionOptionsBadge.textContent = 'Jabatan gagal dimuat';
        positionOptionsBadge.dataset.state = 'error';
        positionOptionsBadge.hidden = false;
      }
      if (positionReloadButton) positionReloadButton.hidden = false;
      return false;
    }
  }



  const markDirty = () => {

    const statusEl = document.getElementById('payrollProfileSaveStatus');

    if (statusEl) {

      statusEl.textContent = 'Belum tersimpan';

      statusEl.dataset.state = 'dirty';

    }

  };



  function makeComponentRow(cfg, saved = null) {

    const cardEl = root.querySelector('#' + cfg.cardId);

    const rowsEl = cardEl?.querySelector('#' + cfg.rowsId);

    if (!rowsEl) return null;

    const tpl = (cfg.templateId && root.querySelector('#' + cfg.templateId)) || genericTemplate;

    if (!tpl) return null;



    const row = tpl.content.firstElementChild.cloneNode(true);
    row.dataset.projectRateRow = 'true';

    row.dataset.dirty = 'false';

    row.dataset.componentCode = cfg.code;

    row.dataset.revisionId = saved?.revision_id || '';

    row.dataset.stateRevision = saved?.state_revision || '';



    const position = row.querySelector('[data-project-rate-position], [data-project-fix-ot-position]');

    const valInput = row.querySelector('[data-project-rate-base], [data-project-fix-ot-value], [data-project-rate-value]');

    if (valInput) {

      valInput.placeholder = cfg.label;

    }



    const remove = row.querySelector('[data-project-rate-remove], [data-project-fix-ot-remove]');

    const addBtn = row.querySelector('[data-project-rate-add], [data-project-fix-ot-add]');



    if (saved) {

      if (position) {

        const savedPositionId = String(saved.position_id);

        if (![...position.options].some(option => option.value === savedPositionId)) {
          const savedLabel = saved.position_name
            ? `${saved.position_name} (tidak digunakan pada Project aktif)`
            : `Jabatan tersimpan ${savedPositionId} (tidak digunakan pada Project aktif)`;
          position.add(new Option(savedLabel, savedPositionId));
        }

        position.value = savedPositionId;

        position.disabled = true;

      }

      const line = saved.lines?.find(l => l.code === cfg.code);

      if (line && valInput) valInput.value = line.value;

    }

    if (position && !saved) position.disabled = !projectPositionsLoaded || projectPositionOptions.length === 0;



    row.addEventListener('input', () => { row.dataset.dirty = 'true'; markDirty(); });

    row.addEventListener('change', () => { row.dataset.dirty = 'true'; markDirty(); });



    if (remove) {

      remove.addEventListener('click', () => {

        if (rowsEl.children.length > 1) {

          row.remove();

        } else {

          if (position) { position.value = ''; position.disabled = false; }

          if (valInput) valInput.value = '';

          row.dataset.dirty = 'false';

          row.dataset.revisionId = '';

        }

        markDirty();

      });

    }

    if (addBtn) {
      addBtn.addEventListener('click', () => {
        const newRow = makeComponentRow(cfg);
        if (newRow) {
          newRow.dataset.dirty = 'true';
          markDirty();
        }
      });
    }



    rowsEl.append(row);

    return row;

  }



  async function load() {

    const period = periodInput ? periodInput.value : '';

    root.dataset.projectCompCanSave = 'false';

    window.dispatchEvent(new Event('payroll-compensation-state-change'));

    const current = ++generation;

    controller?.abort();

    contract = null;



    COMPONENTS.forEach(cfg => {

      const cardEl = root.querySelector('#' + cfg.cardId);

      const rowsEl = cardEl?.querySelector('#' + cfg.rowsId);

      rowsEl?.replaceChildren();

    });



    if (!siteId || !/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) {

      const status = root.querySelector('#pdProjectRatesStatus');

      if (status) status.textContent = 'Pilih Project dan periode untuk memuat Compensation.';

      COMPONENTS.forEach(cfg => makeComponentRow(cfg));

      return;

    }

    await projectPositionOptionsPromise;

    if (current !== generation) return;



    controller = new AbortController();

    try {

      const url = new URL(card.dataset.projectRatesEndpoint, location.origin);

      url.searchParams.set('site_id', siteId);

      url.searchParams.set('period', period);

      const response = await fetch(url, {

        headers: { Accept: 'application/json' },

        credentials: 'same-origin',

        cache: 'no-store',

        signal: controller.signal

      });

      const body = await response.json().catch(() => ({}));

      if (current !== generation) return;



      if (response.ok && body.ok) {

        contract = body.data || {};

        const canSave = Boolean(contract.available && contract.can_save);

        root.dataset.projectCompCanSave = String(canSave);

        const status = root.querySelector('#pdProjectRatesStatus');

        if (status) {
          status.textContent = !contract.available ? 'Compensation belum aktif untuk akun ini.'
            : canSave ? 'Tarif Project disimpan sebagai Compensation DRAFT.'
            : 'Scope ini hanya dapat melihat Compensation.';
          status.dataset.state = canSave ? 'info' : 'warning';
        }

        window.dispatchEvent(new Event('payroll-compensation-state-change'));

        loadedPeriod = period;

        if (periodLabel) periodLabel.textContent = `Berlaku ${contract.effective_from || ''} — ${contract.effective_to || ''}`;



        const rates = contract.rates || [];

        COMPONENTS.forEach(cfg => {

          const matchedRates = new Map();

          rates.forEach(rate => {

            const key = String(rate.position_id);

            const hasLine = (rate.lines || []).some(l => l.code === cfg.code && Number(l.value) > 0);

            if (hasLine && !matchedRates.has(key)) matchedRates.set(key, rate);

          });



          if (matchedRates.size > 0) {

            matchedRates.forEach(rate => makeComponentRow(cfg, rate));

          } else {

            makeComponentRow(cfg);

          }

        });

      }

    } catch (e) {

      const status = root.querySelector('#pdProjectRatesStatus');

      if (status) { status.textContent = 'Compensation tidak dapat dimuat. Coba ganti periode atau muat ulang halaman.'; status.dataset.state = 'error'; }

      root.dataset.projectCompCanSave = 'false';

      window.dispatchEvent(new Event('payroll-compensation-state-change'));

    } finally {

      if (current === generation) {

        COMPONENTS.forEach(cfg => {

          const cardEl = root.querySelector('#' + cfg.cardId);

          const rowsEl = cardEl?.querySelector('#' + cfg.rowsId);

          if (!rowsEl || rowsEl.children.length === 0) makeComponentRow(cfg);

        });

      }

    }

  }



  async function saveAllRates() {

    if (saving) return { savedCount: 0 };

    if (!contract?.available || !contract.can_save) throw new Error('Compensation belum tersedia atau izin simpan tidak ada.');



    // Validate each component's rows

    const filledByComponent = [];

    for (const cfg of COMPONENTS) {

      const cardEl = root.querySelector('#' + cfg.cardId);

      const rowsEl = cardEl?.querySelector('#' + cfg.rowsId);

      const rowList = rowsEl ? [...rowsEl.children] : [];



      const filled = rowList.filter(r => {

        const pos = r.querySelector('[data-project-rate-position], [data-project-fix-ot-position]')?.value;

        const val = r.querySelector('[data-project-rate-base], [data-project-fix-ot-value], [data-project-rate-value]')?.value;

        const isDirty = r.dataset.dirty === 'true';

        return Boolean(pos || (isDirty && val));

      });



      const seen = new Set();

      for (const r of filled) {

        const posSelect = r.querySelector('[data-project-rate-position], [data-project-fix-ot-position]');

        const posVal = posSelect?.value;

        const valInput = r.querySelector('[data-project-rate-base], [data-project-fix-ot-value], [data-project-rate-value]');

        const val = valInput?.value;



        if (!posVal) {

          posSelect?.focus();

          throw new Error(`Pilih Jabatan pada baris ${cfg.label}.`);

        }

        if (seen.has(posVal)) {

          posSelect?.focus();

          throw new Error(`Jabatan "${posSelect.selectedOptions[0]?.text || posVal}" dipilih lebih dari satu kali pada ${cfg.label}.`);

        }

        seen.add(posVal);



        if (!val || Number(val) <= 0) {

          valInput?.focus();

          throw new Error(`Isi nominal ${cfg.label} untuk jabatan "${posSelect.selectedOptions[0]?.text || posVal}".`);

        }

      }



      filledByComponent.push({ cfg, filled });

    }



    const totalFilled = filledByComponent.reduce((acc, c) => acc + c.filled.length, 0);

    if (totalFilled === 0) {

      return { savedCount: 0 };

    }



    // Group lines by position_id

    const positionMap = new Map();



    filledByComponent.forEach(({ cfg, filled }) => {

      filled.forEach(r => {

        const posSelect = r.querySelector('[data-project-rate-position], [data-project-fix-ot-position]');

        const posId = posSelect.value;

        const posName = posSelect.selectedOptions[0]?.text || 'Jabatan';

        const valInput = r.querySelector('[data-project-rate-base], [data-project-fix-ot-value], [data-project-rate-value]');

        const val = valInput.value;



        if (!positionMap.has(posId)) {

          positionMap.set(posId, {

            position_id: Number(posId),

            position_name: posName,

            lines: [],

            rows: [],

            revision_id: r.dataset.revisionId,

            state_revision: r.dataset.stateRevision

          });

        }

        const item = positionMap.get(posId);

        item.lines.push({

          component_code: cfg.code,

          value_decimal: val,

          currency: 'IDR',

          unit: cfg.unit || 'MONTHLY'

        });

        item.rows.push(r);

        if (r.dataset.revisionId) {

          item.revision_id = r.dataset.revisionId;

          item.state_revision = r.dataset.stateRevision;

        }

      });

    });



    const effFrom = contract?.effective_from || (periodInput?.value ? `${periodInput.value}-01` : '2026-01-01');

    const effTo = contract?.effective_to || (periodInput?.value ? `${periodInput.value}-28` : '2026-12-31');



    saving = true;

    let savedCount = 0;



    try {

      for (const [posId, data] of positionMap.entries()) {

        if (!data.lines.length) continue;
        const needsSave = data.rows.some(r => r.dataset.dirty === 'true' || !r.dataset.revisionId);
        if (!needsSave) continue;



        const replacement = {

          record_type: 'SITE_POSITION_RATE',

          site_id: Number(siteId),

          position_id: data.position_id,

          employee_id: null,

          effective_from: effFrom,

          effective_to: effTo,

          policy_version: 'PROJECT_SETUP_DRAFT_V1',

          reason: `Default komponen gaji ${data.position_name}`,

          source_references: [{ kind: 'MANUAL_PROJECT_SETUP', site_id: Number(siteId), period: contract?.period || periodInput?.value || '' }],

          lines: data.lines

        };



        const oldId = data.revision_id;

        const endpoint = oldId ? `/api/payroll/compensation/${encodeURIComponent(oldId)}/revise` : '/api/payroll/compensation';

        const payload = oldId ? { expected_domain_revision: Number(data.state_revision), replacement } : replacement;

        const key = `project-rate:${crypto.randomUUID()}`;



        const response = await fetch(endpoint, {

          method: 'POST',

          credentials: 'same-origin',

          headers: {

            'Content-Type': 'application/json',

            Accept: 'application/json',

            'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content || '',

            'Idempotency-Key': key

          },

          body: JSON.stringify(payload)

        });

        const body = await response.json().catch(() => ({}));

        if (!response.ok || !body.ok) throw new Error(body.reason || `Gagal menyimpan komponen gaji untuk ${data.position_name}.`);



        data.rows.forEach(r => {

          r.dataset.revisionId = String(body.data.revision_id);

          r.dataset.stateRevision = String(body.data.state_revision);

          r.dataset.dirty = 'false';

          const posSelect = r.querySelector('[data-project-rate-position], [data-project-fix-ot-position]');

          if (posSelect) posSelect.disabled = true;

        });



        savedCount++;

      }

    } finally {

      saving = false;

    }



    return { savedCount };

  }



  window.saveAllProjectRates = saveAllRates;

  positionReloadButton?.addEventListener('click', async () => {
    projectPositionOptionsPromise = loadProjectPositionOptions();
    await projectPositionOptionsPromise;
    loadedPeriod = '';
    load();
  });



  // Scope & Binder event listeners

  window.addEventListener('payroll-policy-scope-change', event => {
    const hasDirty = root.querySelector('#payrollSetupCard [data-dirty="true"]');
    if (hasDirty && !window.confirm('Perubahan rate belum disimpan. Ganti scope dan buang perubahan?')) {
      event.preventDefault();
      return;
    }
    if (event.detail?.scope === 'project') setTimeout(load, 0);
  }, true);



  window.addEventListener('payroll-policy-binder-change', event => {

    if (event.detail?.binder === 'policy') setTimeout(load, 0);

  }, true);



  window.addEventListener('payroll-context-period-change', event => {

    if (event.detail?.period === loadedPeriod) return;

    setTimeout(load, 0);

  }, true);



  projectPositionOptionsPromise = loadProjectPositionOptions();

  load();

})();

