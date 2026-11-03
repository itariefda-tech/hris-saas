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
  Object.entries(amounts).forEach(([group,items]) => {
    const grid=root.querySelector(group==='monthly'?'#pdTaxMonthlyAmounts':'#pdTaxAnnualAmounts');
    Object.entries(items).forEach(([key,text]) => {
      const row=node('div');row.className='form-row';const label=node('label',`${text} (Rp)`);label.className='label';label.htmlFor=`pdTax_${key}`;
      const input=node('input');Object.assign(input,{id:`pdTax_${key}`,type:'number',min:'0',max:'1000000000000000',step:'0.01',value:'0',className:'input'});input.dataset.pphField=key;
      row.append(label,input);grid.append(row);
    });
  });
  const fields=[...root.querySelectorAll('[data-pph-field]')];
  let view=null, employee=false, canSave=false;
  const rupiah = n => new Intl.NumberFormat('id-ID',{maximumFractionDigits:2}).format(Number(n));
  const category = code => ['TK0','TK1','K0'].includes(code)?'A':['TK2','TK3','K1','K2'].includes(code)?'B':code==='K3'?'C':'';
  function conditions() {
    root.querySelector('#pdTaxDailyRow').hidden=root.querySelector('#pdTaxClass').value!=='NONPERMANENT_DAILY';
    root.querySelector('#pdTaxSubjectMonthsRow').hidden=root.querySelector('#pdTaxSubject').value!=='RESIDENT_PART_YEAR';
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
  root.querySelector('#pdTaxCopyFinance').addEventListener('click',()=>{root.querySelector('#pdTaxPtkp').value=view?.finance?.ptkp_status||'';changed();});
  function rulesTable(headers, rows) {
    const wrap=node('div');wrap.className='project-table-wrap bpjs-setup__table';wrap.tabIndex=0;
    const table=node('table'),head=node('thead'),title=node('tr');headers.forEach(t=>title.append(node('th',t)));head.append(title);table.append(head);
    const body=node('tbody');rows.forEach(values=>{const row=node('tr');values.forEach(t=>row.append(node('td',t)));body.append(row);});table.append(body);wrap.append(table);return wrap;
  }
  window.PayrollPph21Setup={
    render(data,target) {
      view=data.pph21; employee=target.scope==='employee';canSave=!!data.can_save;
      if(!view) { root.hidden=true;return; } root.hidden=false;
      root.querySelector('#pdPph21Employee').hidden=!employee;
      root.querySelector('#pdPph21ScopeHint').textContent=employee?'Setup pajak untuk Employee dan masa terpilih. Hasil bulanan/tahunan tersedia pada rincian Generate; saldo kumulatif harus ditelaah satu pemberi kerja lintas Project.':'Project menyediakan default pemberi kerja dan metode. Klasifikasi, PTKP, penghasilan dan saldo pajak diisi khusus pada scope Employee.';
      fields.forEach(el=>{el.value=view.policy[el.dataset.pphField];el.disabled=!canSave;});
      root.querySelector('#pdTaxDaily').value=view.policy.daily_payments.map(row=>`${row.gross};${row.days}`).join('\n');
      const f=view.finance||{};
      root.querySelector('#pdTaxFinance').textContent=`Identitas pajak: ${f.tax_number||'belum tersedia'} · PTKP Finance: ${f.ptkp_status||'belum tersedia'}`;
      const link=root.querySelector('#pdTaxFinanceLink');if(data.employee_finance_url)link.href=data.employee_finance_url;else link.removeAttribute('href');
      const pending=root.querySelector('#pdPph21Pending');pending.replaceChildren();
      if(view.pending.length){const list=node('ul');view.pending.forEach(message=>list.append(node('li',message)));pending.append(list);}
      root.querySelector('#pdPph21State').textContent=view.ready?(employee?'Setup lengkap':'Default Project tersimpan'):'Perlu dilengkapi';
      const refs=root.querySelector('#pdTaxReferences');refs.replaceChildren();view.references.forEach(ref=>{const li=node('li'),a=node('a',ref.title);a.href=ref.url;a.target='_blank';a.rel='noopener';li.append(a);refs.append(li);});
      const rules=root.querySelector('#pdTaxRules');rules.replaceChildren();
      rules.append(node('p','TER A: TK/0, TK/1, K/0. TER B: TK/2, TK/3, K/1, K/2. TER C: K/3. Batas atas termasuk dalam lapisan tarif.'));
      Object.entries(view.monthly_rules).forEach(([c,rows])=>{const details=node('details');details.append(node('summary',`Bulanan · tabel TER ${c}`),rulesTable(['Bruto sampai dengan (Rp)','Tarif %'],rows.map(row=>[row.upper==null?'Di atas batas terakhir':rupiah(row.upper),row.percent])));rules.append(details);});
      rules.append(node('h5','Tahunan · tarif progresif Pasal 17'),rulesTable(['PKP sampai dengan (Rp)','Tarif marginal %'],view.annual_brackets.map(row=>[row.upper==null?'Di atas Rp5 miliar':rupiah(row.upper),row.percent])));
      selectTab(tabs[0]);conditions();this.setBusy(false);root.querySelector('#pdPph21Unsaved').hidden=true;
    },
    read() {
      if(!view || !/^2026-/.test(root.querySelector('#pdPolicyTaxPeriod').value))return undefined;
      if(!employee)return {...view.policy,...Object.fromEntries(fields.filter(el=>['employer_reference','facility'].includes(el.dataset.pphField)).map(el=>[el.dataset.pphField,el.value.trim()]))};
      const daily=root.querySelector('#pdTaxDaily').value.trim();
      return {...view.policy,...Object.fromEntries(fields.map(el=>[el.dataset.pphField,el.value.trim()])),daily_payments:daily?daily.split(/\r?\n/).filter(s=>s.trim()).map(line=>{const pair=line.split(';');return {gross:pair.length===2?pair[0].trim():'INVALID',days:pair[1]?.trim()||''};}):[]};
    },
    setBusy(busy) {root.querySelectorAll('input,select,textarea,#pdTaxCopyFinance').forEach(el=>{el.disabled=busy||!canSave;});}
  };
})();
