(() => {
  'use strict';
  const root = document.getElementById('pdBpjsSetup');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = '1';
  const fields = [...root.querySelectorAll('[data-bpjs-field]')];
  const rupiah = value => new Intl.NumberFormat('id-ID', {style:'currency', currency:'IDR', maximumFractionDigits:2}).format(Number(value));
  const percent = value => `${new Intl.NumberFormat('id-ID', {maximumFractionDigits:2}).format(Number(value))}%`;
  let snapshot = null;
  let employeeScope = false;
  let canSave = false;
  let currentTarget = null;
  const node = (tag, text) => { const el = document.createElement(tag); if (text != null) el.textContent = text; return el; };
  const statuses = () => Object.fromEntries([...root.querySelectorAll('[data-bpjs-participation]')].map(el => [el.dataset.bpjsParticipation, el.value]));

  const regionInput = root.querySelector('#pdBpjsRegion');
  const regionPick = root.querySelector('#pdBpjsRegionPick');
  const regionToggleBtn = root.querySelector('#pdBpjsRegionToggleMode');
  const minimumInput = root.querySelector('#pdBpjsMinimum');
  const minimumRefInput = root.querySelector('#pdBpjsMinimumRef');
  const riskSelect = root.querySelector('#pdBpjsRisk');
  let provincialMinimumWages = [];

  const JKK_RATES = {
    VERY_LOW: 0.24,
    LOW: 0.54,
    MEDIUM: 0.89,
    HIGH: 1.27,
    VERY_HIGH: 1.74
  };

  function updateRegionVisibility() {
    if (!regionInput || !regionPick) return;
    // Keep exactly ONE control visible at a time in the field cell.
    // Default mode is the direct input with placeholder "Ketik manual / wilayah khusus..."
    if (regionPick.style.display !== 'none') {
      regionInput.style.display = 'none';
      if (regionToggleBtn) regionToggleBtn.textContent = 'Ketik Manual ✎';
    } else {
      regionInput.style.display = 'block';
      regionInput.hidden = false;
      if (regionToggleBtn) regionToggleBtn.textContent = 'Pilih dari Preset';
    }
  }

  if (regionToggleBtn) {
    regionToggleBtn.addEventListener('click', () => {
      if (regionPick.style.display === 'none') {
        regionPick.style.display = 'block';
        regionInput.style.display = 'none';
        regionToggleBtn.textContent = 'Ketik Manual ✎';
        regionPick.focus();
      } else {
        regionPick.style.display = 'none';
        regionInput.style.display = 'block';
        regionInput.hidden = false;
        regionToggleBtn.textContent = 'Pilih dari Preset';
        regionInput.focus();
      }
    });
  }

  function updateJkkRateInTable() {
    const jkkRow = root.querySelector('tr[data-bpjs-program="JKK"]');
    if (!jkkRow || !jkkRow.children[1]) return;
    const rVal = riskSelect ? riskSelect.value : 'UNRESOLVED';
    const rate = JKK_RATES[rVal];
    jkkRow.children[1].textContent = rate != null ? percent(rate) : 'Pilih kelas risiko';
  }

  function populateRegionOptions(provinces) {
    if (!regionPick || !Array.isArray(provinces) || !provinces.length) return;
    provincialMinimumWages = provinces;
    regionPick.replaceChildren();
    const defaultOpt = node('option', 'Pilih wilayah provinsi (UMP 2026)...');
    defaultOpt.value = '';
    regionPick.append(defaultOpt);
    provinces.forEach(p => {
      const opt = node('option', `${p.name} · UMP ${rupiah(p.ump)}`);
      opt.value = p.code;
      regionPick.append(opt);
    });
    const manualOpt = node('option', 'Ketik manual / wilayah khusus...');
    manualOpt.value = 'MANUAL';
    regionPick.append(manualOpt);
  }

  if (regionPick) {
    regionPick.addEventListener('change', () => {
      const code = regionPick.value;
      if (!code || code === 'MANUAL') {
        if (regionInput) {
          regionPick.style.display = 'none';
          regionInput.style.display = 'block';
          regionInput.hidden = false;
          if (regionToggleBtn) regionToggleBtn.textContent = 'Pilih dari Preset';
          regionInput.focus();
        }
        changed();
        return;
      }
      const item = provincialMinimumWages.find(p => p.code === code);
      if (item) {
        if (regionInput) {
          regionInput.value = item.name;
          regionPick.style.display = 'none';
          regionInput.style.display = 'block';
          regionInput.hidden = false;
          if (regionToggleBtn) regionToggleBtn.textContent = 'Pilih dari Preset';
        }
        if (minimumInput) minimumInput.value = item.ump;
        if (minimumRefInput) minimumRefInput.value = item.reference;
        changed();
      }
    });
  }

  if (regionInput) {
    regionInput.addEventListener('input', () => {
      const current = regionInput.value.trim().toUpperCase();
      const matched = provincialMinimumWages.find(p => p.name === current);
      if (regionPick) {
        if (matched) regionPick.value = matched.code;
        else if (current) regionPick.value = 'MANUAL';
        else regionPick.value = '';
        updateRegionVisibility();
      }
    });
  }
  if (riskSelect) {
    riskSelect.addEventListener('change', () => {
      updateJkkRateInTable();
      changed();
    });
  }
  function conditionalFields() {
    const states = statuses();
    const inactive = Object.values(states).includes('INACTIVE');
    const healthInactive = employeeScope && states.HEALTH === 'INACTIVE';
    const tkInactive = employeeScope && ['JKK','JKM','JHT','JP'].every(key=>states[key]==='INACTIVE');
    const extra = Number(root.querySelector('#pdBpjsFamily').value) > 0;
    root.querySelector('#pdBpjsInactiveRow').hidden = !employeeScope || !inactive;
    root.querySelector('#pdBpjsInactiveReason').required = employeeScope && inactive;
    root.querySelector('#pdBpjsFamilyConsent').required = employeeScope && extra;
    root.querySelector('#pdBpjsFamilyConsent').placeholder=extra?'Wajib · rujukan surat kuasa pemotongan':'Optional · wajib jika ada keluarga tambahan';
    root.querySelector('#pdBpjsHealthWage').placeholder=healthInactive?'Optional · Kesehatan tidak dihitung':'Wajib jika Kesehatan aktif';
    root.querySelector('#pdBpjsTkWage').placeholder=tkInactive?'Optional · seluruh program TK tidak dihitung':'Wajib jika ada program TK aktif';
    root.querySelector('#pdBpjsRegion').placeholder=healthInactive?'Optional · Kesehatan tidak dihitung':'Kabupaten/kota atau provinsi';
    root.querySelector('#pdBpjsMinimum').placeholder=healthInactive?'Optional · Kesehatan tidak dihitung':'Sesuai keputusan wilayah';
    root.querySelector('#pdBpjsMinimumRef').placeholder=healthInactive?'Optional · Kesehatan tidak dihitung':'Nomor keputusan gubernur / rujukan resmi';
    root.querySelector('#pdBpjsNpp').placeholder=tkInactive?'Optional · seluruh program TK tidak dihitung':'Nomor pendaftaran perusahaan';
    root.querySelector('#pdBpjsRisk option[value="UNRESOLVED"]').textContent=employeeScope && states.JKK==='INACTIVE'?'Optional · JKK tidak dihitung':'Pilih sesuai pendaftaran BPJS';
  }
  function changed() {
    root.querySelector('#pdBpjsUnsaved').hidden = false;
    root.querySelector('#pdBpjsState').textContent = 'Belum disimpan';
    root.querySelector('#pdBpjsResult').replaceChildren();
    updateJkkRateInTable();
    updateRegionVisibility();
    conditionalFields();
  }
  root.addEventListener('input', changed);
  root.addEventListener('change', changed);
  window.PayrollBpjsSetup = {
    render(data, target) {
      snapshot = data.bpjs;
      canSave = data.can_save;
      employeeScope = target.scope === 'employee';
      currentTarget = target;
      const isBulk = employeeScope && target.mode === 'bulk';
      root.querySelector('#pdBpjsEmployeeFields').hidden = !employeeScope;
      root.querySelector('[data-bpjs-employee-column]').hidden = !employeeScope;
      root.querySelector('#pdBpjsScopeHint').textContent = isBulk
        ? 'Pengaturan massal untuk beberapa Employee sekaligus. Nilai upah yang dilaporkan akan diterapkan untuk seluruh Employee yang dipilih.'
        : (employeeScope
          ? 'Pengaturan untuk Employee dan periode terpilih. Nilai awal mengikuti Project; setelah disimpan, pengaturan berlaku khusus untuk Employee ini.'
          : 'Project menyediakan default wilayah, upah minimum dan kelas risiko. Kepesertaan serta upah BPJS ditetapkan pada scope Employee.');
      fields.forEach(el => { el.value = snapshot.policy[el.dataset.bpjsField]; el.disabled = !data.can_save; });

      const familyInput = root.querySelector('#pdBpjsFamily');
      const familyConsentInput = root.querySelector('#pdBpjsFamilyConsent');
      const familyHint = root.querySelector('#pdBpjsFamilyHint');
      const familyConsentHint = root.querySelector('#pdBpjsFamilyConsentHint');
      const personalMsg = 'Nilai ditampilkan atau diinput pilih Employee personal';

      if (isBulk) {
        if (familyInput) {
          familyInput.disabled = true;
          familyInput.value = '';
          familyInput.classList.add('pd-input-personal-disabled');
          familyInput.dataset.originalPlaceholder = familyInput.dataset.originalPlaceholder || familyInput.placeholder;
          familyInput.placeholder = personalMsg;
        }
        if (familyConsentInput) {
          familyConsentInput.disabled = true;
          familyConsentInput.value = '';
          familyConsentInput.classList.add('pd-input-personal-disabled');
          familyConsentInput.dataset.originalPlaceholder = familyConsentInput.dataset.originalPlaceholder || familyConsentInput.placeholder;
          familyConsentInput.placeholder = personalMsg;
        }
        if (familyHint) {
          familyHint.dataset.originalText = familyHint.dataset.originalText || familyHint.textContent;
          familyHint.textContent = personalMsg;
          familyHint.classList.add('pd-personal-hint-active');
        }
        if (familyConsentHint) {
          familyConsentHint.dataset.originalText = familyConsentHint.dataset.originalText || familyConsentHint.textContent;
          familyConsentHint.textContent = personalMsg;
          familyConsentHint.classList.add('pd-personal-hint-active');
          familyConsentHint.hidden = false;
        }
      } else {
        if (familyInput) {
          familyInput.classList.remove('pd-input-personal-disabled');
          if (familyInput.dataset.originalPlaceholder !== undefined) {
            familyInput.placeholder = familyInput.dataset.originalPlaceholder;
          }
        }
        if (familyConsentInput) {
          familyConsentInput.classList.remove('pd-input-personal-disabled');
          if (familyConsentInput.dataset.originalPlaceholder !== undefined) {
            familyConsentInput.placeholder = familyConsentInput.dataset.originalPlaceholder;
          }
        }
        if (familyHint && familyHint.dataset.originalText) {
          familyHint.textContent = familyHint.dataset.originalText;
          familyHint.classList.remove('pd-personal-hint-active');
        }
        if (familyConsentHint && familyConsentHint.dataset.originalText) {
          familyConsentHint.textContent = familyConsentHint.dataset.originalText;
          familyConsentHint.classList.remove('pd-personal-hint-active');
          familyConsentHint.hidden = true;
        }
      }

      const provinces = snapshot.provincial_minimum_wages || [];
      const syncPicker = () => {
        const cur = (snapshot.policy.minimum_wage_region || regionInput?.value || '').trim().toUpperCase();
        const matched = provincialMinimumWages.find(p => p.name === cur);
        if (regionPick) {
          if (matched) regionPick.value = matched.code;
          else if (cur) regionPick.value = 'MANUAL';
          else regionPick.value = '';
          regionPick.disabled = !data.can_save;
          regionPick.style.display = 'none';
          regionInput.style.display = 'block';
          regionInput.hidden = false;
          updateRegionVisibility();
        }
      };
      if (provinces.length) {
        populateRegionOptions(provinces);
        syncPicker();
      } else if (!provincialMinimumWages.length) {
        fetch('/api/payroll/reference/minimum-wages')
          .then(res => res.json())
          .then(resp => {
            if (resp && resp.data) {
              populateRegionOptions(resp.data);
              syncPicker();
            }
          })
          .catch(() => {});
      } else {
        syncPicker();
      }
      const membership = snapshot.membership || {};
      const membershipEl = root.querySelector('#pdBpjsMembership');
      const link = root.querySelector('#pdBpjsFinanceLink');
      if (isBulk) {
        membershipEl.textContent = 'Mode Bulk: Upah dan kepesertaan yang diatur di bawah ini akan diterapkan sekaligus ke semua Employee yang dipilih.';
        link.hidden = true;
      } else {
        membershipEl.textContent = `Kesehatan: ${membership.bpjs_health_number || 'nomor belum tersedia'} · ${membership.bpjs_health_status || 'status belum tersedia'} | Ketenagakerjaan: ${membership.bpjs_employment_number || 'nomor belum tersedia'} · ${membership.bpjs_employment_status || 'status belum tersedia'}`;
        link.hidden = false;
        if (data.employee_finance_url) link.href = data.employee_finance_url;
        else link.removeAttribute('href');
      }
      const body = root.querySelector('#pdBpjsRules'); body.replaceChildren();
      snapshot.programs.forEach(rule => {
        const row = node('tr'); row.dataset.bpjsProgram = rule.program;
        const isJkk = rule.program === 'JKK';
        const curRisk = riskSelect?.value || snapshot.policy?.jkk_risk;
        const effEmployerRate = (isJkk && JKK_RATES[curRisk] != null) ? JKK_RATES[curRisk] : rule.employer_rate;
        row.append(node('td', rule.label), node('td', effEmployerRate ? percent(effEmployerRate) : 'Pilih kelas risiko'),
          node('td', percent(rule.employee_rate)), node('td', rule.cap ? `${rule.floor ? 'UMP/UMK s.d. ' : 'Maks. '}${rupiah(rule.cap)}` : 'Tanpa plafon'));
        if (employeeScope) {
          const select = node('select'); select.className = 'input';
          select.dataset.bpjsParticipation = rule.program; select.setAttribute('aria-label', `Kepesertaan ${rule.label}`);
          [['UNRESOLVED','Belum diverifikasi'],['ACTIVE','Aktif'],['INACTIVE','Tidak dihitung · beralasan']].forEach(([value,label]) => {
            const option = node('option',label); option.value = value; select.append(option);
          });
          select.value = snapshot.policy.participation[rule.program]; select.disabled = !data.can_save;
          const cell = node('td'); cell.append(select); row.append(cell);
        }
        body.append(row);
      });
      const result = root.querySelector('#pdBpjsResult'); result.replaceChildren();
      root.querySelector('#pdBpjsState').textContent = snapshot.ready ? (employeeScope ? 'Siap dihitung' : 'Default Project tersimpan') : 'Perlu dilengkapi';
      if (snapshot.pending.length) {
        const list = node('ul'); snapshot.pending.forEach(text => list.append(node('li', text))); result.append(list);
      }
      if (snapshot.calculation) {
        const calc = snapshot.calculation;
        const total = node('div'); total.className = 'bpjs-total';
        total.append(node('strong',`Potongan Employee: ${rupiah(calc.employee_total)}`), node('strong',`Beban perusahaan: ${rupiah(calc.company_total)}`));
        const wrap = node('div'); wrap.className = 'project-table-wrap bpjs-setup__table';
        wrap.tabIndex = 0; wrap.setAttribute('aria-label', 'Rincian hitung BPJS per program');
        const table = node('table'); const head = node('thead'); const title = node('tr');
        ['Program','Dasar upah','Employee','Perusahaan'].forEach(text => title.append(node('th',text))); head.append(title); table.append(head);
        const values = node('tbody'); calc.programs.forEach(item => {
          const row = node('tr'); row.append(node('td',item.label),node('td',rupiah(item.base)),node('td',rupiah(item.employee_amount)),node('td',rupiah(item.employer_amount))); values.append(row);
        }); table.append(values); wrap.append(table);
        result.append(total,wrap,node('p',`Hasil dari setup tersimpan untuk bulan iuran ${snapshot.period}. Generate memakai versi ini dan memeriksa kembali status Employee Finance.`));
      }
      const references = root.querySelector('#pdBpjsReferences'); references.replaceChildren();
      snapshot.references.forEach(ref => { const item = node('li'); const link = node('a',ref.title); link.href = ref.url; link.target = '_blank'; link.rel = 'noopener'; item.append(link); references.append(item); });
      root.querySelector('#pdBpjsUnsaved').hidden = true;
      updateRegionVisibility();
      updateJkkRateInTable();
      conditionalFields();
    },
    read() {
      if (!snapshot.programs.length) return undefined;
      const res = {...snapshot.policy,
        ...Object.fromEntries(fields.map(el => [el.dataset.bpjsField, el.value.trim()])),
        participation: employeeScope ? statuses() : snapshot.policy.participation};
      if (employeeScope && currentTarget?.mode === 'bulk') {
        res.health_extra_dependents = 0;
        res.health_family_consent = '';
      }
      return res;
    },
    setBusy(busy) {
      root.querySelectorAll('input, select').forEach(el => {
        if (currentTarget?.mode === 'bulk' && (el.id === 'pdBpjsFamily' || el.id === 'pdBpjsFamilyConsent')) {
          el.disabled = true;
        } else {
          el.disabled = busy || !canSave;
        }
      });
    }
  };
})();
