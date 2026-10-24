(() => {
  'use strict';
  const root=document.getElementById('gmiDesign'); if(!root || root.dataset.initialized)return; root.dataset.initialized='1';
  const form=root.querySelector('#pdForm'), message=root.querySelector('#pdMessage'), results=root.querySelector('#pdResults'), rows=root.querySelector('#pdEarningRows');
  const keys=['effective_from','effective_to','pay_date','tax_period','bpjs_period','rounding','absence_method','tax_method','tax_rule_reference','bpjs_rule_reference'];
  let source,config,rate,generation=0,controller,saving=false,token,partialRate,formDirty=false;
  let attendanceGeneration=0,attendanceController;
  const el=(tag,text,attrs={})=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,v));return n;};
  const opt=(value,text)=>el('option',text,{value});
  const statusCard=root.querySelector('#pdStatus'),statusLabel=root.querySelector('#pdStatusLabel'),retryButton=root.querySelector('#pdRetry');
  const summarizeStatus=(text,error)=>error?'Perlu ditinjau':/memuat/i.test(text)?'Memuat':/pilih satu project/i.test(text)?'Pilih Project':/belum ada konfigurasi|belum tersimpan|belum ada draft/i.test(text)?'Belum disetup':/tersimpan/i.test(text)?'Draft tersimpan':/dimuat|berhasil/i.test(text)?'Setup dimuat':'Setup';
  const tell=(text,error=false)=>{message.textContent=text;message.setAttribute('role',error?'alert':'status');statusCard.dataset.state=error?'error':/berhasil|siap digunakan|versi setup tersimpan/i.test(text)?'success':'info';statusLabel.textContent=summarizeStatus(text,error);statusCard.title=text;retryButton.hidden=true;};
  const endpoint=(path,period)=>{const u=new URL(path,location.origin);if(period)u.searchParams.set('period',period);return u;};
  const headers=key=>({'Content-Type':'application/json','X-CSRF-Token':document.querySelector('meta[name="csrf-token"]')?.content || '', 'Idempotency-Key':key});
  async function request(url,options={}){const r=await fetch(url,{...options,headers:{Accept:'application/json',...options.headers}});const p=await r.json();if(!r.ok||!p.ok)throw new Error(p.reason||p.message||'Permintaan gagal.');return p.data;}
  const reviewStatus=root.querySelector('#pdReviewStatus'),reviewRows=root.querySelector('#pdReviewDraftRows'),contextPeriod=root.querySelector('#pdContextPeriod');
  const binderTabs=[...root.querySelectorAll('[data-pd-binder-tab]')],binderPanels=[...root.querySelectorAll('[data-pd-binder-panel]')];
  function selectBinder(name){binderTabs.forEach(button=>{const active=button.dataset.pdBinderTab===name;button.classList.toggle('primary',active);button.classList.toggle('secondary',!active);button.setAttribute('aria-selected',String(active));});binderPanels.forEach(panel=>{panel.hidden=panel.dataset.pdBinderPanel!==name;});}
  binderTabs.forEach(button=>button.addEventListener('click',()=>selectBinder(button.dataset.pdBinderTab)));
  selectBinder('policy');
  let reviewGeneration=0;
  const reviewLabels={pay_date:'Tanggal bayar',rounding:'Pembulatan',absence_method:'Metode absen',tax_method:'Metode PPh21',tax_rule_reference:'Referensi aturan PPh21',bpjs_rule_reference:'Referensi aturan BPJS'};
  function reviewValue(value){return !value||value==='UNRESOLVED'?'Belum diverifikasi':value;}
  function reviewMessage(text){const row=el('tr'),cell=el('td',text,{colspan:'6'});row.append(cell);return row;}
  function reviewDetails(draft){
    const details=el('details'),summary=el('summary','Lihat policy');details.append(summary);
    const list=el('ul');
    const policy=draft.project_policy||{};
    list.append(el('li',`Project Schedule: ${policy.project_schedule_days||'Open'} hari · ${policy.project_schedule_status||'UNRESOLVED'}`));
    list.append(el('li',`Corp Rate: ${policy.corp_rate_formula||'Open'} · ${policy.corp_rate_status||'UNRESOLVED'}`));
    list.append(el('li',`Daily: ${policy.daily_treatment||'Open'} · ${policy.daily_status||'UNRESOLVED'}`));
    list.append(el('li',`Lembur eksternal: ${policy.external_overtime_treatment||'Open'} · ${policy.external_overtime_status||'UNRESOLVED'}`));
    if(policy.source_reference)list.append(el('li',`Bukti policy: ${policy.source_reference}`));
    Object.entries(reviewLabels).forEach(([key,label])=>list.append(el('li',`${label}: ${reviewValue(draft.settings[key])}`)));
    draft.bpjs_programs.forEach(p=>list.append(el('li',`BPJS ${p.program}: ${p.status==='OPEN'?'parameter masih terbuka':'siap ditinjau'}`)));
    draft.components.forEach(c=>list.append(el('li',`${c.name}: ${c.mode==='UNRESOLVED'?'perlu verifikasi':c.mode==='CANONICAL'?'sumber operasional':'referensi saja'}${c.reference?` — ${c.reference}`:''}`)));
    details.append(list);return details;
  }
  async function loadReviewDrafts(){
    const generation=++reviewGeneration,period=contextPeriod.value;
    if(!/^\d{4}-\d{2}$/.test(period)){reviewStatus.textContent='Pilih bulan periode yang valid.';reviewRows.replaceChildren();return;}
    reviewRows.replaceChildren(reviewMessage('Memuat draft review…'));
    const selectedSite=document.getElementById('payrollWorkspace')?.dataset.siteId;
    reviewStatus.textContent=selectedSite?'Memuat draft review untuk Project terpilih…':'Memuat draft review seluruh Project tenant…';root.querySelector('#pdReviewReload').disabled=true;
    try{
    const reviewUrl=endpoint(root.dataset.reviewEndpoint,period);if(selectedSite)reviewUrl.searchParams.set('site_id',selectedSite);
    const data=await request(reviewUrl);if(generation!==reviewGeneration)return;
      reviewRows.replaceChildren();
      if(!data.drafts.length){reviewRows.append(reviewMessage(selectedSite?'Belum ada draft policy untuk Project terpilih pada periode ini.':'Belum ada draft policy untuk periode ini.'));reviewStatus.textContent=`Tidak ada draft review untuk ${selectedSite?'Project terpilih dan ':''}periode ${period}.`;return;}
      data.drafts.forEach(draft=>{
        const row=el('tr');row.append(el('td',draft.site_name));
        row.append(el('td',`${draft.effective_from} — ${draft.effective_to}`));
        row.append(el('td',`v${draft.version_no} · ${draft.state}`));
        row.append(el('td',`${draft.project_policy_open_count} aturan Project terbuka · ${draft.component_counts.unresolved} komponen belum ditetapkan · ${draft.bpjs_programs.filter(p=>p.status==='OPEN').length} program BPJS terbuka`));
        row.append(el('td',`${draft.rate_setup_count} rate setup · ${draft.employee_link_count} employee link`));
        const detail=el('td');detail.append(reviewDetails(draft));row.append(detail);reviewRows.append(row);
      });
      reviewStatus.textContent=`${data.drafts.length} draft policy ditemukan untuk ${selectedSite?'Project terpilih, ':''}periode ${period}. Semua nilai tetap berstatus draft review.`;
    }catch(error){if(generation===reviewGeneration){reviewRows.replaceChildren(reviewMessage('Draft review tidak dapat dimuat. Coba muat ulang.'));reviewStatus.textContent=`Gagal memuat draft review: ${error.message}`;}}
    finally{if(generation===reviewGeneration)root.querySelector('#pdReviewReload').disabled=false;}
  }
  root.querySelector('#pdReviewReload').addEventListener('click',loadReviewDrafts);
  let loadedPeriod=contextPeriod.value;
  if(/^\d{4}-\d{2}$/.test(loadedPeriod)){const [year,month]=loadedPeriod.split('-').map(Number),prior=new Date(Date.UTC(year,month-2,16));root.querySelector('#pdContextRange').textContent=`Periode efektif ${prior.toISOString().slice(0,10)} — ${year}-${String(month).padStart(2,'0')}-15`;}
  contextPeriod.addEventListener('change',()=>{
    if(formDirty&&!window.confirm('Ada perubahan yang belum disimpan. Ganti periode dan buang perubahan?')){contextPeriod.value=loadedPeriod;return;}
    const previousPeriod=loadedPeriod;formDirty=false;loadedPeriod=contextPeriod.value;
    form.elements.period.value=loadedPeriod;root.querySelector('#pdPolicyPeriod').value=loadedPeriod;
    const [year,month]=loadedPeriod.split('-').map(Number),prior=new Date(Date.UTC(year,month-2,16));
    root.querySelector('#pdContextRange').textContent=`Periode efektif ${prior.toISOString().slice(0,10)} — ${year}-${String(month).padStart(2,'0')}-15`;
    window.dispatchEvent(new CustomEvent('payroll-context-period-change',{detail:{period:loadedPeriod}}));
    loadConfig(previousPeriod);loadReviewDrafts();
  });
  window.addEventListener('payroll-context-period-reverted',event=>{contextPeriod.value=event.detail.period;loadedPeriod=event.detail.period;form.elements.period.value=event.detail.period;root.querySelector('#pdPolicyPeriod').value=event.detail.period;loadConfig();loadReviewDrafts();});
  function tab(id){root.querySelectorAll('[data-pd-tab]').forEach(b=>{const active=b.dataset.pdTab===id;b.classList.toggle('primary',active);b.classList.toggle('secondary',!active);b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;});['pdConfig','pdComponents','pdSources','pdResult'].forEach(k=>{root.querySelector('#'+k).hidden=k!==id;});}
  root.querySelectorAll('[data-pd-tab]').forEach(b=>b.addEventListener('click',()=>tab(b.dataset.pdTab)));
  root.querySelector('#pdTabs').addEventListener('keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;const bs=[...root.querySelectorAll('[data-pd-tab]')],i=bs.indexOf(document.activeElement);if(i<0)return;e.preventDefault();const j=e.key==='Home'?0:e.key==='End'?bs.length-1:(i+(e.key==='ArrowRight'?1:-1)+bs.length)%bs.length;tab(bs[j].dataset.pdTab);bs[j].focus();});
  const employee=()=>config?.employees.find(e=>e.employee_id===Number(form.elements.employee_id.value));
  const slot=()=>config?.saved?.rate_setups.find(r=>r.employee_id===Number(form.elements.employee_id.value));
  function buttons(){root.querySelector('#pdCalculate').disabled=!rate||!employee()?.setup_eligible||saving;root.querySelector('#pdSave').disabled=!rate||!employee()?.setup_eligible||saving||!config?.can_save;['pdReset','pdInactiveBlanks','pdUseReference'].forEach(id=>{root.querySelector('#'+id).disabled=!rate||!employee()?.setup_eligible||saving;});}
  function invalidate(){if(!saving){token=undefined;partialRate=undefined;}results.replaceChildren();}
  function cohort(){const selected=employee();form.elements.position_id.value=selected?.position_id||'';root.querySelector('#pdEmployeePosition').textContent=selected?.position_name||'—';root.querySelector('#pdCohort').textContent=selected?(selected.setup_eligible?'Employee ID '+selected.employee_id:'Assignment perlu ditinjau'):'Pilih employee';}
  function clearAttendance(text='Pilih employee untuk memuat presensi.'){
    ++attendanceGeneration;attendanceController?.abort();
    ['pdScheduledDays','pdPresentDays','pdFinalPresentDays'].forEach(id=>root.querySelector('#'+id).textContent='—');
    root.querySelector('#pdFormulaDivisor').textContent='—';
    const status=root.querySelector('#pdAttendanceStatus');status.textContent=text;status.setAttribute('role','status');
    root.querySelector('#pdAttendanceRetry').disabled=!employee()||saving;
  }
  async function loadAttendance(){
    clearAttendance();const selected=employee();if(!selected)return;
    const id=attendanceGeneration;attendanceController=new AbortController();const control=attendanceController;
    const retry=root.querySelector('#pdAttendanceRetry'),status=root.querySelector('#pdAttendanceStatus');retry.disabled=true;
    status.textContent='Memuat presensi employee dari Attendance…';
    const url=endpoint(root.dataset.attendanceEndpoint);url.searchParams.set('employee_id',selected.employee_id);
    url.searchParams.set('start_date',config.period_start);url.searchParams.set('end_date',config.period_end);
    const timeout=setTimeout(()=>control.abort(),15000);
    try{
      const data=await request(url,{signal:control.signal});if(id!==attendanceGeneration)return;
      const schedule=data.schedule,attendance=data.attendance;
      root.querySelector('#pdScheduledDays').textContent=schedule.available?String(schedule.scheduled_work_days):'—';
      root.querySelector('#pdPresentDays').textContent=attendance.available?String(attendance.observed_present_days):'—';
      root.querySelector('#pdFinalPresentDays').textContent=attendance.final_summary?String(attendance.final_summary.present_days):'—';
      root.querySelector('#pdFormulaDivisor').textContent=attendance.status==='FINAL'&&Number.isInteger(attendance.formula_divisor)?String(attendance.formula_divisor):'—';
      status.textContent=`${data.period_start} → ${data.period_end}. `+(data.database_available?'Sumber database Attendance. ':'Sumber database belum lengkap; Excel tidak menggantikan jumlah presensi. ')+
        (attendance.status==='FINAL'?'Attendance final tersedia; approval/lock Timesheet dan Overtime tetap diperlukan.':`Attendance belum final lengkap (${attendance.final_calculation_days} hari final). Check-in adalah bukti operasional sementara.`)+
        (schedule.unresolved_days?` ${schedule.unresolved_days} hari roster perlu ditinjau.`:'');
    }catch(error){
      if(id!==attendanceGeneration)return;
      status.textContent='Presensi tidak dapat dimuat: '+(error.name==='AbortError'?'waktu tunggu habis.':error.message)+' Coba muat ulang. Jumlah tidak diambil dari Excel.';
      status.setAttribute('role','alert');
    }finally{clearTimeout(timeout);if(id===attendanceGeneration)retry.disabled=saving;}
  }
  root.querySelector('#pdAttendanceRetry').addEventListener('click',loadAttendance);
  function renderRate(saved=true,useReference=false){
    rate=source.rates.find(r=>r.key===form.elements.rate_key.value);rows.replaceChildren();buttons();if(!rate){root.querySelector('#pdCompensationStatus').textContent='Belum tersimpan';return;}
    const old=saved?slot():undefined,decision=source.configuration_defaults;
    cohort();root.querySelector('#pdCompensationStatus').textContent=old?`${old.compensation_status} · revisi ${old.compensation_revision_id}`:'Belum tersimpan';
    rate.components.forEach(c=>{
      const value=old?.values.find(v=>v.code===c.code),mode=old?.participation.find(v=>v.code===c.code)?.mode;
      const select=el('select',null,{class:'input','data-component-mode':c.code,'aria-label':'Penggunaan '+c.name});select.append(opt('ACTIVE','Aktif'),opt('INACTIVE','Nonaktif'),opt('UNRESOLVED','Belum ditetapkan'));
      select.value=mode||(c.code==='BASE'||useReference&&c.value!=null?'ACTIVE':decision?.period===form.elements.period.value&&decision.inactive_blank_components&&c.value==null?'INACTIVE':'UNRESOLVED');select.disabled=c.code==='BASE';
      const input=el('input',null,{class:'input',type:'number',min:'0',max:'1000000000000',step:'0.01','data-component':c.code,'aria-label':'Nilai '+c.name});input.value=value?.value??(useReference?c.value:'')??'';
      const unit=el('select',null,{class:'input','data-component-unit':c.code,'aria-label':'Unit '+c.name});unit.append(opt('MONTHLY','Bulanan'));if(!['BASE','FIX_OT','POSITION_ALLOWANCE'].includes(c.code))unit.append(opt('DAY','Per hari'),opt('SHIFT','Per shift'));unit.value=value?.unit||'MONTHLY';
      const update=()=>{input.disabled=select.value!=='ACTIVE';input.required=!input.disabled;unit.disabled=input.disabled;};select.addEventListener('change',update);update();
      const tr=el('tr');[el('td',c.name),el('td'),el('td'),el('td'),el('td',c.value==null?'Kosong':new Intl.NumberFormat('id-ID').format(Number(c.value))),el('td',c.locator)].forEach(td=>tr.append(td));tr.children[1].append(select);tr.children[2].append(input);tr.children[3].append(unit);rows.append(tr);
    });cohort();buttons();
  }
  function renderSources(){
    const body=root.querySelector('#pdSourceRows');body.replaceChildren();config.component_catalogue.forEach(c=>{
      const saved=config.saved?.components.find(r=>r.code===c.code),fixed=['ACTUAL_OT','UNPAID_ABSENCE','WORKBOOK_TOTALS'].includes(c.code),statutory=['bpjs','tax'].includes(c.source);
      const select=el('select',null,{class:'input','data-source-mode':c.code,'aria-label':'Penggunaan '+c.name});
      if(c.code==='WORKBOOK_TOTALS')select.append(opt('REFERENCE','Referensi saja'));else{if(!fixed)select.append(opt('UNRESOLVED','Belum ditetapkan'));select.append(opt('CANONICAL','Sumber diusulkan / canonical'));if(!fixed&&!statutory)select.append(opt('INACTIVE','Tidak dipakai periode ini'));}
      select.value=saved?.mode||(c.code==='WORKBOOK_TOTALS'?'REFERENCE':fixed?'CANONICAL':'UNRESOLVED');select.disabled=fixed;
      const input=el('input',null,{class:'input',maxlength:'500','data-source-reference':c.code,'aria-label':'Referensi '+c.name});input.value=saved?.reference||(fixed?c.source:'');
      const tr=el('tr');[el('td',c.name),el('td',c.category+' / '+c.source),el('td'),el('td'),el('td',c.source_locator)].forEach(td=>tr.append(td));tr.children[2].append(select);tr.children[3].append(input);body.append(tr);
    });
  }
  function renderPrograms(programs){
    const body=root.querySelector('#pdBpjsPrograms');body.replaceChildren();
    programs.forEach(p=>{const tr=el('tr');tr.append(el('td',p.program==='HEALTH'?'Kesehatan':p.program));
      ['employer_rate_percent','employee_rate_percent','wage_basis','minimum_base','cap_mode','maximum_base','risk_class','rule_reference'].forEach(field=>{
        const select=field==='wage_basis'||field==='cap_mode';const input=el(select?'select':'input',null,{class:'input','data-bpjs-program':p.program,'data-bpjs-field':field,'aria-label':p.program+' '+field});
        if(field==='wage_basis')input.append(opt('UNRESOLVED','Belum ditetapkan'),opt('EMPLOYEE_MEMBERSHIP_WAGE','Upah kepesertaan employee'),opt('COMPONENT_RULE','Aturan basis komponen'));
        else if(field==='cap_mode')input.append(opt('UNRESOLVED','Belum ditetapkan'),opt('NONE','Tanpa cap (sesuai aturan)'),opt('AMOUNT','Nominal cap'));
        else if(['employer_rate_percent','employee_rate_percent','minimum_base','maximum_base'].includes(field)){input.type='number';input.min='0';input.step='any';input.max=field.includes('percent')?'100':'1000000000000';}
        else {input.type='text';input.maxLength=500;}
        input.value=p[field];const td=el('td');td.append(input);tr.append(td);
      });body.append(tr);
      const cap=tr.querySelector('[data-bpjs-field="cap_mode"]'),amount=tr.querySelector('[data-bpjs-field="maximum_base"]');
      const update=()=>{amount.disabled=cap.value!=='AMOUNT';amount.required=!amount.disabled;if(amount.disabled)amount.value='';};cap.addEventListener('change',update);update();
    });
  }
  const readPrograms=()=>['JKK','JKM','JHT','JP','HEALTH'].map(program=>({program,...Object.fromEntries([...root.querySelectorAll(`[data-bpjs-program="${program}"]`)].map(input=>[input.dataset.bpjsField,input.value]))}));
  function applyConfig(data){
    config=data;const settings=data.saved?.settings||data.defaults;
    keys.forEach(k=>{form.elements[k].value=settings[k];});renderPrograms(settings.bpjs_programs);
    const recommendation=root.querySelector('#pdRecommendation');recommendation.textContent=data.recommendation_reference;recommendation.hidden=!data.recommendation_reference;
    const selectedEmployee=form.elements.employee_id.value;const select=form.elements.employee_id;select.replaceChildren(opt('','Pilih employee periode ini'));
    data.employees.forEach(e=>{const option=opt(String(e.employee_id),[e.employee_number||'ID '+e.employee_id,e.name,e.position_name||(e.setup_eligible?'Tanpa jabatan':'Assignment perlu ditinjau')].join(' · '));option.disabled=!e.setup_eligible;select.append(option);});select.value=selectedEmployee;cohort();
    root.querySelector('#pdServerVersion').textContent=data.saved?'Versi '+data.saved.version_no+' · '+data.saved.state:'Belum tersimpan';
    form.elements.reason.value='';renderSources();if(rate)renderRate();formDirty=false;buttons();loadAttendance();
    root.querySelector('#pdStorageNote').textContent=!data.storage_available?'Penyimpanan server belum tersedia. Migrasi konfigurasi dan Compensation perlu dipasang secara eksplisit.':!data.can_save?'Setup dapat dibaca. Penyimpanan memerlukan akses manage Payroll dan fitur Compensation aktif.':'Save menyimpan tarif ke Compensation, lalu versi konfigurasi Project. Tarif masih draft; persetujuan memakai lifecycle Compensation.';
  }
  function choosePeriod(){rate=undefined;const select=form.elements.rate_key;select.replaceChildren(opt('','Pilih acuan Lookup'));source.rates.filter(r=>r.month===Number(form.elements.period.value.slice(5))).forEach(r=>select.append(opt(r.key,r.position)));select.disabled=select.options.length<2;rows.replaceChildren();root.querySelector('#pdFormulaDivisor').textContent='—';root.querySelector('#pdCompensationStatus').textContent='Belum tersimpan';form.elements.position_id.value='';buttons();}
  async function loadConfig(rollbackPeriod){const id=++generation;controller?.abort();controller=new AbortController();config=undefined;clearAttendance();buttons();if(!form.elements.period.value)return;try{const data=await request(endpoint(root.dataset.configurationEndpoint,form.elements.period.value),{signal:controller.signal});if(id!==generation)return;applyConfig(data);loadedPeriod=form.elements.period.value;tell(data.saved?`Konfigurasi Setup versi ${data.saved.version_no} berhasil dimuat. Ini hanya pengaturan; Payroll belum dihitung atau disetujui.`:`Belum ada konfigurasi tersimpan untuk periode ${form.elements.period.value}. Lengkapi Setup Employee bila diperlukan.`);}catch(e){if(id===generation&&e.name!=='AbortError'){if(rollbackPeriod){contextPeriod.value=rollbackPeriod;loadedPeriod=rollbackPeriod;form.elements.period.value=rollbackPeriod;root.querySelector('#pdPolicyPeriod').value=rollbackPeriod;window.dispatchEvent(new CustomEvent('payroll-context-period-reverted',{detail:{period:rollbackPeriod}}));}tell('Konfigurasi untuk periode ini belum berhasil dimuat. Periksa koneksi, lalu coba lagi.',true);retryButton.hidden=false;}}}
  async function load(){if(saving)return;const id=++generation;controller?.abort();controller=new AbortController();source=undefined;config=undefined;rate=undefined;clearAttendance();form.hidden=true;root.querySelector('#pdTabs').hidden=true;results.replaceChildren();buttons();tell('Memuat katalog referensi UAT untuk Setup Employee…');const workspace=document.getElementById('payrollWorkspace'),siteId=workspace?.dataset.siteId;if(!siteId){tell('Pilih satu Project pada filter di atas untuk membuka Setup Payroll.');return;}const siteName=workspace.querySelector('#payrollProjectSelect option:checked')?.textContent?.trim()||`Project ${siteId}`;try{const data=await request(root.dataset.endpoint,{signal:controller.signal});if(id!==generation)return;source=data;root.querySelector('#pdProjectContext').textContent=data.project.name;root.querySelector('#pdSourceNotes').textContent=data.source.source_notes.join(' ');form.reset();const params=new URL(location.href).searchParams,explicitPeriod=params.get('setup_period')||params.get('period');if(!explicitPeriod&&/^\d{4}-\d{2}$/.test(data.configuration_defaults?.period||'')){contextPeriod.value=data.configuration_defaults.period;loadedPeriod=contextPeriod.value;form.elements.period.value=loadedPeriod;root.querySelector('#pdPolicyPeriod').value=loadedPeriod;const [year,month]=loadedPeriod.split('-').map(Number),prior=new Date(Date.UTC(year,month-2,16));root.querySelector('#pdContextRange').textContent=`Periode efektif ${prior.toISOString().slice(0,10)} — ${year}-${String(month).padStart(2,'0')}-15`;window.dispatchEvent(new CustomEvent('payroll-context-period-change',{detail:{period:loadedPeriod}}));}else form.elements.period.value=contextPeriod.value;choosePeriod();form.hidden=false;root.querySelector('#pdTabs').hidden=false;tab('pdConfig');tell(`Katalog referensi UAT ${data.project.name} dimuat. Membaca konfigurasi periode…`);await loadConfig();}catch(e){if(e.name!=='AbortError'){tell('Katalog referensi UAT belum tersedia untuk Project ini. Policy Project tetap dapat diinput; setup Employee saat ini masih membutuhkan katalog tersebut.',true);retryButton.hidden=false;}}}
  const rateInput=()=>[...rows.querySelectorAll('[data-component]')].map(input=>({code:input.dataset.component,mode:rows.querySelector(`[data-component-mode="${input.dataset.component}"]`).value,value:input.value,unit:rows.querySelector(`[data-component-unit="${input.dataset.component}"]`).value}));
  function validateRate(){const components=rateInput();if(components.some(c=>c.mode==='UNRESOLVED'))throw new Error('Tentukan aktif/nonaktif untuk semua komponen tarif.');return{period:form.elements.period.value,rate_key:rate.key,source_fingerprint:source.source.fingerprint,components:components.map(c=>({code:c.code,value:c.mode==='INACTIVE'?'0':c.value}))};}
  function review(title,pending){results.replaceChildren(el('h4',title));const list=el('ul');pending.forEach(text=>list.append(el('li',text)));results.append(list);tab('pdResult');}
  form.addEventListener('input',()=>{formDirty=true;invalidate();});form.addEventListener('change',()=>{formDirty=true;invalidate();});
  root.querySelector('#pdReason').addEventListener('input',()=>{formDirty=true;});
  form.elements.period.addEventListener('change',()=>{choosePeriod();loadConfig();});
  form.elements.rate_key.addEventListener('change',()=>renderRate());form.elements.employee_id.addEventListener('change',()=>{cohort();const saved=slot();form.elements.rate_key.value=saved?.rate_key||'';renderRate();invalidate();buttons();loadAttendance();});
  form.addEventListener('invalid',e=>{const panel=e.target.closest('[role="tabpanel"]');if(panel)tab(panel.id);},true);
  form.addEventListener('submit',async e=>{e.preventDefault();if(!source||!rate||!employee()?.setup_eligible||saving)return;const id=++generation;controller?.abort();controller=new AbortController();root.querySelector('#pdCalculate').disabled=true;try{const data=await request(root.dataset.endpoint,{method:'POST',signal:controller.signal,headers:headers(''),body:JSON.stringify(validateRate())});if(id!==generation)return;review('Tarif '+data.position+' diperiksa · '+data.period_start+' → '+data.period_end,config?.pending||data.pending);tell('Kelengkapan tarif diperiksa. Persetujuan dan sumber operasional tetap perlu ditinjau.');}catch(error){if(error.name!=='AbortError'&&id===generation)tell(error.message,true);}finally{if(id===generation)buttons();}});
  root.querySelector('#pdSave').addEventListener('click',async()=>{
    if(!rate||!config?.can_save||saving||!form.reportValidity())return;let inputs;try{validateRate();inputs=rateInput();}catch(e){tell(e.message,true);tab('pdComponents');return;}
    if(!employee()?.setup_eligible||!form.elements.reason.value.trim()){tell('Pilih employee dengan Assignment valid dan isi alasan revisi pada tab Review Setup.',true);tab('pdResult');return;}
    token ||= crypto.randomUUID();saving=true;buttons();tell('Menyimpan draft tarif dan versi konfigurasi…');
    const controls=[...form.querySelectorAll('input,select,button')],disabled=controls.map(c=>c.disabled);controls.forEach(c=>{c.disabled=true;});
    try{
      const old=slot();if(old?.compensation_status==='APPROVED')throw new Error('Tarif approved immutable. Buat revisi melalui lifecycle Compensation sebelum mengganti konfigurasi.');
      const replacement={record_type:'EMPLOYEE_RATE',site_id:source.project.site_id,position_id:employee()?.position_id??null,employee_id:Number(form.elements.employee_id.value),effective_from:form.elements.effective_from.value,effective_to:form.elements.effective_to.value,policy_version:'EMPLOYEE_SETUP_DRAFT_V1',reason:form.elements.reason.value,
        source_references:[{fingerprint:source.source.fingerprint,rate_key:rate.key,filename:source.source.filename,period:form.elements.period.value,null_source_components:rate.components.filter(c=>c.value==null).map(c=>c.code),inactive_components:inputs.filter(c=>c.mode==='INACTIVE').map(c=>c.code),locators:rate.components.map(c=>c.locator)}],lines:inputs.filter(c=>c.mode==='ACTIVE').map(c=>({component_code:c.code,value_decimal:c.value,currency:'IDR',unit:c.unit}))};
      if(!partialRate)partialRate=await request(old?`/api/payroll/compensation/${old.compensation_revision_id}/revise`:'/api/payroll/compensation',{method:'POST',headers:headers(token+':rate'),body:JSON.stringify(old?{expected_domain_revision:old.compensation_state_revision,replacement}:replacement)});
      const components=[...root.querySelectorAll('[data-source-mode]')].map(s=>({code:s.dataset.sourceMode,mode:s.value,reference:root.querySelector(`[data-source-reference="${s.dataset.sourceMode}"]`).value}));
      const payload={period:form.elements.period.value,expected_version:config.saved?.version_no||0,source_fingerprint:source.source.fingerprint,settings:{...Object.fromEntries(keys.map(k=>[k,form.elements[k].value])),bpjs_programs:readPrograms()},components,rate_setup:{rate_key:rate.key,employee_id:Number(form.elements.employee_id.value),position_id:employee()?.position_id??null,compensation_revision_id:partialRate.revision_id,participation:inputs.map(c=>({code:c.code,mode:c.mode}))},reason:form.elements.reason.value};
      const data=await request(root.dataset.configurationEndpoint,{method:'POST',headers:headers(token+':configuration'),body:JSON.stringify(payload)});applyConfig(data);formDirty=false;review('Konfigurasi versi '+data.saved.version_no+' tersimpan di server',data.pending);tell('Versi setup tersimpan. Penghasilan '+employee().name+' masih draft Compensation.');token=undefined;partialRate=undefined;
    }catch(e){tell((partialRate?'Draft tarif revisi '+partialRate.revision_id+' sudah tersimpan; konfigurasi belum tersimpan. Coba ulang tanpa mengubah input. ':'')+e.message,true);}
    finally{controls.forEach((c,i)=>{if(c.isConnected)c.disabled=disabled[i];});saving=false;buttons();}
  });
  root.querySelector('#pdInactiveBlanks').addEventListener('click',()=>{formDirty=true;rate.components.filter(c=>c.value==null&&c.code!=='BASE').forEach(c=>{const s=rows.querySelector(`[data-component-mode="${c.code}"]`);s.value='INACTIVE';s.dispatchEvent(new Event('change',{bubbles:true}));});tell('Tarif sumber kosong dinonaktifkan pada setup ini; nilai Excel tetap kosong.');});
  root.querySelector('#pdUseReference').addEventListener('click',()=>{formDirty=true;renderRate(false,true);invalidate();tell('Acuan Excel diterapkan hanya untuk employee yang dipilih. Tinjau nominal individual dan tunjangan jabatan sebelum menyimpan.');});
  root.querySelector('#pdReset').addEventListener('click',()=>{formDirty=true;renderRate(false);invalidate();tab('pdComponents');tell('Nilai penghasilan employee dikosongkan untuk ditinjau ulang; riwayat tersimpan tetap utuh.');});retryButton.addEventListener('click',()=>{if(formDirty&&!window.confirm('Muat ulang akan mengganti perubahan Setup Employee yang belum disimpan. Lanjutkan?'))return;formDirty=false;load();});tab('pdConfig');loadReviewDrafts();load();
  window.addEventListener('payroll-policy-saved', e => {
    if (form.elements.period?.value === e.detail?.period) {
      if(formDirty){tell('Policy Project tersimpan. Setup Employee memiliki perubahan lokal; simpan atau buang perubahan sebelum memuat versi terbaru.',true);return;}
      loadConfig();
    }
  });
  document.getElementById('payrollProjectSelect')?.addEventListener('change',event=>{if(formDirty&&!window.confirm('Perubahan setup employee belum disimpan. Ganti Project dan buang perubahan?')){event.preventDefault();event.stopImmediatePropagation();}},true);
})();
