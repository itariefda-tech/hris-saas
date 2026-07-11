(function(){
  const shell=document.querySelector('[data-employee-detail]');if(!shell)return;
  const tabs=[...shell.querySelectorAll('[data-employee-tab]')];
  const panels=[...shell.querySelectorAll('[data-employee-panel]')];
  const cache=new Map();
  const message=shell.querySelector('[data-employee-detail-message]');
  const labels={personal:'Personal Information',employment:'Employment Information','education-experience':'Education & Experience','payroll-finance':'Payroll & Finance','legal-compliance':'Legal & Compliance','additional-information':'Additional Information',documents:'Documents'};
  const editors={
    personal:{title:'Edit Basic Information',source:'personal',fields:['gender','birth_place','birth_date','religion','blood_type','marital_status','nationality','personal_email','primary_phone','secondary_phone']},
    employment:{title:'Edit Employment Detail',source:'employment',fields:['employment_status','employment_type','join_date','probation_start_date','probation_end_date','permanent_date','last_working_date','work_email','work_phone','supervisor_employee_id','manager_employee_id','department_id','position_id','job_level','job_grade']},
    'payroll-finance':{title:'Edit Payroll Profile',source:'profile',fields:['tax_number','ptkp_status','bpjs_health_number','bpjs_employment_number','payment_method','payroll_effective_date','currency','verification_status']},
    'additional-information':{title:'Edit Additional Profile',source:'profile',fields:['shirt_size','pants_size','jacket_size','shoe_size','height_cm','weight_kg','general_notes','internal_hr_notes','special_requirements','hobbies']}
  };
  let dirty=false;
  function text(value){return value===null||value===undefined||value===''?'-':String(value)}
  function title(key){return String(key).replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase())}
  function escapeHtml(value){return String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))}
  function renderObject(value,depth){
    if(Array.isArray(value))return value.length?value.map((item,index)=>`<section class="employee-data-section"><h4>Record ${index+1}</h4>${renderObject(item,depth+1)}</section>`).join(''):'<div class="muted">Belum ada data.</div>';
    if(value&&typeof value==='object')return `<div class="employee-data-grid">${Object.entries(value).map(([key,item])=>item&&typeof item==='object'?`<section class="employee-data-section"><h4>${title(key)}</h4>${renderObject(item,depth+1)}</section>`:`<div class="employee-data-field"><span>${title(key)}</span><strong>${text(item)}</strong></div>`).join('')}</div>`;
    return `<strong>${escapeHtml(text(value))}</strong>`;
  }
  function sourceValue(data,path){return path.split('.').reduce((value,key)=>value&&value[key],data)||{}}
  function renderEditor(key,data,panel){
    const config=editors[key];if(!config||!panel.dataset.mutationEndpoint)return'';
    const values=sourceValue(data,config.source);
    const fields=config.fields.map(name=>{const value=values[name]??'';const type=/_date$|^birth_date$|^join_date$/.test(name)?'date':(/_id$|_cm$|_kg$/.test(name)?'number':(/email/.test(name)?'email':'text'));return `<label class="form-row"><span class="label">${title(name)}</span><input class="input" name="${name}" type="${type}" value="${escapeHtml(value)}"></label>`}).join('');
    return `<form class="employee-inline-editor" data-inline-editor><h4>${config.title}</h4>${fields}<div class="employee-editor-status" role="status" data-editor-status></div><div class="employee-editor-actions"><button class="btn primary" type="submit">Simpan</button><button class="btn secondary" type="reset">Reset</button></div></form>`;
  }
  function bindEditor(key,panel,data){
    const form=panel.querySelector('[data-inline-editor]');if(!form)return;
    form.addEventListener('input',()=>{dirty=true});
    form.addEventListener('reset',()=>{dirty=false});
    form.addEventListener('submit',async event=>{event.preventDefault();const status=form.querySelector('[data-editor-status]');const body={};new FormData(form).forEach((value,name)=>{body[name]=value});status.textContent='Menyimpan…';try{const response=await fetch(panel.dataset.mutationEndpoint,{method:'POST',headers:{Accept:'application/json','Content-Type':'application/json','X-CSRF-Token':shell.dataset.csrfToken},body:JSON.stringify(body)});const payload=await response.json();if(!response.ok||payload.ok===false)throw new Error(payload.message||'Data gagal disimpan.');dirty=false;cache.delete(key);status.textContent='Data berhasil disimpan.';await load(key,true)}catch(error){status.textContent=error.message}})
  }
  async function load(key,force){
    const panel=panels.find(item=>item.dataset.employeePanel===key);if(!panel)return;
    const target=panel.querySelector('[data-tab-content]');
    if(cache.has(key)&&!force){target.innerHTML=cache.get(key);bindEditor(key,panel,{});return}
    target.innerHTML='<div class="muted">Memuat data…</div>';message.textContent='';
    try{const response=await fetch(panel.dataset.endpoint,{headers:{Accept:'application/json'}});const payload=await response.json();if(!response.ok||payload.ok===false)throw new Error(payload.message||'Gagal memuat data.');const data=payload.data||payload;const html=renderEditor(key,data,panel)+renderObject(data,0);cache.set(key,html);target.innerHTML=html;bindEditor(key,panel,data)}
    catch(error){target.innerHTML='<div class="alert error">Data tidak dapat dimuat.</div>';message.textContent=error.message}
  }
  function activate(key,push){if(!labels[key])key='personal';if(push&&dirty&&!confirm('Perubahan belum disimpan. Pindah tab?'))return;dirty=false;tabs.forEach(tab=>{const active=tab.dataset.employeeTab===key;tab.classList.toggle('active',active);tab.classList.toggle('is-active',active);tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1});panels.forEach(panel=>{const active=panel.dataset.employeePanel===key;panel.classList.toggle('is-active',active);panel.hidden=!active});if(push){const url=new URL(location.href);url.searchParams.set('tab',key);history.pushState({tab:key},'',url)}load(key,false);tabs.find(tab=>tab.dataset.employeeTab===key)?.scrollIntoView({block:'nearest',inline:'nearest'})}
  tabs.forEach((tab,index)=>{tab.addEventListener('click',event=>{event.preventDefault();activate(tab.dataset.employeeTab,true)});tab.addEventListener('keydown',event=>{if(!['ArrowLeft','ArrowRight'].includes(event.key))return;event.preventDefault();const next=event.key==='ArrowRight'?(index+1)%tabs.length:(index-1+tabs.length)%tabs.length;tabs[next].focus();activate(tabs[next].dataset.employeeTab,true)})});
  addEventListener('popstate',()=>activate(new URL(location.href).searchParams.get('tab')||'personal',false));activate(shell.dataset.activeTab||'personal',false);
  addEventListener('beforeunload',event=>{if(!dirty)return;event.preventDefault();event.returnValue=''})
})();
