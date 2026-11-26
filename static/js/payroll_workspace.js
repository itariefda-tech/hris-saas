(function() {



  const workspace = document.getElementById('payrollWorkspace');



  if (!workspace || workspace.dataset.initialized) return;



  workspace.dataset.initialized = 'true';



  const payrollCsrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';



  const payrollInitialScope = new URLSearchParams(window.location.search);



  const payrollEnabled = true;



  const payrollCanManage = workspace.dataset.canManage === 'true';



  const payrollCanApprove = workspace.dataset.canApprove === 'true';



  const payrollSiteId = workspace.dataset.siteId || '';



  function projectUrl(path) {



    const url = new URL(path, location.origin);



    if (payrollSiteId) url.searchParams.set('site_id', payrollSiteId);



    return `${url.pathname}${url.search}`;



  }



  let currentPayrollId = null;
  let currentPayrollTunjangan = 0;



  let profileRequest = 0, profileController, profileReady = false, profileBusy = false;



  let selectedProfileEmployeeEmail = '', selectedProfileEmployeeId = '';
  let selectedProfileEmployeeIds = [];
  let earningSourceRequest = 0, earningSourceController;



  let savedProfileSignature = null, savedProfileAt = '';
  let loadedProfileAllowances = {};



  function currentProfileSignature() {



    const {site_id, period, ...profile} = payrollGenerateProfilePayload();



    return JSON.stringify(profile);



  }



  function updateProfileSaveStatus() {



    const status = document.getElementById('payrollProfileSaveStatus');



    if (!status) return;



    const isProjectScope = Boolean(document.querySelector('[data-pd-setup-scope="project"]')?.checked);



    if (isProjectScope) {



      status.textContent = 'Scope: Fallback Project · Draft per Jabatan';



      status.dataset.state = 'saved';



      return;



    }

    if (selectedProfileEmployeeIds.length > 1) {

      status.textContent = `Mode Bulk · ${selectedProfileEmployeeIds.length} Employee dipilih`;

      status.dataset.state = 'idle';

      return;

    }



    if (!selectedProfileEmployeeEmail) {



      status.textContent = 'Pilih Employee';



      status.dataset.state = 'idle';



    } else if (!profileReady) {



      status.textContent = 'Profil belum dimuat';



      status.dataset.state = 'idle';



    } else if (!savedProfileSignature) {



      status.textContent = 'Belum tersimpan';



      status.dataset.state = 'idle';



    } else if (currentProfileSignature() !== savedProfileSignature) {



      status.textContent = 'Perubahan profil belum disimpan';



      status.dataset.state = 'warning';



    } else {



      status.textContent = `Log Saved · ${savedProfileAt}`;



      status.dataset.state = 'saved';



    }



  }



  function syncProfileControls() {



    const form = document.getElementById('payrollGenerateForm');



    if (!form) return;



    const isProjectScope = Boolean(document.querySelector('[data-pd-setup-scope="project"]')?.checked);
    const isBulkMode = !isProjectScope && selectedProfileEmployeeIds.length > 1;
    const PERSONAL_ONLY_COMP_IDS = new Set([
      'payrollBaseCompensationEmployee',
      'payrollDailyAllowanceEmployee',
      'payrollTransportEmployee',
      'payrollOtherEmployee',
      'payrollThrEmployee',
      'payrollLessSalaryEmployee',
      'payrollOvertimeDutyRateEmployee',
    ]);

    form.querySelectorAll('input, select, button').forEach(control => {
      if (control.id === 'btnOpenOvertimeAllowanceInfo' || control.classList.contains('pd-field-info-btn')) {
        control.disabled = false;
        return;
      }

      if (control.closest('[data-project-component], #pdProjectRatesCard, #pdProjectFixOtCard')) {
        control.disabled = isProjectScope ? (!payrollCanManage || profileBusy || document.getElementById('gmiDesign')?.dataset.projectCompCanSave !== 'true') : true;
        return;
      }

      if (control.closest('[data-personal-field="true"]')) {
        if (isProjectScope || isBulkMode) {
          control.disabled = true;
          return;
        }
      }

      if (control.closest('[data-compensation-draft-field]')) {
        if (isProjectScope || (isBulkMode && PERSONAL_ONLY_COMP_IDS.has(control.id))) {
          control.disabled = true;
          return;
        }
        if (isBulkMode) {
          control.disabled = !payrollCanManage || profileBusy;
          return;
        }
        const row = control.closest('[data-compensation-draft-field]');
        control.disabled = !payrollCanManage || row.dataset.compBusy === 'true' || control.dataset.compReadonly === 'true' || !selectedProfileEmployeeEmail;
        return;
      }

      if (isProjectScope) {
        if (control.id === 'salaryBase' || control.id === 'payrollFixOtEmployee' || control.id === 'payrollTaxStatus' || control.closest('[data-employee-component]')) {
          control.disabled = true;
          return;
        }
        if (control.id === 'btnGeneratePayroll') {
          control.disabled = true;
          control.title = 'Generate dilakukan pada Scope Employee';
          return;
        }
        control.disabled = !payrollCanManage || profileBusy;
      } else if (isBulkMode) {
        if (control.id === 'btnLoadSavedPayrollProfile' || control.id === 'btnGeneratePayroll') {
          control.disabled = true;
          return;
        }
        control.disabled = !payrollCanManage || profileBusy;
      } else {
        control.disabled = !payrollCanManage || profileBusy || !selectedProfileEmployeeEmail ||
          (control.id !== 'period' && !profileReady);
      }
    });

    const salaryBaseEl = document.getElementById('salaryBase');
    if (salaryBaseEl) {
      salaryBaseEl.required = !isProjectScope && !isBulkMode && Boolean(selectedProfileEmployeeEmail);
    }



    form.setAttribute('aria-busy', String(profileBusy));

    const btnLoad = document.getElementById('btnLoadSavedPayrollProfile');



    if (btnLoad) {



      btnLoad.disabled = !payrollCanManage || profileBusy || (!isProjectScope && !selectedProfileEmployeeEmail);



    }



    const isBulkScope = !isProjectScope && selectedProfileEmployeeIds.length > 1;
    const btnGenerate = document.getElementById('btnGeneratePayroll');

    if (btnGenerate) {
      btnGenerate.hidden = true;
      btnGenerate.style.display = 'none';
      btnGenerate.disabled = true;
      btnGenerate.title = 'Generate dilakukan terpusat 1 pintu di Tab 02 Analisa Data (Readiness Checker)';
    }

    const btnSaveText = document.getElementById('btnSavePayrollProfileText');
    if (btnSaveText) {
      if (isProjectScope) {
        btnSaveText.textContent = 'Simpan Profil Project';
      } else if (isBulkScope) {
        btnSaveText.textContent = `Simpan Profil Massal (${selectedProfileEmployeeIds.length} Employee)`;
      } else {
        btnSaveText.textContent = 'Simpan Profil Employee';
      }
    }



    updateProfileSaveStatus();



  }



  function syncOvertimeRateInputMode() {
    const modeEl = document.getElementById('payrollOvertimeRateMode');
    const rateEl = document.getElementById('payrollOvertimeRate');
    if (!modeEl || !rateEl) return;
    const isPp35 = modeEl.value === 'PP35_1_173';
    rateEl.readOnly = isPp35;
    if (isPp35) {
      const baseVal = Number(document.getElementById('salaryBase')?.value || 0);
      let fixedAllow = 0;
      document.querySelectorAll('[data-payroll-allowance]').forEach(el => {
        const key = el.dataset.payrollAllowance;
        if (['jabatan', 'tetap', 'title', 'tunjangan_jabatan'].includes(key)) {
          fixedAllow += Number(el.value || 0);
        }
      });
      const ppRate = baseVal > 0 ? Math.round((baseVal + fixedAllow) / 173) : 0;
      rateEl.value = ppRate > 0 ? ppRate : '';
    }
  }

  document.getElementById('payrollOvertimeRateMode')?.addEventListener('change', syncOvertimeRateInputMode);
  document.getElementById('salaryBase')?.addEventListener('input', syncOvertimeRateInputMode);
  document.querySelectorAll('[data-payroll-allowance="jabatan"], [data-payroll-allowance="tetap"]').forEach(el => {
    el.addEventListener('input', syncOvertimeRateInputMode);
  });

  // Initialize period options



  function initializePeriodOptions() {



    const periodSelect = document.getElementById('periodSelect');



    const periodInput = document.getElementById('period');



    const now = new Date();



    // Generate last 6 months



    for (let i = 0; i < 6; i++) {



      const date = new Date(now.getFullYear(), now.getMonth() - i, 1);



      const period = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;



      const option = new Option(period, period);



      periodSelect.add(option);



    }



    // Determine default active period: URL > localStorage > Workspace reviewPeriod > pdContextPeriod > currentPeriod
    const ws = document.getElementById('payrollWorkspace');
    const serverReviewPeriod = ws?.dataset.reviewPeriod || '';
    const contextPeriod = document.getElementById('pdContextPeriod')?.value || '';
    const localPeriod = localStorage.getItem('payroll_active_period') || '';
    const urlPeriod = payrollInitialScope.get('period') || '';
    const currentPeriod = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;

    let requestedPeriod = currentPeriod;
    if (/^\d{4}-\d{2}$/.test(urlPeriod)) {
      requestedPeriod = urlPeriod;
    } else if (/^\d{4}-\d{2}$/.test(localPeriod)) {
      requestedPeriod = localPeriod;
    } else if (/^\d{4}-\d{2}$/.test(serverReviewPeriod)) {
      requestedPeriod = serverReviewPeriod;
    } else if (/^\d{4}-\d{2}$/.test(contextPeriod)) {
      requestedPeriod = contextPeriod;
    }

    if (![...periodSelect.options].some((option) => option.value === requestedPeriod)) {
      periodSelect.add(new Option(requestedPeriod, requestedPeriod));
    }
    periodSelect.value = requestedPeriod;
    if (periodInput) periodInput.value = requestedPeriod;
    localStorage.setItem('payroll_active_period', requestedPeriod);



  }



  function payrollGenerateProfilePayload() {



    const allowances = {...loadedProfileAllowances};



    const deductions = {};



    document.querySelectorAll('[data-payroll-allowance]').forEach((input) => {



      allowances[input.dataset.payrollAllowance] = parseFloat(input.value || '0');



    });



    document.querySelectorAll('[data-payroll-deduction]').forEach((input) => {



      deductions[input.dataset.payrollDeduction] = parseFloat(input.value || '0');



    });



    return {



      employee_email: selectedProfileEmployeeEmail,



      ...(payrollSiteId ? {site_id: payrollSiteId, period: document.getElementById('period').value} : {}),



      salary_base: parseFloat(document.getElementById('salaryBase').value || '0'),






      potongan_telat_rate: parseFloat(document.getElementById('potonganTelat').value || '50000'),



      potongan_absen_rate: parseFloat(document.getElementById('potonganAbsen').value || '100000'),



      tax_status: document.getElementById('payrollTaxStatus')?.value || window._currentEmployeeProfileTaxStatus || '',



      ...(document.getElementById('payrollBpjsEnabled') ? {bpjs_enabled: Boolean(document.getElementById('payrollBpjsEnabled').checked)} : {}),



      ...(document.getElementById('payrollBpjsKesehatanEnabled') ? {bpjs_kesehatan_enabled: Boolean(document.getElementById('payrollBpjsKesehatanEnabled').checked)} : {}),



      ...(document.getElementById('payrollBpjsTkEnabled') ? {bpjs_tk_enabled: Boolean(document.getElementById('payrollBpjsTkEnabled').checked)} : {}),



      overtime_rate: parseFloat(document.getElementById('payrollOvertimeRate')?.value || '0'),
      overtime_duty_rate: parseFloat(document.getElementById('payrollOvertimeDutyRateEmployee')?.value || '0'),



      thr_base_multiplier: parseFloat(document.getElementById('payrollThrMultiplier')?.value || '1'),



      ...(document.querySelector('[data-payroll-allowance]') ? {allowances} : {}),



      deductions,



    };



  }



  function applyPayrollProfile(profile) {



    profile = profile || {};
    loadedProfileAllowances = {...(profile.allowances || {})};



    document.getElementById('salaryBase').value = profile.salary_base ?? '';






    document.getElementById('potonganTelat').value = profile.potongan_telat_rate ?? 50000;



    document.getElementById('potonganAbsen').value = profile.potongan_absen_rate ?? 100000;



    if (document.getElementById('payrollTaxStatus')) document.getElementById('payrollTaxStatus').value = profile.tax_status || '';
    window._currentEmployeeProfileTaxStatus = profile.tax_status || '';



    if (document.getElementById('payrollBpjsEnabled')) document.getElementById('payrollBpjsEnabled').checked = Boolean(profile.bpjs_enabled);



    if (document.getElementById('payrollBpjsKesehatanEnabled')) document.getElementById('payrollBpjsKesehatanEnabled').checked = profile.bpjs_kesehatan_enabled !== false;



    if (document.getElementById('payrollBpjsTkEnabled')) document.getElementById('payrollBpjsTkEnabled').checked = profile.bpjs_tk_enabled !== false;



    document.getElementById('payrollOvertimeRate').value = Number(profile.overtime_rate || 0) || '';
    const otModeEl = document.getElementById('payrollOvertimeRateMode');
    if (otModeEl) {
      const baseVal = Number(profile.salary_base || 0);
      const allowObj = profile.allowances || {};
      const fixedAllow = Number(allowObj.jabatan || 0) + Number(allowObj.tetap || 0) + Number(allowObj.title || 0) + Number(allowObj.tunjangan_jabatan || 0);
      const ppRate = baseVal > 0 ? Math.round((baseVal + fixedAllow) / 173) : 0;
      const savedRate = Number(profile.overtime_rate || 0);
      if (savedRate > 0 && ppRate > 0 && Math.abs(savedRate - ppRate) > 1) {
        otModeEl.value = 'CUSTOM';
      } else {
        otModeEl.value = 'PP35_1_173';
        if (ppRate > 0) document.getElementById('payrollOvertimeRate').value = ppRate;
      }
      syncOvertimeRateInputMode();
    }
    if (document.getElementById('payrollOvertimeDutyRateEmployee') && profile.overtime_duty_rate) document.getElementById('payrollOvertimeDutyRateEmployee').value = Number(profile.overtime_duty_rate);
    const ptkpBadge = document.getElementById('pdEmployeePtkpBadge');
    if (ptkpBadge) {
      let ptkp = profile.tax_status || '';
      if (!ptkp) {
        const empId = selectedProfileEmployeeIds.length === 1 ? String(selectedProfileEmployeeIds[0]) : '';
        if (empId) {
          fetch(`/dashboard/admin/employees/${encodeURIComponent(empId)}/ptkp-history`)
            .then(r => r.ok ? r.json() : null)
            .then(data => {
              const val = data && (data.active_status || data.ptkp_status || data.current?.ptkp_status);
              if (val) {
                profile.tax_status = val;
                ptkpBadge.textContent = 'PTKP: ' + val;
                ptkpBadge.className = 'exec-badge-pill exec-badge-pill--blue';
                const taxInput = document.getElementById('payrollTaxStatus');
                if (taxInput && !taxInput.value) taxInput.value = val;
                window._currentEmployeeProfileTaxStatus = val;
              }
            })
            .catch(() => {});
        }
      }
      ptkpBadge.textContent = 'PTKP: ' + (ptkp || 'Belum Diset');
      ptkpBadge.className = 'exec-badge-pill ' + (ptkp ? 'exec-badge-pill--blue' : 'exec-badge-pill--amber');
      ptkpBadge.style.display = 'inline-flex';
    }



    document.getElementById('payrollThrMultiplier').value = profile.thr_base_multiplier ?? 1;



    document.querySelectorAll('[data-payroll-allowance]').forEach((input) => {



      input.value = Number((profile.allowances || {})[input.dataset.payrollAllowance] || 0) || '';



    });



    document.querySelectorAll('[data-payroll-deduction]').forEach((input) => {



      input.value = Number((profile.deductions || {})[input.dataset.payrollDeduction] || 0) || '';



    });



    if (profile.updated_at || profile.period || profile.latest_period) {



      showAlert(`Profile payroll ${profile.updated_at ? 'tersimpan' : 'terakhir'} dimuat.`, 'success');



    }



  }

  function loadEmployeeEarningSources() {
    const amountInput = document.getElementById('payrollApprovedOvertimeEmployee');
    const overtimeStatus = document.getElementById('payrollApprovedOvertimeStatus');
    const registrationInput = document.getElementById('payrollLogisticsRegistrationEmployee');
    const registrationStatus = document.getElementById('payrollLogisticsRegistrationStatus');
    if (!amountInput || !registrationInput) return;
    const requestId = ++earningSourceRequest;
    earningSourceController?.abort();
    amountInput.value = 'Menunggu Timesheet dan Overtime final';
    overtimeStatus.textContent = 'Memuat sumber Overtime approved…';
    registrationInput.value = 'Memuat cicilan registrasi…';
    registrationStatus.textContent = 'Memuat data dari modul Logistics & Registrasi…';
    if (!selectedProfileEmployeeId || !payrollSiteId) {
      amountInput.value = 'Pilih Employee dan Project';
      overtimeStatus.textContent = 'Nilai ditampilkan untuk Employee pada Project dan periode terpilih.';
      registrationInput.value = 'Pilih Employee dan Project';
      registrationStatus.textContent = 'Nilai dibaca dari sumber Logistics & Registrasi sesuai periode payroll.';
      return;
    }
    const url = new URL(document.getElementById('payrollSetupCard').dataset.earningSourcesEndpoint, location.origin);
    url.searchParams.set('site_id', payrollSiteId);
    url.searchParams.set('employee_id', selectedProfileEmployeeId);
    url.searchParams.set('period', document.getElementById('period').value || '');
    earningSourceController = new AbortController();
    const timeout = setTimeout(() => earningSourceController.abort(), 15000);
    fetch(url, {headers: {Accept: 'application/json'}, signal: earningSourceController.signal})
      .then(async response => {
        const payload = await response.json();
        if (!response.ok || !payload.ok) throw new Error(payload.message || payload.reason || 'Sumber Payroll tidak dapat dimuat.');
        return payload.data;
      })
      .then(data => {
        if (requestId !== earningSourceRequest) return;
        const money = value => new Intl.NumberFormat('id-ID', {style: 'currency', currency: 'IDR', maximumFractionDigits: 0}).format(Number(value || 0));
        const overtime = data.approved_overtime || {};
        amountInput.value = overtime.status === 'APPROVED_LOCKED' ? money(overtime.amount) : 'Belum disetujui dan dikunci';
        overtimeStatus.textContent = overtime.message || 'Menunggu sumber Overtime approved dan period lock.';
        const registration = data.logistics_registration || {};
        registrationInput.value = Number(registration.amount || 0) > 0 ? money(registration.amount) : 'Tidak ada cicilan Payroll aktif';
        registrationStatus.textContent = registration.status === 'ACTIVE'
          ? `${registration.installments.length} cicilan registrasi aktif pada periode ini. Nilai ini ikut dikurangi saat Generate Payroll.`
          : registration.status === 'SOURCE_UNAVAILABLE'
            ? 'Sumber modul Logistics & Registrasi belum tersedia.'
            : 'Tidak ada cicilan registrasi berstatus Payroll aktif pada periode ini.';
      })
      .catch(error => {
        if (requestId !== earningSourceRequest) return;
        amountInput.value = 'Data Overtime tidak tersedia';
        overtimeStatus.textContent = error.name === 'AbortError' ? 'Waktu tunggu sumber Overtime habis. Muat ulang panel.' : `Gagal memuat approved Overtime: ${error.message}`;
        registrationInput.value = 'Data registrasi tidak tersedia';
        registrationStatus.textContent = error.name === 'AbortError' ? 'Waktu tunggu modul Logistics & Registrasi habis. Muat ulang panel.' : `Gagal memuat modul Logistics & Registrasi: ${error.message}`;
      })
      .finally(() => clearTimeout(timeout));
  }

  async function loadPayrollProfile(employeeEmail) {



    const email = String(employeeEmail || '').trim();



    profileController?.abort();



    const request = ++profileRequest;



    profileReady = false;



    savedProfileSignature = null;



    savedProfileAt = '';



    applyPayrollProfile({});



    ['payrollTenureMonths', 'payrollThrAmount', 'payrollMonthlyTaxOverride'].forEach(id => {



      const el = document.getElementById(id);
      if (el) el.value = '';



    });



    document.getElementById('payrollIsThrPeriod').checked = false;



    syncProfileControls();



    if (!email) return;



    profileController = new AbortController();



    showAlert('Memuat profil Employee terpilih…', 'info');



    try {



      const query = new URLSearchParams({employee_email: email, period: document.getElementById('period').value});



      const response = await fetch(projectUrl(`/api/payroll/profile?${query}`), {



        signal: profileController.signal, cache: 'no-store'



      });



      const body = await response.json();



      if (!response.ok || !body.ok) throw new Error(body.message || 'Gagal memuat profil. Tekan Load Saved.');



      if (request !== profileRequest) return;



      applyPayrollProfile(body.data);



      profileReady = true;



      if (body.data?.updated_at) {



        savedProfileSignature = currentProfileSignature();



        savedProfileAt = body.data.updated_at;



      } else showAlert('Profil belum tersimpan. Isi dan simpan profil untuk Employee ini.', 'info');



    } catch(error) {



      if (request === profileRequest && error.name !== 'AbortError') showAlert(error.message, 'error');



    } finally {



      if (request === profileRequest) syncProfileControls();



    }



  }



  async function persistPayrollProfile(payload) {



    const response = await fetch(projectUrl('/api/payroll/profile'), {



      method: 'POST',



      headers: {



        'Content-Type': 'application/json',



        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})



      },



      body: JSON.stringify(payload)



    });



    const body = await response.json();



    if (!response.ok || !body.ok) throw new Error(body.message || 'Gagal menyimpan profil payroll.');



    if (!body.data?.updated_at) throw new Error('Simpanan profil belum terkonfirmasi. Tekan Load Saved.');



    applyPayrollProfile(body.data);



    savedProfileSignature = currentProfileSignature();



    savedProfileAt = body.data?.updated_at || '';



    return body;



  }



  async function savePayrollProfile() {

    const isProjectScope = Boolean(document.querySelector('[data-pd-setup-scope="project"]')?.checked);

    if (isProjectScope) {

      if (typeof window.saveAllProjectRates === 'function') {

        profileBusy = true;

        syncProfileControls();

        const statusEl = document.getElementById('payrollProfileSaveStatus');

        if (statusEl) {

          statusEl.textContent = 'Menyimpan…';

          statusEl.dataset.state = 'saving';

        }

        try {

          const result = await window.saveAllProjectRates();

          const count = result?.savedCount || 0;

          if (statusEl) {

            statusEl.textContent = 'Tersimpan';

            statusEl.dataset.state = 'saved';

          }

          if (count > 0) {

            showAlert(`Profil Project berhasil disimpan: ${count} gaji pokok jabatan tersimpan sebagai fallback default.`, 'success');

          } else {

            showAlert('Profil Project tersimpan (tidak ada perubahan baru).', 'success');

          }

        } catch (error) {

          if (statusEl) {

            statusEl.textContent = 'Gagal';

            statusEl.dataset.state = 'error';

          }

          showAlert(error.message || 'Gagal menyimpan profil Project.', 'error');

        } finally {

          profileBusy = false;

          syncProfileControls();

        }

      } else {

        showAlert('Modul gaji pokok Project belum siap.', 'error');

      }

      return;

    }

    const isBulkScope = !isProjectScope && selectedProfileEmployeeIds.length > 1;
    if (isBulkScope) {
      if (profileBusy || !payrollCanManage) return;
      const rawSalary = (document.getElementById('salaryBase')?.value || '').trim();
      const rawLate = (document.getElementById('potonganTelat')?.value || '').trim();
      const rawAbsent = (document.getElementById('potonganAbsen')?.value || '').trim();
      const rawOtRate = (document.getElementById('payrollOvertimeRate')?.value || '').trim();
      const rawThrMult = (document.getElementById('payrollThrMultiplier')?.value || '').trim();
      const bulkPayload = {
        employee_ids: selectedProfileEmployeeIds.map(Number),
        ...(payrollSiteId ? { site_id: payrollSiteId, period: document.getElementById('period')?.value || '' } : {}),
      };
      if (rawSalary !== '') bulkPayload.salary_base = parseFloat(rawSalary);
      if (rawLate !== '') bulkPayload.potongan_telat_rate = parseFloat(rawLate);
      if (rawAbsent !== '') bulkPayload.potongan_absen_rate = parseFloat(rawAbsent);
      if (rawOtRate !== '') bulkPayload.overtime_rate = parseFloat(rawOtRate);
      if (rawThrMult !== '') bulkPayload.thr_base_multiplier = parseFloat(rawThrMult);

      const sharedAllowances = {};
      ['jabatan', 'shift_allowance', 'fix_ot'].forEach(key => {
        const el = document.querySelector(`[data-payroll-allowance="${key}"]`);
        const raw = (el?.value || '').trim();
        if (raw !== '') sharedAllowances[key] = parseFloat(raw);
      });
      if (Object.keys(sharedAllowances).length > 0) {
        bulkPayload.allowances = sharedAllowances;
      }

      const statusEl = document.getElementById('payrollProfileSaveStatus');
      profileBusy = true;
      syncProfileControls();
      if (statusEl) {
        statusEl.textContent = 'Menyimpan Massal…';
        statusEl.dataset.state = 'saving';
      }
      try {
        const response = await fetch(projectUrl('/api/payroll/profile/bulk'), {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {}),
          },
          body: JSON.stringify(bulkPayload),
        });
        const body = await response.json().catch(() => ({}));
        if (!response.ok || !body.ok) {
          throw new Error(body.message || 'Gagal menyimpan profil payroll massal.');
        }
        const savedCount = body.data?.saved_count || selectedProfileEmployeeIds.length;
        if (statusEl) {
          statusEl.textContent = `Bulk Saved · ${savedCount} Employee`;
          statusEl.dataset.state = 'saved';
        }
        showAlert(body.message || `Profil payroll massal berhasil disimpan untuk ${savedCount} Employee.`, 'success');
      } catch (error) {
        if (statusEl) {
          statusEl.textContent = 'Gagal';
          statusEl.dataset.state = 'error';
        }
        showAlert(error.message || 'Gagal menyimpan profil payroll massal.', 'error');
      } finally {
        profileBusy = false;
        syncProfileControls();
      }
      return;
    }

    if (!profileReady || profileBusy || !payrollCanManage) return;



    const invalidProfileField = [...document.querySelectorAll('#payrollGenerateForm input, #payrollGenerateForm select')]



      .find(field => !field.disabled && !field.closest('.payroll-generate-only-section, [hidden]') && !field.checkValidity());



    if (invalidProfileField) { invalidProfileField.reportValidity(); return; }



    const payload = payrollGenerateProfilePayload();



    profileBusy = true; syncProfileControls();



    try {



      const body = await persistPayrollProfile(payload);



      showAlert(body.message || 'Profil payroll disimpan di server.', 'success');



    } catch(error) {



      showAlert(error.message || 'Gagal menyimpan profil payroll.', 'error');



    } finally {



      profileBusy = false; syncProfileControls();



    }



  }



  function loadClients() {



    const clientSelect = document.getElementById('clientSelect');



    if (!clientSelect) return;



    fetch('/api/clients')



      .then(r => r.json())



      .then(response => {



        if (response.ok) {



          clientSelect.innerHTML = '<option value="">Semua Client</option>';



          response.data.forEach(c => {



            const option = new Option(c.name || `Client ${c.id}`, c.id);



            clientSelect.add(option);



          });



          if ([...clientSelect.options].some((option) => option.value === payrollInitialScope.get('client_id'))) {



            clientSelect.value = payrollInitialScope.get('client_id');



          }



        } else throw new Error('Filter Client tidak dapat dimuat. Periksa akses Client dan muat ulang halaman.');



      })



      .catch(error => {



        showAlert(error.message || 'Gagal memuat filter Client.', 'error');



      });



  }



  let cachedPayrollRecords = [];



  function payrollRecordQuery() {



    const params = new URLSearchParams({period: document.getElementById('periodSelect').value});



    if (payrollSiteId) params.set('site_id', payrollSiteId);



    for (const [id, key] of [



      ['clientSelect','client_id'],



      ['workforceScopeSelect','workforce_scope'],



      ['statusSelect','status'],



      ['scheduleFilterSelect','payroll_schedule']



    ]) {



      const value = document.getElementById(id)?.value;



      if (value && value !== 'all') params.set(key, value);



    }



    return params;



  }



  let recordsRequest = 0, recordsController;



  function invalidateRecords() {



    recordsController?.abort(); ++recordsRequest;



    renderPayrollKpis([]);



    document.getElementById('payrollRows').innerHTML = '<tr><td colspan="65" class="muted text-center" style="padding:24px 16px;">Filter berubah. Tekan Load Payroll untuk memuat hasil.</td></tr>';



  }



  function applyPayrollClientFilters(records) {



    if (!Array.isArray(records)) return [];



    const search = (document.getElementById('payrollSearchInput')?.value || '').trim().toLowerCase();



    const scheme = document.getElementById('schemeFilterSelect')?.value || '';



    const source = document.getElementById('sourceFilterSelect')?.value || '';



    return records.filter(r => {



      if (scheme && r.payroll_scheme !== scheme) return false;



      if (source) {



        if (source === 'legacy') {



          if (['approved_timesheet_and_overtime', 'work_plan'].includes(r.official_calculation_source)) return false;



        } else if (r.official_calculation_source !== source) {



          return false;



        }



      }



      if (search) {



        const text = [



          r.employee_name,



          r.employee_email,



          r.site_name,



          r.period



        ].filter(Boolean).join(' ').toLowerCase();



        if (!text.includes(search)) return false;



      }



      return true;



    });



  }



  // List and export share exactly the same Records filters.



  function loadPayrollData() {



    const period = document.getElementById('periodSelect').value;



    if (!period) {



      showAlert('Please select a period', 'warning');



      return;



    }



    const tbody = document.getElementById('payrollRows');



    tbody.innerHTML = '<tr><td colspan="65" class="muted text-center" style="padding:24px 16px;"><span class="spinner"></span> Loading payroll data...</td></tr>';



    const params = payrollRecordQuery();



    recordsController?.abort(); recordsController = new AbortController();



    const request = ++recordsRequest;



    fetch(`/api/payroll/list?${params.toString()}`, {signal: recordsController.signal, cache: 'no-store'})



      .then(r => r.json())



      .then(response => {



        if (request !== recordsRequest) return;



        if (response.ok) {
          cachedPayrollRecords = response.data || [];
          const avail = response.meta?.available_periods || [];
          const pSelect = document.getElementById('periodSelect');
          if (pSelect && avail.length > 0) {
            avail.forEach(p => {
              if (![...pSelect.options].some(o => o.value === p)) {
                pSelect.add(new Option(p, p));
              }
            });
          }
          if (cachedPayrollRecords.length === 0 && avail.length > 0 && !avail.includes(period)) {
            const latestAvail = avail[0];
            tbody.innerHTML = `<tr><td colspan="65" class="muted text-center" style="padding:28px 16px;">
              <div style="display:flex;flex-direction:column;align-items:center;gap:10px;">
                <span style="font-size:13px;color:var(--text);font-weight:600;">Belum ada data payroll tersimpan untuk periode <strong>${escapePayrollText(period)}</strong>.</span>
                <span style="font-size:12px;color:var(--muted);">Ditemukan data tersimpan pada periode: <strong>${escapePayrollText(avail.join(', '))}</strong></span>
                <button class="btn primary sm" type="button" id="btnSwitchLatestPeriod" style="height:34px;padding:0 16px;border-radius:8px;font-size:12.5px;font-weight:700;">
                  Beralih ke Periode ${escapePayrollText(latestAvail)} &rarr;
                </button>
              </div>
            </td></tr>`;
            document.getElementById('btnSwitchLatestPeriod')?.addEventListener('click', () => {
              if (pSelect) {
                pSelect.value = latestAvail;
                localStorage.setItem('payroll_active_period', latestAvail);
                loadPayrollData();
              }
            });
            renderPayrollKpis([]);
            return;
          }
          renderPayrollTable(cachedPayrollRecords);
        } else {



          cachedPayrollRecords = [];



          tbody.innerHTML = '<tr><td colspan="65" class="muted text-center" style="padding:24px 16px;">Failed to load payroll data</td></tr>';



          showAlert(response.message || 'Failed to load payroll data', 'error');



        }



      })



      .catch(error => {



        if (request !== recordsRequest || error.name === 'AbortError') return;



        cachedPayrollRecords = [];



        tbody.innerHTML = '<tr><td colspan="65" class="muted text-center" style="padding:24px 16px;">Error loading payroll data</td></tr>';



        showAlert('Error loading payroll data', 'error');



      });



  }



  // Render payroll table



  function payrollMoney(value) {



    return `Rp ${formatNumber(value || 0)}`;



  }



  function payrollNetMoney(value) {

    const num = Number(value || 0);

    return `Rp ${new Intl.NumberFormat('id-ID', { minimumFractionDigits: 3, maximumFractionDigits: 3 }).format(num)}`;

  }



  function payrollBreakdown(record) {



    return record.breakdown || {};



  }



  function escapePayrollText(value) {



    return String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char]));



  }



  function renderPayrollKpis(data) {



    const rows = Array.isArray(data) ? data : [];



    const totalNet = rows.reduce((sum, record) => sum + Number(record.total_gaji || 0), 0);



    const complete = rows.filter((record) => {



      const breakdown = payrollBreakdown(record);



      return Boolean(



        Number(breakdown.bpjs?.employee_total || 0)



        || Number(breakdown.tax?.monthly_tax || 0)



        || Number(breakdown.thr?.amount || 0)



        || Number(breakdown.overtime?.amount || 0)



        || Number(record.tunjangan || 0)



        || Number(record.potongan_lain || 0)



      );



    }).length;



    const statutory = rows.reduce((sum, record) => {



      const breakdown = payrollBreakdown(record);



      return sum + Number(breakdown.bpjs?.employee_total || 0) + Number(breakdown.tax?.monthly_tax || 0);



    }, 0);



    const extra = rows.reduce((sum, record) => {



      const breakdown = payrollBreakdown(record);



      return sum + Number(breakdown.thr?.amount || 0) + Number(breakdown.overtime?.amount || 0);



    }, 0);



    const kpiNet = document.getElementById('payrollKpiNet');



    if (kpiNet) kpiNet.textContent = payrollNetMoney(totalNet);



    const kpiCount = document.getElementById('payrollKpiCount');



    if (kpiCount) kpiCount.textContent = `${rows.length} slip`;



    const kpiComplete = document.getElementById('payrollKpiComplete');



    if (kpiComplete) kpiComplete.textContent = String(complete);



    const kpiStatutory = document.getElementById('payrollKpiStatutory');



    if (kpiStatutory) kpiStatutory.textContent = payrollMoney(statutory);



    const kpiExtra = document.getElementById('payrollKpiExtra');



    if (kpiExtra) kpiExtra.textContent = payrollMoney(extra);



  }



  function renderPayrollTable(data) {



    const tbody = document.getElementById('payrollRows');



    const allRecords = Array.isArray(data) ? data : cachedPayrollRecords;



    renderPayrollKpis(allRecords);



    const filtered = applyPayrollClientFilters(allRecords);



    if (!filtered || filtered.length === 0) {
      tbody.innerHTML = '<tr><td colspan="65" class="muted text-center" style="padding:24px 16px;">No payroll records found for this period</td></tr>';
      return;
    }

    tbody.innerHTML = filtered.map((record, index) => {
      const breakdown = payrollBreakdown(record);
      const deductions = breakdown.deductions || {};
      const customDeductions = deductions.custom?.items || deductions.custom || {};
      const allowances = breakdown.allowances || {};
      const allowanceItems = allowances.items || record.allowance_json || {};
      const bpjs = breakdown.bpjs || {};
      const bpjsCompany = bpjs.items?.company || {};
      const bpjsEmployee = bpjs.items?.employee || {};
      const tax = breakdown.tax || {};
      const overtime = breakdown.overtime || {};

      // Masterdata F-I: Identitas & Pajak
      const npwp = record.employee_npwp || tax.finance_snapshot?.tax_number || record.npwp || '-';
      const ptkp = record.employee_ptkp || record.tax_status || tax.status || 'TK0';
      const tierPph = record.employee_ter_category ? ('TER ' + record.employee_ter_category) : (tax.category ? ('TER ' + tax.category) : '-');
      // Col I: UMP / UMK 2026 (Benchmark display only, tidak untuk dihitung)
      const umpUmk2026 = Number(record.ump_umk_2026 || 4800000);
      const umpIsMock = record.ump_umk_2026_is_mock !== false;

      // Masterdata J-N: Gaji Pokok & Kehadiran
      const baseSalary = Number(record.salary_base || record.base_salary || record.gaji_pokok || 0);
      const scheduleDays = Number(record.scheduled_work_days ?? breakdown.calculation_inputs?.attendance_summary?.scheduled_work_days ?? 0);
      const workingDays = Number(record.working_days ?? record.attendance_days ?? 0);
      const lateDays = Number(record.late_days ?? breakdown.attendance?.late_days ?? 0);
      const absentDays = Number(record.absent_days ?? 0);
      const leaveDays = Number(record.leave_days ?? breakdown.attendance?.leave_days ?? 0);
      const projectScheduleIsFallback = record.project_schedule_days == null && record.scheduled_work_days == null;
      const projectScheduleDays = Number(record.project_schedule_days ?? record.scheduled_work_days ?? 21);

      // Masterdata O-AC: Allowances (Tunjangan)
      // FIX OT: Nilai dari canonical input (allowanceItems.fix_ot, record.fix_ot)
      const fixOt = Number(allowanceItems.fix_ot ?? record.fix_ot ?? 0);
      const titleAllowance = Number(allowanceItems.title || allowanceItems.tunjangan_jabatan || allowanceItems.jabatan || 0);
      const dailyAllowance = Number(allowanceItems.daily || allowanceItems.harian || 0);
      const shiftAllowance = Number(allowanceItems.shift || allowanceItems.shift_allowance || 0);
      const transportAllowance = Number(allowanceItems.transport || 0);
      const otherAllowance = Number(allowanceItems.lain_lain || allowanceItems.other || 0)
        + Number(allowanceItems.makan || 0)
        + Number(allowanceItems.tetap || 0)
        + Number(allowanceItems.custom || 0)
        + Number(allowanceItems.period_adjustment || 0);
      const jkkJkm = Number(bpjsCompany.jkk || 0) + Number(bpjsCompany.jkm || 0);
      const jhtCompany = Number(bpjsCompany.jht || 0);
      const jpCompany = Number(bpjsCompany.jp || 0);
      const bpjsKesCompany = Number(bpjsCompany.kesehatan || 0);
      const medicalClaim = Number(allowanceItems.medical_claim ?? record.medical_claim ?? 0);
      const thrAmount = Number(breakdown.thr?.amount || allowanceItems.thr || 0);
      const lessSalary = Number(allowanceItems.less_salary || 0);
      const totalAllowances = Number(
        allowances.total ?? record.tunjangan ?? (fixOt + titleAllowance + dailyAllowance + shiftAllowance + transportAllowance + otherAllowance + medicalClaim + lessSalary)
      ) + Number(tax.tax_allowance || 0);

      // Masterdata AD: Gross Salary (canonical basic gross + allowances + THR)
      const grossSalary = Number(breakdown.gross ?? record.gross_salary ?? baseSalary) + totalAllowances + thrAmount;

      // Masterdata AE-AG & Duty: Overtime (Pisahkan Lembur Jam vs Lembur Hari/Duty)
      const otHours = Number(record.overtime_hours ?? overtime.hours ?? 0);
      const otRate = Number(record.overtime_rate ?? overtime.rate ?? 0);
      const otHoursAmount = Number(overtime.hours_amount ?? (otHours * otRate));

      const otDutyDays = Number(record.overtime_duty_days ?? record.overtime_duty_count ?? overtime.duty_days ?? (record.overtime_days || 0));
      const otDutyRate = Number(record.overtime_duty_rate ?? overtime.duty_rate ?? (otDutyDays > 0 && overtime.duty_amount ? Math.round(overtime.duty_amount / otDutyDays) : 0));
      const otDutyAmount = Number(overtime.duty_amount ?? (otDutyDays * otDutyRate));
      const otHoursHoliday = Number(record.overtime_hours_holiday ?? overtime.hours_holiday ?? 0);
      const otDutyHoliday = Number(record.overtime_duty_holiday ?? overtime.duty_holiday ?? 0);

      const otTotalAmount = Number(overtime.amount ?? record.overtime_pay ?? (otHoursAmount + otDutyAmount));

      // Masterdata AH: Gross after OT
      const grossAfterOt = grossSalary + otTotalAmount;

      // Masterdata AI-AV: DEDUCTION (Potongan)
      const loanKoperasi = Number(customDeductions.loan || customDeductions.pinjaman_koperasi || record.potongan_pinjaman || 0);
      const loanOffice = Number(customDeductions.loan_office || record.loan_office || 0);
      const loan = loanKoperasi;
      const reg = Number(customDeductions.reg || customDeductions.potongan_reg || 0);
      const wagely = Number(customDeductions.wagely || record.wagely || 0);
      const gajiku = Number(customDeductions.gajiku || record.gajiku || 0);
      const potThr = Number(customDeductions.thr || customDeductions.potongan_thr || 0);
      const deductionLain = Number(
        customDeductions.potongan_lain
        || customDeductions.deduction
        || customDeductions.deduction_lain
        || customDeductions.custom
        || customDeductions.lain
        || customDeductions.penalty
        || customDeductions.period_adjustment
        || breakdown.adjustment?.potongan_lain
        || (breakdown.deductions?.custom ? 0 : (record.potongan_lain || 0))
      );
      const potTelat = Number(deductions.potongan_telat ?? record.potongan_telat ?? 0);
      const potAbsen = Number(deductions.potongan_absen ?? record.potongan_absen ?? 0)
        + Number(deductions.potongan_under_minimum_work ?? record.potongan_under_minimum_work ?? 0);
      const bpjsTkCompany = Number(bpjs.company_total || (jkkJkm + jhtCompany + jpCompany));
      const bpjsTkEmployee = Number(bpjsEmployee.jht || 0) + Number(bpjsEmployee.jp || 0);
      const bpjsKesCompanyDed = bpjsKesCompany;
      const bpjsKesEmployee = Number(bpjsEmployee.kesehatan || 0);
      const grossTax = Number(tax.gross_monthly_taxable_base || 0);
      const taxRate = Number(tax.ter_rate_percent || 0);
      const pph21 = Number(tax.monthly_tax || 0);
      const totalDeductions = Number(breakdown.total_deductions ?? (loan + loanOffice + reg + wagely + gajiku + potThr + deductionLain + potTelat + potAbsen + bpjsTkEmployee + bpjsKesEmployee + pph21));

      // Masterdata AW: SALARY NET (23 = 15 - 22)
      const salaryNet = Number(breakdown.net ?? record.total_gaji ?? (grossAfterOt - totalDeductions));

      const status = record.status === 'approved' ? 'approved' : 'draft';

      return `
      <tr>
        <td class="col-freeze-no text-center">${index + 1}</td>
        <td class="col-freeze-name" title="${escapePayrollText(record.employee_name || record.employee_email || '')}">
          <strong class="payroll-emp-name" style="white-space:nowrap;">${escapePayrollText(record.employee_name || record.employee_email || '-')}</strong>
        </td>
        <td class="col-nip"><span class="payroll-code-text">${escapePayrollText(record.employee_number || '-')}</span></td>
        <td class="col-jabatan"><span>${escapePayrollText(record.employee_job_title && record.employee_job_title !== '-' ? record.employee_job_title : '-')}</span></td>
        <td class="col-rekening"><span>${escapePayrollText(record.employee_bank_account ? ((record.employee_bank_name ? record.employee_bank_name + ' - ' : '') + record.employee_bank_account) : '-')}</span></td>
        <td class="col-site">
          <span class="payroll-site-tag">${escapePayrollText(record.site_name || '-')}</span>
        </td>
        <td class="col-periode-bulan">${escapePayrollText(record.period || '-')}</td>
        <td class="col-periode">
          <span class="payroll-period-dates">${escapePayrollText(record.period_start || '')} – ${escapePayrollText(record.period_end || '')}</span>
        </td>
        <td class="col-skema">
          <div class="payroll-scheme-wrap">
            <span class="payroll-scheme-name">${record.payroll_scheme === 'FULL_MONTHLY_DEDUCTION' ? 'Full Monthly' : 'Prorated'}</span>
            <span class="payroll-source-badge" title="Official calculation source">${record.official_calculation_source === 'approved_timesheet_and_overtime' ? 'Canonical Timesheet + Overtime' : record.official_calculation_source === 'work_plan' ? 'Work Plan' : 'Legacy Baseline'}</span>
          </div>
        </td>

        <!-- Identitas & Pajak -->
        <td class="col-npwp"><span class="payroll-code-text">${escapePayrollText(npwp)}</span></td>
        <td class="col-ptkp text-center"><span class="payroll-tax-badge">${escapePayrollText(ptkp)}</span></td>
        <td class="col-tier-pph text-center"><span class="payroll-ter-badge">${escapePayrollText(tierPph)}</span></td>
        <td class="col-ump text-right tabular-nums td-col-ump" title="Nilai patokan UMP/UMK Project">${payrollMoney(umpUmk2026)}</td>

        <!-- Gaji Pokok & Kehadiran -->
        <td class="col-base-salary text-right tabular-nums font-semibold">${payrollMoney(baseSalary)}</td>
        <td class="col-hk text-center tabular-nums">${scheduleDays}</td>
        <td class="col-hk text-center tabular-nums">${workingDays}</td>
        <td class="col-hk text-center tabular-nums ${lateDays > 0 ? 'payroll-text-danger' : ''}">${lateDays}</td>
        <td class="col-hk text-center tabular-nums ${absentDays > 0 ? 'payroll-text-danger' : ''}">${absentDays}</td>
        <td class="col-hk text-center tabular-nums">${leaveDays}</td>
        <td class="col-hk text-center tabular-nums">${projectScheduleDays}</td>

        <!-- Tunjangan / Allowances -->
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(fixOt)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(titleAllowance)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(dailyAllowance)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(shiftAllowance)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(transportAllowance)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(otherAllowance)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(jkkJkm)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(jhtCompany)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(jpCompany)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(bpjsKesCompany)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(medicalClaim)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(thrAmount)}</td>
        <td class="col-tunjangan-detail text-right tabular-nums">${payrollMoney(lessSalary)}</td>
        <td class="col-total-tunjangan text-right tabular-nums font-semibold" style="color:var(--text);">${payrollMoney(totalAllowances)}</td>

        <!-- Gross Salary -->
        <td class="col-gross text-right tabular-nums font-bold" style="background:color-mix(in srgb, #10b981 8%, transparent);">${payrollMoney(grossSalary)}</td>

        <!-- Overtime (Jam & Duty Dipisahkan) -->
        <td class="col-overtime text-center tabular-nums">${otHours}</td>
        <td class="col-overtime text-right tabular-nums">${payrollMoney(otRate)}</td>
        <td class="col-overtime text-right tabular-nums">${payrollMoney(otHoursAmount)}</td>
        <td class="col-overtime text-center tabular-nums">${otDutyDays}</td>
        <td class="col-overtime text-right tabular-nums">${payrollMoney(otDutyRate)}</td>
        <td class="col-overtime text-right tabular-nums">${payrollMoney(otDutyAmount)}</td>
        <td class="col-overtime text-center tabular-nums">${otHoursHoliday}</td>
        <td class="col-overtime text-center tabular-nums">${otDutyHoliday}</td>
        <td class="col-overtime text-right tabular-nums font-semibold">${payrollMoney(otTotalAmount)}</td>

        <!-- Gross after OT -->
        <td class="col-gross-ot text-right tabular-nums font-bold" style="background:color-mix(in srgb, #f59e0b 8%, transparent);">${payrollMoney(grossAfterOt)}</td>

        <!-- Potongan -->
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(loan)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(loanOffice)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(reg)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(wagely)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(gajiku)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(potThr)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(deductionLain)}</td>
        <td class="col-potongan-detail text-right tabular-nums ${potTelat > 0 ? 'payroll-text-danger' : ''}">${payrollMoney(potTelat)}</td>
        <td class="col-potongan-detail text-right tabular-nums ${potAbsen > 0 ? 'payroll-text-danger' : ''}">${payrollMoney(potAbsen)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(bpjsTkCompany)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(bpjsTkEmployee)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(bpjsKesCompanyDed)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(bpjsKesEmployee)}</td>
        <td class="col-potongan-detail text-right tabular-nums">${payrollMoney(grossTax)}</td>
        <td class="col-potongan-detail text-center tabular-nums">${taxRate > 0 ? (taxRate + '%') : '0%'}</td>
        <td class="col-pph21 text-right tabular-nums">${payrollMoney(pph21)}</td>
        <td class="col-total-potongan text-right tabular-nums font-semibold ${totalDeductions > 0 ? 'payroll-text-danger' : ''}">${payrollMoney(totalDeductions)}</td>

        <!-- SALARY NET -->
        <td class="col-salary-net text-right tabular-nums payroll-net-cell" style="background:color-mix(in srgb, #8b5cf6 10%, transparent);">
          <strong>${payrollNetMoney(salaryNet)}</strong>
        </td>

        <td class="col-status text-center">
          <span class="payroll-status-pill ${status}">${escapePayrollText(record.status || '-')}</span>
        </td>
        <td class="col-freeze-action text-center">
          <button class="btn small secondary payroll-row-action" type="button" onclick="showPayrollDetail(${Number(record.id)})">Detail</button>
        </td>
      </tr>`;



    }).join('');

    window.initMatrixPan?.();
  }



  // Show payroll detail



  function showPayrollDetail(payrollId) {



    fetch(projectUrl(`/api/payroll/${payrollId}`))



      .then(r => r.json())



      .then(response => {



        if (response.ok) {



          populatePayrollDetail(response.data);



          document.getElementById('payrollDetailModal').setAttribute('aria-hidden', 'false');



          document.getElementById('payrollDetailModal').classList.add('show');



        } else {



          showAlert(response.message || 'Failed to load payroll detail', 'error');



        }



      })



      .catch(() => showAlert('Gagal memuat detail Payroll. Coba buka Detail kembali.', 'error'));



  }



  function payrollBreakdownValue(value, currency = true) {



    const number = Number(value || 0);



    return currency ? `Rp ${formatNumber(number)}` : formatNumber(number);



  }



  function renderPayrollBreakdown(record) {



    const root = document.getElementById('payrollEngineBreakdown');



    if (!root) return;



    const breakdown = record.breakdown || {};



    if (!Object.keys(breakdown).length) {



      root.innerHTML = '<div class="muted">Breakdown belum tersedia.</div>';



      return;



    }



    const deductions = breakdown.deductions || {};



    const rows = [



      ['Gross Salary', breakdown.gross ?? record.gross_salary, true],



      ['Basic Salary', breakdown.basic_salary?.salary_base ?? record.salary_base, true],



      ['Daily Rate', breakdown.basic_salary?.daily_rate ?? record.daily_rate, true],



      ['Attendance Deduction', Number(deductions.potongan_telat || 0) + Number(deductions.potongan_absen || 0), true],



      ['Custom Deduction', deductions.custom?.total ?? record.potongan_lain, true],



      ['Pinjaman / Koperasi', deductions.loan ?? deductions.custom?.items?.loan ?? record.potongan_pinjaman ?? 0, true],



      ['Allowances', breakdown.allowances?.total ?? record.tunjangan, true],



      ['BPJS Employee', breakdown.bpjs?.employee_total || 0, true],



      ['BPJS Company', breakdown.bpjs?.company_total || 0, true],



      [breakdown.tax?.rule_version ? 'PPh21 masa ini / pengembalian (-)' : 'Tax Estimate (legacy)', breakdown.tax?.monthly_tax || 0, true],



      ['THR', breakdown.thr?.amount || 0, true],



      ['Overtime', breakdown.overtime?.amount || 0, true],



      ['Net Salary', breakdown.net ?? record.total_gaji, true],



    ];



    if (breakdown.tax?.rule_version) {
      const tax = breakdown.tax;
      rows.push(['PPh21 — metode', `${tax.method} · ${tax.funding_method}`, false],
        ['Masa pajak / kategori TER', `${tax.period} · ${tax.category || '-'}`, false],
        ['Bruto pajak masa ini (akumulasi)', tax.gross_monthly_taxable_base, true],
        ['Tunjangan PPh21 Gross-up', tax.tax_allowance || 0, true],
        ['Premi perusahaan kena pajak', tax.employer_taxable_premiums, true],
        ['Iuran Employee memenuhi syarat (pengurang tahunan)', tax.employee_eligible_pension, true]);
      if (tax.ter_rate_percent != null) rows.push(['Tarif TER %', tax.ter_rate_percent, false]);
      if (tax.method === 'PASAL17_FINAL') rows.push(
        ['Tahunan — bruto', tax.annual_gross, true], ['Tahunan — biaya jabatan', tax.occupational_expense, true],
        ['Tahunan — iuran pensiun/JHT/JP', tax.annual_pension, true], ['Tahunan — zakat wajib', tax.annual_donation, true],
        ['Tahunan — neto aktual', tax.annual_net, true], ['Tahunan — neto disetahunkan', tax.annualized_net, true],
        ['Tahunan — PTKP', tax.ptkp, true], ['Tahunan — PKP ribuan', tax.annual_taxable, true],
        ['Tahunan — PPh21 terutang', tax.annual_tax, true], ['Tahunan — sudah dipotong', tax.previous_withholding, true],
        ['Pengembalian PPh21 Employee', tax.refund, true]);
    }
    root.innerHTML = '';



    rows.forEach(([label, value, currency]) => {



      const item = document.createElement('div');



      item.className = 'payroll-breakdown-item';



      const labelEl = document.createElement('span');



      const valueEl = document.createElement('strong');



      labelEl.textContent = label;



      valueEl.textContent = label === 'Net Salary' ? payrollNetMoney(value) : (currency ? payrollBreakdownValue(value, true) : String(value || '-'));



      item.append(labelEl, valueEl);



      root.appendChild(item);



    });



  }



  // Populate payroll detail modal



  function populatePayrollDetail(record) {



    const detailAlert = document.getElementById('payrollDetailAlert');



    if (detailAlert && currentPayrollId !== record.id) detailAlert.style.display = 'none';



    currentPayrollId = record.id;



    document.getElementById('detailEmployeeName').textContent = record.employee_name || '-';



    document.getElementById('detailEmployeeEmail').textContent = record.employee_email;



    document.getElementById('detailPeriod').textContent = record.period;



    document.getElementById('detailAttendancePeriod').textContent = `${record.period_start || '-'} - ${record.period_end || '-'}`;



    document.getElementById('detailPayDate').textContent = record.pay_date || '-';



    document.getElementById('detailPayrollSchedule').textContent = record.payroll_schedule === 'MID_MONTH' ? 'Tengah Bulan' : 'Akhir Bulan';



    document.getElementById('detailPayrollScheme').textContent = record.payroll_scheme === 'FULL_MONTHLY_DEDUCTION' ? 'Full Monthly' : 'Prorated';



    document.getElementById('detailOfficialSource').textContent = record.official_calculation_source === 'approved_timesheet_and_overtime' ? 'Canonical Timesheet + Overtime' : record.official_calculation_source === 'work_plan' ? 'Work Plan / Roster (Legacy)' : 'Baseline Attendance (Legacy)';



    document.getElementById('detailAttendanceDays').textContent = record.attendance_days;



    document.getElementById('detailLateDays').textContent = record.late_days;



    document.getElementById('detailAbsentDays').textContent = record.absent_days;



    document.getElementById('detailLeaveDays').textContent = record.leave_days;



    document.getElementById('calcBaseSalary').textContent = `Rp ${formatNumber(record.salary_base)}`;



    document.getElementById('calcLateDeduction').textContent = `Rp ${formatNumber(record.potongan_telat)}`;



    document.getElementById('calcAbsentDeduction').textContent = `Rp ${formatNumber(record.potongan_absen)}`;



    const bdown = payrollBreakdown(record);
    const bDeductions = bdown.deductions || {};
    const bOvertime = bdown.overtime || {};
    const pAuth = record.payroll_authority || {};

    let parsedDeductions = {};
    try {
      if (typeof record.deduction_json === 'string') parsedDeductions = JSON.parse(record.deduction_json || '{}');
      else if (typeof record.deduction_json === 'object') parsedDeductions = record.deduction_json || {};
    } catch (_) {}

    currentPayrollTunjangan = Number(bdown.adjustment?.tunjangan ?? bdown.calculation_inputs?.config?.tunjangan ?? 0);
    const customDedItems = bDeductions.custom?.items || bDeductions.custom || {};
    const otherDeductionsVal = Number(
      bdown.adjustment?.potongan_lain
      ?? bdown.calculation_inputs?.config?.potongan_lain
      ?? parsedDeductions.period_adjustment
      ?? parsedDeductions.potongan_lain
      ?? customDedItems.potongan_lain
      ?? (Object.keys(bdown).length ? 0 : (record.potongan_lain || 0))
    );
    document.getElementById('calcOtherDeductions').textContent = `Rp ${formatNumber(otherDeductionsVal)}`;

    const otHours = Number(record.overtime_hours ?? bOvertime.hours ?? pAuth.overtime_hours ?? 0);
    const otRate = Number(record.overtime_rate ?? bOvertime.rate ?? 0);
    const otDutyDays = Number(record.overtime_duty_days ?? record.overtime_duty_count ?? bOvertime.duty_days ?? pAuth.overtime_duty_days ?? (record.overtime_days || 0));
    const otDutyRate = Number(record.overtime_duty_rate ?? bOvertime.duty_rate ?? (otDutyDays > 0 && bOvertime.duty_amount ? Math.round(bOvertime.duty_amount / otDutyDays) : 0));

    const otHoursHoliday = Number(record.overtime_hours_holiday ?? bOvertime.hours_holiday ?? pAuth.overtime_hours_holiday ?? 0);
    const otDutyHoliday = Number(record.overtime_duty_holiday ?? bOvertime.duty_holiday ?? pAuth.overtime_duty_holiday ?? 0);

    const otHoursElem = document.getElementById('detailOvertimeHours');
    if (otHoursElem) {
      otHoursElem.textContent = `${formatNumber(otHours)} Jam`;
    }
    const otHoursSub = document.getElementById('detailOvertimeHoursSub');
    if (otHoursSub) {
      otHoursSub.textContent = otRate > 0 ? `Rate: Rp ${formatNumber(otRate)}/jam` : 'Jam Tambahan Bertugas';
    }

    const otDutyElem = document.getElementById('detailOvertimeDuty');
    if (otDutyElem) {
      otDutyElem.textContent = `${otDutyDays} Hari`;
    }
    const otDutySub = document.getElementById('detailOvertimeDutySub');
    if (otDutySub) {
      otDutySub.textContent = otDutyRate > 0 ? `Rate: Rp ${formatNumber(otDutyRate)}/duty` : 'Tukar Jaga / Tambah 1 Duty';
    }

    const otHoursHolElem = document.getElementById('detailOvertimeHoursHoliday');
    if (otHoursHolElem) {
      otHoursHolElem.textContent = `${formatNumber(otHoursHoliday)} Jam`;
    }
    const otHoursHolSub = document.getElementById('detailOvertimeHoursHolidaySub');
    if (otHoursHolSub) {
      otHoursHolSub.textContent = otRate > 0 ? `Rate Libur: Rp ${formatNumber(otRate)}/jam` : 'Jam Lembur Hari Libur';
    }

    const otDutyHolElem = document.getElementById('detailOvertimeDutyHoliday');
    if (otDutyHolElem) {
      otDutyHolElem.textContent = `${otDutyHoliday} Hari`;
    }
    const otDutyHolSub = document.getElementById('detailOvertimeDutyHolidaySub');
    if (otDutyHolSub) {
      otDutyHolSub.textContent = otDutyRate > 0 ? `Rate Libur: Rp ${formatNumber(otDutyRate)}/duty` : 'Tugas Lembur Hari Libur';
    }

    const loanVal = Number(record.potongan_pinjaman ?? bDeductions.loan ?? parsedDeductions.loan ?? customDedItems.loan ?? 0);
    const loanOfficeVal = Number(record.loan_office ?? bDeductions.loan_office ?? parsedDeductions.loan_office ?? customDedItems.loan_office ?? 0);
    const wagelyVal = Number(record.wagely ?? bDeductions.wagely ?? parsedDeductions.wagely ?? customDedItems.wagely ?? 0);
    const gajikuVal = Number(record.gajiku ?? bDeductions.gajiku ?? parsedDeductions.gajiku ?? customDedItems.gajiku ?? 0);
    const potonganThrVal = Number(record.potongan_thr ?? bDeductions.potongan_thr ?? parsedDeductions.potongan_thr ?? customDedItems.potongan_thr ?? customDedItems.thr ?? 0);

    const calcLoanElem = document.getElementById('calcLoanDeduction');
    if (calcLoanElem) calcLoanElem.textContent = `Rp ${formatNumber(loanVal)}`;

    const calcLoanOfficeElem = document.getElementById('calcLoanOffice');
    if (calcLoanOfficeElem) calcLoanOfficeElem.textContent = `Rp ${formatNumber(loanOfficeVal)}`;

    const calcWagelyElem = document.getElementById('calcWagely');
    if (calcWagelyElem) calcWagelyElem.textContent = `Rp ${formatNumber(wagelyVal)}`;

    const calcGajikuElem = document.getElementById('calcGajiku');
    if (calcGajikuElem) calcGajikuElem.textContent = `Rp ${formatNumber(gajikuVal)}`;

    const calcPotonganThrElem = document.getElementById('calcPotonganThr');
    if (calcPotonganThrElem) calcPotonganThrElem.textContent = `Rp ${formatNumber(potonganThrVal)}`;

    document.getElementById('calcAllowances').textContent = `Rp ${formatNumber(Number(record.tunjangan || 0) + Number(payrollBreakdown(record).tax?.tax_allowance || 0))}`;
    document.getElementById('calcTotalSalary').textContent = payrollNetMoney(record.total_gaji);

    let parsedAllowances = {};
    try {
      if (typeof record.allowance_json === 'string') parsedAllowances = JSON.parse(record.allowance_json || '{}');
      else if (typeof record.allowance_json === 'object') parsedAllowances = record.allowance_json || {};
    } catch (_) {}
    const bAllowances = (record.breakdown && record.breakdown.allowances && record.breakdown.allowances.items) || {};
    const fixOtVal = Number(record.fix_ot ?? parsedAllowances.fix_ot ?? bAllowances.fix_ot ?? 0);
    const medicalClaimVal = Number(record.medical_claim ?? parsedAllowances.medical_claim ?? bAllowances.medical_claim ?? 0);
    const lessSalaryVal = Number(record.less_salary ?? parsedAllowances.less_salary ?? bAllowances.less_salary ?? bdown.adjustment?.less_salary ?? 0);

    const calcLessSalaryElem = document.getElementById('calcLessSalary');
    if (calcLessSalaryElem) calcLessSalaryElem.textContent = `Rp ${formatNumber(lessSalaryVal)}`;

    const calcFixOtElem = document.getElementById('calcFixOt');
    if (calcFixOtElem) calcFixOtElem.textContent = `Rp ${formatNumber(fixOtVal)}`;

    const calcMedicalClaimElem = document.getElementById('calcMedicalClaim');
    if (calcMedicalClaimElem) calcMedicalClaimElem.textContent = `Rp ${formatNumber(medicalClaimVal)}`;

    const bpjsKesehatanEnabled = (record.bpjs_kesehatan_enabled !== 0 && record.bpjs_kesehatan_enabled !== false && record.bpjs_kesehatan_enabled !== '0');
    const bpjsCompanyKes = Number((record.breakdown?.bpjs?.items?.company?.kesehatan) || 0);
    const bpjsEmpKes = Number((record.breakdown?.bpjs?.items?.employee?.kesehatan) || 0);
    const isBpjsKesOffCover = !bpjsKesehatanEnabled || (!record.bpjs_enabled && bpjsCompanyKes === 0 && bpjsEmpKes === 0);

    const canonicalDraft = record.official_calculation_source === 'approved_timesheet_and_overtime' &&
      !record.read_only && String(record.status || '').toLowerCase() === 'draft';
    const editable = payrollCanManage && canonicalDraft;

    if (payrollEnabled) {
      const editOtherDedElem = document.getElementById('editOtherDeductions');
      if (editOtherDedElem) editOtherDedElem.value = otherDeductionsVal;
      const editLoanElem = document.getElementById('editLoanDeduction');
      if (editLoanElem) editLoanElem.value = loanVal;
      const editLoanOfficeElem = document.getElementById('editLoanOffice');
      if (editLoanOfficeElem) editLoanOfficeElem.value = loanOfficeVal;
      const editWagelyElem = document.getElementById('editLoanWagely');
      if (editWagelyElem) editWagelyElem.value = wagelyVal;
      const editGajikuElem = document.getElementById('editLoanGajiku');
      if (editGajikuElem) editGajikuElem.value = gajikuVal;
      const editPotonganThrElem = document.getElementById('editPotonganThr');
      if (editPotonganThrElem) editPotonganThrElem.value = potonganThrVal;
      const editLessSalaryElem = document.getElementById('editLessSalary');
      if (editLessSalaryElem) editLessSalaryElem.value = lessSalaryVal;

      const editMedicalElem = document.getElementById('editMedicalClaim');
      if (editMedicalElem) {
        editMedicalElem.value = medicalClaimVal;
        if (!isBpjsKesOffCover) {
          // BPJS Kes dicover -> Medical disabled (abu-abu)
          editMedicalElem.disabled = true;
          editMedicalElem.style.backgroundColor = 'var(--bg-muted, #f1f5f9)';
          editMedicalElem.style.cursor = 'not-allowed';
        } else {
          // BPJS Kes off-cover -> Medical bisa diinput jika draft/editable
          editMedicalElem.disabled = !editable;
          editMedicalElem.style.backgroundColor = '';
          editMedicalElem.style.cursor = '';
        }
      }
    }

    renderPayrollBreakdown(record);

    ['btnSavePayroll', 'editOtherDeductions', 'editLoanDeduction', 'editLoanOffice', 'editLoanWagely', 'editLoanGajiku', 'editPotonganThr', 'editLessSalary'].forEach(id => {
      const control = document.getElementById(id);
      if (control) control.disabled = !editable;
    });



    const approveBtn = document.getElementById('btnApprovePayroll');



    if (approveBtn) {



      const approved = String(record.status || '').toLowerCase() === 'approved';



      approveBtn.disabled = !canonicalDraft || !payrollCanApprove;



      approveBtn.textContent = approved ? 'Approved' : 'Approve';



    }



  }



  // Generate uses the profile saved by the separate Save action.



  async function generatePayroll(formData) {



    if (!profileReady || profileBusy || !payrollCanManage || !savedProfileSignature ||



        currentProfileSignature() !== savedProfileSignature) return;



    profileBusy = true; syncProfileControls();



    try {



      const response = await fetch(projectUrl('/api/payroll/generate'), {



        method: 'POST',



        headers: {
          'Content-Type': 'application/json',
          'Idempotency-Key': (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : ('idemp-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9)),
          ...(payrollCsrfToken ? {'X-CSRF-Token': payrollCsrfToken} : {})
        },



        body: JSON.stringify(formData)



      });



      const body = await response.json();



      if (!response.ok || !body.ok) throw new Error(body.message || 'Generate gagal. Periksa sumber Timesheet dan Overtime yang approved/locked.');



      const periodSelect = document.getElementById('periodSelect');



      if (![...periodSelect.options].some(option => option.value === formData.period)) periodSelect.add(new Option(formData.period, formData.period));



      periodSelect.value = formData.period;



      document.getElementById('gmiTabRecords').click();



      loadPayrollData();



      populatePayrollDetail(body.data);



      const modal = document.getElementById('payrollDetailModal');



      modal.setAttribute('aria-hidden', 'false'); modal.classList.add('show');



      showAlert(body.message || 'Draft Payroll existing dibuat; periksa detail sebelum Approve.', 'success');



    } catch(error) {



      showAlert(error.message || 'Gagal membuat Payroll.', 'error');



    } finally {



      profileBusy = false; syncProfileControls();



    }



  }



  async function exportRecords() {



    const params = payrollRecordQuery();



    if (!params.get('period')) {showAlert('Pilih periode Records terlebih dahulu.', 'warning'); return;}



    try {



      const response = await fetch(`/api/payroll/list?${params}`, {cache: 'no-store'});



      const body = await response.json();



      if (!response.ok || !body.ok) throw new Error(body.message || 'Gagal memuat data ekspor.');



      const filteredExport = applyPayrollClientFilters(body.data || []);

      if (!filteredExport.length) {showAlert('Tidak ada data pada filter ini untuk diekspor.', 'warning'); return;}

      exportToCSV(filteredExport, `payroll_${params.get('period')}.csv`);



    } catch(error) {showAlert(error.message || 'Gagal mengekspor Records.', 'error');}



  }



  function exportToCSV(data, filename) {



    // Keep the existing export columns for historical consumers. Retired review



    // metadata is archival only and cannot enable any action on this page.



    const money = value => Number(value || 0);



    const headers = [
      'Employee', 'NIP', 'Jabatan', 'No Rekening', 'Period', 'Attendance Period', 'Pay Date', 'Schedule', 'Scheme', 'Official Source',
      'NPWP', 'Status PTKP', 'Tier PPh', 'UMP / UMK 2026',
      'Base Salary', 'Scheduled Days', 'Working Days', 'Late Days', 'Absent Days', 'Leave Days', 'Project Schedule Days',
      'FIX OT', 'Title Allowance', 'Daily Allowance', 'Shift Allowance', 'Transport Allowance', 'Lain-lain Allowance',
      'JKK JKM Company', 'JHT Company', 'JP Company', 'BPJS Kesehatan Company', 'Medical Claim', 'THR Allowance', 'Less Salary', 'Total Allowances',
      'Gross Salary', 'Jam Lembur', 'Rate Jam', 'Total Lembur Jam', 'Hari/Duty Lembur', 'Rate Duty', 'Total Lembur Duty', 'Jam Lembur Libur', 'Duty Lembur Libur', 'Total Lembur', 'Gross After OT',
      'Potongan Koperasi', 'Potongan Pinjaman', 'Kasbon Reguler', 'Kasbon Wagely', 'Kasbon Gajiku', 'Potongan THR', 'Potongan Lain-lain', 'Potongan Telat', 'Potongan Absen',
      'BPJS-TK Company Total', 'BPJS-TK Employee Total', 'BPJS Kesehatan Company Ded', 'BPJS Kesehatan Employee',
      'Gross Taxable Base', 'TER Tax Rate', 'PPh21 Amount', 'Total Deductions', 'Salary Net',
      'Status', 'Site', 'Workforce Scope', 'Client Scope Type', 'Site Scope Type'
    ];

    const csvRows = data.map(record => {
      const breakdown = record.breakdown || {};
      const deductions = breakdown.deductions || {};
      const customDeductions = deductions.custom?.items || deductions.custom || {};
      const allowances = breakdown.allowances || {};
      const allowanceItems = allowances.items || record.allowance_json || {};
      const bpjs = breakdown.bpjs || {};
      const bpjsCompany = bpjs.items?.company || {};
      const bpjsEmployee = bpjs.items?.employee || {};
      const tax = breakdown.tax || {};
      const overtime = breakdown.overtime || {};

      const baseSalary = money(record.salary_base || record.base_salary || record.gaji_pokok);
      const scheduleDays = Number(record.scheduled_work_days ?? breakdown.calculation_inputs?.attendance_summary?.scheduled_work_days ?? 0);
      const workingDays = Number(record.working_days ?? record.attendance_days ?? 0);
      const lateDays = Number(record.late_days ?? breakdown.attendance?.late_days ?? 0);
      const absentDays = Number(record.absent_days ?? 0);
      const leaveDays = Number(record.leave_days ?? breakdown.attendance?.leave_days ?? 0);
      const projectScheduleDays = Number(record.project_schedule_days ?? record.scheduled_work_days ?? 21);

      // FIX OT: Nilai dari canonical input (allowanceItems.fix_ot, record.fix_ot)
      const fixOt = money(allowanceItems.fix_ot ?? record.fix_ot ?? 0);
      const titleAllowance = money(allowanceItems.title || allowanceItems.tunjangan_jabatan || allowanceItems.jabatan);
      const dailyAllowance = money(allowanceItems.daily || allowanceItems.harian);
      const shiftAllowance = money(allowanceItems.shift || allowanceItems.shift_allowance);
      const transportAllowance = money(allowanceItems.transport);
      const otherAllowance = money(allowanceItems.lain_lain || allowanceItems.other)
        + money(allowanceItems.makan)
        + money(allowanceItems.tetap)
        + money(allowanceItems.custom)
        + money(allowanceItems.period_adjustment);
      const jkkJkm = money(bpjsCompany.jkk) + money(bpjsCompany.jkm);
      const jhtCompany = money(bpjsCompany.jht);
      const jpCompany = money(bpjsCompany.jp);
      const bpjsKesCompany = money(bpjsCompany.kesehatan);
      const medicalClaim = money(allowanceItems.medical_claim ?? record.medical_claim ?? 0);
      const thrAmount = money(breakdown.thr?.amount || allowanceItems.thr);
      const lessSalary = money(allowanceItems.less_salary);
      const totalAllowances = money(
        allowances.total ?? record.tunjangan ?? (fixOt + titleAllowance + dailyAllowance + shiftAllowance + transportAllowance + otherAllowance + medicalClaim + lessSalary)
      ) + money(tax.tax_allowance);

      const grossSalary = money(breakdown.gross ?? record.gross_salary ?? baseSalary) + totalAllowances + thrAmount;
      const otHours = Number(record.overtime_hours ?? overtime.hours ?? 0);
      const otRate = money(record.overtime_rate ?? overtime.rate ?? 0);
      const otHoursAmount = money(overtime.hours_amount ?? (otHours * otRate));
      const otDutyDays = Number(record.overtime_duty_days ?? record.overtime_duty_count ?? overtime.duty_days ?? (record.overtime_days || 0));
      const otDutyRate = money(record.overtime_duty_rate ?? overtime.duty_rate ?? (otDutyDays > 0 && overtime.duty_amount ? Math.round(overtime.duty_amount / otDutyDays) : 0));
      const otDutyAmount = money(overtime.duty_amount ?? (otDutyDays * otDutyRate));
      const otHoursHoliday = Number(record.overtime_hours_holiday ?? overtime.hours_holiday ?? 0);
      const otDutyHoliday = Number(record.overtime_duty_holiday ?? overtime.duty_holiday ?? 0);
      const otTotalAmount = money(overtime.amount ?? record.overtime_pay ?? (otHoursAmount + otDutyAmount));
      const grossAfterOt = grossSalary + otTotalAmount;

      const loanKoperasi = money(customDeductions.loan || customDeductions.pinjaman_koperasi || record.potongan_pinjaman);
      const loanOffice = money(customDeductions.loan_office || record.loan_office);
      const loan = loanKoperasi;
      const reg = money(customDeductions.reg || customDeductions.potongan_reg);
      const wagely = money(customDeductions.wagely || record.wagely);
      const gajiku = money(customDeductions.gajiku || record.gajiku);
      const potThr = money(customDeductions.thr || customDeductions.potongan_thr);
      const deductionLain = money(
        customDeductions.potongan_lain
        || customDeductions.deduction
        || customDeductions.deduction_lain
        || customDeductions.custom
        || customDeductions.lain
        || customDeductions.penalty
        || customDeductions.period_adjustment
        || breakdown.adjustment?.potongan_lain
        || (breakdown.deductions?.custom ? 0 : record.potongan_lain)
      );
      const potTelat = money(deductions.potongan_telat ?? record.potongan_telat);
      const potAbsen = money(deductions.potongan_absen ?? record.potongan_absen)
        + money(deductions.potongan_under_minimum_work ?? record.potongan_under_minimum_work);
      const bpjsTkCompany = money(bpjs.company_total || (jkkJkm + jhtCompany + jpCompany));
      const bpjsTkEmployee = money(bpjsEmployee.jht) + money(bpjsEmployee.jp);
      const bpjsKesCompanyDed = bpjsKesCompany;
      const bpjsKesEmployee = money(bpjsEmployee.kesehatan);
      const grossTax = money(tax.gross_monthly_taxable_base);
      const taxRate = Number(tax.ter_rate_percent || 0);
      const pph21 = money(tax.monthly_tax);
      const totalDeductions = money(breakdown.total_deductions ?? (loan + loanOffice + reg + wagely + gajiku + potThr + deductionLain + potTelat + potAbsen + bpjsTkEmployee + bpjsKesEmployee + pph21));
      const salaryNet = money(breakdown.net ?? record.total_gaji ?? (grossAfterOt - totalDeductions));

      return [
        record.employee_name || record.employee_email,
        record.employee_number || '',
        record.employee_job_title || '',
        record.employee_bank_account ? ((record.employee_bank_name ? record.employee_bank_name + ' - ' : '') + record.employee_bank_account) : '',
        record.period,
        `${record.period_start || ''} - ${record.period_end || ''}`,
        record.pay_date || '',
        record.payroll_schedule || 'MONTH_END',
        record.payroll_scheme || 'PRORATED_ATTENDANCE',
        record.official_calculation_source || 'attendance_summary_by_cycle',

        // Masterdata F-I
        record.employee_npwp || tax.finance_snapshot?.tax_number || record.npwp || '-',
        record.employee_ptkp || record.tax_status || tax.status || 'TK0',
        record.employee_ter_category ? ('TER ' + record.employee_ter_category) : (tax.category ? ('TER ' + tax.category) : '-'),
        Number(record.ump_umk_2026 || 4800000),

        // Masterdata J-N
        baseSalary,
        scheduleDays,
        workingDays,
        lateDays,
        absentDays,
        leaveDays,
        projectScheduleDays,

        // Masterdata O-AC
        fixOt,
        titleAllowance,
        dailyAllowance,
        shiftAllowance,
        transportAllowance,
        otherAllowance,
        jkkJkm,
        jhtCompany,
        jpCompany,
        bpjsKesCompany,
        medicalClaim,
        thrAmount,
        lessSalary,
        totalAllowances,

        // Masterdata AD
        grossSalary,

        // Overtime: Jam & Duty dipisahkan
        otHours,
        otRate,
        otHoursAmount,
        otDutyDays,
        otDutyRate,
        otDutyAmount,
        otHoursHoliday,
        otDutyHoliday,
        otTotalAmount,

        // Masterdata AH
        grossAfterOt,

        // Masterdata AI-AV
        loan,
        loanOffice,
        reg,
        wagely,
        gajiku,
        potThr,
        deductionLain,
        potTelat,
        potAbsen,
        bpjsTkCompany,
        bpjsTkEmployee,
        bpjsKesCompanyDed,
        bpjsKesEmployee,
        grossTax,
        taxRate,
        pph21,
        totalDeductions,

        // Masterdata AW
        salaryNet,

        record.status,
        record.site_name || '',
        record.workforce_scope || 'customer',
        record.client_scope_type || 'customer',
        record.site_scope_type || 'customer'
      ];
    });



    const csvCell = value => {



      let text = String(value ?? '');



      if (typeof value === 'string' && /^[\s\u0000-\u001f]*[=+@-]/.test(text)) text = "'" + text;



      return '"' + text.replace(/"/g, '""') + '"';



    };



    const csvContent = [headers, ...csvRows].map(row => row.map(csvCell).join(',')).join('\n');



    const url = URL.createObjectURL(new Blob([csvContent], {type: 'text/csv;charset=utf-8'}));



    const link = document.createElement('a'); link.href = url; link.download = filename;



    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);



  }



  // Utility functions



  function formatNumber(num) {



    return new Intl.NumberFormat('id-ID').format(num);



  }



  let alertTimer;



  function showAlert(message, type = 'info') {



    clearTimeout(alertTimer);



    const alert = document.getElementById('payrollAlert');



    alert.textContent = message;



    alert.className = `alert ${type}`;



    alert.style.display = 'block';



    const detailAlert = document.getElementById('payrollDetailAlert');



    if (detailAlert && document.getElementById('payrollDetailModal').classList.contains('show')) {



      detailAlert.textContent = message;



      detailAlert.className = `alert ${type}`;



      detailAlert.style.display = 'block';



    }



    if (type === 'success' || type === 'info') alertTimer = setTimeout(() => {



      alert.style.display = 'none';



      if (detailAlert) detailAlert.style.display = 'none';



    }, 10000);



  }



  function savePayrollAdjustment() {
    if (!currentPayrollId || !payrollEnabled) return;
    const readNonNegative = (id) => {
      const raw = document.getElementById(id)?.value;
      const num = raw === '' || raw === undefined || raw === null ? 0 : Number(raw);
      return Number.isFinite(num) && num >= 0 ? num : null;
    };
    const potonganLain = readNonNegative('editOtherDeductions');
    const loan = readNonNegative('editLoanDeduction');
    const loanOffice = readNonNegative('editLoanOffice');
    const wagely = readNonNegative('editLoanWagely');
    const gajiku = readNonNegative('editLoanGajiku');
    const potonganThr = readNonNegative('editPotonganThr');
    const lessSalary = readNonNegative('editLessSalary');
    const medicalClaim = readNonNegative('editMedicalClaim');
    if ([potonganLain, loan, loanOffice, wagely, gajiku, potonganThr, lessSalary, medicalClaim].some(v => v === null)) {
      showAlert('Nominal penyesuaian payroll tidak valid atau bernilai minus.', 'error');
      return;
    }
    const saveBtn = document.getElementById('btnSavePayroll');
    if (saveBtn) {
      if (saveBtn.disabled) return;
      saveBtn.disabled = true;
    }

    fetch(projectUrl(`/api/payroll/${currentPayrollId}/update`), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})
      },
      body: JSON.stringify({
        tunjangan: currentPayrollTunjangan,
        potongan_lain: potonganLain,
        loan,
        potongan_pinjaman: loan,
        loan_office: loanOffice,
        wagely,
        gajiku,
        potongan_thr: potonganThr,
        less_salary: lessSalary,
        medical_claim: medicalClaim
      })
    })
    .then(async r => {
      const text = await r.text();
      try {
        return JSON.parse(text);
      } catch (_) {
        throw new Error(`HTTP ${r.status}`);
      }
    })
    .then(response => {
      if (response.ok) {
        populatePayrollDetail(response.data);
        loadPayrollData();
        showAlert(response.message || 'Payroll updated', 'success');
      } else {
        showAlert(response.message || 'Failed to update payroll', 'error');
      }
    })
    .catch((err) => showAlert(err?.message ? `Gagal memperbarui payroll: ${err.message}` : 'Error updating payroll', 'error'))
    .finally(() => {
      if (saveBtn && currentPayrollId) {
        // Re-sync based on latest populated state if still draft
        const approveBtn = document.getElementById('btnApprovePayroll');
        const isApproved = approveBtn && approveBtn.textContent === 'Approved';
        if (!isApproved) saveBtn.disabled = false;
      }
    });
  }

  function approvePayroll() {
    if (!currentPayrollId) return;
    const approveBtn = document.getElementById('btnApprovePayroll');
    if (approveBtn) {
      if (approveBtn.disabled) return;
      approveBtn.disabled = true;
    }

    fetch(projectUrl(`/api/payroll/${currentPayrollId}/approve`), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})
      },
      body: JSON.stringify({})
    })
    .then(async r => {
      const text = await r.text();
      try {
        return JSON.parse(text);
      } catch (_) {
        throw new Error(`HTTP ${r.status}`);
      }
    })
    .then(response => {
      if (response.ok) {
        populatePayrollDetail(response.data);
        loadPayrollData();
        showAlert(response.message || 'Payroll approved', 'success');
      } else {
        showAlert(response.message || 'Failed to approve payroll', 'error');
      }
    })
    .catch((err) => showAlert(err?.message ? `Gagal approve payroll: ${err.message}` : 'Error approving payroll', 'error'));
  }



  // Event listeners



  function initialize() {



    if (!payrollCanManage) {



      document.querySelectorAll('#payrollGenerateForm input, #payrollGenerateForm select, #payrollGenerateForm button, [data-payroll-cycle-cutoff-form] input, [data-payroll-cycle-cutoff-form] select, [data-payroll-cycle-cutoff-form] button')



        .forEach(control => { control.disabled = true; });



    }



    const cutoffLoadBtn = document.getElementById('payrollCutoffLoadSaved');



    const cutoffForm = document.querySelector('[data-payroll-cycle-cutoff-form]');



    if (cutoffLoadBtn && cutoffForm) {



      cutoffLoadBtn.addEventListener('click', () => {



        const savedCutoffDay = cutoffForm.dataset.savedCutoffDay;



        const savedCutoffTime = cutoffForm.dataset.savedCutoffTime;



        const savedReviewDays = cutoffForm.dataset.savedReviewDays;



        const savedEffectiveFrom = cutoffForm.dataset.savedEffectiveFrom;



        const cutoffDayInput = document.getElementById('payrollCutoffDay');



        const cutoffTimeInput = document.getElementById('payrollCutoffTime');



        const reviewDaysInput = document.getElementById('payrollReviewDays');



        const effectiveFromInput = document.getElementById('payrollCycleEffectiveFrom');



        if (cutoffDayInput && savedCutoffDay !== undefined) cutoffDayInput.value = savedCutoffDay;



        if (cutoffTimeInput && savedCutoffTime !== undefined) cutoffTimeInput.value = savedCutoffTime;



        if (reviewDaysInput && savedReviewDays !== undefined) reviewDaysInput.value = savedReviewDays;



        if (effectiveFromInput && savedEffectiveFrom !== undefined) effectiveFromInput.value = savedEffectiveFrom;



      });



    }



    initializePeriodOptions();



    loadClients();



    document.getElementById('payrollProjectSelect').addEventListener('change', event => {



      const url = new URL(location.href);



      const tab = url.searchParams.get('payroll_tab');



      if (tab === 'gmiRecords') url.searchParams.set('period', document.getElementById('periodSelect').value);



      if (event.target.value) url.searchParams.set('site_id', event.target.value);



      else url.searchParams.delete('site_id');



      ['client_id', 'gmi_site_id', 'gmi_after'].forEach(key => url.searchParams.delete(key));



      location.assign(url);



    });



    window.addEventListener('payroll-policy-scope-change', event => {
      if (profileBusy) { event.preventDefault(); event.stopImmediatePropagation(); return; }
      syncProfileControls();
    });

    window.addEventListener('payroll-compensation-state-change', syncProfileControls);



    window.addEventListener('payroll-policy-binder-change', event => {



      if (profileBusy) { event.preventDefault(); event.stopImmediatePropagation(); }



    });



    window.addEventListener('payroll-context-period-change', event => {



      if (profileBusy) {



        event.stopImmediatePropagation();



        document.getElementById('pdContextPeriod').value = document.getElementById('period').value;



        window.dispatchEvent(new CustomEvent('payroll-context-period-reverted', {



          detail: {period: document.getElementById('period').value},



        }));



        return;



      }



      document.getElementById('period').value = event.detail?.period || '';
      loadEmployeeEarningSources();



    });



    window.addEventListener('payroll-profile-employee-change', event => {

      const detail = event.detail || {};

      selectedProfileEmployeeIds = detail.scope === 'employee' && Array.isArray(detail.employee_ids)
        ? detail.employee_ids.map(String).filter(Boolean)
        : [];

      const isSingle = detail.scope === 'employee' && selectedProfileEmployeeIds.length === 1 && String(detail.site_id) === String(payrollSiteId);

      selectedProfileEmployeeEmail = isSingle
        ? String(detail.employee_email || '').trim() : '';

      selectedProfileEmployeeId = selectedProfileEmployeeEmail ? String(detail.employee_id || '') : '';

      document.getElementById('period').value = detail.period || document.getElementById('pdContextPeriod')?.value || '';

      loadPayrollProfile(selectedProfileEmployeeEmail);
      loadEmployeeEarningSources();

    });



    // Dropdown filter and live search initialization



    function initPayrollFilterDropdown() {



      const filterShell = document.getElementById('payrollFilterShell');



      const filterPanel = document.getElementById('payrollFilterPanel');



      const filterToggle = document.getElementById('btnTogglePayrollFilter');



      const filterClose = document.getElementById('btnClosePayrollFilter');



      const filterReset = document.getElementById('btnResetPayrollFilter');



      const filterApply = document.getElementById('btnApplyPayrollFilter');



      const searchInput = document.getElementById('payrollSearchInput');



      if (!filterShell || !filterPanel || !filterToggle) return;



      const filterControls = [



        document.getElementById('statusSelect'),



        document.getElementById('workforceScopeSelect'),



        document.getElementById('clientSelect'),



        document.getElementById('schemeFilterSelect'),



        document.getElementById('scheduleFilterSelect'),



        document.getElementById('sourceFilterSelect')



      ].filter(Boolean);



      function syncFilterCount() {



        let count = 0;



        filterControls.forEach(ctrl => {



          const val = ctrl.value;



          const hasVal = Boolean(val && val !== 'all');



          if (hasVal) count++;



          const field = ctrl.closest('.employee-filter-field');



          if (field) field.classList.toggle('has-value', hasVal);



        });



        const countBadge = document.getElementById('payrollFilterCount');



        if (countBadge) {



          countBadge.hidden = count === 0;



          countBadge.textContent = String(count);



        }



        const panelBadge = document.getElementById('payrollFilterBadge');



        if (panelBadge) {



          panelBadge.hidden = count === 0;



          panelBadge.textContent = String(count);



        }



        filterToggle.classList.toggle('has-active-filters', count > 0);



        filterToggle.setAttribute('aria-expanded', filterPanel.hidden ? 'false' : 'true');



      }



      function openFilter() {



        filterPanel.hidden = false;



        syncFilterCount();



      }



      function closeFilter() {



        filterPanel.hidden = true;



        syncFilterCount();



      }



      filterToggle.addEventListener('click', (e) => {



        e.stopPropagation();



        if (filterPanel.hidden) openFilter();



        else closeFilter();



      });



      filterClose?.addEventListener('click', (e) => {



        e.stopPropagation();



        closeFilter();



        filterToggle.focus();



      });



      filterApply?.addEventListener('click', (e) => {



        e.stopPropagation();



        closeFilter();



        loadPayrollData();



      });



      filterReset?.addEventListener('click', (e) => {



        e.stopPropagation();



        filterControls.forEach(ctrl => {



          if (ctrl.id === 'workforceScopeSelect') ctrl.value = 'all';



          else ctrl.value = '';



        });



        syncFilterCount();



        loadPayrollData();



      });



      document.addEventListener('click', (e) => {



        if (filterPanel.hidden) return;



        if (!filterShell.contains(e.target)) {



          closeFilter();



        }



      });



      document.addEventListener('keydown', (e) => {



        if (e.key === 'Escape' && !filterPanel.hidden) {



          closeFilter();



        }



      });



      filterControls.forEach(ctrl => {



        ctrl.addEventListener('change', () => {



          syncFilterCount();



          if (['schemeFilterSelect', 'sourceFilterSelect'].includes(ctrl.id)) {



            renderPayrollTable(cachedPayrollRecords);



          } else {



            invalidateRecords();



          }



        });



      });



      searchInput?.addEventListener('input', () => {



        renderPayrollTable(cachedPayrollRecords);



      });



      syncFilterCount();
    }

    // Column manager dropdown and visibility toggle
    function initPayrollColumnManager() {
      const colShell = document.getElementById('payrollColManagerShell');
      const colToggle = document.getElementById('btnToggleColManager');
      const colPanel = document.getElementById('payrollColManagerPanel');
      const colClose = document.getElementById('btnCloseColManager');
      const btnShowAll = document.getElementById('btnColShowAll');
      const btnResetDefault = document.getElementById('btnColResetDefault');
      const tableWrap = document.getElementById('payrollTable');

      if (!colShell || !colToggle || !colPanel || !tableWrap) return;

      function openColManager() {
        colPanel.hidden = false;
        colToggle.setAttribute('aria-expanded', 'true');
        colToggle.classList.add('is-active');
      }

      function closeColManager() {
        colPanel.hidden = true;
        colToggle.setAttribute('aria-expanded', 'false');
        colToggle.classList.remove('is-active');
      }

      colToggle.addEventListener('click', (e) => {
        e.stopPropagation();
        if (colPanel.hidden) openColManager();
        else closeColManager();
      });

      colClose?.addEventListener('click', (e) => {
        e.stopPropagation();
        closeColManager();
        colToggle.focus();
      });

      document.addEventListener('click', (e) => {
        if (colPanel.hidden) return;
        if (!colShell.contains(e.target)) {
          closeColManager();
        }
      });

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !colPanel.hidden) {
          closeColManager();
        }
      });

      const checkboxes = colPanel.querySelectorAll('input[data-col-target]');

      const DEFAULT_HIDDEN_COLS = ['col-rekening', 'col-site', 'col-periode', 'col-skema'];

      function applyColumnVisibility() {
        const hiddenCols = [];
        checkboxes.forEach(cb => {
          const targetClass = cb.getAttribute('data-col-target');
          const hideClass = 'hide-' + targetClass;
          if (!cb.checked) {
            tableWrap.classList.add(hideClass);
            hiddenCols.push(targetClass);
          } else {
            tableWrap.classList.remove(hideClass);
          }
        });
        try {
          localStorage.setItem('payroll_hidden_cols', JSON.stringify(hiddenCols));
        } catch (err) {}
      }

      // Load saved preferences or fallback to default unchecked columns
      try {
        const stored = localStorage.getItem('payroll_hidden_cols');
        const hiddenCols = stored !== null ? JSON.parse(stored) : DEFAULT_HIDDEN_COLS;
        if (Array.isArray(hiddenCols)) {
          checkboxes.forEach(cb => {
            const target = cb.getAttribute('data-col-target');
            if (hiddenCols.includes(target)) {
              cb.checked = false;
              tableWrap.classList.add('hide-' + target);
            } else {
              cb.checked = true;
              tableWrap.classList.remove('hide-' + target);
            }
          });
        }
      } catch (err) {}

      checkboxes.forEach(cb => {
        cb.addEventListener('change', applyColumnVisibility);
      });

      btnShowAll?.addEventListener('click', () => {
        checkboxes.forEach(cb => cb.checked = true);
        applyColumnVisibility();
      });

      btnResetDefault?.addEventListener('click', () => {
        checkboxes.forEach(cb => {
          const target = cb.getAttribute('data-col-target');
          cb.checked = !DEFAULT_HIDDEN_COLS.includes(target);
        });
        try {
          localStorage.removeItem('payroll_hidden_cols');
        } catch (err) {}
        applyColumnVisibility();
      });
    }

    initPayrollFilterDropdown();
    initPayrollColumnManager();



    // Load payroll button



    document.getElementById('btnLoadPayroll').addEventListener('click', loadPayrollData);



    ['clientSelect', 'workforceScopeSelect', 'statusSelect', 'scheduleFilterSelect'].forEach(id => {
      document.getElementById(id)?.addEventListener('change', invalidateRecords);
    });

    document.getElementById('periodSelect')?.addEventListener('change', (e) => {
      if (e.target.value) {
        localStorage.setItem('payroll_active_period', e.target.value);
        const pdContext = document.getElementById('pdContextPeriod');
        if (pdContext && pdContext.value !== e.target.value) pdContext.value = e.target.value;
        const gmiPeriod = document.getElementById('gmiPeriodMonth');
        if (gmiPeriod && gmiPeriod.value !== e.target.value) gmiPeriod.value = e.target.value;
        loadPayrollData();
      }
    });

    document.getElementById('pdContextPeriod')?.addEventListener('change', (e) => {
      if (e.target.value) {
        localStorage.setItem('payroll_active_period', e.target.value);
        const pSel = document.getElementById('periodSelect');
        if (pSel) {
          if (![...pSel.options].some(o => o.value === e.target.value)) pSel.add(new Option(e.target.value, e.target.value));
          pSel.value = e.target.value;
        }
      }
    });

    document.getElementById('gmiPeriodMonth')?.addEventListener('change', (e) => {
      if (e.target.value) {
        localStorage.setItem('payroll_active_period', e.target.value);
        const pSel = document.getElementById('periodSelect');
        if (pSel) {
          if (![...pSel.options].some(o => o.value === e.target.value)) pSel.add(new Option(e.target.value, e.target.value));
          pSel.value = e.target.value;
        }
      }
    });

    if (document.getElementById('gmiTabRecords')?.getAttribute('aria-selected') === 'true') {
      loadPayrollData();
    }

    document.getElementById('gmiTabRecords')?.addEventListener('click', () => {
      const pSel = document.getElementById('periodSelect');
      const stored = localStorage.getItem('payroll_active_period') || document.getElementById('pdContextPeriod')?.value;
      if (pSel && stored && pSel.value !== stored) {
        if (![...pSel.options].some(o => o.value === stored)) {
          pSel.add(new Option(stored, stored));
        }
        pSel.value = stored;
      }
      loadPayrollData();
    });



    const otInfoModal = document.getElementById('payrollOvertimeAllowanceInfoModal');
    const otInfoOpenBtn = document.getElementById('btnOpenOvertimeAllowanceInfo');
    const closeOtInfoModal = () => {
      if (!otInfoModal) return;
      otInfoModal.classList.remove('show');
      otInfoModal.setAttribute('aria-hidden', 'true');
    };
    otInfoOpenBtn?.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      if (!otInfoModal) return;
      otInfoModal.classList.add('show');
      otInfoModal.setAttribute('aria-hidden', 'false');
    });
    document.getElementById('btnCloseOvertimeAllowanceInfo')?.addEventListener('click', closeOtInfoModal);
    document.getElementById('btnCloseOvertimeAllowanceInfoX')?.addEventListener('click', closeOtInfoModal);
    otInfoModal?.addEventListener('click', (e) => {
      if (e.target === otInfoModal) closeOtInfoModal();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && otInfoModal?.classList.contains('show')) closeOtInfoModal();
    });

    const profileInfoModal = document.getElementById('payrollProfileInfoModal');



    const profileInfoButton = document.getElementById('btnPayrollProfileInfo');



    const profileInfoClose = document.getElementById('btnClosePayrollProfileInfo');



    const closeProfileInfo = () => {



      profileInfoModal.classList.remove('show');



      profileInfoModal.setAttribute('aria-hidden', 'true');



      profileInfoButton.focus();



    };



    if (profileInfoButton && profileInfoModal) {



      profileInfoButton.addEventListener('click', () => {



        profileInfoModal.classList.add('show');



        profileInfoModal.setAttribute('aria-hidden', 'false');



        if (profileInfoClose) profileInfoClose.focus();



      });



      if (profileInfoClose) profileInfoClose.addEventListener('click', closeProfileInfo);



      profileInfoModal.addEventListener('click', event => {



        if (event.target === profileInfoModal) closeProfileInfo();



      });



      profileInfoModal.addEventListener('keydown', event => {



        if (event.key === 'Escape') closeProfileInfo();



        if (event.key === 'Tab') { event.preventDefault(); if (profileInfoClose) profileInfoClose.focus(); }



      });



    }



    const guideModal = document.getElementById('payrollWorkflowGuideModal');



    const guideButton = document.getElementById('btnOpenPayrollGuide');



    const guideClose = document.getElementById('btnClosePayrollGuide');



    const guideCloseFooter = document.getElementById('btnClosePayrollGuideFooter');



    const closeGuideModal = () => {



      if (!guideModal) return;



      guideModal.classList.remove('show');



      guideModal.setAttribute('aria-hidden', 'true');



      if (guideButton) guideButton.focus();



    };



    const openGuideModal = () => {



      if (!guideModal) return;



      guideModal.classList.add('show');



      guideModal.setAttribute('aria-hidden', 'false');



      if (guideClose) guideClose.focus();



    };



    if (guideButton && guideModal) {



      guideButton.addEventListener('click', openGuideModal);



      if (guideClose) guideClose.addEventListener('click', closeGuideModal);



      if (guideCloseFooter) guideCloseFooter.addEventListener('click', closeGuideModal);



      guideModal.addEventListener('click', event => {



        if (event.target === guideModal) closeGuideModal();



      });



      guideModal.addEventListener('keydown', event => {



        if (event.key === 'Escape') closeGuideModal();



      });



    }



    document.getElementById('btnSavePayrollProfile').addEventListener('click', savePayrollProfile);



    document.getElementById('btnLoadSavedPayrollProfile').addEventListener('click', () => loadPayrollProfile(selectedProfileEmployeeEmail));

    window.loadPayrollData = loadPayrollData;
    window.addEventListener('payroll-project-deductions-imported', () => {
      loadPayrollData();
      if (selectedProfileEmployeeEmail) {
        loadPayrollProfile(selectedProfileEmployeeEmail);
      }
    });




    const profileForm = document.getElementById('payrollGenerateForm');



    profileForm.addEventListener('input', syncProfileControls);



    profileForm.addEventListener('change', syncProfileControls);



    syncProfileControls();



    // Generate form submit



    document.getElementById('payrollGenerateForm').addEventListener('submit', (e) => {



      e.preventDefault();



      const optionalNumber = (id) => {



        const raw = document.getElementById(id)?.value;



        return raw === undefined || raw === null || raw === '' ? null : parseFloat(raw);



      };



      const formData = {



        employee_email: selectedProfileEmployeeEmail,



        period: document.getElementById('period').value,



        salary_base: parseFloat(document.getElementById('salaryBase').value),



        potongan_telat_rate: parseFloat(document.getElementById('potonganTelat').value),



        potongan_absen_rate: parseFloat(document.getElementById('potonganAbsen').value),



        is_thr_period: Boolean(document.getElementById('payrollIsThrPeriod')?.checked)



      };



      [



        ['tenure_months', 'payrollTenureMonths'],



        ['thr_amount', 'payrollThrAmount'],






      ].forEach(([key, id]) => {



        const value = optionalNumber(id);



        if (value !== null && !Number.isNaN(value)) formData[key] = value;



      });



      generatePayroll(formData);



    });



    // Export button



    document.getElementById('btnExportCsv').addEventListener('click', exportRecords);



    // Modal close
    ['btnCloseDetail', 'btnCloseDetailX'].forEach(id => {
      const btn = document.getElementById(id);
      if (btn) {
        btn.addEventListener('click', () => {
          const modal = document.getElementById('payrollDetailModal');
          if (modal) {
            modal.setAttribute('aria-hidden', 'true');
            modal.classList.remove('show');
          }
          currentPayrollId = null;
        });
      }
    });

    const payrollModal = document.getElementById('payrollDetailModal');
    if (payrollModal) {
      payrollModal.addEventListener('click', (e) => {
        if (e.target === payrollModal) {
          payrollModal.setAttribute('aria-hidden', 'true');
          payrollModal.classList.remove('show');
          currentPayrollId = null;
        }
      });
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && payrollModal.classList.contains('show')) {
          payrollModal.setAttribute('aria-hidden', 'true');
          payrollModal.classList.remove('show');
          currentPayrollId = null;
        }
      });
    }



    const saveButton = document.getElementById('btnSavePayroll');



    if (saveButton) saveButton.addEventListener('click', savePayrollAdjustment);



    document.getElementById('btnApprovePayroll').addEventListener('click', approvePayroll);



  }



  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initialize, {once: true});



  else initialize();



  window.showPayrollDetail = showPayrollDetail;
  window.loadPayrollData = loadPayrollData;
  window.showAlert = showAlert;



})();



