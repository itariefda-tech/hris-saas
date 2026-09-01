(function () {
  const shell = document.querySelector("[data-employee-detail]");
  if (!shell) return;

  const tabs = Array.from(shell.querySelectorAll("[data-employee-tab]"));
  const panels = Array.from(shell.querySelectorAll("[data-employee-panel]"));
  const message = shell.querySelector("[data-employee-detail-message]");
  const csrfToken = shell.dataset.csrfToken || "";
  const cache = new Map();
  let dirty = false;
  const personalSectionLabels = {
    basic: "Basic Information",
    "identity-address": "Identity & Address",
    family: "Family Information",
    emergency: "Emergency Contact",
  };
  const detailSectionLabels = {
    employment: {
      "employment-detail": "Employment Detail",
      "reporting-structure": "Reporting Structure",
      "work-information": "Work Information",
    },
    "education-experience": {
      education: "Education",
      "work-experience": "Work Experience",
      certification: "Certification",
    },
    "additional-information": {
      physical: "Physical",
      medical: "Medical",
      notes: "Notes",
      document: "Document",
    },
  };

  const tabLabels = {
    personal: "Personal",
    employment: "Employment",
    "education-experience": "Education & Experience",
    "payroll-finance": "Payroll & Finance",
    "legal-compliance": "Legal & Compliance",
    "additional-information": "Add On",
  };

  const formConfigs = {
    personal: [
      {
        title: "Basic Information",
        action: "basic",
        source: "personal",
        submit: "Simpan Basic",
        fields: [
          ["gender", "select", [["", "-"], ["male", "Male"], ["female", "Female"]]],
          ["marital_status", "select", [["", "-"], ["single", "Single"], ["married", "Married"], ["divorced", "Divorced"], ["widowed", "Widowed"]]],
          ["birth_place"], ["birth_date", "date"], ["religion"],
          ["blood_type", "select", [["", "-"], ["A", "A"], ["B", "B"], ["AB", "AB"], ["O", "O"], ["unknown", "Unknown"]]],
          ["nationality"], ["personal_email", "email"], ["primary_phone", "tel"], ["secondary_phone", "tel"],
        ],
      },
      { title: "Identity", action: "identity", source: "identity", submit: "Simpan Identity", fields: [["national_id_number"], ["tax_number"]] },
      {
        title: "Registered or Domicile Address",
        action: "address",
        source: "primary_address",
        submit: "Simpan Address",
        fields: [
          ["address_type", "select", [["registered", "Registered"], ["domicile", "Domicile"], ["other", "Other"]]],
          ["address_line"], ["province"], ["city"], ["district"], ["subdistrict"], ["postal_code"], ["is_same_as_registered", "checkbox"],
        ],
      },
      {
        title: "Emergency Contact",
        action: "emergency",
        source: "primary_emergency",
        submit: "Simpan Emergency",
        fields: [["full_name"], ["relationship"], ["phone_number", "tel"], ["alternate_phone", "tel"], ["address"], ["priority_order", "number"]],
      },
      {
        title: "Add Family Member",
        action: "family",
        submit: "Tambah Family",
        resetAfterSubmit: true,
        fields: [
          ["full_name"], ["relationship"], ["gender", "select", [["", "-"], ["male", "Male"], ["female", "Female"]]],
          ["birth_place"], ["birth_date", "date"], ["birth_notes"], ["national_id_number"], ["phone_number", "tel"],
          ["is_dependent", "checkbox"], ["sort_order", "number"], ["notes"],
        ],
      },
    ],
    employment: [
      {
        title: "Employment Detail",
        action: "employment",
        source: "employment",
        submit: "Simpan Employment",
        fields: [
          ["employment_status", "select", [["draft", "Draft"], ["active", "Active"], ["probation", "Probation"], ["contract", "Contract"], ["permanent", "Permanent"], ["suspended", "Suspended"]]],
          ["employment_type", "select", [["", "-"], ["permanent", "Permanent"], ["contract", "Contract"], ["probation", "Probation"], ["intern", "Intern"], ["daily", "Daily"], ["freelance", "Freelance"], ["outsourced", "Outsourced"]]],
          ["join_date", "date"], ["probation_start_date", "date"], ["probation_end_date", "date"], ["permanent_date", "date"], ["last_working_date", "date"], ["exit_reason"],
          ["department_name"], ["position_name"], ["job_level_name"], ["project_or_division_name"],
          ["work_email", "email"], ["work_phone", "tel"], ["supervisor_employee_id", "number"], ["manager_employee_id", "number"], ["department_id", "number"], ["position_id", "number"], ["job_level_id", "number"], ["grade_id", "number"],
        ],
      },
      {
        title: "Add Contract",
        action: "contract",
        submit: "Tambah Kontrak",
        resetAfterSubmit: true,
        fields: [["contract_number"], ["contract_type"], ["contract_status", "select", [["draft", "Draft"], ["active", "Active"], ["expired", "Expired"], ["terminated", "Terminated"], ["archived", "Archived"]]], ["start_date", "date"], ["end_date", "date"], ["is_active", "checkbox"], ["notes"]],
      },
    ],
    "education-experience": [
      { title: "Add Education", action: "education", submit: "Tambah Education", resetAfterSubmit: true, fields: [["education_level"], ["institution_name"], ["major"], ["start_year", "number"], ["graduation_year", "number"], ["document_id", "number"]] },
      { title: "Add Work Experience", action: "experience", submit: "Tambah Experience", resetAfterSubmit: true, fields: [["company_name"], ["position_name"], ["industry"], ["start_date", "date"], ["end_date", "date"], ["is_current", "checkbox"], ["job_description"], ["reason_for_leaving"], ["reference_contact"], ["document_id", "number"], ["sort_order", "number"]] },
      { title: "Add Certification", action: "certification", submit: "Tambah Certification", resetAfterSubmit: true, fields: [["certification_name"], ["issuing_organization"], ["issue_date", "date"], ["expiry_date", "date"], ["certificate_number"], ["document_id", "number"]] },
    ],
    "payroll-finance": [
      {
        title: "Payroll Profile",
        action: "profile",
        source: "profile",
        submit: "Simpan Profile",
        fields: [["tax_number"], ["ptkp_status"], ["bpjs_health_number"], ["bpjs_employment_number"], ["payment_method", "select", [["", "-"], ["bank_transfer", "Bank Transfer"], ["cash", "Cash"], ["other", "Other"]]], ["payroll_effective_date", "date"], ["currency"], ["verification_status", "select", [["unverified", "Unverified"], ["pending", "Pending"], ["verified", "Verified"], ["rejected", "Rejected"]]]],
      },
      { title: "Add Bank Account", action: "bank", submit: "Tambah Rekening", resetAfterSubmit: true, fields: [["bank_name"], ["bank_branch"], ["account_number"], ["account_holder_name"], ["is_primary", "checkbox"], ["verification_status", "select", [["unverified", "Unverified"], ["pending", "Pending"], ["verified", "Verified"], ["rejected", "Rejected"]]]] },
    ],
    "legal-compliance": [
      { title: "Add Compliance Record", action: "record", submit: "Tambah Compliance", resetAfterSubmit: true, fields: [["compliance_type", "select", [["kta", "KTA"], ["skck", "SKCK"], ["sim_a", "SIM A"], ["sim_b1", "SIM B1"], ["sim_b2", "SIM B2"], ["sim_c", "SIM C"], ["passport", "Passport"], ["visa", "Visa"], ["work_permit", "Work Permit"], ["security_license", "Security License"], ["medical_clearance", "Medical Clearance"], ["other", "Other"]]], ["document_number"], ["issued_date", "date"], ["expiry_date", "date"], ["issuing_authority"], ["status", "select", [["pending_verification", "Pending Verification"], ["valid", "Valid"], ["not_required", "Not Required"], ["expired", "Expired"]]], ["document_id", "number"], ["notes"]] },
    ],
    "additional-information": [
      { title: "Add On Profile", action: "profile", source: "profile", submit: "Simpan Profile", fields: [["shirt_size"], ["pants_size"], ["jacket_size"], ["shoe_size"], ["height_cm", "number"], ["weight_kg", "number"], ["general_notes"], ["internal_hr_notes"], ["special_requirements"], ["hobbies"]] },
      { title: "Medical", action: "medical", source: "medical", submit: "Simpan Medical", fields: [["medical_clearance_status", "select", [["unknown", "Unknown"], ["fit", "Fit"], ["fit_with_restriction", "Fit With Restriction"], ["unfit", "Unfit"], ["pending", "Pending"]]], ["last_medical_check_date", "date"], ["allergy_notes"], ["medical_condition_notes"], ["medication_notes"], ["work_restriction_notes"]] },
      { title: "Add Skill", action: "skill", submit: "Tambah Skill", resetAfterSubmit: true, fields: [["skill_name"], ["skill_level"], ["notes"]] },
      { title: "Add Language", action: "language", submit: "Tambah Language", resetAfterSubmit: true, fields: [["language_name"], ["language_level"], ["notes"]] },
      { title: "Upload Document", action: "upload", submit: "Upload", upload: true, resetAfterSubmit: true, fields: [["document_type", "select", [["ktp", "KTP"], ["kk", "Kartu Keluarga"], ["npwp", "NPWP"], ["bpjs_health", "BPJS Health"], ["bpjs_employment", "BPJS Employment"], ["bank_book", "Bank Book"], ["diploma", "Diploma"], ["transcript", "Transcript"], ["certificate", "Certificate"], ["skck", "SKCK"], ["kta", "KTA"], ["sim", "SIM"], ["contract", "Contract"], ["cv", "CV"], ["medical_document", "Medical Document"], ["other", "Other"]]], ["document_name"], ["document_number"], ["issued_date", "date"], ["expiry_date", "date"], ["verification_status", "select", [["unverified", "Unverified"], ["pending", "Pending"], ["verified", "Verified"], ["rejected", "Rejected"]]], ["notes"], ["is_confidential", "checkbox"], ["file", "file"]] },
    ],
  };

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }
  function label(name) {
    const overrides = {
      account_holder_name: "Nama Pemilik Rek.",
      bank_account_name: "Nama Pemilik Rek.",
      supervisor_employee_id: "Supervisor ID",
      personal_email: "Email Pribadi",
      work_email: "Email Login",
    };
    if (overrides[name]) return overrides[name];
    return String(name).replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
  }
  function fieldHint(name) {
    const hints = {
      personal_email: "Email pribadi tidak digunakan untuk login dan tidak dihitung sebagai Email Login.",
      work_email: "Email Login digunakan untuk akses akun Employee dan status Perlu dilengkapi.",
    };
    return hints[name] || "";
  }
  function valueAt(data, path) {
    return path.split(".").reduce((value, key) => value && value[key], data) || {};
  }
  function normalizedData(key, data) {
    if (key !== "personal") return data;
    const addresses = data.addresses || [];
    const contacts = data.emergency_contacts || [];
    return {
      ...data,
      primary_address: addresses.find((item) => item.is_primary) || addresses[0] || {},
      primary_emergency: contacts.find((item) => item.is_primary) || contacts[0] || { priority_order: 1 },
    };
  }
  function fieldHtml(field, values) {
    const [name, type = "text", options = []] = field;
    const id = `employee-detail-${name}-${Math.random().toString(36).slice(2)}`;
    const raw = values[name];
    if (type === "select") {
      const employmentStatus = name === "employment_status" ? String(raw || "draft").toLowerCase() : "";
      if (name === "employment_status" && employmentStatus === "draft") {
        return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><select class="input" id="${id}" disabled><option selected>Draft</option></select><input type="hidden" name="${name}" value="draft"><small class="muted">Simpan Employment tidak mengaktifkan Employee. Gunakan aksi Aktifkan Employee setelah readiness terpenuhi.</small></label>`;
      }
      const protectedEmploymentStatus = name === "employment_status" && ["inactive", "resigned", "terminated", "retired", "blacklisted"].includes(String(raw || "").toLowerCase());
      if (protectedEmploymentStatus) {
        return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><select class="input" id="${id}" disabled><option selected>${escapeHtml(label(String(raw)))}</option></select><input type="hidden" name="${name}" value="${escapeHtml(raw)}"><small class="muted">Gunakan Movement &amp; Status atau Rehire untuk mengubah status ini.</small></label>`;
      }
      const selectableOptions = name === "employment_status"
        ? options.filter(([value]) => value !== "draft")
        : options;
      const opts = selectableOptions.map(([value, text]) => `<option value="${escapeHtml(value)}"${String(raw ?? "") === String(value) ? " selected" : ""}>${escapeHtml(text)}</option>`).join("");
      return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><select class="input" id="${id}" name="${name}">${opts}</select></label>`;
    }
    if (type === "checkbox") {
      return `<label class="form-row employee-checkbox-row" for="${id}"><span class="label">${label(name)}</span><input id="${id}" name="${name}" type="checkbox" value="1"${raw ? " checked" : ""}></label>`;
    }
    const accept = type === "file" ? ' accept="application/pdf,image/jpeg,image/png,image/webp"' : "";
    const hint = fieldHint(name);
    return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><input class="input" id="${id}" name="${name}" type="${type}" value="${type === "file" ? "" : escapeHtml(raw ?? "")}"${accept}>${hint ? `<small class="muted">${escapeHtml(hint)}</small>` : ""}</label>`;
  }
  function renderForm(config, panel, data) {
    const values = config.source ? valueAt(data, config.source) : {};
    const fields = config.fields.map((field) => fieldHtml(field, values)).join("");
    return `<form class="employee-inline-editor" data-detail-form data-action="${escapeHtml(config.action)}"${config.upload ? " enctype=\"multipart/form-data\"" : ""}${config.resetAfterSubmit ? " data-reset-after-submit=\"1\"" : ""}><h4>${escapeHtml(config.title)}</h4>${fields}<div class="employee-editor-status" role="status" data-editor-status></div><div class="employee-editor-actions"><button class="btn primary" type="submit">${escapeHtml(config.submit)}</button><button class="btn secondary" type="reset">Reset</button></div></form>`;
  }
  function readonlyField(labelText, value) {
    return `<div class="employee-data-field"><span>${escapeHtml(labelText)}</span><strong>${escapeHtml(value === null || value === undefined || value === "" ? "-" : value)}</strong></div>`;
  }
  function readonlyGrid(fields) {
    return `<div class="employee-data-grid">${fields.map(([labelText, value]) => readonlyField(labelText, value)).join("")}</div>`;
  }
  function personalForm(action, data) {
    const config = (formConfigs.personal || []).find((item) => item.action === action);
    return config ? renderForm(config, null, data) : "";
  }
  function renderPersonalRecordList(title, rows, emptyText, renderRow) {
    return `<section class="employee-data-section"><h4>${escapeHtml(title)}</h4>${rows.length ? rows.map(renderRow).join("") : `<div class="employee-empty-state">${escapeHtml(emptyText)}</div>`}</section>`;
  }
  function renderPersonalSection(section, data) {
    const summary = data.summary || {};
    const personal = data.personal || {};
    const identity = data.identity || {};
    const addresses = data.addresses || [];
    const contacts = data.emergency_contacts || [];
    if (section === "basic") {
      return `
        <div class="employee-child-overview">
          ${readonlyGrid([
            ["Employee Number", summary.employee_number], ["Full Name", summary.full_name],
            ["Gender", personal.gender], ["Birth Place", personal.birth_place], ["Birth Date", personal.birth_date],
            ["Religion", personal.religion], ["Blood Type", personal.blood_type], ["Marital Status", personal.marital_status],
            ["Nationality", personal.nationality], ["Email Pribadi", personal.personal_email],
            ["Primary Phone", personal.primary_phone], ["Secondary Phone", personal.secondary_phone],
          ])}
        </div>
        <section class="employee-login-email-guidance" aria-label="Email Login Employee">
          <div>
            <strong>Email Login</strong>
            <p class="muted">Email Pribadi tidak dipakai untuk login atau KPI kelengkapan employee.</p>
          </div>
          <a class="btn secondary" href="?tab=employment&amp;section=employment-detail">Isi Email Login</a>
        </section>
        ${personalForm("basic", data)}
      `;
    }
    if (section === "identity-address") {
      const addressCards = renderPersonalRecordList("Address Records", addresses, "Belum ada alamat.", (item) => recordCard(
        item.address_type || "Address",
        [item.address_line, item.city, item.province, item.postal_code, item.is_primary ? "Primary" : ""].filter(Boolean).join(" - "),
        ""
      ));
      return `
        <div class="employee-child-overview">
          ${readonlyGrid([["National ID", identity.national_id_number], ["Tax Number", identity.tax_number], ["Sensitive Masked", data.sensitive_masked ? "Yes" : "No"]])}
        </div>
        ${addressCards}
        <div class="employee-child-form-grid">${personalForm("identity", data)}${personalForm("address", data)}</div>
      `;
    }
    if (section === "family") {
      const rows = data.family_members || [];
      return `
        ${personalForm("family", data)}
        ${renderPersonalRecordList("Family Members", rows, "Belum ada data keluarga.", (item) => recordCard(item.full_name, [item.relationship, item.gender, item.birth_date || item.birth_notes, item.phone_number, item.is_dependent ? "Dependent" : ""].filter(Boolean).join(" - "), archiveButton("family", item.id)))}
        <section class="employee-data-section"><h4>Family Contact Snapshot</h4>${readonlyGrid([["Primary Emergency Contact", contacts[0]?.full_name], ["Relationship", contacts[0]?.relationship], ["Phone", contacts[0]?.phone_number]])}</section>
      `;
    }
    if (section === "emergency") {
      const contactCards = renderPersonalRecordList("Emergency Contacts", contacts, "Belum ada kontak darurat.", (item) => recordCard(
        item.full_name,
        [item.relationship, item.phone_number, item.alternate_phone, item.is_primary ? "Primary" : ""].filter(Boolean).join(" - "),
        ""
      ));
      return `${contactCards}${personalForm("emergency", data)}`;
    }
    return "";
  }
  function renderPersonalSections(panel, data) {
    panel.querySelectorAll("[data-personal-section-content]").forEach((container) => {
      const section = container.dataset.personalSectionContent;
      container.innerHTML = renderPersonalSection(section, data);
    });
    panel.querySelectorAll("[data-personal-section-status]").forEach((status) => {
      status.textContent = status.dataset.personalSectionStatus === "family" ? "Ready" : "API Ready";
    });
  }
  function detailReadyField(name, hint) {
    return `<label class="form-row employee-field-ready"><span class="label">${escapeHtml(name)}</span><input class="input" type="text" value="" placeholder="${escapeHtml(hint || "Siap dipetakan ke backend")}" disabled></label>`;
  }
  function detailReadyGrid(fields) {
    return `<div class="employee-child-form-grid">${fields.map(([name, hint]) => detailReadyField(name, hint)).join("")}</div>`;
  }
  function formByAction(tabKey, action, data, panel) {
    const config = (formConfigs[tabKey] || []).find((item) => item.action === action);
    return config ? renderForm(config, panel, data) : "";
  }
  function activationPanel(data) {
    const readiness = data.activation_readiness || {};
    const completeness = readiness.completeness || {};
    const account = readiness.account || {};
    const blockers = readiness.blockers || [];
    const blockerHtml = blockers.length
      ? `<ul class="employee-readiness-blockers">${blockers.map((item) => `<li>${escapeHtml(item.message || item.code)}</li>`).join("")}</ul>`
      : '<div class="alert success">Readiness profile dan seluruh field kritis sudah memenuhi syarat.</div>';
    if (readiness.root_is_active && readiness.assignment_eligible) {
      return `<section class="employee-data-section employee-activation-panel"><h4>Activation Readiness</h4>${readonlyGrid([
        ["Lifecycle", readiness.employment_status],
        ["Completeness", `${completeness.percent || 0}% (${completeness.done || 0}/${completeness.total || 6})`],
        ["Account", account.status || "not_available"],
        ["Status", "Employee aktif"],
      ])}</section>`;
    }
    const disabled = readiness.ready_for_activation ? "" : " disabled";
    return `<section class="employee-data-section employee-activation-panel">
      <h4>Activation Readiness</h4>
      ${readonlyGrid([
        ["Lifecycle saat ini", readiness.employment_status],
        ["Root active", readiness.root_is_active ? "Ya" : "Tidak"],
        ["Completeness", `${completeness.percent || 0}% (${completeness.done || 0}/${completeness.total || 6}; minimum 3/6)`],
        ["Critical fields", readiness.critical_fields_complete ? "Lengkap" : "Belum lengkap"],
        ["Account", account.status || "not_available"],
      ])}
      ${blockerHtml}
      <form class="employee-inline-editor" data-detail-form data-action="activation">
        <h4>Aktifkan Employee</h4>
        <input type="hidden" name="expected_readiness_version" value="${escapeHtml(readiness.readiness_version || "")}">
        <label class="form-row"><span class="label">Target Status</span><select class="input" name="target_status"${disabled}><option value="active">Active</option><option value="probation">Probation</option><option value="contract">Contract</option><option value="permanent">Permanent</option></select></label>
        <label class="form-row"><span class="label">Alasan Aktivasi</span><input class="input" name="reason" type="text" maxlength="500" placeholder="Opsional, tanpa data sensitif"${disabled}></label>
        <div class="employee-editor-status" role="status" data-editor-status></div>
        <div class="employee-editor-actions"><button class="btn primary" type="submit"${disabled}>Aktifkan Employee</button></div>
      </form>
    </section>`;
  }
  function renderDetailSection(key, section, data, panel) {
    if (key === "employment") {
      const employment = data.employment || {};
      if (section === "employment-detail") {
        return `
          <div class="employee-child-overview">${readonlyGrid([
            ["Status Bekerja", employment.employment_status], ["Status Karyawan", employment.employment_type],
            ["Tanggal Masuk", employment.join_date], ["Tanggal NonAktif", employment.last_working_date],
            ["Ket NonAktif", employment.exit_reason || employment.migration_notes],
          ])}</div>
          ${formByAction(key, "employment", data, panel)}
          ${activationPanel(data)}
          ${formByAction(key, "contract", data, panel)}
          ${renderRecords(key, data, panel)}
        `;
      }
      if (section === "reporting-structure") {
        return `
          <div class="employee-child-overview">${readonlyGrid([
            ["Departement", employment.department_name || employment.department_id], ["Jabatan", employment.position_name || employment.position_id],
            ["Level Jabatan", employment.job_level_name || employment.job_level_id], ["Supervisor", employment.supervisor_employee_id],
            ["Manager", employment.manager_employee_id],
          ])}</div>
          ${detailReadyGrid([["Departement", "Master department/display name"], ["Jabatan", "Master position/display name"], ["Level Jabatan", "Master job level/display name"]])}
        `;
      }
      if (section === "work-information") {
        return `
          <div class="employee-child-overview">${readonlyGrid([
            ["Email Login", employment.work_email], ["Work Phone", employment.work_phone],
            ["Work Location", employment.work_location_id],
            ["Divisi Project", employment.project_or_division_name || employment.division_id],
          ])}</div>
          ${detailReadyGrid([["Divisi Project", "Konteks UI Employment; kandidat Assignment & Deployment"], ["Work Location", "ID lokasi kerja"], ["Default Shift", "ID shift default"]])}
        `;
      }
    }
    if (key === "education-experience") {
      if (section === "education") return `${formByAction(key, "education", data, panel)}${renderRecordCollection("Educations", data.educations || [], (item) => recordCard(item.institution_name || item.education_level, [item.education_level, item.major, item.graduation_year || item.end_year].filter(Boolean).join(" - "), archiveButton("education", item.id)))}`;
      if (section === "work-experience") return `${formByAction(key, "experience", data, panel)}${renderRecordCollection("Work Experiences", data.experiences || [], (item) => recordCard(item.company_name, [item.position_name, item.industry, item.start_date, item.end_date, item.is_current ? "Current" : "", item.reference_contact].filter(Boolean).join(" - "), archiveButton("experience", item.id)))}`;
      if (section === "certification") return `${formByAction(key, "certification", data, panel)}${renderRecordCollection("Certifications", data.certifications || [], (item) => recordCard(item.certification_name, [item.issuing_organization, item.issue_date || item.issued_year, item.expiry_date].filter(Boolean).join(" - "), archiveButton("certification", item.id)))}`;
    }
    if (key === "additional-information") {
      const profile = data.profile || {};
      if (section === "physical") return `<div class="employee-child-overview">${readonlyGrid([["Size Baju", profile.shirt_size], ["Size Sepatu", profile.shoe_size], ["Tinggi Badan", profile.height_cm], ["Berat Badan", profile.weight_kg]])}</div>${formByAction(key, "profile", data, panel)}`;
      if (section === "medical") return `<div class="employee-child-overview">${readonlyGrid([["Medical Clearance", data.medical?.medical_clearance_status], ["Last Check", data.medical?.last_medical_check_date], ["Medication", data.medical?.medication_notes], ["Restricted", data.medical?.restricted ? "Yes" : "No"]])}</div>${formByAction(key, "medical", data, panel)}<p class="muted">Golongan darah dan BPJS Kesehatan tampil sebagai referensi dari Personal/Legal sesuai mapping.</p>`;
      if (section === "notes") return `<div class="employee-child-overview">${readonlyGrid([["KET", profile.general_notes], ["Internal HR Notes", profile.internal_hr_notes], ["Special Requirements", profile.special_requirements]])}</div>${formByAction(key, "skill", data, panel)}${formByAction(key, "language", data, panel)}${renderRecordCollection("Skills", data.skills || [], (item) => recordCard(item.skill_name, [item.skill_level, item.notes].filter(Boolean).join(" - "), archiveButton("skill", item.id)))}${renderRecordCollection("Languages", data.languages || [], (item) => recordCard(item.language_name, [item.language_level, item.notes].filter(Boolean).join(" - "), archiveButton("language", item.id)))}`;
      if (section === "document") return `${formByAction(key, "upload", data, panel)}${renderDocuments(panel, data.documents || [])}`;
    }
    return `<section class="employee-data-section"><h4>Raw Detail</h4>${renderObject(data)}</section>`;
  }
  function renderRecordCollection(title, rows, renderRow) {
    return `<section class="employee-data-section"><h4>${escapeHtml(title)}</h4>${rows.length ? rows.map(renderRow).join("") : '<div class="muted">Belum ada data.</div>'}</section>`;
  }
  function renderDocuments(panel, rows) {
    const base = panel.dataset.documentBase || "";
    return `<section class="employee-data-section"><h4>Documents</h4>${rows.length ? rows.map((item) => {
      const download = `${base}/${item.id}/download`;
      const actions = `<span class="employee-document-upload-badge"><span aria-hidden="true">✓</span> File sudah diupload</span><a class="btn secondary" href="${escapeHtml(download)}">Download</a><button class="btn secondary" type="button" data-document-verify="${escapeHtml(item.id)}">Verify</button><button class="btn secondary" type="button" data-document-archive="${escapeHtml(item.id)}">Archive</button>`;
      return recordCard(item.document_name || item.document_type, [item.document_type_label || item.document_type, item.mime_type, item.verification_status, item.is_confidential ? "Confidential" : ""].filter(Boolean).join(" - "), actions);
    }).join("") : '<div class="muted">Belum ada dokumen.</div>'}</section>`;
  }
  function renderDetailChildSections(panel, key, data) {
    panel.querySelectorAll("[data-detail-section-content]").forEach((container) => {
      container.innerHTML = renderDetailSection(key, container.dataset.detailSectionContent, data, panel);
    });
    panel.querySelectorAll("[data-detail-section-status]").forEach((status) => { status.textContent = "API Ready"; });
  }
  function renderObject(value) {
    if (Array.isArray(value)) {
      return value.length ? value.map((item, index) => `<section class="employee-data-section"><h4>Record ${index + 1}</h4>${renderObject(item)}</section>`).join("") : '<div class="muted">Belum ada data.</div>';
    }
    if (value && typeof value === "object") {
      return `<div class="employee-data-grid">${Object.entries(value).map(([key, item]) => item && typeof item === "object" ? `<section class="employee-data-section"><h4>${label(key)}</h4>${renderObject(item)}</section>` : `<div class="employee-data-field"><span>${label(key)}</span><strong>${escapeHtml(item === null || item === undefined || item === "" ? "-" : item)}</strong></div>`).join("")}</div>`;
    }
    return `<strong>${escapeHtml(value || "-")}</strong>`;
  }
  function recordCard(title, meta, actions) {
    return `<div class="employee-record-card"><div><strong>${escapeHtml(title || "-")}</strong><span class="muted">${escapeHtml(meta || "-")}</span></div><div class="employee-record-actions">${actions || ""}</div></div>`;
  }
  function archiveButton(type, id) {
    return `<button class="btn secondary" type="button" data-detail-archive="${escapeHtml(type)}" data-record-id="${escapeHtml(id)}">Archive</button>`;
  }
  function renderRecords(key, data, panel) {
    if (key === "employment") {
      const rows = data.contracts || [];
      return `<section class="employee-data-section"><h4>Contract History</h4>${rows.length ? rows.map((item) => recordCard(item.contract_number || item.contract_type, [item.contract_status, item.start_date, item.end_date, item.is_active ? "Active" : "Inactive"].filter(Boolean).join(" - "), "")).join("") : '<div class="muted">Belum ada kontrak.</div>'}</section>`;
    }
    if (key === "education-experience") {
      return ["education", "experience", "certification"].map((type) => {
        const source = type === "education" ? "educations" : type === "experience" ? "experiences" : "certifications";
        const rows = data[source] || [];
        return `<section class="employee-data-section"><h4>${label(source)}</h4>${rows.length ? rows.map((item) => recordCard(item.institution_name || item.company_name || item.certification_name, [item.education_level, item.major, item.position_name, item.issuing_organization, item.start_date, item.end_date, item.graduation_year, item.expiry_date].filter(Boolean).join(" - "), archiveButton(type, item.id))).join("") : '<div class="muted">Belum ada data.</div>'}</section>`;
      }).join("");
    }
    if (key === "payroll-finance") {
      const rows = data.bank_accounts || [];
      return `<section class="employee-data-section"><h4>Bank Accounts</h4>${rows.length ? rows.map((item) => recordCard(item.bank_name, [item.account_number, item.account_holder_name, item.is_primary ? "Primary" : "", item.verification_status].filter(Boolean).join(" - "), archiveButton("bank", item.id))).join("") : '<div class="muted">Belum ada rekening.</div>'}</section>`;
    }
    if (key === "legal-compliance") {
      const rows = data.compliance_records || [];
      return `<section class="employee-data-section"><h4>Compliance Records</h4><div class="employee-filter-row"><button class="btn secondary" type="button" data-legal-filter="">All</button><button class="btn secondary" type="button" data-legal-filter="expiring_soon">Expiring</button><button class="btn secondary" type="button" data-legal-filter="expired">Expired</button></div>${rows.length ? rows.map((item) => recordCard(item.document_number || item.compliance_type, [item.compliance_type_label || item.compliance_type, item.expiry_date, item.expiry_status, item.status].filter(Boolean).join(" - "), archiveButton("compliance", item.id))).join("") : '<div class="muted">Belum ada compliance.</div>'}</section>`;
    }
    if (key === "additional-information") {
      const addOnRecords = ["skill", "language"].map((type) => {
        const source = type === "skill" ? "skills" : "languages";
        const rows = data[source] || [];
        return `<section class="employee-data-section"><h4>${label(source)}</h4>${rows.length ? rows.map((item) => recordCard(item.skill_name || item.language_name, [item.skill_level, item.language_level, item.notes].filter(Boolean).join(" - "), archiveButton(type, item.id))).join("") : '<div class="muted">Belum ada data.</div>'}</section>`;
      }).join("");
      const rows = data.documents || [];
      const base = panel.dataset.documentBase || "";
      const documents = `<section class="employee-data-section"><h4>Documents</h4>${rows.length ? rows.map((item) => {
        const download = `${base}/${item.id}/download`;
        const actions = `<span class="employee-document-upload-badge"><span aria-hidden="true">✓</span> File sudah diupload</span><a class="btn secondary" href="${escapeHtml(download)}">Download</a><button class="btn secondary" type="button" data-document-verify="${escapeHtml(item.id)}">Verify</button><button class="btn secondary" type="button" data-document-archive="${escapeHtml(item.id)}">Archive</button>`;
        return recordCard(item.document_name || item.document_type, [item.document_type_label || item.document_type, item.mime_type, item.verification_status, item.is_confidential ? "Confidential" : ""].filter(Boolean).join(" - "), actions);
      }).join("") : '<div class="muted">Belum ada dokumen.</div>'}</section>`;
      return `${addOnRecords}${documents}`;
    }
    return "";
  }
  function payloadFromForm(form) {
    const payload = {};
    Array.from(form.elements).forEach((field) => {
      if (!field.name || field.disabled || field.type === "file") return;
      payload[field.name] = field.type === "checkbox" ? field.checked : field.value;
    });
    return payload;
  }
  async function submitForm(panel, form, key) {
    const status = form.querySelector("[data-editor-status]");
    const action = form.dataset.action;
    const endpoint = panel.dataset[`action${action.charAt(0).toUpperCase()}${action.slice(1)}`];
    if (!endpoint) return;
    status.textContent = "Menyimpan...";
    const upload = form.enctype === "multipart/form-data";
    const response = await fetch(endpoint, upload ? {
      method: "POST",
      headers: { Accept: "application/json", "X-CSRF-Token": csrfToken },
      body: new FormData(form),
    } : {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify(payloadFromForm(form)),
    });
    const payload = await response.json();
    if (!response.ok || payload.ok === false) throw new Error(payload.message || "Data gagal disimpan.");
    dirty = false;
    if (form.dataset.resetAfterSubmit) form.reset();
    cache.delete(key);
    status.textContent = "Data berhasil disimpan.";
    await load(key, true);
  }
  function bindPanel(key, panel) {
    panel.querySelectorAll("[data-detail-form]").forEach((form) => {
      form.addEventListener("input", () => { dirty = true; });
      form.addEventListener("reset", () => { dirty = false; });
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        try {
          await submitForm(panel, form, key);
        } catch (error) {
          form.querySelector("[data-editor-status]").textContent = error.message;
        }
      });
    });
    panel.querySelectorAll("[data-detail-archive]").forEach((button) => {
      button.addEventListener("click", async () => {
        const type = button.dataset.detailArchive;
        const id = button.dataset.recordId;
        const actionKey = type === "bank" ? "bank" : type === "compliance" ? "record" : type;
        const base = panel.dataset[`action${actionKey.charAt(0).toUpperCase()}${actionKey.slice(1)}`];
        if (!base || !id) return;
        const response = await fetch(`${base}/${id}/archive`, { method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRF-Token": csrfToken }, body: JSON.stringify({ reason: "Archived from Employee Data detail binder." }) });
        const payload = await response.json();
        if (!response.ok || payload.ok === false) {
          message.textContent = payload.message || "Gagal archive record.";
          return;
        }
        cache.delete(key);
        await load(key, true);
      });
    });
    panel.querySelectorAll("[data-document-verify], [data-document-archive]").forEach((button) => {
      button.addEventListener("click", async () => {
        const id = button.dataset.documentVerify || button.dataset.documentArchive;
        const action = button.dataset.documentVerify ? "verify" : "archive";
        const response = await fetch(`${panel.dataset.documentBase}/${id}/${action}`, { method: "POST", headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRF-Token": csrfToken }, body: JSON.stringify(action === "verify" ? { verification_status: "verified" } : { reason: "Archived from Employee Data detail binder." }) });
        const payload = await response.json();
        if (!response.ok || payload.ok === false) {
          message.textContent = payload.message || "Gagal memproses dokumen.";
          return;
        }
        cache.delete(key);
        await load(key, true);
      });
    });
    panel.querySelectorAll("[data-legal-filter]").forEach((button) => {
      button.addEventListener("click", () => {
        const url = new URL(panel.dataset.endpoint, window.location.origin);
        if (button.dataset.legalFilter) url.searchParams.set("expiry_filter", button.dataset.legalFilter);
        panel.dataset.endpoint = url.pathname + url.search;
        cache.delete(key);
        load(key, true);
      });
    });
  }
  function activatePersonalSection(section, push) {
    if (!personalSectionLabels[section]) section = "basic";
    const shellNode = shell.querySelector("[data-personal-child-shell]");
    if (!shellNode) return;
    shellNode.dataset.activeSection = section;
    shell.querySelectorAll("[data-personal-section-tab]").forEach((tab) => {
      const active = tab.dataset.personalSectionTab === section;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    shell.querySelectorAll("[data-personal-section-panel]").forEach((panel) => {
      const active = panel.dataset.personalSectionPanel === section;
      panel.classList.toggle("is-active", active);
      panel.hidden = !active;
    });
    if (push) {
      const url = new URL(location.href);
      url.searchParams.set("tab", "personal");
      url.searchParams.set("section", section);
      history.pushState({ tab: "personal", section }, "", url);
    }
  }
  function bindPersonalChildShell() {
    const shellNode = shell.querySelector("[data-personal-child-shell]");
    if (!shellNode || shellNode.dataset.bound === "1") return;
    shellNode.dataset.bound = "1";
    shellNode.querySelectorAll("[data-personal-section-tab]").forEach((tab) => {
      tab.addEventListener("click", () => activatePersonalSection(tab.dataset.personalSectionTab, true));
      tab.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        const sectionTabs = Array.from(shellNode.querySelectorAll("[data-personal-section-tab]"));
        const index = sectionTabs.indexOf(tab);
        const next = event.key === "ArrowRight" ? (index + 1) % sectionTabs.length : (index - 1 + sectionTabs.length) % sectionTabs.length;
        sectionTabs[next].focus();
        activatePersonalSection(sectionTabs[next].dataset.personalSectionTab, true);
      });
    });
    activatePersonalSection(shell.dataset.activeSection || new URL(location.href).searchParams.get("section") || shellNode.dataset.activeSection || "basic", false);
  }
  function activateDetailSection(group, section) {
    const labels = detailSectionLabels[group] || {};
    if (!labels[section]) section = Object.keys(labels)[0];
    const shellNode = shell.querySelector(`[data-detail-child-shell="${group}"]`);
    if (!shellNode || !section) return;
    shellNode.dataset.activeSection = section;
    shellNode.querySelectorAll("[data-detail-section-tab]").forEach((tab) => {
      const active = tab.dataset.detailSectionTab === section;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    shellNode.querySelectorAll("[data-detail-section-panel]").forEach((panel) => {
      const active = panel.dataset.detailSectionPanel === section;
      panel.classList.toggle("is-active", active);
      panel.hidden = !active;
    });
  }
  function bindDetailChildShell(group) {
    const shellNode = shell.querySelector(`[data-detail-child-shell="${group}"]`);
    if (!shellNode || shellNode.dataset.bound === "1") return;
    shellNode.dataset.bound = "1";
    const sectionTabs = Array.from(shellNode.querySelectorAll("[data-detail-section-tab]"));
    sectionTabs.forEach((tab, index) => {
      tab.addEventListener("click", () => activateDetailSection(group, tab.dataset.detailSectionTab));
      tab.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
        event.preventDefault();
        const next = event.key === "ArrowRight" ? (index + 1) % sectionTabs.length : (index - 1 + sectionTabs.length) % sectionTabs.length;
        sectionTabs[next].focus();
        activateDetailSection(group, sectionTabs[next].dataset.detailSectionTab);
      });
    });
    activateDetailSection(group, shellNode.dataset.activeSection || Object.keys(detailSectionLabels[group] || {})[0]);
  }
  async function load(key, force) {
    const panel = panels.find((item) => item.dataset.employeePanel === key);
    if (!panel) return;
    if (key === "personal") {
      bindPersonalChildShell();
      activatePersonalSection(new URL(location.href).searchParams.get("section") || shell.dataset.activeSection || "basic", false);
      if (cache.has(key) && !force) {
        renderPersonalSections(panel, cache.get(key));
        bindPanel(key, panel);
        return;
      }
      panel.querySelectorAll("[data-personal-section-status]").forEach((status) => { status.textContent = "Loading"; });
      try {
        const response = await fetch(panel.dataset.endpoint, { headers: { Accept: "application/json" } });
        const payload = await response.json();
        if (!response.ok || payload.ok === false) throw new Error(payload.message || "Gagal memuat personal.");
        const data = normalizedData(key, payload.data || payload);
        cache.set(key, data);
        renderPersonalSections(panel, data);
        bindPanel(key, panel);
      } catch (error) {
        message.textContent = error.message;
        panel.querySelectorAll("[data-personal-section-content]").forEach((container) => {
          container.innerHTML = '<div class="alert error">Data personal tidak dapat dimuat.</div>';
        });
      }
      return;
    }
    const hasDetailChildShell = Boolean(panel.querySelector("[data-detail-child-shell]"));
    if (hasDetailChildShell) bindDetailChildShell(key);
    const target = panel.querySelector("[data-tab-content]");
    if (cache.has(key) && !force) {
      if (hasDetailChildShell) renderDetailChildSections(panel, key, cache.get(key));
      else target.innerHTML = cache.get(key);
      bindPanel(key, panel);
      return;
    }
    if (hasDetailChildShell) panel.querySelectorAll("[data-detail-section-status]").forEach((status) => { status.textContent = "Loading"; });
    else target.innerHTML = '<div class="muted">Memuat data...</div>';
    message.textContent = "";
    try {
      const response = await fetch(panel.dataset.endpoint, { headers: { Accept: "application/json" } });
      const payload = await response.json();
      if (!response.ok || payload.ok === false) throw new Error(payload.message || "Gagal memuat data.");
      const data = normalizedData(key, payload.data || payload);
      if (key === "additional-information" && panel.dataset.documentEndpoint) {
        const documentResponse = await fetch(panel.dataset.documentEndpoint, { headers: { Accept: "application/json" } });
        const documentPayload = await documentResponse.json();
        if (!documentResponse.ok || documentPayload.ok === false) throw new Error(documentPayload.message || "Gagal memuat dokumen.");
        data.documents = (documentPayload.data || documentPayload).documents || [];
      }
      if (hasDetailChildShell) {
        cache.set(key, data);
        renderDetailChildSections(panel, key, data);
      } else {
        const forms = (formConfigs[key] || []).map((config) => renderForm(config, panel, data)).join("");
        const html = `${forms}${renderRecords(key, data, panel)}<section class="employee-data-section"><h4>Raw Detail</h4>${renderObject(data)}</section>`;
        cache.set(key, html);
        target.innerHTML = html;
      }
      bindPanel(key, panel);
    } catch (error) {
      if (hasDetailChildShell) {
        panel.querySelectorAll("[data-detail-section-content]").forEach((container) => { container.innerHTML = '<div class="alert error">Data tidak dapat dimuat.</div>'; });
      } else {
        target.innerHTML = '<div class="alert error">Data tidak dapat dimuat.</div>';
      }
      message.textContent = error.message;
    }
  }
  function activate(key, push) {
    if (!tabLabels[key]) key = "personal";
    if (push && dirty && !confirm("Perubahan belum disimpan. Pindah tab?")) return;
    dirty = false;
    tabs.forEach((tab) => {
      const active = tab.dataset.employeeTab === key;
      tab.classList.toggle("active", active);
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
    });
    panels.forEach((panel) => {
      const active = panel.dataset.employeePanel === key;
      panel.classList.toggle("is-active", active);
      panel.hidden = !active;
    });
    if (push) {
      const url = new URL(location.href);
      url.searchParams.set("tab", key);
      history.pushState({ tab: key }, "", url);
    }
    if (key !== "personal" && push) {
      const url = new URL(location.href);
      url.searchParams.delete("section");
      history.replaceState({ tab: key }, "", url);
    }
    load(key, false);
    tabs.find((tab) => tab.dataset.employeeTab === key)?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      activate(tab.dataset.employeeTab, true);
    });
    tab.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      const next = event.key === "ArrowRight" ? (index + 1) % tabs.length : (index - 1 + tabs.length) % tabs.length;
      tabs[next].focus();
      activate(tabs[next].dataset.employeeTab, true);
    });
  });
  addEventListener("popstate", () => {
    const url = new URL(location.href);
    activate(url.searchParams.get("tab") || "personal", false);
    if ((url.searchParams.get("tab") || "personal") === "personal") {
      activatePersonalSection(url.searchParams.get("section") || "basic", false);
    }
  });
  addEventListener("beforeunload", (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
  activate(shell.dataset.activeTab || "personal", false);
})();
