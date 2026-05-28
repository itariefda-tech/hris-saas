(function(){
  const initial = window.__OWNER_CONSOLE_INITIAL__ || {};
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const addonToggles = Array.from(document.querySelectorAll("[data-owner-addon]"));
  const displayToggles = Array.from(document.querySelectorAll("[data-owner-display]"));
  const attendanceToggles = Array.from(document.querySelectorAll("[data-owner-attendance-mode]"));
  const companyLabelInput = document.querySelector("[data-owner-company-label]");
  const primaryKeySelect = document.querySelector("[data-owner-primary-key]");
  const logoUrlInput = document.querySelector("[data-owner-logo-url]");
  const logoFileInput = document.querySelector("[data-owner-logo-file]");
  const logoPreview = document.querySelector("[data-owner-logo-preview]");
  const uploadLogoButton = document.querySelector("[data-owner-upload-logo]");
  const extraThemesToggle = document.querySelector("[data-owner-extra-themes]");
  const premiumFabToggle = document.querySelector("[data-owner-premium-fab]");
  const statusBox = document.querySelector("[data-owner-console-status]");
  const saveAddonsButton = document.querySelector("[data-owner-save-addons]");
  const saveDisplayButton = document.querySelector("[data-owner-save-display]");
  const tenantSelect = document.querySelector("[data-owner-tenant-select]");
  const scopeLabel = document.querySelector("[data-owner-scope-label]");
  const toolCards = Array.from(document.querySelectorAll("[data-owner-tool-card]"));
  const suiteLabel = document.querySelector("[data-owner-suite-label]");
  const toolCount = document.querySelector("[data-owner-tool-count]");
  const communicationLabel = document.querySelector("[data-owner-communication-label]");
  const revisionLabel = document.querySelector("[data-owner-revision]");

  const enterpriseKey = "enterprise_tier";
  const proKey = "hris_pro";
  const proPlusKey = "hris_pro_plus";
  const billingKey = "billing_engine";
  const contractKey = "contract_management";
  const chatKey = "communication_chat";
  const announcementKey = "communication_announcement";
  const incidentKey = "communication_incident";
  const modeKeys = new Set([enterpriseKey, proKey, proPlusKey]);
  const addonAliases = { payroll: "payroll_plus" };
  const attendanceOrder = ["gps_selfie", "gps", "qr"];
  const defaultDisplay = {
    logo: true,
    label: true,
    clock: true,
    notice: false,
    invite: false,
    heroCircles: true,
    formCircles: true,
    lockCircles: false,
    companyLabel: "GroupMitraIndonesia",
    logoUrl: "/static/img/gmi_logo.gif",
    primaryKey: "both",
    attendanceModes: {
      gps_selfie: false,
      gps: true,
      qr: true,
    },
  };
  let selectedTenantId = initial.tenantId || "";
  const tenantMap = new Map((initial.tenants || []).map((tenant) => [String(tenant.id), tenant]));

  function ownerApiUrl(path){
    if (!selectedTenantId) return path;
    const separator = path.includes("?") ? "&" : "?";
    return `${path}${separator}tenant_id=${encodeURIComponent(selectedTenantId)}`;
  }

  function ownerRequestBody(payload){
    return selectedTenantId ? {...payload, tenant_id: selectedTenantId} : payload;
  }

  function updateScopeLabel(){
    if (!scopeLabel) return;
    if (!selectedTenantId){
      scopeLabel.textContent = "Global default";
      return;
    }
    const tenant = tenantMap.get(String(selectedTenantId));
    scopeLabel.textContent = tenant?.name ? `Tenant: ${tenant.name}` : `Tenant #${selectedTenantId}`;
  }

  function showStatus(message, state){
    if (!statusBox) return;
    statusBox.textContent = message || "";
    statusBox.classList.toggle("is-visible", Boolean(message));
    statusBox.classList.toggle("error", state === "error");
    statusBox.classList.toggle("success", state === "success");
  }

  function updateRevisionLabel(revision){
    if (!revisionLabel || !revision) return;
    revisionLabel.textContent = String(revision);
  }

  function currentSuiteLabel(){
    if (addonToggles.find((toggle) => toggle.value === enterpriseKey)?.checked) return "HRIS Enterprise";
    if (addonToggles.find((toggle) => toggle.value === proPlusKey)?.checked) return "HRIS Pro Plus";
    return "HRIS Pro";
  }

  function updateToolBuilderSummary(revision){
    const features = featureToggles();
    const activeFeatureCount = features.filter((toggle) => toggle.checked).length;
    const chat = addonToggles.find((toggle) => toggle.value === chatKey)?.checked;
    const announcement = addonToggles.find((toggle) => toggle.value === announcementKey)?.checked;
    const incident = addonToggles.find((toggle) => toggle.value === incidentKey)?.checked;
    toolCards.forEach((card) => {
      const input = card.querySelector("[data-owner-addon]");
      const enabled = Boolean(input?.checked);
      const state = card.querySelector("[data-owner-tool-state]");
      card.classList.toggle("is-enabled", enabled);
      if (state) state.textContent = enabled ? "Aktif" : "Off";
    });
    if (suiteLabel) suiteLabel.textContent = currentSuiteLabel();
    if (toolCount) toolCount.textContent = `${activeFeatureCount}/${features.length}`;
    if (communicationLabel){
      communicationLabel.textContent = incident
        ? "Incident"
        : announcement
          ? "Announcement"
          : chat
            ? "Live Chat"
            : "Nonaktif";
    }
    updateRevisionLabel(revision);
  }

  function setBusy(button, busy){
    if (!button) return;
    if (!button.dataset.defaultLabel){
      button.dataset.defaultLabel = button.textContent || "";
    }
    button.disabled = busy;
    button.textContent = busy ? "Menyimpan..." : button.dataset.defaultLabel;
  }

  async function requestJson(url, options = {}){
    const response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
        ...(options.headers || {}),
      },
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false){
      throw new Error(payload.message || "Request Owner Console gagal.");
    }
    return payload;
  }

  function normalizeAttendanceModes(rawModes){
    const source = rawModes && typeof rawModes === "object" ? rawModes : {};
    const modes = {};
    attendanceOrder.forEach((key) => {
      modes[key] = typeof source[key] === "boolean" ? source[key] : Boolean(defaultDisplay.attendanceModes[key]);
    });
    if (modes.gps_selfie && modes.gps){
      modes.gps_selfie = false;
    }
    if (!modes.gps_selfie && !modes.gps && !modes.qr){
      modes.gps_selfie = true;
    }
    return modes;
  }

  function normalizeDisplaySettings(settings){
    const source = settings && typeof settings === "object" ? settings : {};
    const next = {...defaultDisplay};
    Object.keys(defaultDisplay).forEach((key) => {
      if (key === "attendanceModes") return;
      if (typeof defaultDisplay[key] === "boolean"){
        next[key] = typeof source[key] === "boolean" ? source[key] : defaultDisplay[key];
      }
    });
    next.companyLabel = typeof source.companyLabel === "string" ? source.companyLabel : defaultDisplay.companyLabel;
    next.logoUrl = typeof source.logoUrl === "string"
      ? source.logoUrl
      : (typeof source.logo_url === "string" ? source.logo_url : defaultDisplay.logoUrl);
    next.primaryKey = ["both", "email", "phone"].includes(source.primaryKey) ? source.primaryKey : defaultDisplay.primaryKey;
    next.attendanceModes = normalizeAttendanceModes(source.attendanceModes || source.attendance_modes);
    return next;
  }

  function applyAddonValues(addons){
    const active = new Set(Array.isArray(addons) ? addons : []);
    addonToggles.forEach((toggle) => {
      const canonical = addonAliases[toggle.value] || toggle.value;
      if (toggle.value === billingKey){
        toggle.checked = active.has(billingKey) && active.has(contractKey);
        return;
      }
      toggle.checked = active.has(toggle.value) || active.has(canonical);
    });
    applySuiteMode();
    applyCommunicationRules();
    updateToolBuilderSummary();
  }

  function featureToggles(){
    return addonToggles.filter((toggle) => toggle.value && !modeKeys.has(toggle.value) && toggle.value !== contractKey);
  }

  function anyFeatureEnabled(){
    return featureToggles().some((toggle) => toggle.checked);
  }

  function applySuiteMode(changedKey){
    const enterpriseToggle = addonToggles.find((toggle) => toggle.value === enterpriseKey);
    const proToggle = addonToggles.find((toggle) => toggle.value === proKey);
    const proPlusToggle = addonToggles.find((toggle) => toggle.value === proPlusKey);
    const features = featureToggles();
    const allFeaturesEnabled = features.length > 0 && features.every((toggle) => toggle.checked);

    if (changedKey === enterpriseKey && enterpriseToggle?.checked){
      if (proToggle) proToggle.checked = false;
      if (proPlusToggle) proPlusToggle.checked = false;
      features.forEach((toggle) => { toggle.checked = true; });
    } else if (changedKey === proKey && proToggle?.checked){
      if (enterpriseToggle) enterpriseToggle.checked = false;
      if (proPlusToggle) proPlusToggle.checked = false;
      features.forEach((toggle) => { toggle.checked = false; });
    } else if (changedKey === proPlusKey && proPlusToggle?.checked){
      if (enterpriseToggle) enterpriseToggle.checked = false;
      if (proToggle) proToggle.checked = false;
    } else if (!enterpriseToggle?.checked && !proToggle?.checked && !proPlusToggle?.checked){
      if (anyFeatureEnabled()){
        if (proPlusToggle) proPlusToggle.checked = true;
      } else if (proToggle){
        proToggle.checked = true;
      }
    }

    if (!modeKeys.has(changedKey || "")){
      if (enterpriseToggle?.checked && !allFeaturesEnabled){
        enterpriseToggle.checked = false;
        if (proPlusToggle) proPlusToggle.checked = true;
      } else if (proToggle?.checked && anyFeatureEnabled()){
        proToggle.checked = false;
        if (proPlusToggle) proPlusToggle.checked = true;
      }
    }

    if (enterpriseToggle?.checked){
      features.forEach((toggle) => { toggle.checked = true; });
    }

    const selectedMode = enterpriseToggle?.checked
      ? enterpriseKey
      : proPlusToggle?.checked
        ? proPlusKey
        : proKey;
    if (enterpriseToggle) enterpriseToggle.checked = selectedMode === enterpriseKey;
    if (proPlusToggle) proPlusToggle.checked = selectedMode === proPlusKey;
    if (proToggle) proToggle.checked = selectedMode === proKey;
  }

  function applyCommunicationRules(){
    const chat = addonToggles.find((toggle) => toggle.value === chatKey);
    const announcement = addonToggles.find((toggle) => toggle.value === announcementKey);
    const incident = addonToggles.find((toggle) => toggle.value === incidentKey);
    if (incident?.checked){
      if (chat) chat.checked = true;
      if (announcement) announcement.checked = true;
    }
    if (announcement?.checked && chat){
      chat.checked = true;
    }
    if (!chat?.checked){
      if (announcement) announcement.checked = false;
      if (incident) incident.checked = false;
    }
  }

  function selectedAddons(){
    applySuiteMode();
    applyCommunicationRules();
    const selected = [];
    addonToggles.forEach((toggle) => {
      if (!toggle.checked || !toggle.value || toggle.value === contractKey) return;
      if (toggle.value === billingKey){
        selected.push(billingKey, contractKey);
        return;
      }
      selected.push(addonAliases[toggle.value] || toggle.value);
    });
    return selected;
  }

  function applyDisplayValues(settings){
    const normalized = normalizeDisplaySettings(settings);
    displayToggles.forEach((toggle) => {
      const key = toggle.dataset.ownerDisplay;
      toggle.checked = Boolean(normalized[key]);
    });
    attendanceToggles.forEach((toggle) => {
      const key = toggle.dataset.ownerAttendanceMode;
      toggle.checked = Boolean(normalized.attendanceModes[key]);
    });
    if (companyLabelInput) companyLabelInput.value = normalized.companyLabel;
    if (logoUrlInput) logoUrlInput.value = normalized.logoUrl;
    if (logoPreview) logoPreview.src = normalized.logoUrl || defaultDisplay.logoUrl;
    if (primaryKeySelect) primaryKeySelect.value = normalized.primaryKey;
  }

  function enforceAttendanceModes(source){
    const selfie = attendanceToggles.find((toggle) => toggle.dataset.ownerAttendanceMode === "gps_selfie");
    const gps = attendanceToggles.find((toggle) => toggle.dataset.ownerAttendanceMode === "gps");
    if (source === selfie && selfie?.checked && gps) gps.checked = false;
    if (source === gps && gps?.checked && selfie) selfie.checked = false;
    if (!attendanceToggles.some((toggle) => toggle.checked)){
      if (source && source !== selfie && selfie) selfie.checked = true;
      else if (gps) gps.checked = true;
    }
  }

  function currentDisplaySettings(){
    const settings = {};
    displayToggles.forEach((toggle) => {
      settings[toggle.dataset.ownerDisplay] = Boolean(toggle.checked);
    });
    settings.companyLabel = companyLabelInput?.value || "";
    settings.logoUrl = logoUrlInput?.value || "";
    settings.primaryKey = primaryKeySelect?.value || "both";
    settings.attendanceModes = {};
    attendanceToggles.forEach((toggle) => {
      settings.attendanceModes[toggle.dataset.ownerAttendanceMode] = Boolean(toggle.checked);
    });
    return normalizeDisplaySettings(settings);
  }

  async function loadOwnerState(){
    try {
      updateScopeLabel();
      showStatus(selectedTenantId ? "Memuat pengaturan tenant..." : "Memuat pengaturan global...", "loading");
      const payload = await requestJson(ownerApiUrl("/api/owner/addons"), { method: "GET" });
      applyAddonValues(payload.data?.addons || []);
      applyDisplayValues(payload.data?.display_settings || initial.displaySettings || {});
      if (extraThemesToggle) extraThemesToggle.checked = Boolean(payload.data?.extra_themes_enabled);
      if (premiumFabToggle) premiumFabToggle.checked = payload.data?.employee_v2_premium_fab_enabled !== false;
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateRevisionLabel(payload.data?.settings_revision);
      showStatus("", "");
    } catch (error){
      showStatus(error.message || "Owner Console belum dapat memuat data.", "error");
    }
  }

  saveAddonsButton?.addEventListener("click", async () => {
    setBusy(saveAddonsButton, true);
    showStatus("Menyimpan Tool Builder...", "loading");
    try {
      const payload = await requestJson("/api/owner/addons", {
        method: "POST",
        body: JSON.stringify(ownerRequestBody({ addons: selectedAddons() })),
      });
      applyAddonValues(payload.data?.addons || []);
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateToolBuilderSummary(payload.data?.settings_revision);
      showStatus(selectedTenantId ? "Tool Builder tenant tersimpan." : "Tool Builder tersimpan global.", "success");
    } catch (error){
      showStatus(error.message || "Tool Builder gagal disimpan.", "error");
    } finally {
      setBusy(saveAddonsButton, false);
    }
  });

  saveDisplayButton?.addEventListener("click", async () => {
    enforceAttendanceModes(null);
    setBusy(saveDisplayButton, true);
    showStatus(selectedTenantId ? "Menerapkan pengaturan tenant..." : "Menerapkan pengaturan global...", "loading");
    try {
      const payload = await requestJson("/api/owner/addons", {
        method: "POST",
        body: JSON.stringify(ownerRequestBody({
          display_settings: currentDisplaySettings(),
          extra_themes_enabled: Boolean(extraThemesToggle?.checked),
          employee_v2_premium_fab_enabled: Boolean(premiumFabToggle?.checked),
        })),
      });
      applyDisplayValues(payload.data?.display_settings || {});
      if (extraThemesToggle) extraThemesToggle.checked = Boolean(payload.data?.extra_themes_enabled);
      if (premiumFabToggle) premiumFabToggle.checked = payload.data?.employee_v2_premium_fab_enabled !== false;
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateRevisionLabel(payload.data?.settings_revision);
      showStatus(selectedTenantId ? "Pengaturan tenant diterapkan." : "Pengaturan global diterapkan.", "success");
    } catch (error){
      showStatus(error.message || "Pengaturan global gagal disimpan.", "error");
    } finally {
      setBusy(saveDisplayButton, false);
    }
  });

  uploadLogoButton?.addEventListener("click", async () => {
    const file = logoFileInput?.files?.[0];
    if (!file){
      showStatus("Pilih file logo terlebih dahulu.", "error");
      return;
    }
    const formData = new FormData();
    formData.append("logo", file);
    formData.append("csrf_token", csrfToken);
    if (selectedTenantId) formData.append("tenant_id", selectedTenantId);
    setBusy(uploadLogoButton, true);
    showStatus("Mengunggah logo login...", "loading");
    try {
      const response = await fetch(ownerApiUrl("/api/owner/login-logo"), {
        method: "POST",
        credentials: "same-origin",
        headers: {"X-CSRF-Token": csrfToken},
        body: formData,
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || payload.ok === false){
        throw new Error(payload.message || "Upload logo gagal.");
      }
      applyDisplayValues(payload.data?.display_settings || {});
      if (logoFileInput) logoFileInput.value = "";
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateRevisionLabel(payload.data?.settings_revision);
      showStatus("Logo login berhasil diunggah.", "success");
    } catch (error){
      showStatus(error.message || "Upload logo gagal.", "error");
    } finally {
      setBusy(uploadLogoButton, false);
    }
  });

  addonToggles.forEach((toggle) => {
    toggle.addEventListener("change", () => {
      applySuiteMode(toggle.value);
      applyCommunicationRules();
      updateToolBuilderSummary();
    });
  });
  attendanceToggles.forEach((toggle) => {
    toggle.addEventListener("change", () => enforceAttendanceModes(toggle));
  });
  tenantSelect?.addEventListener("change", () => {
    selectedTenantId = tenantSelect.value || "";
    loadOwnerState();
  });

  if (tenantSelect) tenantSelect.value = selectedTenantId;
  updateScopeLabel();
  applyAddonValues(initial.addons || []);
  applyDisplayValues(initial.displaySettings || {});
  if (extraThemesToggle) extraThemesToggle.checked = Boolean(initial.extraThemesEnabled);
  if (premiumFabToggle) premiumFabToggle.checked = initial.employeeV2PremiumFabEnabled !== false;
  updateToolBuilderSummary(initial.settingsRevision);
  loadOwnerState();
})();
