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

  const tabLabels = {
    personal: "Personal Information",
    employment: "Employment Information",
    "education-experience": "Education & Experience",
    "payroll-finance": "Payroll & Finance",
    "legal-compliance": "Legal & Compliance",
    "additional-information": "Additional Information",
    documents: "Documents",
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
      { title: "Identity Information", action: "identity", source: "identity", submit: "Simpan Identity", fields: [["national_id_number"], ["tax_number"]] },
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
    ],
    employment: [
      {
        title: "Employment Detail",
        action: "employment",
        source: "employment",
        submit: "Simpan Employment",
        fields: [
          ["employment_status", "select", [["draft", "Draft"], ["active", "Active"], ["probation", "Probation"], ["contract", "Contract"], ["permanent", "Permanent"], ["suspended", "Suspended"], ["resigned", "Resigned"], ["terminated", "Terminated"], ["retired", "Retired"], ["inactive", "Inactive"]]],
          ["employment_type", "select", [["", "-"], ["permanent", "Permanent"], ["contract", "Contract"], ["probation", "Probation"], ["intern", "Intern"], ["daily", "Daily"], ["freelance", "Freelance"], ["outsourced", "Outsourced"]]],
          ["join_date", "date"], ["probation_start_date", "date"], ["probation_end_date", "date"], ["permanent_date", "date"], ["last_working_date", "date"],
          ["work_email", "email"], ["work_phone", "tel"], ["supervisor_employee_id", "number"], ["manager_employee_id", "number"], ["department_id", "number"], ["position_id", "number"], ["job_level"], ["job_grade"],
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
      { title: "Add Work Experience", action: "experience", submit: "Tambah Experience", resetAfterSubmit: true, fields: [["company_name"], ["position_name"], ["start_date", "date"], ["end_date", "date"], ["is_current", "checkbox"], ["document_id", "number"]] },
      { title: "Add Certification", action: "certification", submit: "Tambah Certification", resetAfterSubmit: true, fields: [["certification_name"], ["issuing_organization"], ["issue_date", "date"], ["expiry_date", "date"], ["credential_number"], ["document_id", "number"]] },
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
      { title: "Additional Profile", action: "profile", source: "profile", submit: "Simpan Profile", fields: [["shirt_size"], ["pants_size"], ["jacket_size"], ["shoe_size"], ["height_cm", "number"], ["weight_kg", "number"], ["general_notes"], ["internal_hr_notes"], ["special_requirements"], ["hobbies"]] },
      { title: "Medical Information", action: "medical", source: "medical", submit: "Simpan Medical", fields: [["medical_clearance_status", "select", [["unknown", "Unknown"], ["fit", "Fit"], ["fit_with_restriction", "Fit With Restriction"], ["unfit", "Unfit"], ["pending", "Pending"]]], ["last_medical_check_date", "date"], ["allergy_notes"], ["medical_condition_notes"], ["work_restriction_notes"]] },
      { title: "Add Skill", action: "skill", submit: "Tambah Skill", resetAfterSubmit: true, fields: [["skill_name"], ["skill_level"], ["notes"]] },
      { title: "Add Language", action: "language", submit: "Tambah Language", resetAfterSubmit: true, fields: [["language_name"], ["language_level"], ["notes"]] },
    ],
    documents: [
      { title: "Upload Document", action: "upload", submit: "Upload", upload: true, resetAfterSubmit: true, fields: [["document_type", "select", [["ktp", "KTP"], ["kk", "Kartu Keluarga"], ["npwp", "NPWP"], ["bpjs_health", "BPJS Health"], ["bpjs_employment", "BPJS Employment"], ["bank_book", "Bank Book"], ["diploma", "Diploma"], ["transcript", "Transcript"], ["certificate", "Certificate"], ["skck", "SKCK"], ["kta", "KTA"], ["sim", "SIM"], ["contract", "Contract"], ["cv", "CV"], ["medical_document", "Medical Document"], ["other", "Other"]]], ["document_name"], ["document_number"], ["expiry_date", "date"], ["is_confidential", "checkbox"], ["file", "file"]] },
    ],
  };

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
  }
  function label(name) {
    return String(name).replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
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
      const opts = options.map(([value, text]) => `<option value="${escapeHtml(value)}"${String(raw ?? "") === String(value) ? " selected" : ""}>${escapeHtml(text)}</option>`).join("");
      return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><select class="input" id="${id}" name="${name}">${opts}</select></label>`;
    }
    if (type === "checkbox") {
      return `<label class="form-row employee-checkbox-row" for="${id}"><span class="label">${label(name)}</span><input id="${id}" name="${name}" type="checkbox" value="1"${raw ? " checked" : ""}></label>`;
    }
    const accept = type === "file" ? ' accept="application/pdf,image/jpeg,image/png,image/webp"' : "";
    return `<label class="form-row" for="${id}"><span class="label">${label(name)}</span><input class="input" id="${id}" name="${name}" type="${type}" value="${type === "file" ? "" : escapeHtml(raw ?? "")}"${accept}></label>`;
  }
  function renderForm(config, panel, data) {
    const values = config.source ? valueAt(data, config.source) : {};
    const fields = config.fields.map((field) => fieldHtml(field, values)).join("");
    return `<form class="employee-inline-editor" data-detail-form data-action="${escapeHtml(config.action)}"${config.upload ? " enctype=\"multipart/form-data\"" : ""}${config.resetAfterSubmit ? " data-reset-after-submit=\"1\"" : ""}><h4>${escapeHtml(config.title)}</h4>${fields}<div class="employee-editor-status" role="status" data-editor-status></div><div class="employee-editor-actions"><button class="btn primary" type="submit">${escapeHtml(config.submit)}</button><button class="btn secondary" type="reset">Reset</button></div></form>`;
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
      return ["skill", "language"].map((type) => {
        const source = type === "skill" ? "skills" : "languages";
        const rows = data[source] || [];
        return `<section class="employee-data-section"><h4>${label(source)}</h4>${rows.length ? rows.map((item) => recordCard(item.skill_name || item.language_name, [item.skill_level, item.language_level, item.notes].filter(Boolean).join(" - "), archiveButton(type, item.id))).join("") : '<div class="muted">Belum ada data.</div>'}</section>`;
      }).join("");
    }
    if (key === "documents") {
      const rows = data.documents || [];
      const base = panel.dataset.documentBase || "";
      return `<section class="employee-data-section"><h4>Document List</h4>${rows.length ? rows.map((item) => {
        const download = `${base}/${item.id}/download`;
        const actions = `<a class="btn secondary" href="${escapeHtml(download)}">Download</a><button class="btn secondary" type="button" data-document-verify="${escapeHtml(item.id)}">Verify</button><button class="btn secondary" type="button" data-document-archive="${escapeHtml(item.id)}">Archive</button>`;
        return recordCard(item.document_name || item.document_type, [item.document_type_label || item.document_type, item.mime_type, item.verification_status, item.is_confidential ? "Confidential" : ""].filter(Boolean).join(" - "), actions);
      }).join("") : '<div class="muted">Belum ada dokumen.</div>'}</section>`;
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
  async function load(key, force) {
    const panel = panels.find((item) => item.dataset.employeePanel === key);
    if (!panel) return;
    if (key === "personal") {
      bindPersonalChildShell();
      activatePersonalSection(new URL(location.href).searchParams.get("section") || shell.dataset.activeSection || "basic", false);
      return;
    }
    const target = panel.querySelector("[data-tab-content]");
    if (cache.has(key) && !force) {
      target.innerHTML = cache.get(key);
      bindPanel(key, panel);
      return;
    }
    target.innerHTML = '<div class="muted">Memuat data...</div>';
    message.textContent = "";
    try {
      const response = await fetch(panel.dataset.endpoint, { headers: { Accept: "application/json" } });
      const payload = await response.json();
      if (!response.ok || payload.ok === false) throw new Error(payload.message || "Gagal memuat data.");
      const data = normalizedData(key, payload.data || payload);
      const forms = (formConfigs[key] || []).map((config) => renderForm(config, panel, data)).join("");
      const html = `${forms}${renderRecords(key, data, panel)}<section class="employee-data-section"><h4>Raw Detail</h4>${renderObject(data)}</section>`;
      cache.set(key, html);
      target.innerHTML = html;
      bindPanel(key, panel);
    } catch (error) {
      target.innerHTML = '<div class="alert error">Data tidak dapat dimuat.</div>';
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
