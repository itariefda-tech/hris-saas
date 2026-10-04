(function() {
  const workspace = document.getElementById('payrollWorkspace');
  if (!workspace || workspace.dataset.initialized) return;
  workspace.dataset.initialized = 'true';
  const payrollCsrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const payrollInitialScope = new URLSearchParams(window.location.search);
  const payrollEnabled = true;
  const payrollCanManage = workspace.dataset.canManage === 'true';
  const payrollCanApprove = workspace.dataset.canApprove === 'true';
  let currentPayrollId = null;
  let profileRequest = 0, profileController, profileReady = false, profileBusy = false;

  function syncProfileControls() {
    const form = document.getElementById('payrollGenerateForm');
    form.querySelectorAll('input, select, button').forEach(control => {
      if (control.id === 'btnCancelGenerate') return;
      control.disabled = !payrollCanManage || profileBusy ||
        (control.id !== 'employeeEmail' && !profileReady);
    });
    form.setAttribute('aria-busy', String(profileBusy));
    document.getElementById('btnRetryPayrollProfile').disabled =
      !document.getElementById('employeeEmail').value || profileBusy;
  }

  function setPayrollSetupOpen(open) {
    const card = document.getElementById('payrollSetupCard');
    const body = document.getElementById('generateForm');
    const button = document.getElementById('btnTogglePayrollSetup');
    if (!card || !body || !button) return;
    card.classList.toggle('is-collapsed', !open);
    body.hidden = !open;
    button.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      window.requestAnimationFrame(() => {
        document.getElementById('employeeEmail')?.focus();
      });
    }
  }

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

    // Preserve an explicit Project Workspace period when supplied.
    const currentPeriod = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
    const requestedPeriod = /^\d{4}-\d{2}$/.test(payrollInitialScope.get('period') || '')
      ? payrollInitialScope.get('period') : currentPeriod;
    if (![...periodSelect.options].some((option) => option.value === requestedPeriod)) {
      periodSelect.add(new Option(requestedPeriod, requestedPeriod));
    }
    periodSelect.value = requestedPeriod;
    periodInput.value = requestedPeriod;
  }

  // Load employees
  function loadEmployees() {
    const employeeSelect = document.getElementById('employeeEmail');

    fetch('/api/employees')
      .then(r => r.json())
      .then(response => {
        if (response.ok) {
          employeeSelect.innerHTML = '<option value="">Select Employee</option>';
          response.data.forEach(emp => {
            const option = new Option(`${emp.name} (${emp.email})`, emp.email);
            employeeSelect.add(option);
          });
        } else throw new Error('Employee tidak dapat dimuat. Periksa akses Employee dan muat ulang halaman.');
      })
      .catch(error => {
        showAlert(error.message || 'Gagal memuat Employee. Muat ulang halaman untuk mencoba kembali.', 'error');
      });
  }

  function payrollGenerateProfilePayload() {
    const allowances = {};
    const deductions = {};
    document.querySelectorAll('[data-payroll-allowance]').forEach((input) => {
      allowances[input.dataset.payrollAllowance] = parseFloat(input.value || '0');
    });
    document.querySelectorAll('[data-payroll-deduction]').forEach((input) => {
      deductions[input.dataset.payrollDeduction] = parseFloat(input.value || '0');
    });
    return {
      employee_email: document.getElementById('employeeEmail').value,
      salary_base: parseFloat(document.getElementById('salaryBase').value || '0'),
      payroll_scheme: document.getElementById('payrollProfileScheme')?.value || '',
      potongan_telat_rate: parseFloat(document.getElementById('potonganTelat').value || '50000'),
      potongan_absen_rate: parseFloat(document.getElementById('potonganAbsen').value || '100000'),
      tax_status: document.getElementById('payrollTaxStatus')?.value || '',
      bpjs_enabled: Boolean(document.getElementById('payrollBpjsEnabled')?.checked),
      bpjs_kesehatan_enabled: Boolean(document.getElementById('payrollBpjsKesehatanEnabled')?.checked),
      bpjs_tk_enabled: Boolean(document.getElementById('payrollBpjsTkEnabled')?.checked),
      overtime_rate: parseFloat(document.getElementById('payrollOvertimeRate')?.value || '0'),
      thr_base_multiplier: parseFloat(document.getElementById('payrollThrMultiplier')?.value || '1'),
      allowances,
      deductions,
    };
  }

  function applyPayrollProfile(profile) {
    profile = profile || {};
    document.getElementById('salaryBase').value = profile.salary_base ?? '';
    document.getElementById('payrollProfileScheme').value = profile.payroll_scheme || '';
    document.getElementById('potonganTelat').value = profile.potongan_telat_rate ?? 50000;
    document.getElementById('potonganAbsen').value = profile.potongan_absen_rate ?? 100000;
    document.getElementById('payrollTaxStatus').value = profile.tax_status || '';
    document.getElementById('payrollBpjsEnabled').checked = Boolean(profile.bpjs_enabled);
    document.getElementById('payrollBpjsKesehatanEnabled').checked = profile.bpjs_kesehatan_enabled !== false;
    document.getElementById('payrollBpjsTkEnabled').checked = profile.bpjs_tk_enabled !== false;
    document.getElementById('payrollOvertimeRate').value = Number(profile.overtime_rate || 0) || '';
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

  async function loadPayrollProfile(employeeEmail) {
    const email = String(employeeEmail || '').trim();
    profileController?.abort();
    const request = ++profileRequest;
    profileReady = false;
    applyPayrollProfile({});
    ['payrollTenureMonths', 'payrollThrAmount', 'payrollMonthlyTaxOverride'].forEach(id => {
      document.getElementById(id).value = '';
    });
    document.getElementById('payrollIsThrPeriod').checked = false;
    syncProfileControls();
    if (!email) return;
    profileController = new AbortController();
    showAlert('Memuat profil Employee terpilih…', 'info');
    try {
      const response = await fetch(`/api/payroll/profile?employee_email=${encodeURIComponent(email)}`, {
        signal: profileController.signal, cache: 'no-store'
      });
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.message || 'Gagal memuat profil. Tekan Muat ulang profil.');
      if (request !== profileRequest) return;
      applyPayrollProfile(body.data);
      profileReady = true;
      if (!body.data || !Object.keys(body.data).length) showAlert('Profil belum tersedia. Isi dan simpan profil untuk Employee ini.', 'info');
    } catch(error) {
      if (request === profileRequest && error.name !== 'AbortError') showAlert(error.message, 'error');
    } finally {
      if (request === profileRequest) syncProfileControls();
    }
  }

  async function persistPayrollProfile(payload) {
    const response = await fetch('/api/payroll/profile', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})
      },
      body: JSON.stringify(payload)
    });
    const body = await response.json();
    if (!response.ok || !body.ok) throw new Error(body.message || 'Gagal menyimpan profil payroll.');
    applyPayrollProfile(body.data);
    return body;
  }

  async function savePayrollProfile() {
    if (!profileReady || profileBusy || !payrollCanManage || !document.getElementById('payrollGenerateForm').reportValidity()) return;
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

  // Load sites for filter
  function loadSites() {
    const siteSelect = document.getElementById('siteSelect');
    fetch('/api/sites')
      .then(r => r.json())
      .then(response => {
        if (response.ok) {
          siteSelect.innerHTML = '<option value="">All Sites</option>';
          response.data.forEach(s => {
            const option = new Option(s.name || s.address || `Site ${s.id}`, s.id);
            option.dataset.clientId = String(s.client_id || '');
            siteSelect.add(option);
          });
          if ([...siteSelect.options].some((option) => option.value === payrollInitialScope.get('site_id'))) {
            siteSelect.value = payrollInitialScope.get('site_id');
          }
          updatePayrollFilterCascade();
        } else throw new Error('Filter Site tidak dapat dimuat. Periksa akses Site dan muat ulang halaman.');
      })
      .catch(error => {
        showAlert(error.message || 'Gagal memuat filter Site.', 'error');
      });
  }

  function setPayrollOptionVisibility(option, visible) {
    option.hidden = !visible;
    option.disabled = !visible;
  }

  function updatePayrollFilterCascade(options = {}) {
    const clientSelect = document.getElementById('clientSelect');
    const siteSelect = document.getElementById('siteSelect');
    const clientId = clientSelect?.value || '';
    if (!siteSelect) return;

    Array.from(siteSelect.options).forEach(option => {
      if (!option.value) {
        setPayrollOptionVisibility(option, true);
        return;
      }
      setPayrollOptionVisibility(option, !clientId || option.dataset.clientId === clientId);
    });

    if (options.resetSite || (siteSelect.value && siteSelect.selectedOptions[0]?.disabled)) {
      siteSelect.value = '';
    }
  }

  function loadClients() {
    const clientSelect = document.getElementById('clientSelect');
    fetch('/api/clients')
      .then(r => r.json())
      .then(response => {
        if (response.ok) {
          clientSelect.innerHTML = '<option value="">All Clients</option>';
          response.data.forEach(c => {
            const option = new Option(c.name || `Client ${c.id}`, c.id);
            clientSelect.add(option);
          });
          if ([...clientSelect.options].some((option) => option.value === payrollInitialScope.get('client_id'))) {
            clientSelect.value = payrollInitialScope.get('client_id');
          }
          updatePayrollFilterCascade();
        } else throw new Error('Filter Client tidak dapat dimuat. Periksa akses Client dan muat ulang halaman.');
      })
      .catch(error => {
        showAlert(error.message || 'Gagal memuat filter Client.', 'error');
      });
  }

  function payrollRecordQuery() {
    const params = new URLSearchParams({period: document.getElementById('periodSelect').value});
    for (const [id, key] of [['clientSelect','client_id'], ['siteSelect','site_id'], ['workforceScopeSelect','workforce_scope'], ['statusSelect','status']]) {
      const value = document.getElementById(id).value;
      if (value && value !== 'all') params.set(key, value);
    }
    return params;
  }

  let recordsRequest = 0, recordsController;
  function invalidateRecords() {
    recordsController?.abort(); ++recordsRequest;
    renderPayrollKpis([]);
    document.getElementById('payrollRows').innerHTML = '<tr><td colspan="9" class="muted">Filter berubah. Tekan Load Payroll untuk memuat hasil.</td></tr>';
  }

  // List and export share exactly the same Records filters.
  function loadPayrollData() {
    const period = document.getElementById('periodSelect').value;
    if (!period) {
      showAlert('Please select a period', 'warning');
      return;
    }

    const tbody = document.getElementById('payrollRows');
    tbody.innerHTML = '<tr><td colspan="9" class="muted"><span class="spinner"></span> Loading payroll data...</td></tr>';

    const params = payrollRecordQuery();
    recordsController?.abort(); recordsController = new AbortController();
    const request = ++recordsRequest;
    fetch(`/api/payroll/list?${params.toString()}`, {signal: recordsController.signal, cache: 'no-store'})
      .then(r => r.json())
      .then(response => {
        if (request !== recordsRequest) return;
        if (response.ok) {
          renderPayrollTable(response.data);
        } else {
          tbody.innerHTML = '<tr><td colspan="9" class="muted">Failed to load payroll data</td></tr>';
          showAlert(response.message || 'Failed to load payroll data', 'error');
        }
      })
      .catch(error => {
        if (request !== recordsRequest || error.name === 'AbortError') return;
        tbody.innerHTML = '<tr><td colspan="9" class="muted">Error loading payroll data</td></tr>';
        showAlert('Error loading payroll data', 'error');
      });
  }

  // Render payroll table
  function payrollMoney(value) {
    return `Rp ${formatNumber(value || 0)}`;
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
    document.getElementById('payrollKpiNet').textContent = payrollMoney(totalNet);
    document.getElementById('payrollKpiCount').textContent = `${rows.length} slip`;
    document.getElementById('payrollKpiComplete').textContent = String(complete);
    document.getElementById('payrollKpiStatutory').textContent = payrollMoney(statutory);
    document.getElementById('payrollKpiExtra').textContent = payrollMoney(extra);
  }

  function renderPayrollTable(data) {
    const tbody = document.getElementById('payrollRows');
    renderPayrollKpis(data || []);

    if (!data || data.length === 0) {
      tbody.innerHTML = '<tr><td colspan="9" class="muted">No payroll records found for this period</td></tr>';
      return;
    }

    tbody.innerHTML = data.map(record => {
      const breakdown = payrollBreakdown(record);
      const deductions = breakdown.deductions || {};
      const attendanceDeduction = Number(deductions.potongan_telat ?? record.potongan_telat ?? 0) + Number(deductions.potongan_absen ?? record.potongan_absen ?? 0);
      const status = record.status === 'approved' ? 'approved' : 'draft';
      return `
      <tr>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${escapePayrollText(record.employee_name || record.employee_email || '-')}</strong>
              <span>${escapePayrollText(record.employee_email || '-')}</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${escapePayrollText(record.site_name || '-')}</strong>
              <span>Site</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${escapePayrollText(record.period || '-')}</strong>
              <span>Payroll period</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${escapePayrollText(record.pay_date || '-')}</strong>
              <span>Pay date</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${escapePayrollText(record.period_start || '-')} - ${escapePayrollText(record.period_end || '-')}</strong>
              <span>Attendance period</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${record.payroll_schedule === 'MID_MONTH' ? 'Tengah Bulan' : 'Akhir Bulan'}</strong>
              <span>Schedule</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${record.payroll_scheme === 'FULL_MONTHLY_DEDUCTION' ? 'Full Monthly' : 'Prorated'}</strong>
              <span>Payroll scheme</span>
            </div>
            <div class="payroll-cell-sub">
              <strong><span class="payroll-status-pill ${status}">${escapePayrollText(record.status || '-')}</span></strong>
              <span>${record.read_only ? 'Terkunci / historis' : 'Status'}</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${record.official_calculation_source === 'approved_timesheet_and_overtime' ? 'Canonical Timesheet + Overtime' : record.official_calculation_source === 'work_plan' ? 'Work Plan' : 'Legacy Baseline'}</strong>
              <span>Official source</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${payrollMoney(breakdown.gross ?? record.gross_salary)}</strong>
              <span>Gross salary</span>
            </div>
            <div class="payroll-cell-sub">
              <strong class="payroll-money-strong">${payrollMoney(breakdown.net ?? record.total_gaji)}</strong>
              <span>Net salary</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${payrollMoney(record.tunjangan || 0)}</strong>
              <span>Allowance</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${payrollMoney(Number(breakdown.thr?.amount || 0) + Number(breakdown.overtime?.amount || 0))}</strong>
              <span>THR + overtime</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${payrollMoney(attendanceDeduction)}</strong>
              <span>Attendance</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${payrollMoney(record.potongan_lain || 0)}</strong>
              <span>Other deduction</span>
            </div>
          </div>
        </td>
        <td>
          <div class="payroll-cell-pair">
            <div class="payroll-cell-main">
              <strong>${payrollMoney(breakdown.bpjs?.employee_total || 0)}</strong>
              <span>BPJS employee</span>
            </div>
            <div class="payroll-cell-sub">
              <strong>${payrollMoney(breakdown.tax?.monthly_tax || 0)}</strong>
              <span>PPh21 estimate</span>
            </div>
          </div>
        </td>
        <td>
          <button class="btn small primary" onclick="showPayrollDetail(${Number(record.id)})">Detail</button>
        </td>
      </tr>
    `;
    }).join('');
  }

  // Show payroll detail
  function showPayrollDetail(payrollId) {
    fetch(`/api/payroll/${payrollId}`)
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
      ['Allowances', breakdown.allowances?.total ?? record.tunjangan, true],
      ['BPJS Employee', breakdown.bpjs?.employee_total || 0, true],
      ['BPJS Company', breakdown.bpjs?.company_total || 0, true],
      ['Tax Estimate', breakdown.tax?.monthly_tax || 0, true],
      ['THR', breakdown.thr?.amount || 0, true],
      ['Overtime', breakdown.overtime?.amount || 0, true],
      ['Net Salary', breakdown.net ?? record.total_gaji, true],
    ];
    root.innerHTML = '';
    rows.forEach(([label, value, currency]) => {
      const item = document.createElement('div');
      item.className = 'payroll-breakdown-item';
      const labelEl = document.createElement('span');
      const valueEl = document.createElement('strong');
      labelEl.textContent = label;
      valueEl.textContent = currency ? payrollBreakdownValue(value, true) : String(value || '-');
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
    document.getElementById('calcOtherDeductions').textContent = `Rp ${formatNumber(record.potongan_lain || 0)}`;
    document.getElementById('calcAllowances').textContent = `Rp ${formatNumber(record.tunjangan || 0)}`;
    document.getElementById('calcTotalSalary').textContent = `Rp ${formatNumber(record.total_gaji)}`;
    if (payrollEnabled) {
      document.getElementById('editOtherDeductions').value = Number(record.potongan_lain || 0);
      document.getElementById('editAllowances').value = Number(record.tunjangan || 0);
    }
    renderPayrollBreakdown(record);
    const canonicalDraft = record.official_calculation_source === 'approved_timesheet_and_overtime' &&
      !record.read_only && String(record.status || '').toLowerCase() === 'draft';
    const editable = payrollCanManage && canonicalDraft;
    ['btnSavePayroll', 'editOtherDeductions', 'editAllowances'].forEach(id => {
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

  // Persist the selected profile before generating from canonical approved sources.
  async function generatePayroll(formData, profilePayload) {
    if (!profileReady || profileBusy || !payrollCanManage) return;
    profileBusy = true; syncProfileControls();
    let profileSaved = false;
    try {
      await persistPayrollProfile(profilePayload);
      profileSaved = true;
      const response = await fetch('/api/payroll/generate', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', ...(payrollCsrfToken ? {'X-CSRF-Token': payrollCsrfToken} : {})},
        body: JSON.stringify(formData)
      });
      const body = await response.json();
      if (!response.ok || !body.ok) throw new Error(body.message || 'Generate gagal. Periksa sumber Timesheet dan Overtime yang approved/locked.');
      setPayrollSetupOpen(false);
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
      showAlert(`${profileSaved ? 'Profil tersimpan; payroll belum berhasil dibuat. ' : ''}${error.message || 'Gagal menyimpan profil / generate payroll.'}`, 'error');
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
      if (!body.data.length) {showAlert('Tidak ada data pada filter ini untuk diekspor.', 'warning'); return;}
      exportToCSV(body.data, `payroll_${params.get('period')}.csv`);
    } catch(error) {showAlert(error.message || 'Gagal mengekspor Records.', 'error');}
  }

  function exportToCSV(data, filename) {
    // Keep the existing export columns for historical consumers. Retired review
    // metadata is archival only and cannot enable any action on this page.
    const money = value => Number(value || 0);
    const headers = ['Employee', 'Period', 'Attendance Period', 'Pay Date', 'Schedule', 'Scheme', 'Official Source', 'Work Plan Review', 'Work Plan Review Approved', 'Work Plan Review Approved By', 'Cutover Ready', 'Review Reasons', 'Site', 'Workforce Scope', 'Client Scope Type', 'Site Scope Type', 'Base Salary', 'Gross Salary', 'Attendance Days', 'Late Days', 'Absent Days', 'Under Minimum Work Days', 'Leave Days', 'Work Plan Working Days', 'Work Plan Late Days', 'Work Plan Absent Days', 'Work Plan Under Minimum Days', 'Work Plan Off Days', 'Scheduled Work Days', 'Roster Source Days', 'Assignment Fallback Days', 'Mobile Work Days', 'Onsite Work Days', 'Work Plan Diff', 'Critical Diff Keys', 'Late Deduction', 'Absent Deduction', 'Under Minimum Deduction', 'Other Deduction', 'Allowance', 'BPJS Employee', 'BPJS Company', 'PPh21 Estimate', 'THR', 'Overtime', 'Net Salary', 'Status'];
    const csvRows = data.map(record => {
      const breakdown = record.breakdown || {}, dryRun = record.work_plan_dry_run || {};
      const workPlan = dryRun.work_plan || {}, diff = dryRun.diff || {}, review = record.work_plan_review || {};
      return [
        record.employee_name || record.employee_email, record.period,
        `${record.period_start || ''} - ${record.period_end || ''}`, record.pay_date || '',
        record.payroll_schedule || 'MONTH_END', record.payroll_scheme || 'PRORATED_ATTENDANCE',
        record.official_calculation_source || 'attendance_summary_by_cycle', review.label || '',
        review.review_approved ? 'yes' : 'no', review.review_approved_by || '', review.cutover_ready ? 'yes' : 'no',
        Array.isArray(review.reasons) ? review.reasons.join(' ') : '', record.site_name || '',
        record.workforce_scope || 'customer', record.client_scope_type || 'customer', record.site_scope_type || 'customer',
        record.salary_base, breakdown.gross ?? record.gross_salary, record.attendance_days, record.late_days,
        record.absent_days, record.under_minimum_work_days || 0, record.leave_days,
        workPlan.working_days ?? '', workPlan.late_days ?? '', workPlan.absent_days ?? '',
        workPlan.under_minimum_work_days ?? '', workPlan.off_days ?? '',
        workPlan.scheduled_work_days ?? record.scheduled_work_days ?? '', workPlan.roster_source_days ?? '',
        workPlan.assignment_fallback_days ?? '', workPlan.mobile_work_days ?? '', workPlan.onsite_work_days ?? '',
        Object.keys(diff).join('|'), (review.critical_diff_keys || []).join('|'), record.potongan_telat,
        record.potongan_absen, record.potongan_under_minimum_work || breakdown.deductions?.potongan_under_minimum_work || 0,
        record.potongan_lain || 0, record.tunjangan || 0, money(breakdown.bpjs?.employee_total),
        money(breakdown.bpjs?.company_total), money(breakdown.tax?.monthly_tax), money(breakdown.thr?.amount),
        money(breakdown.overtime?.amount), record.total_gaji, record.status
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
    fetch(`/api/payroll/${currentPayrollId}/update`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})
      },
      body: JSON.stringify({
        potongan_lain: parseFloat(document.getElementById('editOtherDeductions').value || '0'),
        tunjangan: parseFloat(document.getElementById('editAllowances').value || '0')
      })
    })
    .then(r => r.json())
    .then(response => {
      if (response.ok) {
        populatePayrollDetail(response.data);
        loadPayrollData();
        showAlert(response.message || 'Payroll updated', 'success');
      } else {
        showAlert(response.message || 'Failed to update payroll', 'error');
      }
    })
    .catch(() => showAlert('Error updating payroll', 'error'));
  }

  function approvePayroll() {
    if (!currentPayrollId) return;
    fetch(`/api/payroll/${currentPayrollId}/approve`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(payrollCsrfToken ? { 'X-CSRF-Token': payrollCsrfToken } : {})
      },
      body: JSON.stringify({})
    })
    .then(r => r.json())
    .then(response => {
      if (response.ok) {
        populatePayrollDetail(response.data);
        loadPayrollData();
        showAlert(response.message || 'Payroll approved', 'success');
      } else {
        showAlert(response.message || 'Failed to approve payroll', 'error');
      }
    })
    .catch(() => showAlert('Error approving payroll', 'error'));
  }

  // Event listeners
  function initialize() {
    if (!payrollCanManage) {
      document.querySelectorAll('#payrollGenerateForm input, #payrollGenerateForm select, #payrollGenerateForm button, [data-payroll-cycle-cutoff-form] input, [data-payroll-cycle-cutoff-form] select, [data-payroll-cycle-cutoff-form] button')
        .forEach(control => { control.disabled = true; });
    }
    initializePeriodOptions();
    loadEmployees();
    loadClients();
    loadSites();

    // Load payroll button
    document.getElementById('btnLoadPayroll').addEventListener('click', loadPayrollData);
    ['periodSelect', 'clientSelect', 'siteSelect', 'workforceScopeSelect', 'statusSelect'].forEach(id => {
      document.getElementById(id).addEventListener('change', invalidateRecords);
    });
    document.getElementById('clientSelect').addEventListener('change', () => {
      updatePayrollFilterCascade({ resetSite: true });
    });
    document.getElementById('siteSelect').addEventListener('change', updatePayrollFilterCascade);

    // Setup payroll collapse button
    document.getElementById('btnTogglePayrollSetup').addEventListener('click', () => {
      const isOpen = !document.getElementById('generateForm').hidden;
      setPayrollSetupOpen(!isOpen);
    });

    // Cancel generate button
    document.getElementById('btnCancelGenerate').addEventListener('click', () => {
      setPayrollSetupOpen(false);
    });

    document.getElementById('employeeEmail').addEventListener('change', (event) => {
      loadPayrollProfile(event.target.value);
    });

    document.getElementById('btnSavePayrollProfile').addEventListener('click', savePayrollProfile);
    document.getElementById('btnRetryPayrollProfile').addEventListener('click', () => loadPayrollProfile(document.getElementById('employeeEmail').value));
    syncProfileControls();

    // Generate form submit
    document.getElementById('payrollGenerateForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const optionalNumber = (id) => {
        const raw = document.getElementById(id)?.value;
        return raw === undefined || raw === null || raw === '' ? null : parseFloat(raw);
      };
      const formData = {
        employee_email: document.getElementById('employeeEmail').value,
        period: document.getElementById('period').value,
        salary_base: parseFloat(document.getElementById('salaryBase').value),
        potongan_telat_rate: parseFloat(document.getElementById('potonganTelat').value),
        potongan_absen_rate: parseFloat(document.getElementById('potonganAbsen').value),
        is_thr_period: Boolean(document.getElementById('payrollIsThrPeriod')?.checked)
      };
      [
        ['tenure_months', 'payrollTenureMonths'],
        ['thr_amount', 'payrollThrAmount'],
        ['monthly_tax_override', 'payrollMonthlyTaxOverride'],
      ].forEach(([key, id]) => {
        const value = optionalNumber(id);
        if (value !== null && !Number.isNaN(value)) formData[key] = value;
      });
      generatePayroll(formData, payrollGenerateProfilePayload());
    });

    // Export button
    document.getElementById('btnExportExcel').addEventListener('click', exportRecords);

    // Modal close
    document.getElementById('btnCloseDetail').addEventListener('click', () => {
      document.getElementById('payrollDetailModal').setAttribute('aria-hidden', 'true');
      document.getElementById('payrollDetailModal').classList.remove('show');
      currentPayrollId = null;
    });
    const saveButton = document.getElementById('btnSavePayroll');
    if (saveButton) saveButton.addEventListener('click', savePayrollAdjustment);
    document.getElementById('btnApprovePayroll').addEventListener('click', approvePayroll);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initialize, {once: true});
  else initialize();

  window.showPayrollDetail = showPayrollDetail;
})();
