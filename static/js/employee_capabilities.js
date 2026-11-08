(function () {
  "use strict";

  var root = document.querySelector("[data-employee-capability-page]");
  if (!root) return;

  var scopeInput = root.querySelector("[data-capability-scope]");
  var targetInput = root.querySelector("[data-capability-target]");
  var targetRadios = Array.prototype.slice.call(root.querySelectorAll("[data-capability-target-radio]"));
  var modeDisplay = root.querySelector("[data-capability-mode-display]");
  var siteInput = root.querySelector("[data-capability-site]");
  var positionInput = root.querySelector("[data-capability-position]");
  var employeeInput = root.querySelector("[data-capability-employee]");
  var effectiveFromInput = root.querySelector("[data-capability-effective-from]");
  var effectiveToInput = root.querySelector("[data-capability-effective-to]");
  var loadButton = root.querySelector("[data-capability-load]");
  var saveButton = root.querySelector("[data-capability-save]");
  var loadState = root.querySelector("[data-capability-status-state], [data-capability-load-state]");
  var revisionBadge = root.querySelector("[data-capability-revision]");
  var saveSummary = root.querySelector("[data-capability-save-summary]");
  var historyBody = root.querySelector("[data-capability-history]");
  var historyCount = root.querySelector("[data-capability-history-count]");
  var toggles = Array.prototype.slice.call(root.querySelectorAll("[data-capability-toggle]"));
  var leaveChildKeys = ["leave.annual", "leave.sick", "leave.permission", "leave.special", "leave.unpaid"];
  var state = { settingId: null, revision: null, loaded: false, baseline: {}, decisions: {} };

  function setMessage(message, kind) {
    if (!loadState) return;
    if (!message) {
      loadState.textContent = "";
      loadState.hidden = true;
      loadState.classList.remove("is-error", "is-success", "is-warning");
      return;
    }
    loadState.textContent = message;
    loadState.hidden = false;
    loadState.classList.toggle("is-error", kind === "error");
    loadState.classList.toggle("is-warning", kind === "warning");
    loadState.classList.toggle("is-success", kind === "success");
  }

  function selectedNumber(input) {
    var value = input && String(input.value || "").trim();
    return value && /^\d+$/.test(value) ? Number(value) : null;
  }

  function selectedSiteId() {
    return selectedNumber(siteInput) || selectedNumber({ value: root.dataset.projectSiteId });
  }

  function currentTarget() {
    var checkedRadio = root.querySelector("[data-capability-target-radio]:checked");
    if (checkedRadio) return checkedRadio.value;
    return targetInput ? targetInput.value : "CONTEXT";
  }

  function optionMatches(option, attribute, expected) {
    if (!expected) return true;
    return Number(option.getAttribute(attribute) || 0) === Number(expected);
  }

  function filterOptions(select, predicate) {
    if (!select) return;
    Array.prototype.forEach.call(select.options, function (option, index) {
      if (index === 0) return;
      var visible = predicate(option);
      option.hidden = !visible;
      option.disabled = !visible;
      if (!visible && option.selected) select.value = "";
    });
  }

  function syncScopeFields(autoLoad) {
    var target = currentTarget();
    var siteId = selectedSiteId();
    var positionRow = root.querySelector("[data-capability-position-row]");
    var employeeRow = root.querySelector("[data-capability-employee-row]");

    if (targetInput) targetInput.value = target;

    scopeInput.value = target === "POSITION"
      ? "POSITION"
      : target === "EMPLOYEE"
        ? "EMPLOYEE"
        : siteId
          ? "SITE"
          : "TENANT";

    if (modeDisplay) {
      if (target === "POSITION") {
        modeDisplay.textContent = "Jabatan Level";
      } else if (target === "EMPLOYEE") {
        modeDisplay.textContent = "Employee Level";
      } else {
        modeDisplay.textContent = siteId ? "Project Level" : "Tenant Level";
      }
    }

    if (positionRow) positionRow.hidden = target !== "POSITION";
    if (employeeRow) employeeRow.hidden = target !== "EMPLOYEE";
    if (positionInput) positionInput.disabled = target !== "POSITION";
    if (employeeInput) {
      employeeInput.disabled = target !== "EMPLOYEE";
      filterOptions(employeeInput, function (option) {
        return optionMatches(option, "data-site-id", siteId);
      });
    }
    invalidateLoadedState();

    if (autoLoad !== false) {
      if (target === "POSITION") {
        if (selectedNumber(positionInput)) {
          loadCapabilities();
        } else {
          setMessage("", "");
        }
      } else if (target === "EMPLOYEE") {
        if (selectedNumber(employeeInput)) {
          loadCapabilities();
        } else {
          setMessage("", "");
        }
      } else {
        loadCapabilities();
      }
    }
  }

  function validateContext() {
    var scope = scopeInput.value;
    if (scope === "POSITION" && !selectedNumber(positionInput)) return "Pilih Jabatan terlebih dahulu.";
    if (scope === "EMPLOYEE" && !selectedNumber(employeeInput)) return "Pilih Employee terlebih dahulu.";
    if (!effectiveFromInput || !effectiveFromInput.value) return "Tanggal berlaku mulai wajib diisi.";
    if (effectiveToInput && effectiveToInput.value && effectiveToInput.value < effectiveFromInput.value) {
      return "Tanggal selesai tidak boleh sebelum tanggal mulai.";
    }
    return "";
  }

  function contextPayload() {
    var scope = scopeInput.value;
    var projectSiteId = selectedNumber({ value: root.dataset.projectSiteId });
    var payload = {
      scope_type: scope,
      tenant_id: selectedNumber({ value: root.dataset.tenantId }),
      project_site_id: projectSiteId,
      client_id: null,
      site_id: selectedSiteId(),
      position_id: selectedNumber(positionInput),
      employee_id: selectedNumber(employeeInput)
    };
    if (scope === "TENANT") payload.site_id = payload.position_id = payload.employee_id = null;
    if (scope === "SITE") payload.position_id = payload.employee_id = null;
    if (scope === "POSITION") payload.site_id = payload.employee_id = null;
    if (scope === "EMPLOYEE") payload.position_id = null;
    return payload;
  }

  function apiError(payload, fallback) {
    return payload && payload.message ? payload.message : fallback;
  }

  function updateCard(toggle, decision) {
    var card = toggle.closest("[data-capability-card]");
    var status = card.querySelector("[data-capability-status]");
    var tierGated = card.dataset.commercialMode === "TIER_GATED";
    var requested = decision && typeof decision.requested_enabled === "boolean"
      ? decision.requested_enabled
      : Boolean(decision && decision.enabled);
    toggle.checked = requested;
    card.classList.toggle("is-enabled", requested);
    card.classList.toggle("is-tier-blocked", Boolean(decision && decision.reason === "tier_not_entitled"));
    if (!decision) {
      status.textContent = "Default";
    } else if (decision.reason === "tier_not_entitled") {
      status.textContent = "Diminta ON · paket OFF";
    } else if (tierGated && decision.requested_enabled && typeof decision.reason === "undefined") {
      status.textContent = "Diminta ON · cek paket";
    } else {
      status.textContent = decision.enabled ? "Effective ON" : "Effective OFF";
    }
  }

  function syncLeaveRequestDependents() {
    var parent = root.querySelector('[data-capability-toggle][data-capability-key="leave.request"]');
    var leaveRequestEnabled = !parent || Boolean(parent.checked);
    leaveChildKeys.forEach(function (key) {
      var toggle = root.querySelector('[data-capability-toggle][data-capability-key="' + key + '"]');
      if (!toggle) return;
      var card = toggle.closest("[data-capability-card]");
      var status = card.querySelector("[data-capability-status]");
      toggle.disabled = !leaveRequestEnabled;
      card.classList.toggle("is-disabled", !leaveRequestEnabled);
      card.setAttribute("aria-disabled", leaveRequestEnabled ? "false" : "true");
      if (!leaveRequestEnabled) {
        status.textContent = "Nonaktif oleh Leave Request";
      } else {
        status.textContent = toggle.checked ? "Effective ON" : "Effective OFF";
      }
    });
  }

  function collectValues() {
    var values = {};
    toggles.forEach(function (toggle) { values[toggle.dataset.capabilityKey] = Boolean(toggle.checked); });
    return values;
  }

  function updateDirtyState() {
    if (!state.loaded) {
      saveButton.disabled = true;
      saveSummary.textContent = "Pilih scope untuk memuat capability.";
      return;
    }
    var current = collectValues();
    var changed = Object.keys(current).filter(function (key) { return current[key] !== state.baseline[key]; });
    saveButton.disabled = changed.length === 0;
    saveSummary.textContent = changed.length ? changed.length + " capability berubah." : "Belum ada perubahan.";
  }

  function invalidateLoadedState() {
    state.loaded = false;
    state.settingId = null;
    state.revision = null;
    state.decisions = {};
    if (revisionBadge) {
      revisionBadge.textContent = "";
      revisionBadge.hidden = true;
    }
    if (historyBody) historyBody.innerHTML = '<tr><td colspan="4" class="muted">Memuat data capability...</td></tr>';
    if (historyCount) historyCount.textContent = "Belum dimuat";
    updateDirtyState();
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function historyStatusLabel(status) {
    return {
      effective: "Sedang berlaku",
      scheduled: "Terjadwal",
      superseded: "Digantikan",
      expired: "Berakhir",
      inactive: "Nonaktif",
      archived: "Diarsipkan"
    }[status] || "Tidak diketahui";
  }

  function renderHistory(items) {
    if (!historyBody) return;
    var rows = Array.isArray(items) ? items : [];
    if (historyCount) historyCount.textContent = rows.length + " perubahan";
    if (!rows.length) {
      historyBody.innerHTML = '<tr><td colspan="4" class="muted">Belum ada perubahan tersimpan pada scope ini.</td></tr>';
      return;
    }
    historyBody.innerHTML = rows.map(function (item) {
      var status = String(item.status || "").toLowerCase();
      var period = escapeHtml(item.effective_from || "-") + " s.d. " + escapeHtml(item.effective_to || "tanpa batas");
      var saved = escapeHtml(item.saved_at || "-");
      var summary = "Revision " + escapeHtml(item.revision || 1) + " · " +
        escapeHtml(item.enabled_count || 0) + "/" + escapeHtml(item.capability_count || 0) + " ON";
      return "<tr><td>" + saved + "</td><td>" + period + "</td><td><span class=\"capability-history-status is-" +
        escapeHtml(status) + "\">" + escapeHtml(historyStatusLabel(status)) + "</span></td><td>" + summary + "</td></tr>";
    }).join("");
  }

  async function loadHistory() {
    if (!historyBody || !root.dataset.historyUrl) return;
    var payload = contextPayload();
    var params = new URLSearchParams();
    Object.keys(payload).forEach(function (key) {
      if (payload[key] !== null) params.set(key, payload[key]);
    });
    try {
      var response = await fetch(root.dataset.historyUrl + "?" + params.toString(), {
        headers: { "Accept": "application/json" }, credentials: "same-origin"
      });
      var body = await response.json();
      if (!response.ok || !body.ok) throw new Error(apiError(body, "Log perubahan gagal dimuat."));
      renderHistory(body.data && body.data.items);
    } catch (error) {
      historyBody.innerHTML = '<tr><td colspan="4" class="muted">Log perubahan belum dapat dimuat.</td></tr>';
      if (historyCount) historyCount.textContent = "Tidak tersedia";
    }
  }

  function resolveEditableSetting(capabilities) {
    var settingIds = {};
    var revisions = {};
    Object.keys(capabilities || {}).forEach(function (key) {
      var decision = capabilities[key] || {};
      if (decision.setting_id && decision.scope_type === scopeInput.value && !decision.setting_source_type) {
        settingIds[decision.setting_id] = true;
        revisions[decision.revision] = true;
      }
    });
    var ids = Object.keys(settingIds);
    var revisionsList = Object.keys(revisions);
    return ids.length === 1 && revisionsList.length === 1
      ? { id: Number(ids[0]), revision: Number(revisionsList[0]) }
      : { id: null, revision: null };
  }

  async function loadCapabilities() {
    var invalid = validateContext();
    if (invalid) {
      setMessage(invalid, "error");
      return;
    }
    if (loadButton) loadButton.disabled = true;
    setMessage("Memuat keputusan effective...", "");
    try {
      var payload = contextPayload();
      var params = new URLSearchParams();
      Object.keys(payload).forEach(function (key) {
        if (payload[key] !== null) params.set(key, payload[key]);
      });
      params.set("date", effectiveFromInput.value);
      var response = await fetch(root.dataset.effectiveUrl + "?" + params.toString(), {
        headers: { "Accept": "application/json" },
        credentials: "same-origin"
      });
      var body = await response.json();
      if (!response.ok || !body.ok) throw new Error(apiError(body, "Status capability gagal dimuat."));
      var capabilities = body.data.capabilities || {};
      toggles.forEach(function (toggle) { updateCard(toggle, capabilities[toggle.dataset.capabilityKey]); });
      state.decisions = capabilities;
      syncLeaveRequestDependents();
      var editable = resolveEditableSetting(capabilities);
      state.settingId = editable.id;
      state.revision = editable.revision;
      state.loaded = true;
      state.baseline = collectValues();
      if (revisionBadge) {
        if (state.revision) {
          revisionBadge.textContent = "Revision " + state.revision;
          revisionBadge.hidden = false;
        } else {
          revisionBadge.textContent = "";
          revisionBadge.hidden = true;
        }
      }
      await loadHistory();
      if (body.data.mismatch_count) {
        setMessage(body.data.mismatch_count + " perbedaan terhadap regulasi legacy terdeteksi.", "warning");
      } else {
        setMessage("", "");
      }
      updateDirtyState();
    } catch (error) {
      invalidateLoadedState();
      setMessage(error.message || "Status capability gagal dimuat.", "error");
    } finally {
      if (loadButton) loadButton.disabled = false;
    }
  }

  async function saveCapabilities() {
    var invalid = validateContext();
    if (invalid) {
      setMessage(invalid, "error");
      return;
    }
    if (!state.loaded) {
      setMessage("Pilih scope sebelum menyimpan.", "error");
      return;
    }
    var payload = contextPayload();
    payload.effective_from = effectiveFromInput.value;
    payload.effective_to = effectiveToInput ? (effectiveToInput.value || null) : null;
    payload.status = "active";
    payload.capabilities = collectValues();
    if (state.settingId) {
      payload.setting_id = state.settingId;
      payload.expected_revision = state.revision;
    }
    saveButton.disabled = true;
    setMessage("Menyimpan capability...", "");
    try {
      var response = await fetch(root.dataset.saveUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Accept": "application/json",
          "Content-Type": "application/json",
          "X-CSRF-Token": root.dataset.csrfToken || ""
        },
        body: JSON.stringify(payload)
      });
      var body = await response.json();
      if (!response.ok || !body.ok) throw new Error(apiError(body, "Capability gagal disimpan."));
      await loadCapabilities();
      setMessage("Pengaturan Employee Capability berhasil disimpan.", "success");
      updateDirtyState();
    } catch (error) {
      if (String(error.message || "").toLowerCase().indexOf("berubah") !== -1) invalidateLoadedState();
      setMessage(error.message || "Capability gagal disimpan.", "error");
      updateDirtyState();
    }
  }

  targetRadios.forEach(function (radio) {
    radio.addEventListener("change", function () {
      if (radio.checked) {
        if (targetInput) targetInput.value = radio.value;
        syncScopeFields(true);
      }
    });
  });

  if (targetInput) {
    targetInput.addEventListener("change", function () {
      targetRadios.forEach(function (r) {
        r.checked = (r.value === targetInput.value);
      });
      syncScopeFields(true);
    });
  }

  if (siteInput) siteInput.addEventListener("change", function () {
    syncScopeFields(true);
  });

  if (positionInput) {
    positionInput.addEventListener("change", function () {
      invalidateLoadedState();
      if (positionInput.value) loadCapabilities();
    });
  }

  if (employeeInput) {
    employeeInput.addEventListener("change", function () {
      invalidateLoadedState();
      if (employeeInput.value) loadCapabilities();
    });
  }

  if (effectiveFromInput) {
    effectiveFromInput.addEventListener("change", function () {
      invalidateLoadedState();
      if (effectiveFromInput.value) loadCapabilities();
    });
  }

  if (effectiveToInput) {
    effectiveToInput.addEventListener("change", updateDirtyState);
  }

  toggles.forEach(function (toggle) {
    toggle.addEventListener("change", function () {
      updateCard(toggle, { enabled: toggle.checked, requested_enabled: toggle.checked });
      if (toggle.dataset.capabilityKey === "leave.request") syncLeaveRequestDependents();
      updateDirtyState();
    });
  });

  if (loadButton) {
    loadButton.addEventListener("click", loadCapabilities);
  }
  saveButton.addEventListener("click", saveCapabilities);

  syncScopeFields(false);
  syncLeaveRequestDependents();
  loadCapabilities();
}());
