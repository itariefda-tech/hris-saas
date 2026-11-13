(() => {



  'use strict';







  const root = document.getElementById('gmiDesign');



  if (!root || root.dataset.scopeInitialized) return;



  root.dataset.scopeInitialized = '1';







  const workspace = document.getElementById('payrollWorkspace');



  const siteId = String(root.dataset.siteId || workspace?.dataset.siteId || '').trim();



  const periodInput = root.querySelector('#pdContextPeriod');



  const rangeLabel = root.querySelector('#pdContextRange');



  const scopeInputs = [...root.querySelectorAll('[data-pd-setup-scope]')];



  const binderButtons = [...root.querySelectorAll('[data-pd-binder-tab]')];



  const policyCard = root.querySelector('#pdProjectPolicyCard');



  const projectRatesCard = root.querySelector('#pdProjectRatesCard');



  const profileCard = root.querySelector('#payrollSetupCard');



  const scopePicker = root.querySelector('#pdSetupScope');



  const policyFormPanel = root.querySelector('[data-pd-scope-panel="policy-form"]');



  const employeePanel = root.querySelector('[data-pd-scope-panel="employee"]');



  const reviewPanel = root.querySelector('[data-pd-binder-panel="review"]');



  const employeeSelect = root.querySelector('#pdScopeEmployeeSelect');
  const employeeStatus = root.querySelector('#pdScopeEmployeeStatus');
  const employeeRetry = root.querySelector('#pdScopeEmployeeRetry');
  const bulkEmployeeCard = root.querySelector('#pdBulkEmployeeScopeCard');
  const personalEmployeeCard = root.querySelector('#pdPersonalEmployeeScopeCard');
  const employeeSingleContainer = root.querySelector('#pdEmployeeSingleContainer');
  const employeeBulkContainer = root.querySelector('#pdEmployeeBulkContainer');
  const employeeBulkList = root.querySelector('#pdEmployeeBulkList');
  const employeeBulkSelectAll = root.querySelector('#pdEmployeeBulkSelectAll');
  const employeeBulkCount = root.querySelector('#pdEmployeeBulkCount');
  const employeeBulkSearch = root.querySelector('#pdEmployeeBulkSearch');
  const employeeBulkEmpty = root.querySelector('#pdEmployeeBulkEmpty');
  const employeeModeToggle = root.querySelector('#pdEmployeeModeToggle');
  const employeeModeToggleLabel = root.querySelector('#pdEmployeeModeToggleLabel');
  const employeeModeStatusBadge = root.querySelector('#pdEmployeeModeStatusBadge');
  const employeeScopeSubtitle = root.querySelector('#pdEmployeeScopeSubtitle');

  const attendancePanel = root.querySelector('#pdScopeAttendancePanel');
  const attendanceStatus = root.querySelector('#pdScopeAttendanceStatus');
  const attendanceRetry = root.querySelector('#pdScopeAttendanceRetry');
  const reviewStatus = root.querySelector('#pdReviewStatus');
  const reviewRows = root.querySelector('#pdReviewDraftRows');
  const reviewReload = root.querySelector('#pdReviewReload');

  let activeBinder = 'policy';
  let activeScope = 'project';
  let employeeMode = 'single';
  let employees = [];
  let periodMeta = null;
  let selectedEmployeeId = '';
  let selectedEmployeeIds = [];
  let employeeGeneration = 0;
  let attendanceGeneration = 0;



  let reviewGeneration = 0;



  let employeeController;



  let attendanceController;







  const element = (tag, text, attrs = {}) => {



    const node = document.createElement(tag);



    if (text != null) node.textContent = text;



    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));



    return node;



  };



  const option = (value, text) => element('option', text, { value });



  const validPeriod = () => /^\d{4}-\d{2}$/.test(periodInput.value);



  const requestPolicyScope = (scope, employeeId = '', mode = employeeMode, employeeIds = selectedEmployeeIds) => window.dispatchEvent(new CustomEvent(



    'payroll-policy-scope-change',



    {detail: {scope, mode, employee_id: employeeId || '', employee_ids: employeeIds || [], site_id: siteId, period: periodInput.value}, cancelable: true},



  ));



  const requestBinderChange = binder => window.dispatchEvent(new CustomEvent(



    'payroll-policy-binder-change', {detail: {binder}, cancelable: true},



  ));



  const notifyProfileSelection = () => {
    const employee = employees.find(item => String(item.id) === selectedEmployeeId);
    const ptkpBadge = root.querySelector('#pdEmployeePtkpBadge');
    if (ptkpBadge) {
      if (activeScope === 'employee' && employeeMode === 'single' && selectedEmployeeId) {
        if (employee?.ptkp_status) {
          ptkpBadge.textContent = `PTKP: ${employee.ptkp_status}`;
          ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue';
          ptkpBadge.style.display = 'inline-flex';
        } else {
          ptkpBadge.textContent = 'Memuat PTKP...';
          ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue';
          ptkpBadge.style.display = 'inline-flex';
          fetch(`/dashboard/admin/employees/${encodeURIComponent(selectedEmployeeId)}/ptkp-history`)
            .then(r => r.ok ? r.json() : null)
            .then(data => {
              if (data) {
                const val = data.active_status || data.ptkp_status || data.current?.ptkp_status || '';
                if (val) {
                  if (employee) employee.ptkp_status = val;
                  ptkpBadge.textContent = `PTKP: ${val}`;
                  ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue';
                }
              }
            })
            .catch(() => {});
        }
      } else {
        ptkpBadge.style.display = 'none';
      }
    }
    window.dispatchEvent(new CustomEvent('payroll-profile-employee-change', {detail: {
      scope: activeScope, mode: employeeMode, employee_id: employee?.id || '', employee_ids: selectedEmployeeIds, employee_email: employee?.email || '',
      site_id: siteId, period: periodInput.value,
    }}));
  };










  function updatePanels() {

    policyCard.hidden = false;

    projectRatesCard.hidden = activeScope !== 'project';

    const isBulk = activeScope === 'employee' && employeeMode === 'bulk';
    const isPersonal = activeScope === 'employee' && employeeMode === 'single';
    const hasEmployeeTarget = isBulk ? selectedEmployeeIds.length > 0 : !!selectedEmployeeId;

    if (bulkEmployeeCard) bulkEmployeeCard.hidden = !isBulk;
    if (personalEmployeeCard) personalEmployeeCard.hidden = !isPersonal;
    if (employeeSingleContainer) employeeSingleContainer.hidden = !isPersonal;
    if (employeeBulkContainer) employeeBulkContainer.hidden = !isBulk;

    profileCard.hidden = (activeScope === 'employee' && !hasEmployeeTarget);

    scopePicker.hidden = false;

    policyFormPanel.hidden = (activeScope === 'employee' && !hasEmployeeTarget);

    employeePanel.hidden = activeScope !== 'employee';

    reviewPanel.hidden = false;

    policyCard.dataset.scope = activeScope;

    profileCard.dataset.scope = activeScope;

    profileCard.querySelectorAll('[data-project-component]').forEach(el => {

      el.hidden = activeScope !== 'project';

      el.querySelectorAll('input, select, button').forEach(inp => { inp.disabled = activeScope !== 'project'; });
    });

    const PERSONAL_COMPONENTS = ['LOAN', 'POTONGAN_LAIN', 'BACKPAY_CANDIDATE', 'LOGISTICS_REGISTRATION'];
    const personalMsg = 'Nilai ditampilkan atau diinput pilih Employee personal';

    profileCard.querySelectorAll('[data-employee-component]').forEach(el => {
      el.hidden = activeScope !== 'employee';
      const isPersonal = el.dataset.personalField === 'true' || PERSONAL_COMPONENTS.includes(el.dataset.employeeComponent);
      const hint = el.querySelector('.field-hint');

      el.querySelectorAll('input, select').forEach(inp => {
        if (activeScope === 'employee' && employeeMode === 'bulk' && isPersonal) {
          inp.disabled = true;
          inp.value = '';
          inp.classList.add('pd-input-personal-disabled');
          inp.dataset.originalPlaceholder = inp.dataset.originalPlaceholder ?? inp.placeholder;
          inp.placeholder = personalMsg;
        } else {
          inp.disabled = activeScope !== 'employee' || !hasEmployeeTarget;
          inp.classList.remove('pd-input-personal-disabled');
          if (inp.dataset.originalPlaceholder !== undefined) {
            inp.placeholder = inp.dataset.originalPlaceholder;
          }
        }
      });

      if (hint) {
        if (activeScope === 'employee' && employeeMode === 'bulk' && isPersonal) {
          hint.dataset.originalText = hint.dataset.originalText ?? hint.textContent;
          hint.textContent = personalMsg;
          hint.classList.add('pd-personal-hint-active');
          hint.hidden = false;
        } else if (hint.dataset.originalText) {
          hint.textContent = hint.dataset.originalText;
          hint.classList.remove('pd-personal-hint-active');
        }
      }
    });

    const salaryBaseInput = profileCard.querySelector('#salaryBase');
    if (salaryBaseInput) {
      salaryBaseInput.required = activeScope === 'employee' && employeeMode === 'single';
      salaryBaseInput.disabled = activeScope !== 'employee' || !hasEmployeeTarget;
    }



    const generateSection = profileCard.querySelector('#pdEmployeeGenerateSection');

    const projectBanner = profileCard.querySelector('#pdProjectGenerateBanner');
    const generateBtn = profileCard.querySelector('#btnGeneratePayroll');

    if (generateSection) generateSection.hidden = activeScope !== 'employee';

    if (projectBanner) projectBanner.hidden = activeScope !== 'project';

    if (generateBtn) {
      // In bulk mode, generate button must be hidden! Only Save is allowed.
      generateBtn.hidden = (activeScope === 'project' || isBulk);
    }

    const taxStatus = profileCard.querySelector('#payrollTaxStatus');

    const taxStatusHint = profileCard.querySelector('#payrollTaxStatusHint');

    if (taxStatus) taxStatus.disabled = activeScope === 'project';

    if (taxStatusHint) taxStatusHint.hidden = activeScope !== 'project';














    const scopeBadge = document.getElementById('pdPolicyScopeBadge');
    const activeBadge = document.getElementById('pdPolicyActiveBadge');

    if (scopeBadge) {
      if (activeScope === 'employee') {
        if (isBulk) {
          scopeBadge.textContent = `Scope: Bulk Employee (${selectedEmployeeIds.length} Dipilih)`;
          scopeBadge.className = 'exec-badge-pill exec-badge-pill--purple';
          scopeBadge.title = `Policy massal untuk ${selectedEmployeeIds.length} Employee terpilih`;
        } else {
          const emp = employees.find(item => String(item.id) === selectedEmployeeId);
          if (emp) {
            scopeBadge.textContent = `Scope: Personal (${emp.name || `ID ${emp.id}`})`;
            scopeBadge.className = 'exec-badge-pill exec-badge-pill--purple';
            scopeBadge.title = `Policy individual untuk ${emp.name || `ID ${emp.id}`}`;
          } else {
            scopeBadge.textContent = 'Scope: Personal (Pilih Karyawan)';
            scopeBadge.className = 'exec-badge-pill exec-badge-pill--amber';
            scopeBadge.title = 'Pilih karyawan untuk mengonfigurasi policy individual';
          }
        }
      } else {
        scopeBadge.textContent = 'Default policy';
        scopeBadge.className = 'exec-badge-pill exec-badge-pill--blue';
        scopeBadge.title = 'Fallback default policy untuk seluruh personil Project';
      }
    }

    if (activeBadge) {
      activeBadge.textContent = 'Active';
      activeBadge.className = 'exec-badge-pill exec-badge-pill--green';
      activeBadge.title = 'Metode ini langsung aktif pada Project dan digunakan oleh kalkulasi Generate Payroll periode ini.';
    }

    const profileBadge = document.getElementById('payrollSetupBadge');
    const profilePositionBadge = document.getElementById('payrollSetupPositionBadge');
    const profileSubtitle = document.getElementById('payrollSetupSubtitle');
    const profileHeader = document.getElementById('payrollSetupHeader');
    const profileIcon = document.getElementById('payrollSetupIcon');

    if (profileBadge && profileSubtitle) {
      if (activeScope === 'project') {
        if (profilePositionBadge) profilePositionBadge.hidden = false;
        profileBadge.textContent = 'Fallback Project (Default)';
        profileBadge.className = 'exec-badge-pill exec-badge-pill--green';
        profileSubtitle.textContent = 'Setup payroll sebagai fallback (default) Project: gaji pokok per Jabatan & komponen gaji.';
        if (profileHeader) {
          profileHeader.classList.remove('exec-card__header--amber');
          profileHeader.classList.add('exec-card__header--green');
        }
        if (profileIcon) {
          profileIcon.classList.remove('exec-card__icon--amber');
          profileIcon.classList.add('exec-card__icon--green');
        }
      } else {
        if (profilePositionBadge) profilePositionBadge.hidden = true;
        if (isBulk) {
          profileBadge.textContent = `Scope: Bulk Employee (${selectedEmployeeIds.length} Dipilih)`;
          profileBadge.className = 'exec-badge-pill exec-badge-pill--purple';
          profileSubtitle.textContent = `Konfigurasi komponen massal untuk ${selectedEmployeeIds.length} personil penempatan terpilih.`;
        } else {
          const emp = employees.find(item => String(item.id) === selectedEmployeeId);
          profileBadge.textContent = emp ? `Override Employee (${emp.name || `ID ${emp.id}`})` : 'Scope: Personal Employee';
          profileBadge.className = 'exec-badge-pill exec-badge-pill--amber';
          profileSubtitle.textContent = emp
            ? `Profil Existing milik ${emp.name || 'Employee'}; komponen spesifik untuk validasi Gaji Net.`
            : 'Pilih Employee untuk melihat dan mengonfigurasi profil gaji individual.';
        }
        if (profileHeader) {
          profileHeader.classList.remove('exec-card__header--green');
          profileHeader.classList.add('exec-card__header--amber');
        }
        if (profileIcon) {
          profileIcon.classList.remove('exec-card__icon--green');
          profileIcon.classList.add('exec-card__icon--amber');
        }
      }
    }
  }







  async function getJson(url, signal) {



    const response = await fetch(url, {



      method: 'GET',



      credentials: 'same-origin',



      cache: 'no-store',



      headers: { Accept: 'application/json' },



      signal,



    });



    const payload = await response.json().catch(() => ({}));



    if (!response.ok || !payload.ok) {



      throw new Error(payload.reason || payload.message || 'Permintaan tidak dapat diproses.');



    }



    return payload;



  }







  function formatRange(start, end) {



    return start && end ? `${start} — ${end}` : '—';



  }







  function cancelEmployeeRequests() {



    ++employeeGeneration;



    ++attendanceGeneration;



    employeeController?.abort();



    attendanceController?.abort();



    employeeRetry.hidden = true;



    attendanceRetry.disabled = true;



  }







  function clearAttendance(message = 'Pilih Employee untuk melihat rekap Attendance.') {



    ++attendanceGeneration;



    attendanceController?.abort();



    attendancePanel.hidden = true;



    ['pdScopeScheduledDays', 'pdScopeObservedDays', 'pdScopeFinalDays']



      .forEach(id => { root.querySelector(`#${id}`).textContent = '—'; });



    root.querySelector('#pdScopeAttendanceEmployee').textContent = '';



    attendanceStatus.textContent = message;



    attendanceStatus.setAttribute('role', 'status');



    attendanceRetry.disabled = true;



  }







  function setBinder(name) {



    const nextBinder = name === 'review' ? 'review' : 'policy';



    if (nextBinder !== activeBinder && !requestBinderChange(nextBinder)) return;



    activeBinder = nextBinder;



    binderButtons.forEach((button, index) => {



      const active = button.dataset.pdBinderTab === activeBinder;



      button.classList.toggle('primary', active);



      button.classList.toggle('secondary', !active);



      button.setAttribute('aria-selected', String(active));



      button.tabIndex = active ? 0 : -1;



    });



    updatePanels();



    loadReviewDrafts();



    if (activeScope === 'employee') loadEmployees(selectedEmployeeId);



  }







  function syncScopeInputs() {
    scopeInputs.forEach(input => {
      const scopeVal = input.dataset.pdSetupScope;
      if (scopeVal === 'project') {
        input.checked = (activeScope === 'project');
      } else if (scopeVal === 'bulk') {
        input.checked = (activeScope === 'employee' && employeeMode === 'bulk');
      } else if (scopeVal === 'employee' || scopeVal === 'personal') {
        input.checked = (activeScope === 'employee' && employeeMode === 'single');
      }
    });
  }

  function setScope(name) {
    let nextScope = 'project';
    let nextMode = 'single';

    if (name === 'bulk' && siteId) {
      nextScope = 'employee';
      nextMode = 'bulk';
    } else if ((name === 'employee' || name === 'personal') && siteId) {
      nextScope = 'employee';
      nextMode = 'single';
    } else {
      nextScope = 'project';
      nextMode = 'single';
    }

    if ((nextScope !== activeScope || nextMode !== employeeMode) &&
        !requestPolicyScope(nextScope, (nextMode === 'single' ? selectedEmployeeId : ''), nextMode, selectedEmployeeIds)) {
      syncScopeInputs();
      return;
    }

    activeScope = nextScope;
    employeeMode = nextMode;

    if (activeScope === 'project') {
      selectedEmployeeId = '';
    }

    notifyProfileSelection();
    syncScopeInputs();
    updatePanels();
    loadReviewDrafts();

    const toolbarScope = document.getElementById('pdToolbarScopeDisplay');
    if (toolbarScope) {
      if (activeScope === 'project') {
        toolbarScope.textContent = 'Project Level';
      } else if (employeeMode === 'bulk') {
        toolbarScope.textContent = 'Bulk Employee Level';
      } else {
        toolbarScope.textContent = 'Personal Employee Level';
      }
    }

    if (typeof window.updateStepperActiveState === 'function') {
      window.updateStepperActiveState(activeScope === 'project' ? 'project' : (employeeMode === 'bulk' ? 'bulk' : 'personal'));
    }

    if (activeScope === 'employee') {
      loadEmployees(selectedEmployeeId);
      if (employeeMode === 'bulk') {
        renderBulkEmployeeList(employeeBulkSearch?.value || '');
      }
    } else {
      cancelEmployeeRequests();
    }
  }







  async function loadEmployees(preserveEmployeeId = '') {



    cancelEmployeeRequests();



    clearAttendance();



    selectedEmployeeId = '';



    notifyProfileSelection();



    updatePanels();



    employees = [];



    periodMeta = null;



    employeeSelect.replaceChildren(option('', 'Memuat daftar Employee…'));







    if (!siteId) {



      employeeSelect.replaceChildren(option('', 'Pilih Project terlebih dahulu'));



      employeeSelect.disabled = true;



      employeeStatus.textContent = 'Pilih satu Project pada filter Payroll di atas.';



      return;



    }



    if (!validPeriod()) {



      employeeSelect.replaceChildren(option('', 'Pilih periode Payroll yang valid'));



      employeeSelect.disabled = true;



      employeeStatus.textContent = 'Pilih periode Payroll yang valid untuk memuat daftar Employee.';



      rangeLabel.textContent = 'Periode Project belum valid';



      return;



    }







    const generation = ++employeeGeneration;



    employeeController = new AbortController();



    const controller = employeeController;



    const timeout = setTimeout(() => controller.abort(), 15000);



    employeeSelect.disabled = true;



    employeeRetry.hidden = true;



    employeeStatus.textContent = 'Memuat Employee dari Assignment Project dan periode efektif…';



    employeeStatus.setAttribute('role', 'status');



    rangeLabel.textContent = 'Mengambil cutoff Project…';







    const url = new URL(root.dataset.projectEmployeesEndpoint, location.origin);



    url.searchParams.set('site_id', siteId);



    url.searchParams.set('period', periodInput.value);



    try {



      const payload = await getJson(url, controller.signal);



      if (generation !== employeeGeneration) return;



      if (!/^\d{4}-\d{2}-\d{2}$/.test(payload.meta?.period_start || '') || !/^\d{4}-\d{2}-\d{2}$/.test(payload.meta?.period_end || '')) {



        throw new Error('Rentang Payroll Project tidak tersedia.');



      }



      employees = Array.isArray(payload.data) ? payload.data : [];



      periodMeta = payload.meta || null;



      const range = formatRange(periodMeta?.period_start, periodMeta?.period_end);



      rangeLabel.textContent = `Periode efektif ${range}`;



      employeeSelect.replaceChildren(option('', employees.length ? 'Pilih Employee' : 'Tidak ada Employee pada periode ini'));



      employees.forEach(employee => {
        const id = String(employee.id);
        const ptkpLabel = employee.ptkp_status ? ` · PTKP: ${employee.ptkp_status}` : '';
        const label = `${employee.name || 'Employee'}${ptkpLabel} · ID ${id}`;
        const choice = option(id, label);
        choice.dataset.employeeEmail = employee.email || '';
        employeeSelect.append(choice);
      });
      renderBulkEmployeeList(employeeBulkSearch?.value || '');



      employeeSelect.disabled = employees.length === 0;



      employeeStatus.textContent = employees.length



        ? ''



        : 'Tidak ada Employee dengan Assignment yang mencakup periode efektif ini.';



      if (preserveEmployeeId && employees.some(item => String(item.id) === String(preserveEmployeeId))) {



        employeeSelect.value = String(preserveEmployeeId);



        if (!requestPolicyScope('employee', employeeSelect.value)) {



          employeeSelect.value = '';



          employeeStatus.textContent = 'Perubahan policy belum disimpan. Pilih Employee kembali setelah menyimpan atau membuang perubahan.';



          return;



        }



        selectedEmployeeId = employeeSelect.value;



        updatePanels();



        notifyProfileSelection();



        await loadAttendance();



      } else if (preserveEmployeeId) {



        employeeStatus.textContent = 'Employee sebelumnya tidak memiliki Assignment pada periode baru. Pilih Employee yang tersedia.';



      }



    } catch (error) {



      if (generation !== employeeGeneration) return;



      employees = [];



      periodMeta = null;



      employeeSelect.replaceChildren(option('', 'Daftar Employee gagal dimuat'));



      employeeSelect.disabled = true;



      employeeStatus.textContent = `Daftar Employee tidak dapat dimuat: ${error.name === 'AbortError' ? 'waktu tunggu habis.' : error.message} Coba muat ulang.`;



      employeeStatus.setAttribute('role', 'alert');



      employeeRetry.hidden = false;



    } finally {



      clearTimeout(timeout);



      if (generation === employeeGeneration) employeeSelect.disabled = employees.length === 0;



    }



  }







  async function loadAttendance() {



    const employee = employees.find(item => String(item.id) === String(employeeSelect.value));



    selectedEmployeeId = employee ? String(employee.id) : '';



    if (!employee || !periodMeta?.period_start || !periodMeta?.period_end) {



      clearAttendance();



      return;



    }







    ++attendanceGeneration;



    attendanceController?.abort();



    const generation = attendanceGeneration;



    attendanceController = new AbortController();



    const controller = attendanceController;



    const timeout = setTimeout(() => controller.abort(), 15000);



    attendancePanel.hidden = false;



    attendanceRetry.disabled = true;



    ['pdScopeScheduledDays', 'pdScopeObservedDays', 'pdScopeFinalDays']



      .forEach(id => { root.querySelector(`#${id}`).textContent = '—'; });



    root.querySelector('#pdScopeAttendanceEmployee').textContent = `${employee.name || 'Employee'} · ID ${employee.id}`;



    attendanceStatus.textContent = 'Memuat rekap dari Attendance…';



    attendanceStatus.setAttribute('role', 'status');







    const url = new URL(root.dataset.attendanceEndpoint, location.origin);



    url.searchParams.set('site_id', siteId);



    url.searchParams.set('employee_id', String(employee.id));



    url.searchParams.set('start_date', periodMeta.period_start);



    url.searchParams.set('end_date', periodMeta.period_end);



    try {



      const payload = await getJson(url, controller.signal);



      if (generation !== attendanceGeneration) return;



      const data = payload.data;



      const schedule = data.schedule || {};



      const attendance = data.attendance || {};



      root.querySelector('#pdScopeScheduledDays').textContent = schedule.available ? String(schedule.scheduled_work_days) : '—';



      root.querySelector('#pdScopeObservedDays').textContent = attendance.available ? String(attendance.observed_present_days) : '—';



      root.querySelector('#pdScopeFinalDays').textContent = attendance.final_summary ? String(attendance.final_summary.present_days) : '—';



      attendanceStatus.textContent = `${data.period_start} → ${data.period_end}. ` +



        (data.database_available ? 'Sumber database Attendance. ' : 'Sumber database Attendance belum lengkap. ') +



        (attendance.status === 'FINAL'



          ? 'Attendance final tersedia; approval/lock Timesheet dan Overtime tetap diperlukan.'



          : `Attendance belum final lengkap (${attendance.final_calculation_days || 0} hari final). Check-in adalah bukti operasional sementara.`) +



        (schedule.unresolved_days ? ` ${schedule.unresolved_days} hari roster perlu ditinjau.` : '');



    } catch (error) {



      if (generation !== attendanceGeneration) return;



      attendanceStatus.textContent = `Rekap Attendance tidak dapat dimuat: ${error.name === 'AbortError' ? 'waktu tunggu habis.' : error.message} Coba muat ulang. Jumlah hadir belum tersedia.`;



      attendanceStatus.setAttribute('role', 'alert');



    } finally {



      clearTimeout(timeout);



      if (generation === attendanceGeneration) attendanceRetry.disabled = false;



    }



  }







  const reviewLabels = {



    pay_date: 'Tanggal bayar', rounding: 'Pembulatan', absence_method: 'Metode absen',



    tax_method: 'Metode PPh21', tax_rule_reference: 'Referensi aturan PPh21',



    bpjs_rule_reference: 'Referensi aturan BPJS',



  };



  function reviewMessage(text) {



    const row = element('tr');



    row.append(element('td', text, { colspan: '6' }));



    return row;



  }



  function reviewDetails(draft) {



    const details = element('details');



    details.append(element('summary', 'Lihat policy'));



    const list = element('ul');



    const policy = draft.project_policy || {};



    list.append(element('li', `Project Schedule: ${policy.project_schedule_days || 'Open'} hari · ${policy.project_schedule_status || 'UNRESOLVED'}`));



    list.append(element('li', `Corp Rate: ${policy.corp_rate_formula || 'Open'} · ${policy.corp_rate_status || 'UNRESOLVED'}`));



    list.append(element('li', `Daily: ${policy.daily_treatment || 'Open'} · ${policy.daily_status || 'UNRESOLVED'}`));



    list.append(element('li', `Lembur eksternal: ${policy.external_overtime_treatment || 'Open'} · ${policy.external_overtime_status || 'UNRESOLVED'}`));



    if (policy.source_reference) list.append(element('li', `Bukti policy: ${policy.source_reference}`));



    Object.entries(reviewLabels).forEach(([key, label]) => {



      const value = key === 'bpjs_rule_reference'
        ? (draft.bpjs_official ? 'Peraturan resmi BPJS PPU 2026' : '') : draft.settings[key];



      list.append(element('li', `${label}: ${!value || value === 'UNRESOLVED' ? 'Belum diverifikasi' : value}`));



    });



    if (draft.pph21_official) {
      const tax = draft.pph21_official;
      list.append(element('li', `PPh21 resmi · ${tax.period}: ${tax.ready ? 'setup lengkap' : 'perlu dilengkapi'}`));
      tax.pending.forEach(message => list.append(element('li', message)));
    }
    if (draft.bpjs_official) {
      const bpjs = draft.bpjs_official;
      list.append(element('li', `BPJS resmi 2026 · ${bpjs.period}: ${bpjs.ready ? 'setup lengkap' : 'perlu dilengkapi'}`));
      bpjs.pending.forEach(message => list.append(element('li', message)));
    } else list.append(element('li', 'BPJS resmi 2026 belum disimpan; parameter legacy tidak menjadi aturan hitung.'));



    (draft.components || []).forEach(component => {



      const state = component.mode === 'UNRESOLVED' ? 'perlu verifikasi' : component.mode === 'CANONICAL' ? 'sumber operasional' : 'referensi saja';



      list.append(element('li', `${component.name}: ${state}${component.reference ? ` — ${component.reference}` : ''}`));



    });



    details.append(list);



    return details;



  }







  async function loadReviewDrafts() {



    const generation = ++reviewGeneration;



    const period = periodInput.value;



    if (!/^\d{4}-\d{2}$/.test(period)) {



      reviewStatus.textContent = 'Pilih bulan periode yang valid.';



      reviewRows.replaceChildren();



      return;



    }



    reviewRows.replaceChildren(reviewMessage('Memuat riwayat konfigurasi…'));



    reviewStatus.textContent = siteId



      ? 'Memuat riwayat konfigurasi untuk Project terpilih…'



      : 'Memuat riwayat konfigurasi seluruh Project tenant…';



    reviewReload.disabled = true;



    const url = new URL(root.dataset.reviewEndpoint, location.origin);



    url.searchParams.set('period', period);



    if (siteId) url.searchParams.set('site_id', siteId);



    try {



      const payload = await getJson(url);



      if (generation !== reviewGeneration) return;



      const allDrafts = Array.isArray(payload.data?.drafts) ? payload.data.drafts : [];



      const drafts = allDrafts.filter(draft => {

        if (activeScope === 'project') {

          return (draft.scope || '').toUpperCase() === 'PROJECT';

        } else {

          if (selectedEmployeeId) {

            return (draft.scope || '').toUpperCase() === 'EMPLOYEE' && String(draft.employee_id) === String(selectedEmployeeId);

          }

          return (draft.scope || '').toUpperCase() === 'EMPLOYEE';

        }

      });



      reviewRows.replaceChildren();



      const reviewBadge = root.querySelector('#pdReviewScopeBadge');

      if (reviewBadge) {

        if (activeScope === 'project') {

          reviewBadge.textContent = 'Riwayat Setup: Project';

          reviewBadge.className = 'exec-badge-pill exec-badge-pill--blue';

        } else {

          const emp = employees.find(item => String(item.id) === selectedEmployeeId);

          reviewBadge.textContent = emp ? `Riwayat Setup: Employee (${emp.name || `ID ${emp.id}`})` : 'Riwayat Setup: Employee';

          reviewBadge.className = 'exec-badge-pill exec-badge-pill--purple';

        }

      }



      if (!drafts.length) {



        const scopeEmptyMsg = activeScope === 'project'

          ? (siteId ? 'Belum ada riwayat setup policy untuk Project terpilih pada periode ini.' : 'Belum ada riwayat setup policy Project pada periode ini.')

          : (selectedEmployeeId ? 'Belum ada riwayat setup policy untuk Employee ini pada periode ini.' : 'Belum ada riwayat setup policy Employee pada periode ini.');



        reviewRows.append(reviewMessage(scopeEmptyMsg));



        reviewStatus.textContent = `Tidak ada riwayat setup untuk scope ${activeScope === 'project' ? 'Project' : 'Employee'}${siteId ? ' di Project terpilih' : ''} pada periode ${period}.`;



        return;



      }



      drafts.forEach(draft => {



        const row = element('tr');



        const scopeLabel = draft.scope === 'EMPLOYEE'



          ? `Employee · ${draft.employee_name || `ID ${draft.employee_id}`} · ${draft.site_name}`



          : `Project · ${draft.site_name}`;



        row.append(element('td', scopeLabel));



        row.append(element('td', `${draft.effective_from} — ${draft.effective_to}`));



        row.append(element('td', `v${draft.version_no} · ${draft.state}`));



        row.append(element('td', `${draft.project_policy_open_count} policy terbuka · ${draft.component_counts.unresolved} komponen belum ditetapkan · ${draft.bpjs_programs.filter(item => item.status === 'OPEN').length} program BPJS terbuka`));



        row.append(element('td', `${draft.rate_setup_count} rate setup · ${draft.employee_link_count} employee link`));



        const detail = element('td');



        detail.append(reviewDetails(draft));



        row.append(detail);



        reviewRows.append(row);



      });



      reviewStatus.textContent = `${drafts.length} draft policy ditemukan untuk ${siteId ? 'Project terpilih, ' : ''}periode ${period}. Konfigurasi tersimpan siap ditinjau dan digunakan untuk kalkulasi.`;



    } catch (error) {



      if (generation !== reviewGeneration) return;



      reviewRows.replaceChildren(reviewMessage('Riwayat setup tidak dapat dimuat. Coba muat ulang.'));



      reviewStatus.textContent = `Gagal memuat riwayat setup: ${error.message}`;



    } finally {



      if (generation === reviewGeneration) reviewReload.disabled = false;



    }



  }







  binderButtons.forEach(button => button.addEventListener('click', () => setBinder(button.dataset.pdBinderTab)));



  root.querySelector('.pd-binder-nav')?.addEventListener('keydown', event => {



    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;



    const index = binderButtons.indexOf(document.activeElement);



    if (index < 0) return;



    event.preventDefault();



    const next = event.key === 'Home' ? 0 : event.key === 'End' ? binderButtons.length - 1



      : (index + (event.key === 'ArrowRight' ? 1 : -1) + binderButtons.length) % binderButtons.length;



    binderButtons[next].focus();



    setBinder(binderButtons[next].dataset.pdBinderTab);



  });



  scopeInputs.forEach(input => input.addEventListener('change', () => {



    if (input.checked) setScope(input.dataset.pdSetupScope);



  }));



  document.querySelectorAll('[data-payroll-employee-scope]').forEach(button => {



    button.addEventListener('click', () => setScope('employee'));



  });



  employeeSelect.addEventListener('change', () => {



    const nextEmployeeId = String(employeeSelect.value || '');



    if (!requestPolicyScope('employee', nextEmployeeId)) {



      employeeSelect.value = selectedEmployeeId;



      return;



    }



    selectedEmployeeId = nextEmployeeId;



    updatePanels();



    notifyProfileSelection();

    loadAttendance();

  });

  function renderBulkEmployeeList(filterText = '') {
    if (!employeeBulkList) return;
    employeeBulkList.replaceChildren();
    const term = (filterText || '').trim().toLowerCase();
    let visibleCount = 0;

    employees.forEach(employee => {
      const id = String(employee.id);
      const name = employee.name || 'Employee';
      const ptkp = employee.ptkp_status || '-';
      const rawMarital = (employee.status_nikah || '').trim();
      let maritalLabel = 'Belum Menikah';
      if (rawMarital) {
        const s = rawMarital.toLowerCase();
        if (['married', 'menikah', 'kawin', 'k'].includes(s)) maritalLabel = 'Menikah';
        else if (['single', 'lajang', 'belum menikah', 'belum_kawin', 'tk'].includes(s)) maritalLabel = 'Belum Menikah';
        else if (['divorced', 'cerai', 'janda', 'duda'].includes(s)) maritalLabel = 'Cerai';
        else maritalLabel = rawMarital.charAt(0).toUpperCase() + rawMarital.slice(1);
      }
      const depCount = Math.max(0, parseInt(employee.number_of_dependents ?? 0, 10) || 0);
      const depLabel = `${depCount} Tanggungan`;
      const positionName = (employee.position_name || employee.job_title || '').trim();
      const positionLabel = positionName || 'Tanpa Jabatan';

      if (term && !name.toLowerCase().includes(term) && !ptkp.toLowerCase().includes(term) && !maritalLabel.toLowerCase().includes(term) && !depLabel.toLowerCase().includes(term) && !positionName.toLowerCase().includes(term)) {
        return;
      }
      visibleCount++;

      const label = document.createElement('label');
      label.className = 'pd-employee-bulk-option';
      label.dataset.employeeId = id;

      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.value = id;
      checkbox.className = 'pd-employee-bulk-checkbox';
      checkbox.checked = selectedEmployeeIds.includes(id);

      checkbox.addEventListener('change', () => {
        if (checkbox.checked) {
          if (!selectedEmployeeIds.includes(id)) selectedEmployeeIds.push(id);
        } else {
          selectedEmployeeIds = selectedEmployeeIds.filter(x => x !== id);
        }
        syncBulkState();
      });

      const info = document.createElement('div');
      const strong = document.createElement('strong');
      strong.className = 'pd-employee-bulk-name';
      strong.textContent = name;
      const meta = document.createElement('span');
      meta.className = 'pd-employee-bulk-meta';
      meta.textContent = `${positionLabel} · ${maritalLabel} · ${depLabel}`;
      info.append(strong, meta);

      const tags = document.createElement('div');
      const ptkpBadge = document.createElement('span');
      ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue pd-employee-bulk-ptkp';
      ptkpBadge.textContent = `PTKP: ${ptkp}`;
      tags.append(ptkpBadge);

      label.append(checkbox, info, tags);
      employeeBulkList.append(label);
    });

    if (employeeBulkEmpty) {
      employeeBulkEmpty.hidden = visibleCount > 0;
      if (visibleCount === 0 && employees.length > 0) {
        employeeBulkEmpty.textContent = `Tidak ada Employee yang cocok dengan "${filterText}".`;
      } else if (employees.length === 0) {
        employeeBulkEmpty.textContent = 'Tidak ada Employee dengan Assignment yang mencakup periode efektif ini.';
      }
    }
    updateBulkSelectAllState();
  }

  function syncBulkState() {
    const count = selectedEmployeeIds.length;
    if (employeeBulkCount) {
      employeeBulkCount.textContent = `${count} dipilih`;
    }
    if (employeeModeStatusBadge) {
      employeeModeStatusBadge.textContent = `${count} Employee Dipilih`;
    }
    updateBulkSelectAllState();
    updatePanels();
    if (activeScope === 'employee' && employeeMode === 'bulk') {
      requestPolicyScope('employee', '', 'bulk', selectedEmployeeIds);
    }
  }

  function updateBulkSelectAllState() {
    if (!employeeBulkSelectAll || !employeeBulkList) return;
    const visibleCheckboxes = [...employeeBulkList.querySelectorAll('.pd-employee-bulk-checkbox')];
    if (visibleCheckboxes.length === 0) {
      employeeBulkSelectAll.checked = false;
      employeeBulkSelectAll.indeterminate = false;
      employeeBulkSelectAll.disabled = true;
    } else {
      employeeBulkSelectAll.disabled = false;
      const allChecked = visibleCheckboxes.every(cb => cb.checked);
      const someChecked = visibleCheckboxes.some(cb => cb.checked);
      employeeBulkSelectAll.checked = allChecked;
      employeeBulkSelectAll.indeterminate = !allChecked && someChecked;
    }
  }

  if (employeeBulkSelectAll) {
    employeeBulkSelectAll.addEventListener('change', () => {
      const checked = employeeBulkSelectAll.checked;
      const visibleCheckboxes = [...employeeBulkList.querySelectorAll('.pd-employee-bulk-checkbox')];
      visibleCheckboxes.forEach(cb => {
        cb.checked = checked;
        const id = cb.value;
        if (checked) {
          if (!selectedEmployeeIds.includes(id)) selectedEmployeeIds.push(id);
        } else {
          selectedEmployeeIds = selectedEmployeeIds.filter(x => x !== id);
        }
      });
      syncBulkState();
    });
  }

  if (employeeBulkSearch) {
    employeeBulkSearch.addEventListener('input', () => {
      renderBulkEmployeeList(employeeBulkSearch.value);
    });
  }

  function setEmployeeMode(mode) {
    employeeMode = mode === 'bulk' ? 'bulk' : 'single';
    if (employeeModeToggle && employeeModeToggle.checked !== (employeeMode === 'bulk')) {
      employeeModeToggle.checked = employeeMode === 'bulk';
    }
    if (employeeModeToggleLabel) {
      employeeModeToggleLabel.textContent = employeeMode === 'bulk'
        ? 'Mode Bulk: Aktif'
        : 'Mode Bulk: Nonaktif (1 Employee)';
    }
    syncScopeInputs();
    if (bulkEmployeeCard) bulkEmployeeCard.hidden = employeeMode !== 'bulk';
    if (personalEmployeeCard) personalEmployeeCard.hidden = employeeMode === 'bulk';
    if (employeeSingleContainer) employeeSingleContainer.hidden = employeeMode === 'bulk';
    if (employeeBulkContainer) employeeBulkContainer.hidden = employeeMode !== 'bulk';
    if (employeeModeStatusBadge) {
      employeeModeStatusBadge.textContent = employeeMode === 'bulk'
        ? `${selectedEmployeeIds.length} Employee Dipilih`
        : (selectedEmployeeId ? '1 Employee Terpilih' : '1 Employee Aktif');
      employeeModeStatusBadge.className = 'exec-badge-pill ' + (employeeMode === 'bulk' ? 'exec-badge-pill--purple' : 'exec-badge-pill--blue');
    }
    if (employeeScopeSubtitle) {
      employeeScopeSubtitle.textContent = employeeMode === 'bulk'
        ? 'Pilih beberapa Employee sekaligus untuk mengonfigurasi policy dan tarif standar secara massal.'
        : 'Pilih Employee untuk melihat rekap Attendance & mengonfigurasi policy individual.';
    }
    if (employeeMode === 'bulk') {
      if (attendancePanel) attendancePanel.hidden = true;
      renderBulkEmployeeList(employeeBulkSearch?.value || '');
    } else {
      if (selectedEmployeeId) {
        loadAttendance(selectedEmployeeId);
      }
    }
    notifyProfileSelection();
    updatePanels();
    if (activeScope === 'employee') {
      if (employeeMode === 'bulk') {
        requestPolicyScope('employee', '', 'bulk', selectedEmployeeIds);
      } else {
        requestPolicyScope('employee', selectedEmployeeId, 'single');
      }
    }
  }

  if (employeeModeToggle) {
    employeeModeToggle.addEventListener('change', () => {
      setEmployeeMode(employeeModeToggle.checked ? 'bulk' : 'single');
    });
  }



  employeeRetry.addEventListener('click', () => loadEmployees(selectedEmployeeId));



  attendanceRetry.addEventListener('click', loadAttendance);



  reviewReload.addEventListener('click', loadReviewDrafts);







  let lastAcceptedCompensationPeriod = periodInput.value;

  periodInput.addEventListener('change', () => {



    const requestedPeriod = periodInput.value;

    if (!window.dispatchEvent(new CustomEvent('payroll-compensation-period-change',
      {detail: {period: requestedPeriod}, cancelable: true}))) {
      periodInput.value = lastAcceptedCompensationPeriod;
      return;
    }



    window.dispatchEvent(new CustomEvent('payroll-context-period-change', {



      detail: { period: requestedPeriod },



    }));



    if (periodInput.value !== requestedPeriod) {
      lastAcceptedCompensationPeriod = periodInput.value;
      return;
    }

    lastAcceptedCompensationPeriod = requestedPeriod;



    loadReviewDrafts();



    if (activeBinder === 'policy' && activeScope === 'employee') loadEmployees(selectedEmployeeId);



  });



  window.addEventListener('payroll-context-period-reverted', event => {



    periodInput.value = event.detail.period;

    lastAcceptedCompensationPeriod = periodInput.value;



    loadReviewDrafts();



    if (activeBinder === 'policy' && activeScope === 'employee') loadEmployees(selectedEmployeeId);



  });







  if (!siteId) {



    employeeSelect.disabled = true;



    employeeStatus.textContent = 'Pilih satu Project pada filter Payroll di atas sebelum memilih Employee.';



  }



  setBinder('policy');



  setScope('project');



})();



