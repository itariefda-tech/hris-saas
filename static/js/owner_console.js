(function(){
  const initial = window.__OWNER_CONSOLE_INITIAL__ || {};
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const addonToggles = Array.from(document.querySelectorAll("[data-owner-addon]"));
  const independentFeatureToggles = Array.from(document.querySelectorAll("[data-owner-independent-feature]"));
  const independentFeatureCards = Array.from(document.querySelectorAll("[data-owner-independent-card]"));
  const statusBox = document.querySelector("[data-owner-console-status]");
  const saveAddonsButton = document.querySelector("[data-owner-save-addons]");
  const saveIndependentFeaturesButton = document.querySelector("[data-owner-save-independent-features]");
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
  const tenantMap = new Map((initial.tenants || []).map((tenant) => [String(tenant.id), tenant]));
  const fallbackTenant = (initial.tenants || []).find((tenant) => tenant.is_default_fallback) || (initial.tenants || [])[0] || null;
  let selectedTenantId = initial.tenantId || (fallbackTenant?.id ? String(fallbackTenant.id) : "");
  let currentToolContext = {};
  let currentIndependentFeatureStates = initial.independentFeatureStates || {};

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
      scopeLabel.textContent = "Tidak ada akun bisnis fallback";
      return;
    }
    const tenant = tenantMap.get(String(selectedTenantId));
    if (tenant?.is_default_fallback){
      scopeLabel.textContent = `Fallback: ${tenant.name}`;
      return;
    }
    scopeLabel.textContent = tenant?.name ? `Akun Bisnis: ${tenant.name}` : `Akun Bisnis #${selectedTenantId}`;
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
    if (addonToggles.find((toggle) => toggle.value === proPlusKey)?.checked) return "Pro Plus Bundle";
    return "HRIS Pro";
  }

  function updateToolStatus(card, enabled){
    const statusNode = card.querySelector("[data-owner-tool-status]");
    if (!statusNode) return;
    const statusOverride = card.dataset.ownerToolStatusOverride || "";
    const type = card.dataset.ownerToolType || "addon";
    const defaultStatus = card.dataset.ownerToolStatusDefault || "Optional add-on";
    let nextStatus = statusOverride || defaultStatus;
    let nextClass = "";
    if (statusOverride){
      nextClass = "is-disabled";
    } else if (enabled && type === "bundle"){
      nextStatus = "Enabled by bundle";
      nextClass = "is-bundle";
    } else if (enabled && type === "package"){
      nextStatus = "Included by package";
    } else if (enabled){
      nextStatus = "Manual override active";
      nextClass = "is-manual";
    } else if (type === "enterprise_addon"){
      nextStatus = "Enterprise only";
      nextClass = "is-enterprise";
    }
    statusNode.textContent = nextStatus;
    statusNode.classList.toggle("is-manual", nextClass === "is-manual");
    statusNode.classList.toggle("is-enterprise", nextClass === "is-enterprise");
    statusNode.classList.toggle("is-bundle", nextClass === "is-bundle");
    statusNode.classList.toggle("is-disabled", nextClass === "is-disabled");
  }

  function applyToolContext(context){
    currentToolContext = context?.tools || {};
    toolCards.forEach((card) => {
      const input = card.querySelector("[data-owner-addon]");
      const tool = input?.value ? currentToolContext[input.value] : null;
      const disabled = Boolean(tool?.disabled);
      card.classList.toggle("is-disabled", disabled);
      card.dataset.ownerToolStatusOverride = disabled ? (tool.status_label || "") : "";
      if (input) input.disabled = disabled;
      if (tool?.message) card.title = tool.message;
      else card.removeAttribute("title");
    });
    updateToolBuilderSummary();
  }

  function updateToolBuilderSummary(revision){
    const features = featureToggles();
    const activeFeatureCount = features.filter((toggle) => toggle.checked).length
      + independentFeatureToggles.filter((toggle) => toggle.checked).length;
    const totalFeatureCount = features.length + independentFeatureToggles.length;
    const chat = addonToggles.find((toggle) => toggle.value === chatKey)?.checked;
    const announcement = addonToggles.find((toggle) => toggle.value === announcementKey)?.checked;
    const incident = addonToggles.find((toggle) => toggle.value === incidentKey)?.checked;
    toolCards.forEach((card) => {
      const input = card.querySelector("[data-owner-addon]");
      const enabled = Boolean(input?.checked);
      card.classList.toggle("is-enabled", enabled);
      updateToolStatus(card, enabled);
    });
    if (suiteLabel) suiteLabel.textContent = currentSuiteLabel();
    independentFeatureCards.forEach((card) => {
      const input = card.querySelector("[data-owner-independent-feature]");
      card.classList.toggle("is-enabled", Boolean(input?.checked));
    });
    if (toolCount) toolCount.textContent = `${activeFeatureCount}/${totalFeatureCount}`;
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

  function applyIndependentFeatureValues(features, featureStates){
    const values = features && typeof features === "object" ? features : {};
    currentIndependentFeatureStates = featureStates && typeof featureStates === "object"
      ? featureStates
      : {};
    independentFeatureToggles.forEach((toggle) => {
      toggle.checked = Boolean(values[toggle.value]);
    });
    independentFeatureCards.forEach((card) => {
      const toggle = card.querySelector("[data-owner-independent-feature]");
      const status = card.querySelector("[data-owner-independent-status]");
      if (!status || !toggle) return;
      const featureState = currentIndependentFeatureStates[toggle.value] || {};
      if (toggle.checked && featureState.global_enabled){
        status.textContent = "Aktif";
      } else if (toggle.checked){
        status.textContent = "Akun bisnis aktif, global switch nonaktif";
      } else {
        status.textContent = "Nonaktif";
      }
    });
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
      if (toggle.disabled) return;
      if (toggle.value === billingKey){
        selected.push(billingKey, contractKey);
        return;
      }
      selected.push(addonAliases[toggle.value] || toggle.value);
    });
    return selected;
  }

  function selectedIndependentFeatures(){
    return Object.fromEntries(
      independentFeatureToggles.map((toggle) => [toggle.value, Boolean(toggle.checked)])
    );
  }

  async function loadOwnerState(){
    try {
      updateScopeLabel();
      showStatus("Memuat pengaturan akun bisnis...", "loading");
      const payload = await requestJson(ownerApiUrl("/api/owner/addons"), { method: "GET" });
      applyAddonValues(payload.data?.addons || []);
      applyToolContext(payload.data?.tool_builder_context);
      applyIndependentFeatureValues(
        payload.data?.independent_features || {},
        payload.data?.independent_feature_states || {}
      );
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
      applyToolContext(payload.data?.tool_builder_context);
      applyIndependentFeatureValues(
        payload.data?.independent_features || {},
        payload.data?.independent_feature_states || {}
      );
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateToolBuilderSummary(payload.data?.settings_revision);
      showStatus("Tool Builder akun bisnis tersimpan.", "success");
    } catch (error){
      showStatus(error.message || "Tool Builder gagal disimpan.", "error");
    } finally {
      setBusy(saveAddonsButton, false);
    }
  });

  saveIndependentFeaturesButton?.addEventListener("click", async () => {
    setBusy(saveIndependentFeaturesButton, true);
    showStatus("Menyimpan fitur independen akun bisnis...", "loading");
    try {
      const payload = await requestJson("/api/owner/addons", {
        method: "POST",
        body: JSON.stringify(ownerRequestBody({
          independent_features: selectedIndependentFeatures(),
        })),
      });
      applyIndependentFeatureValues(
        payload.data?.independent_features || {},
        payload.data?.independent_feature_states || {}
      );
      if (payload.data?.settings_revision && window.GMISettingsSync){
        window.GMISettingsSync.setRevision(payload.data.settings_revision);
      }
      updateToolBuilderSummary(payload.data?.settings_revision);
      showStatus("Fitur independen akun bisnis tersimpan.", "success");
    } catch (error){
      showStatus(error.message || "Fitur independen gagal disimpan.", "error");
    } finally {
      setBusy(saveIndependentFeaturesButton, false);
    }
  });

  addonToggles.forEach((toggle) => {
    toggle.addEventListener("change", () => {
      applySuiteMode(toggle.value);
      applyCommunicationRules();
      updateToolBuilderSummary();
    });
  });
  independentFeatureToggles.forEach((toggle) => {
    toggle.addEventListener("change", () => {
      applyIndependentFeatureValues(selectedIndependentFeatures(), currentIndependentFeatureStates);
    });
  });
  tenantSelect?.addEventListener("change", () => {
    selectedTenantId = tenantSelect.value || "";
    loadOwnerState();
  });

  if (tenantSelect) tenantSelect.value = selectedTenantId;
  updateScopeLabel();
  applyAddonValues(initial.addons || []);
  applyIndependentFeatureValues(
    initial.independentFeatures || {},
    initial.independentFeatureStates || {}
  );
  updateToolBuilderSummary(initial.settingsRevision);
  loadOwnerState();
})();
