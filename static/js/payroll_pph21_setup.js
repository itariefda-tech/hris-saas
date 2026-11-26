(() => {
  'use strict';
  const root = document.getElementById('pdPph21Setup');
  if (!root || root.dataset.initialized) return;
  root.dataset.initialized = '1';
  const node = (tag,text) => { const el=document.createElement(tag); if (text!=null) el.textContent=text; return el; };
  const amounts = {
    monthly: {noncash_taxable:'Natura/premi kena pajak lain · bukan tunai',cash_exempt:'Bagian earning tunai Payroll yang dikecualikan · wajib dasar hukum',pension_extra:'Iuran pensiun memenuhi syarat selain JHT/JP otomatis',religious_donation:'Zakat/sumbangan wajib melalui pemberi kerja',same_month_gross:'Bruto pembayaran sebelumnya dalam masa yang sama',same_month_tax:'PPh21 sudah dipotong dalam masa yang sama',same_month_pension:'Iuran pensiun/JHT/JP pembayaran sebelumnya dalam masa yang sama',same_month_donation:'Zakat pembayaran sebelumnya dalam masa yang sama'},
    annual: {ytd_gross:'Bruto kumulatif sebelum masa ini · termasuk tunjangan pajak/premi/natura',ytd_pension:'Iuran pensiun/JHT/JP kumulatif sebelum masa ini',ytd_donation:'Zakat wajib melalui pemberi kerja kumulatif sebelum masa ini',ytd_tax:'PPh21 telah dipotong sebelum masa ini · tanpa DTP'}
  };
  const PERSONAL_CUMULATIVE_KEYS = new Set([
    'same_month_gross', 'same_month_tax', 'same_month_pension', 'same_month_donation',
    'ytd_gross', 'ytd_pension', 'ytd_donation', 'ytd_tax',
  ]);
  const PERSONAL_PPH21_MSG = 'Pilih tepat 1 Employee untuk melihat atau menginput field ini';

  Object.entries(amounts).forEach(([group,items]) => {
    const grid=root.querySelector(group==='monthly'?'#pdTaxMonthlyAmounts':'#pdTaxAnnualAmounts');
    Object.entries(items).forEach(([key,text]) => {
      const row=node('div');row.className='form-row';
      if (PERSONAL_CUMULATIVE_KEYS.has(key)) row.dataset.personalField = 'true';
      const label=node('label',`${text} (Rp)`);label.className='label';label.htmlFor=`pdTax_${key}`;
      const input=node('input');Object.assign(input,{id:`pdTax_${key}`,type:'number',min:'0',max:'1000000000000000',step:'0.01',value:'0',className:'input',placeholder:'Optional · kosong = Rp0 (nihil)'});input.dataset.pphField=key;
      row.append(label,input);grid.append(row);
    });
  });
  const fields=[...root.querySelectorAll('[data-pph-field]')];
  let view=null, employee=false, canSave=false, companyOption=null, projectName='', currentTarget=null;
  const rupiah = n => new Intl.NumberFormat('id-ID',{maximumFractionDigits:2}).format(Number(n));
  const normalizePtkpCode = code => {
    if (!code) return '';
    const raw = String(code).trim().toUpperCase();
    if (/^K[\/-]?I[\/-]?(\d)$/i.test(raw)) {
      return 'KI' + raw.match(/^K[\/-]?I[\/-]?(\d)$/i)[1];
    }
    return raw.replace(/[^A-Z0-9]/g, '');
  };
  const category = code => {
    const clean = normalizePtkpCode(code);
    return clean === 'KI0' || clean === 'KI1' || clean === 'KI2' || clean === 'KI3' ? 'C'
      : ['TK0','TK1','K0'].includes(clean) ? 'A'
      : ['TK2','TK3','K1','K2'].includes(clean) ? 'B'
      : clean === 'K3' ? 'C' : '';
  };

  async function fetchEmployeePtkp(employeeId) {
    if (!employeeId) return null;
    try {
      const res = await fetch(`/dashboard/admin/employees/${encodeURIComponent(employeeId)}/ptkp-history`);
      if (!res.ok) return null;
      return await res.json();
    } catch (e) {
      console.warn('Gagal fetch PTKP history:', e);
      return null;
    }
  }

  async function syncPtkpFromApi(force) {
    if (!currentTarget || currentTarget.scope !== 'employee' || !currentTarget.employeeId) return;
    const ptkpInput = root.querySelector('#pdTaxPtkp');
    if (!ptkpInput) return;
    if (!force && ptkpInput.value && ptkpInput.value.trim() !== '') return;

    const data = await fetchEmployeePtkp(currentTarget.employeeId);
    if (!data) return;

    const activeRaw = data.active_status || data.ptkp_status || data.current?.ptkp_status || (data.employee && data.employee.recommended_ptkp) || '';
    const cleanCode = normalizePtkpCode(activeRaw);
    if (!cleanCode) return;

    if (view) {
      if (!view.finance) view.finance = {};
      view.finance.ptkp_status = cleanCode;
      if (view.policy) view.policy.ptkp = cleanCode;
    }

    const fText = root.querySelector('#pdTaxFinance');
    if (fText) {
      const taxNum = (view && view.finance && view.finance.tax_number) || (data.employee && data.employee.tax_number) || 'belum tersedia';
      fText.textContent = `Identitas pajak: ${taxNum} · PTKP Finance: ${activeRaw || cleanCode}`;
    }

    ptkpInput.value = cleanCode;
    conditions();
    if (force && canSave) {
      changed();
    }
  }

  // Employer toggle (dropdown: COMPANY=company profile, MANUAL=project)
  const employer = root.querySelector('#pdTaxEmployer');
  const employerSource = root.querySelector('#pdTaxEmployerSource');
  const companyOptionEl = root.querySelector('#pdTaxSourceCompanyOpt');
  const manualOptionEl = root.querySelector('#pdTaxSourceManualOpt');

  function applyEmployerToggle() {
    if (!employerSource) return;
    const isCompany = employerSource.value === 'COMPANY';
    if (isCompany && companyOption) {
      employer.value = companyOption.reference;
      employer.readOnly = true;
    } else if (!isCompany) {
      if (employer.value === (companyOption && companyOption.reference)) employer.value = projectName || '';
      employer.readOnly = false;
    }
  }

  if (employerSource) employerSource.addEventListener('change', () => { applyEmployerToggle(); changed(); });

  function conditions() {
    const regular=root.querySelector('#pdTaxClass').value==='REGULAR_EMPLOYEE';
    const daily=root.querySelector('#pdTaxClass').value==='NONPERMANENT_DAILY';
    const partial=root.querySelector('#pdTaxSubject').value==='RESIDENT_PART_YEAR';
    const final=regular && (root.querySelector('#pdPolicyTaxPeriod').value.endsWith('-12') || root.querySelector('#pdTaxFinal').value!=='NONE');
    root.querySelector('#pdTaxDailyRow').hidden=!daily;
    root.querySelector('#pdTaxSubjectMonthsRow').hidden=!partial;
    root.querySelector('#pdTaxPtkp').placeholder=daily?'Optional · tidak dipakai untuk harian':'Ambil PTKP dari Employee Finance';
    root.querySelector('#pdTaxStart').placeholder=regular?'Wajib · bulan 1–12':'Optional · khusus pegawai tetap pajak';
    root.querySelector('#pdTaxEmploymentMonths').placeholder=final?'Wajib · jumlah bulan bekerja':'Optional · wajib pada masa terakhir pegawai tetap';
    root.querySelector('#pdTaxSubjectMonths').placeholder=final && partial?'Wajib · jumlah bulan subjektif':'Optional · untuk masa terakhir subjek sebagian tahun';
    root.querySelector('#pdTaxYtdRef').placeholder=final?'Wajib · rekap saldo termasuk konfirmasi nihil':'Optional · wajib pada masa terakhir pegawai tetap';
    const c=category(root.querySelector('#pdTaxPtkp').value);
    root.querySelector('#pdTaxCategory').textContent=c?`Kategori TER ${c}`:'PTKP belum tersedia';
  }
  function changed() { root.querySelector('#pdPph21Unsaved').hidden=false;root.querySelector('#pdPph21State').textContent='Belum disimpan';conditions(); }
  root.addEventListener('input',changed);root.addEventListener('change',changed);
  const tabs=[...root.querySelectorAll('[data-tax-tab]')];
  function selectTab(tab) {
    tabs.forEach(button=>{const active=button===tab;button.setAttribute('aria-selected',String(active));button.tabIndex=active?0:-1;});
    root.querySelectorAll('[data-tax-panel]').forEach(panel=>{panel.hidden=panel.dataset.taxPanel!==tab.dataset.taxTab;});
  }
  tabs.forEach((button,index)=>{
    button.addEventListener('click',()=>selectTab(button));
    button.addEventListener('keydown',event=>{
      const next=event.key==='ArrowRight'?(index+1)%tabs.length:event.key==='ArrowLeft'?(index+tabs.length-1)%tabs.length:event.key==='Home'?0:event.key==='End'?tabs.length-1:null;
      if(next!==null){event.preventDefault();selectTab(tabs[next]);tabs[next].focus();}
    });
  });
  root.querySelector('#pdTaxCopyFinance').addEventListener('click', async () => {
    const prev = view?.finance?.ptkp_status || '';
    if (prev) {
      root.querySelector('#pdTaxPtkp').value = normalizePtkpCode(prev);
      changed();
    } else {
      await syncPtkpFromApi(true);
    }
  });
  function rulesTable(headers, rows) {
    const wrap=node('div');wrap.className='project-table-wrap bpjs-setup__table';wrap.tabIndex=0;
    const table=node('table'),head=node('thead'),title=node('tr');headers.forEach(t=>title.append(node('th',t)));head.append(title);table.append(head);
    const body=node('tbody');rows.forEach(values=>{const row=node('tr');values.forEach(t=>row.append(node('td',t)));body.append(row);});table.append(body);wrap.append(table);return wrap;
  }
  window.PayrollPph21Setup={
    render(data,target) {
      view=data.pph21; employee=target.scope==='employee';canSave=!!data.can_save;
      const isBulk = employee && target.mode === 'bulk';
      currentTarget=target;
      companyOption=view?.employer_option || null;
      projectName=(data.project && data.project.name) ? data.project.name.trim().toUpperCase() : '';
      if(!view) { root.hidden=true;return; } root.hidden=false;
      root.querySelector('#pdPph21Employee').hidden=!employee;
      fields.forEach(el=>{el.value=view.policy[el.dataset.pphField];el.disabled=!canSave;});

      // Set up employer dropdown toggle and default value
      if (companyOptionEl) companyOptionEl.textContent = companyOption ? companyOption.label : 'Perusahaan';
      if (manualOptionEl) manualOptionEl.textContent = projectName || 'Project';
      if (employerSource) employerSource.disabled = !canSave;

      // Determine which source is active from stored value
      const storedRef = view.policy.employer_reference || '';
      if (companyOption && storedRef === companyOption.reference) {
        if (employerSource) employerSource.value = 'COMPANY';
        employer.readOnly = true;
      } else if (storedRef) {
        if (employerSource) employerSource.value = 'MANUAL';
        employer.readOnly = false;
      } else {
        // Default: company profile (tenant value) if available, else project
        if (companyOption) {
          if (employerSource) employerSource.value = 'COMPANY';
          employer.value = companyOption.reference;
          employer.readOnly = true;
        } else {
          if (employerSource) employerSource.value = 'MANUAL';
          employer.value = projectName;
          employer.readOnly = false;
        }
      }
      employer.disabled = !canSave;

      root.querySelector('#pdTaxDaily').value=view.policy.daily_payments.map(row=>`${row.gross};${row.days}`).join('\n');
      const f=view.finance||{};
      const taxFinanceEl = root.querySelector('#pdTaxFinance');
      const link=root.querySelector('#pdTaxFinanceLink');
      const copyFinanceBtn = root.querySelector('#pdTaxCopyFinance');
      const ptkpInput = root.querySelector('#pdTaxPtkp');
      const taxCategory = root.querySelector('#pdTaxCategory');
      const dailyRow = root.querySelector('#pdTaxDailyRow');

      const dailyInput = root.querySelector('#pdTaxDaily');
      const dailyHint = root.querySelector('#pdTaxDailyHint');
      const ytdRefInput = root.querySelector('#pdTaxYtdRef');
      const personalMsg = PERSONAL_PPH21_MSG;
      const cumulativeInputs = [...PERSONAL_CUMULATIVE_KEYS].map(k => root.querySelector(`#pdTax_${k}`)).filter(Boolean);

      if (isBulk) {
        if (taxFinanceEl) taxFinanceEl.textContent = 'Mode Bulk: Status PTKP & saldo kumulatif masing-masing Employee dipertahankan otomatis sesuai data profil/riwayat.';
        if (link) link.hidden = true;
        if (copyFinanceBtn) copyFinanceBtn.hidden = true;
        if (ptkpInput) {
          ptkpInput.value = 'Sesuai PTKP masing-masing Employee (Otomatis)';
          ptkpInput.readOnly = true;
          ptkpInput.disabled = true;
          ptkpInput.classList.add('pd-input-personal-disabled');
        }
        if (taxCategory) taxCategory.textContent = 'TER mengikuti PTKP masing-masing Employee';
        [dailyInput, ytdRefInput, ...cumulativeInputs].filter(Boolean).forEach(inp => {
          inp.disabled = true;
          inp.value = '';
          inp.classList.add('pd-input-personal-disabled');
          inp.dataset.originalPlaceholder = inp.dataset.originalPlaceholder ?? inp.placeholder;
          inp.placeholder = personalMsg;
        });
        if (dailyHint) {
          dailyHint.dataset.originalText = dailyHint.dataset.originalText || dailyHint.textContent;
          dailyHint.textContent = personalMsg;
          dailyHint.classList.add('pd-personal-hint-active');
        }
      } else {
        if (taxFinanceEl) taxFinanceEl.textContent = `Identitas pajak: ${f.tax_number||'belum tersedia'} · PTKP Finance: ${f.ptkp_status||'belum tersedia'}`;
        if (link) link.hidden = false;
        if (copyFinanceBtn) copyFinanceBtn.hidden = false;
        if (data.employee_finance_url && link) link.href=data.employee_finance_url;
        else if (link) link.removeAttribute('href');
        if (ptkpInput) {
          ptkpInput.readOnly = false;
          ptkpInput.disabled = !canSave;
          ptkpInput.classList.remove('pd-input-personal-disabled');
        }
        [dailyInput, ytdRefInput, ...cumulativeInputs].filter(Boolean).forEach(inp => {
          inp.disabled = !canSave;
          inp.classList.remove('pd-input-personal-disabled');
          if (inp.dataset.originalPlaceholder !== undefined) {
            inp.placeholder = inp.dataset.originalPlaceholder;
          }
        });
        if (dailyHint && dailyHint.dataset.originalText) {
          dailyHint.textContent = dailyHint.dataset.originalText;
          dailyHint.classList.remove('pd-personal-hint-active');
        }
      }

      const pending=root.querySelector('#pdPph21Pending');if(pending)pending.replaceChildren();
      if(view.pending.length && pending){const list=node('ul');view.pending.forEach(message=>list.append(node('li',message)));pending.append(list);}
      const pphState = root.querySelector('#pdPph21State');
      if (pphState) pphState.textContent=view.ready?(employee?'Setup lengkap':'Default Project tersimpan'):'Perlu dilengkapi';
      const refs=root.querySelector('#pdTaxReferences');refs.replaceChildren();view.references.forEach(ref=>{const li=node('li'),a=node('a',ref.title);a.href=ref.url;a.target='_blank';a.rel='noopener';li.append(a);refs.append(li);});
      const rules=root.querySelector('#pdTaxRules');rules.replaceChildren();
      rules.append(node('p','TER A: TK/0, TK/1, K/0. TER B: TK/2, TK/3, K/1, K/2. TER C: K/3. Batas atas termasuk dalam lapisan tarif.'));
      Object.entries(view.monthly_rules).forEach(([c,rows])=>{const details=node('details');details.append(node('summary',`Bulanan · tabel TER ${c}`),rulesTable(['Bruto sampai dengan (Rp)','Tarif %'],rows.map(row=>[row.upper==null?'Di atas batas terakhir':rupiah(row.upper),row.percent])));rules.append(details);});
      rules.append(node('h5','Tahunan · tarif progresif Pasal 17'),rulesTable(['PKP sampai dengan (Rp)','Tarif marginal %'],view.annual_brackets.map(row=>[row.upper==null?'Di atas Rp5 miliar':rupiah(row.upper),row.percent])));
      selectTab(tabs[0]);conditions();this.setBusy(false);root.querySelector('#pdPph21Unsaved').hidden=true;
      if (employee && target.employeeId && !isBulk) {
        if (!ptkpInput.value || ptkpInput.value.trim() === '') {
          syncPtkpFromApi(false);
        }
      }
    },
    read() {
      if(!view || !/^2026-/.test(root.querySelector('#pdPolicyTaxPeriod').value))return undefined;
      if(!employee)return {...view.policy,...Object.fromEntries(fields.filter(el=>['facility'].includes(el.dataset.pphField)).map(el=>[el.dataset.pphField,el.value.trim()])),employer_reference:employer.value.trim()};
      const daily= (currentTarget?.mode === 'bulk') ? '' : root.querySelector('#pdTaxDaily').value.trim();
      const readFields = Object.fromEntries(fields.map(el=>[el.dataset.pphField,el.value.trim()]));
      if (currentTarget?.mode === 'bulk' || (readFields.ptkp && (readFields.ptkp.includes('Otomatis') || readFields.ptkp.includes('Employee')))) {
        readFields.ptkp = 'AUTO';
      }
      if (currentTarget?.mode === 'bulk') {
        PERSONAL_CUMULATIVE_KEYS.forEach(k => { readFields[k] = '0'; });
        readFields.ytd_reference = '';
      }
      return {...view.policy,...readFields,employer_reference:employer.value.trim(),daily_payments:daily?daily.split(/\r?\n/).filter(s=>s.trim()).map(line=>{const pair=line.split(';');return {gross:pair.length===2?pair[0].trim():'INVALID',days:pair[1]?.trim()||''};}):[]};
    },
    setBusy(busy) {
      root.querySelectorAll('input,select,textarea,#pdTaxCopyFinance').forEach(el=>{
        const isBulkPersonalEl = currentTarget?.mode === 'bulk' && (
          el.id === 'pdTaxDaily' || el.id === 'pdTaxPtkp' || el.id === 'pdTaxCopyFinance' ||
          el.id === 'pdTaxYtdRef' || PERSONAL_CUMULATIVE_KEYS.has(el.dataset?.pphField)
        );
        if (isBulkPersonalEl) {
          el.disabled = true;
        } else {
          el.disabled=busy||!canSave;
        }
      });
      if(employerSource) employerSource.disabled=busy||!canSave;
    }
  };
})();
