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



  const employeeStatus = root.querySelector('#pdScopeEmployeeStatus');
  const employeeRetry = root.querySelector('#pdScopeEmployeeRetry');
  const bulkEmployeeCard = root.querySelector('#pdBulkEmployeeScopeCard');
  const employeeBulkContainer = root.querySelector('#pdEmployeeBulkContainer');
  const employeeBulkList = root.querySelector('#pdEmployeeBulkList');
  const employeeBulkSelectAll = root.querySelector('#pdEmployeeBulkSelectAll');
  const employeeBulkReset = root.querySelector('#pdEmployeeBulkReset');
  const employeeBulkCount = root.querySelector('#pdEmployeeBulkCount');
  const employeeBulkSearch = root.querySelector('#pdEmployeeBulkSearch');
  const employeeBulkEmpty = root.querySelector('#pdEmployeeBulkEmpty');
  const employeeScopeModeText = root.querySelector('#pdEmployeeScopeModeText');
  const employeeReadinessCallout = root.querySelector('#pdEmployeeScopeReadinessCallout');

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
  let pendingSingleSelectId = '';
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

    const count = selectedEmployeeIds.length;
    const isBulk = activeScope === 'employee' && count > 1;
    const isPersonal = activeScope === 'employee' && count === 1;
    const hasEmployeeTarget = activeScope === 'employee' && count > 0;
    employeeMode = isBulk ? 'bulk' : 'single';
    selectedEmployeeId = isPersonal ? selectedEmployeeIds[0] : '';

    if (bulkEmployeeCard) bulkEmployeeCard.hidden = activeScope !== 'employee';
    if (employeeBulkContainer) employeeBulkContainer.hidden = activeScope !== 'employee';
    if (employeeBulkReset) employeeBulkReset.hidden = count === 0;
    if (employeeReadinessCallout && !isPersonal) employeeReadinessCallout.style.display = 'none';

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

    const PERSONAL_COMPONENTS = ['LOAN', 'LOAN_OFFICE', 'WAGELY', 'GAJIKU', 'POTONGAN_LAIN', 'BACKPAY_CANDIDATE', 'LOGISTICS_REGISTRATION', 'APPROVED_OVERTIME'];
    const PERSONAL_ONLY_COMPENSATION_IDS = ['payrollBaseCompensationEmployee', 'payrollDailyAllowanceEmployee', 'payrollTransportEmployee', 'payrollOtherEmployee', 'payrollThrEmployee', 'payrollOvertimeDutyRateEmployee'];
    const personalMsg = 'Pilih tepat 1 Employee untuk melihat atau menginput field ini';

    profileCard.querySelectorAll('[data-employee-component]').forEach(el => {
      el.hidden = activeScope !== 'employee';
      const isPersonalField = el.dataset.personalField === 'true' || PERSONAL_COMPONENTS.includes(el.dataset.employeeComponent);
      const hint = el.querySelector('.field-hint');

      el.querySelectorAll('input, select').forEach(inp => {
        const isCompPersonalOnly = PERSONAL_ONLY_COMPENSATION_IDS.includes(inp.id);
        if (isBulk && (isPersonalField || isCompPersonalOnly)) {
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
        if (isBulk && isPersonalField) {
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
      salaryBaseInput.required = isPersonal;
      salaryBaseInput.disabled = activeScope !== 'employee' || !hasEmployeeTarget;
    }

    if (employeeScopeModeText) {
      if (isPersonal) {
        const emp = employees.find(item => String(item.id) === selectedEmployeeId);
        const empName = emp?.name || `ID ${selectedEmployeeId}`;
        employeeScopeModeText.innerHTML = '';
        const strong = document.createElement('strong');
        strong.textContent = 'Mode Personal Aktif: ';
        const nameStrong = document.createElement('strong');
        nameStrong.textContent = empName;
        employeeScopeModeText.append(strong, 'Konfigurasi individual untuk ', nameStrong, '. Seluruh field spesifik personal terbuka dan rekap Attendance ditampilkan.');
      } else if (isBulk) {
        employeeScopeModeText.innerHTML = '';
        const strong = document.createElement('strong');
        strong.textContent = `Mode Bulk Aktif (${count} Employee): `;
        employeeScopeModeText.append(strong, 'Form berfungsi sebagai template massal. Field khusus personal dinonaktifkan (abu-abu) agar data individu masing-masing Employee tidak tertimpa.');
      } else {
        employeeScopeModeText.innerHTML = '';
        const strong = document.createElement('strong');
        strong.textContent = 'Panduan Scope: ';
        employeeScopeModeText.append(strong, 'Pilih ', Object.assign(document.createElement('strong'), {textContent: '1 Employee'}), ' untuk konfigurasi ', Object.assign(document.createElement('strong'), {textContent: 'Personal'}), ' lengkap, atau pilih ', Object.assign(document.createElement('strong'), {textContent: '> 1 Employee'}), ' untuk konfigurasi ', Object.assign(document.createElement('strong'), {textContent: 'Bulk Massal'}), '.');
      }
    }



    const generateSection = profileCard.querySelector('#pdEmployeeGenerateSection');

    const projectBanner = profileCard.querySelector('#pdProjectGenerateBanner');
    const generateBtn = profileCard.querySelector('#btnGeneratePayroll');

    if (generateSection) generateSection.hidden = activeScope !== 'employee';

    if (projectBanner) projectBanner.hidden = activeScope !== 'project';

    if (generateBtn) {
      // Generate button is permanently removed from Personal/Employee scope per 1-pintu rule on Analisa Data
      generateBtn.hidden = true;
      generateBtn.style.display = 'none';
      generateBtn.disabled = true;
    }

    const scopeBadge = document.getElementById('pdPolicyScopeBadge');
    const activeBadge = document.getElementById('pdPolicyActiveBadge');

    if (scopeBadge) {
      if (activeScope === 'employee') {
        if (isBulk) {
          scopeBadge.textContent = `Scope: Bulk Employee (${count} Dipilih)`;
          scopeBadge.className = 'exec-badge-pill exec-badge-pill--purple';
          scopeBadge.title = `Policy massal untuk ${count} Employee terpilih`;
        } else if (isPersonal) {
          const emp = employees.find(item => String(item.id) === selectedEmployeeId);
          scopeBadge.textContent = `Scope: Personal (${emp?.name || `ID ${selectedEmployeeId}`})`;
          scopeBadge.className = 'exec-badge-pill exec-badge-pill--purple';
          scopeBadge.title = `Policy individual untuk ${emp?.name || `ID ${selectedEmployeeId}`}`;
        } else {
          scopeBadge.textContent = 'Scope: Bulk Employee (0 Dipilih)';
          scopeBadge.className = 'exec-badge-pill exec-badge-pill--amber';
          scopeBadge.title = 'Pilih 1 Employee untuk Personal atau >1 Employee untuk Bulk';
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
          profileBadge.textContent = `Scope: Bulk Employee (${count} Dipilih)`;
          profileBadge.className = 'exec-badge-pill exec-badge-pill--purple';
          profileSubtitle.textContent = `Konfigurasi komponen massal untuk ${count} personil penempatan terpilih.`;
        } else if (isPersonal) {
          const emp = employees.find(item => String(item.id) === selectedEmployeeId);
          profileBadge.textContent = `Override Employee (${emp?.name || `ID ${selectedEmployeeId}`})`;
          profileBadge.className = 'exec-badge-pill exec-badge-pill--amber';
          profileSubtitle.textContent = `Profil Existing milik ${emp?.name || 'Employee'}; seluruh field personal aktif.`;
        } else {
          profileBadge.textContent = 'Scope: Bulk Employee';
          profileBadge.className = 'exec-badge-pill exec-badge-pill--amber';
          profileSubtitle.textContent = 'Pilih 1 Employee untuk profil personal atau beberapa Employee untuk konfigurasi massal.';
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

    const toolbarScope = document.getElementById('pdToolbarScopeDisplay');
    if (toolbarScope) {
      if (activeScope === 'project') {
        toolbarScope.textContent = 'Project Level';
      } else if (isPersonal) {
        toolbarScope.textContent = 'Personal Employee Level';
      } else {
        toolbarScope.textContent = 'Bulk Employee Level';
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

    if (activeScope === 'employee') loadEmployees(selectedEmployeeIds);

  }







  function syncScopeInputs() {
    scopeInputs.forEach(input => {
      const scopeVal = input.dataset.pdSetupScope;
      if (scopeVal === 'project') {
        input.checked = (activeScope === 'project');
      } else if (scopeVal === 'bulk') {
        input.checked = (activeScope === 'employee');
      }
    });
  }

  function setScope(name) {
    const isEmployeeScope = (name === 'bulk' || name === 'employee' || name === 'personal') && Boolean(siteId);
    const nextScope = isEmployeeScope ? 'employee' : 'project';
    const nextMode = (nextScope === 'employee' && selectedEmployeeIds.length > 1) ? 'bulk' : 'single';
    const nextEmpId = (nextScope === 'employee' && selectedEmployeeIds.length === 1) ? selectedEmployeeIds[0] : '';

    if ((nextScope !== activeScope || nextMode !== employeeMode) &&
        !requestPolicyScope(nextScope, nextEmpId, nextMode, selectedEmployeeIds)) {
      syncScopeInputs();
      window.dispatchEvent(new Event('payroll-compensation-state-change'));
      return;
    }

    activeScope = nextScope;
    employeeMode = nextMode;
    selectedEmployeeId = nextEmpId;

    notifyProfileSelection();
    syncScopeInputs();
    updatePanels();
    loadReviewDrafts();

    if (activeScope === 'employee') {
      loadEmployees(selectedEmployeeIds);
    } else {
      cancelEmployeeRequests();
    }
  }







  async function loadEmployees(preserveSelection = []) {
    const preserveIds = Array.isArray(preserveSelection)
      ? preserveSelection.map(String).filter(Boolean)
      : (preserveSelection ? [String(preserveSelection)] : [...selectedEmployeeIds]);

    cancelEmployeeRequests();
    clearAttendance();
    selectedEmployeeId = '';
    selectedEmployeeIds = [];
    notifyProfileSelection();
    updatePanels();

    employees = [];
    periodMeta = null;

    if (employeeBulkList) employeeBulkList.replaceChildren();
    if (employeeBulkEmpty) {
      employeeBulkEmpty.hidden = false;
      employeeBulkEmpty.textContent = 'Memuat daftar Employee…';
    }
    if (employeeBulkSelectAll) employeeBulkSelectAll.disabled = true;

    if (!siteId) {
      if (employeeBulkEmpty) employeeBulkEmpty.textContent = 'Pilih Project terlebih dahulu.';
      employeeStatus.textContent = 'Pilih satu Project pada filter Payroll di atas.';
      return;
    }

    if (!validPeriod()) {
      if (employeeBulkEmpty) employeeBulkEmpty.textContent = 'Pilih periode Payroll yang valid.';
      employeeStatus.textContent = 'Pilih periode Payroll yang valid untuk memuat daftar Employee.';
      rangeLabel.textContent = 'Periode Project belum valid';
      return;
    }

    const generation = ++employeeGeneration;
    employeeController = new AbortController();
    const controller = employeeController;
    const timeout = setTimeout(() => controller.abort(), 15000);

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

      const targetIds = pendingSingleSelectId ? [pendingSingleSelectId] : preserveIds;
      pendingSingleSelectId = '';
      selectedEmployeeIds = targetIds.filter(id => employees.some(item => String(item.id) === id));

      renderBulkEmployeeList(employeeBulkSearch?.value || '');

      employeeStatus.textContent = employees.length
        ? ''
        : 'Tidak ada Employee dengan Assignment yang mencakup periode efektif ini.';

      if (targetIds.length && selectedEmployeeIds.length < targetIds.length) {
        employeeStatus.textContent = 'Sebagian atau seluruh Employee sebelumnya tidak memiliki Assignment pada periode baru.';
      }

      if (selectedEmployeeIds.length > 0) {
        const nextMode = selectedEmployeeIds.length > 1 ? 'bulk' : 'single';
        const nextSingleId = nextMode === 'single' ? selectedEmployeeIds[0] : '';
        if (!requestPolicyScope('employee', nextSingleId, nextMode, selectedEmployeeIds)) {
          selectedEmployeeIds = [];
          renderBulkEmployeeList(employeeBulkSearch?.value || '');
          employeeStatus.textContent = 'Perubahan policy belum disimpan. Pilih Employee kembali setelah menyimpan atau membuang perubahan.';
          updatePanels();
          notifyProfileSelection();
          return;
        }
        updatePanels();
        notifyProfileSelection();
        if (nextMode === 'single') {
          await loadAttendance();
        }
      } else {
        updatePanels();
        notifyProfileSelection();
      }
    } catch (error) {
      if (generation !== employeeGeneration) return;
      employees = [];
      periodMeta = null;
      selectedEmployeeIds = [];
      renderBulkEmployeeList('');
      employeeStatus.textContent = `Daftar Employee tidak dapat dimuat: ${error.name === 'AbortError' ? 'waktu tunggu habis.' : error.message} Coba muat ulang.`;
      employeeStatus.setAttribute('role', 'alert');
      employeeRetry.hidden = false;
    } finally {
      clearTimeout(timeout);
    }
  }







  async function loadAttendance() {

    const singleId = selectedEmployeeIds.length === 1 ? selectedEmployeeIds[0] : '';
    const employee = employees.find(item => String(item.id) === String(singleId));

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
          if (selectedEmployeeIds.length === 1) {
            return (draft.scope || '').toUpperCase() === 'EMPLOYEE' && String(draft.employee_id) === String(selectedEmployeeIds[0]);
          }
          if (selectedEmployeeIds.length > 1) {
            const selectedSet = new Set(selectedEmployeeIds.map(String));
            return (draft.scope || '').toUpperCase() === 'EMPLOYEE' && selectedSet.has(String(draft.employee_id));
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
    button.addEventListener('click', () => setScope('bulk'));
  });

  window.addEventListener('payroll-select-single-employee', event => {
    const empId = String(event.detail?.employee_id || '').trim();
    if (!empId || !siteId) return;
    if (activeScope !== 'employee') {
      pendingSingleSelectId = empId;
      setScope('bulk');
      return;
    }
    if (employees.some(item => String(item.id) === empId)) {
      applyEmployeeSelection([empId]);
    } else {
      pendingSingleSelectId = empId;
      loadEmployees([empId]);
    }
  });

  function applyEmployeeSelection(nextIds) {
    const cleanIds = [...new Set((nextIds || []).map(String).filter(Boolean))];
    const nextMode = cleanIds.length > 1 ? 'bulk' : 'single';
    const nextSingleId = nextMode === 'single' ? cleanIds[0] : '';

    if (!requestPolicyScope('employee', nextSingleId, nextMode, cleanIds)) {
      renderBulkEmployeeList(employeeBulkSearch?.value || '');
      return false;
    }

    selectedEmployeeIds = cleanIds;
    renderBulkEmployeeList(employeeBulkSearch?.value || '');
    syncBulkState();
    return true;
  }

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
        const nextIds = checkbox.checked
          ? (selectedEmployeeIds.includes(id) ? selectedEmployeeIds : [...selectedEmployeeIds, id])
          : selectedEmployeeIds.filter(x => x !== id);
        if (!applyEmployeeSelection(nextIds)) {
          checkbox.checked = selectedEmployeeIds.includes(id);
        }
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
      tags.className = 'pd-employee-bulk-actions';
      const ptkpBadge = document.createElement('span');
      ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue pd-employee-bulk-ptkp';
      ptkpBadge.textContent = `PTKP: ${ptkp}`;
      const personalBtn = document.createElement('button');
      personalBtn.type = 'button';
      const isActivePersonal = selectedEmployeeIds.length === 1 && selectedEmployeeIds[0] === id;
      personalBtn.className = `pd-employee-bulk-personal-btn${isActivePersonal ? ' is-active' : ''}`;
      personalBtn.dataset.employeeId = id;
      personalBtn.dataset.employeeEmail = employee.email || '';
      personalBtn.textContent = isActivePersonal ? 'Personal Aktif' : 'Pilih Personal';
      personalBtn.title = `Pilih hanya ${name} untuk mode Personal`;
      personalBtn.addEventListener('click', e => {
        e.preventDefault();
        e.stopPropagation();
        applyEmployeeSelection([id]);
      });
      tags.append(ptkpBadge, personalBtn);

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
    if (employeeBulkCount) {
      employeeBulkCount.textContent = `${selectedEmployeeIds.length} dipilih`;
    }
    updateBulkSelectAllState();
  }

  function syncBulkState() {
    const count = selectedEmployeeIds.length;
    if (employeeBulkCount) {
      employeeBulkCount.textContent = `${count} dipilih`;
    }
    updateBulkSelectAllState();
    updatePanels();
    if (activeScope === 'employee') {
      notifyProfileSelection();
      if (count === 1) {
        loadAttendance();
      } else {
        clearAttendance(count > 1 ? 'Rekap Attendance hanya tersedia saat memilih tepat 1 Employee.' : 'Pilih 1 Employee untuk melihat rekap Attendance.');
      }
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
      const visibleIds = [...employeeBulkList.querySelectorAll('.pd-employee-bulk-checkbox')].map(cb => cb.value);
      const nextIds = checked
        ? [...new Set([...selectedEmployeeIds, ...visibleIds])]
        : selectedEmployeeIds.filter(id => !visibleIds.includes(id));
      applyEmployeeSelection(nextIds);
    });
  }

  if (employeeBulkReset) {
    employeeBulkReset.addEventListener('click', () => {
      applyEmployeeSelection([]);
    });
  }

  if (employeeBulkSearch) {
    employeeBulkSearch.addEventListener('input', () => {
      renderBulkEmployeeList(employeeBulkSearch.value);
    });
  }

  employeeRetry.addEventListener('click', () => loadEmployees(selectedEmployeeIds));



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



    if (activeScope === 'employee') loadEmployees(selectedEmployeeIds);



  });



  window.addEventListener('payroll-context-period-reverted', event => {



    periodInput.value = event.detail.period;

    lastAcceptedCompensationPeriod = periodInput.value;



    loadReviewDrafts();



    if (activeScope === 'employee') loadEmployees(selectedEmployeeIds);



  });







  if (!siteId) {
    employeeStatus.textContent = 'Pilih satu Project pada filter Payroll di atas sebelum memilih Employee.';
  }



  setBinder('policy');



  setScope('project');



})();



