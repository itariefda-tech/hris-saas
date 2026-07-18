(() => {
  const root = document.querySelector("[data-employee-movement]");
  if (!root) return;

  const apiBase = root.dataset.apiBase || "";
  const historyBase = root.dataset.historyBase || "";
  const rehireApiBase = root.dataset.rehireApiBase || "";
  const rehireFormerLookupUrl = root.dataset.rehireFormerLookupUrl || "";
  const rehireHistoryBase = root.dataset.rehireHistoryBase || "";
  const csrfToken = root.dataset.csrfToken || "";
  const message = root.querySelector("[data-movement-message]");
  const detailPanel = root.querySelector("[data-movement-detail-panel]");
  const modal = root.querySelector("[data-movement-modal]");
  const form = root.querySelector("[data-movement-form]");
  const rehireDetailPanel = root.querySelector("[data-rehire-detail-panel]");
  const rehireModal = root.querySelector("[data-rehire-modal]");
  const rehireForm = root.querySelector("[data-rehire-form]");
  const rehireLookupResults = root.querySelector("[data-rehire-lookup-results]");
  const initialData = (() => {
    try {
      return JSON.parse(document.getElementById("movement-initial-data")?.textContent || "[]");
    } catch (error) {
      return [];
    }
  })();
  const rehireInitialData = (() => {
    try {
      return JSON.parse(document.getElementById("rehire-initial-data")?.textContent || "[]");
    } catch (error) {
      return [];
    }
  })();
  const cache = new Map(initialData.map((item) => [String(item.id), item]));
  const rehireCache = new Map(rehireInitialData.map((item) => [String(item.id), item]));

  const setMessage = (text, type = "") => {
    if (!message) return;
    message.textContent = text || "";
    message.classList.toggle("is-error", type === "error");
    message.classList.toggle("is-success", type === "success");
  };

  const escapeHtml = (value) => String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");

  const title = (value) => String(value || "-").replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
  const badgeClass = (status) => `movement-badge is-${String(status || "").toLowerCase().replace(/_/g, "-")}`;

  const requestJson = async (url, options = {}) => {
    const response = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
        ...(options.headers || {}),
      },
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false) {
      const error = new Error(payload.message || "Request gagal.");
      error.payload = payload;
      throw error;
    }
    return payload.data;
  };

  const renderItems = (items = []) => {
    if (!items.length) return '<div class="muted">Belum ada before/after item.</div>';
    return items.map((item) => `
      <div class="movement-item-card">
        <span>${escapeHtml(title(item.field_name))}</span>
        <strong>${escapeHtml(item.before_display || item.before_value || "-")} -> ${escapeHtml(item.after_display || item.after_value || "-")}</strong>
      </div>
    `).join("");
  };

  const renderIntegrationStatus = (status = {}) => {
    if (!status || !Object.keys(status).length) {
      return '<div class="muted">Integration status akan muncul setelah rehire apply.</div>';
    }
    const cards = [];
    const assignment = status.assignment || {};
    cards.push(`
      <div class="rehire-integration-card ${assignment.status === "pending_manual_setup" ? "is-pending" : "is-ok"}">
        <span>Assignment</span>
        <strong>${escapeHtml(title(assignment.status || "not_requested"))}</strong>
        <div class="muted">${escapeHtml(assignment.message || "")}</div>
        ${assignment.payload_keys?.length ? `<div class="muted">Payload: ${escapeHtml(assignment.payload_keys.join(", "))}</div>` : ""}
      </div>
    `);
    const account = status.account || {};
    cards.push(`
      <div class="rehire-integration-card ${account.status === "pending_policy_review" ? "is-pending" : "is-ok"}">
        <span>Account</span>
        <strong>${escapeHtml(title(account.status || "not_requested"))}</strong>
        <div class="muted">${escapeHtml(account.message || "")}</div>
        ${account.user?.id ? `<div class="muted">User ID ${escapeHtml(account.user.id)} - ${escapeHtml(account.user.role || "-")}</div>` : ""}
      </div>
    `);
    const payroll = status.payroll || {};
    const components = payroll.components || {};
    const componentText = Object.entries(components)
      .map(([key, item]) => `${key}: ${title(item.status || "not_requested")}`)
      .join(" | ");
    cards.push(`
      <div class="rehire-integration-card ${payroll.status === "pending_manual_setup" ? "is-pending" : "is-ok"}">
        <span>Payroll / Benefit / Leave / BPJS / Tax</span>
        <strong>${escapeHtml(title(payroll.status || "not_requested"))}</strong>
        <div class="muted">${escapeHtml(componentText || "No component requested")}</div>
      </div>
    `);
    return `<div class="rehire-integration-list">${cards.join("")}</div>`;
  };

  const actionButtons = (movement) => {
    const status = movement.request_status || "";
    const buttons = [];
    if (status === "DRAFT") {
      buttons.push(`<button class="btn secondary" type="button" data-movement-edit="${movement.id}">Edit Draft</button>`);
      buttons.push(`<button class="btn" type="button" data-movement-action="submit" data-movement-id="${movement.id}">Submit</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-movement-action="cancel" data-movement-id="${movement.id}">Cancel</button>`);
    }
    if (status === "PENDING_APPROVAL") {
      buttons.push(`<button class="btn" type="button" data-movement-action="approve" data-movement-id="${movement.id}">Approve</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-movement-action="reject" data-movement-id="${movement.id}">Reject</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-movement-action="cancel" data-movement-id="${movement.id}">Cancel</button>`);
    }
    if (status === "APPROVED" || status === "SCHEDULED" || status === "FAILED") {
      buttons.push(`<button class="btn" type="button" data-movement-action="apply" data-movement-id="${movement.id}">${status === "FAILED" ? "Retry Apply" : "Apply"}</button>`);
      if (status !== "FAILED") buttons.push(`<button class="btn secondary" type="button" data-movement-action="cancel" data-movement-id="${movement.id}">Cancel</button>`);
    }
    buttons.push(`<button class="btn secondary" type="button" data-movement-history="${movement.employee_id}">History</button>`);
    return buttons.join("");
  };

  const rehireActionButtons = (rehire) => {
    const status = rehire.request_status || "";
    const buttons = [];
    if (status === "DRAFT") {
      buttons.push(`<button class="btn" type="button" data-rehire-action="submit" data-rehire-id="${rehire.id}">Submit</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-rehire-action="cancel" data-rehire-id="${rehire.id}">Cancel</button>`);
    }
    if (status === "PENDING_APPROVAL") {
      buttons.push(`<button class="btn" type="button" data-rehire-action="approve" data-rehire-id="${rehire.id}">Approve</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-rehire-action="reject" data-rehire-id="${rehire.id}">Reject</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-rehire-action="cancel" data-rehire-id="${rehire.id}">Cancel</button>`);
    }
    if (status === "APPROVED" || status === "SCHEDULED" || status === "FAILED") {
      buttons.push(`<button class="btn" type="button" data-rehire-action="apply" data-rehire-id="${rehire.id}">${status === "FAILED" ? "Retry Apply" : "Apply"}</button>`);
      if (status !== "FAILED") buttons.push(`<button class="btn secondary" type="button" data-rehire-action="cancel" data-rehire-id="${rehire.id}">Cancel</button>`);
    }
    buttons.push(`<button class="btn secondary" type="button" data-rehire-history="${rehire.employee_id}">History</button>`);
    return buttons.join("");
  };

  const renderDetail = (movement, history = null) => {
    if (!detailPanel) return;
    const historyHtml = Array.isArray(history)
      ? `<div class="movement-item-list"><strong>Employee Movement History</strong>${history.length ? history.slice(0, 5).map((item) => `<div class="movement-item-card"><span>${escapeHtml(item.movement_number)}</span><strong>${escapeHtml(title(item.movement_type))} - ${escapeHtml(title(item.request_status))}</strong></div>`).join("") : '<div class="muted">Belum ada history.</div>'}</div>`
      : "";
    detailPanel.innerHTML = `
      <div class="movement-detail-header">
        <div>
          <strong>${escapeHtml(movement.movement_number || "-")}</strong>
          <div class="muted">${escapeHtml(movement.employee_name || `Employee ${movement.employee_id}`)}</div>
        </div>
        <span class="${badgeClass(movement.request_status)}">${escapeHtml(title(movement.request_status))}</span>
      </div>
      <div class="movement-detail-grid">
        <div class="movement-detail-field"><span>Type</span><strong>${escapeHtml(title(movement.movement_type))}</strong></div>
        <div class="movement-detail-field"><span>Effective Date</span><strong>${escapeHtml(movement.effective_date || "-")}</strong></div>
        <div class="movement-detail-field"><span>Reason</span><strong>${escapeHtml(movement.reason || "-")}</strong></div>
        <div class="movement-detail-field"><span>Document ID</span><strong>${escapeHtml(movement.supporting_document_id || "-")}</strong></div>
      </div>
      <div class="movement-item-list">
        <strong>Before / After</strong>
        ${renderItems(movement.items || [])}
      </div>
      <div class="movement-action-bar">${actionButtons(movement)}</div>
      ${movement.apply_error ? `<div class="movement-message is-error">${escapeHtml(movement.apply_error)}</div>` : ""}
      ${historyHtml}
    `;
  };

  const renderRehireDetail = (rehire, history = null) => {
    if (!rehireDetailPanel) return;
    const eligibility = rehire.eligibility || {};
    const periods = eligibility.periods || [];
    const periodHtml = periods.length
      ? periods.slice(0, 5).map((period) => `
        <div class="movement-item-card">
          <span>Period ${escapeHtml(period.period_number || "-")} - ${escapeHtml(title(period.status || "-"))}</span>
          <strong>${escapeHtml(period.start_date || "-")} -> ${escapeHtml(period.end_date || "Active")}</strong>
          <div class="muted">${escapeHtml(period.exit_reason || period.entry_type || "-")}</div>
        </div>
      `).join("")
      : '<div class="muted">Previous period belum tersedia.</div>';
    const historyHtml = Array.isArray(history)
      ? `<div class="movement-item-list"><strong>Rehire History</strong>${history.length ? history.slice(0, 5).map((item) => `<div class="movement-item-card"><span>${escapeHtml(item.movement_number)}</span><strong>${escapeHtml(title(item.request_status))} - ${escapeHtml(item.effective_date || "-")}</strong></div>`).join("") : '<div class="muted">Belum ada history rehire.</div>'}</div>`
      : "";
    rehireDetailPanel.innerHTML = `
      <div class="movement-detail-header">
        <div>
          <strong>${escapeHtml(rehire.movement_number || "-")}</strong>
          <div class="muted">${escapeHtml(rehire.employee_name || `Employee ${rehire.employee_id}`)}</div>
        </div>
        <span class="${badgeClass(rehire.request_status)}">${escapeHtml(title(rehire.request_status))}</span>
      </div>
      <div class="movement-detail-grid">
        <div class="movement-detail-field"><span>Rehire Date</span><strong>${escapeHtml(rehire.effective_date || "-")}</strong></div>
        <div class="movement-detail-field"><span>Reason</span><strong>${escapeHtml(rehire.reason || "-")}</strong></div>
        <div class="movement-detail-field"><span>Current Position</span><strong>${escapeHtml(rehire.current_position_name || "-")}</strong></div>
        <div class="movement-detail-field"><span>Current Department</span><strong>${escapeHtml(rehire.current_department_name || "-")}</strong></div>
      </div>
      <div class="movement-item-list">
        <strong>Eligibility & Previous Periods</strong>
        <div class="movement-item-card">
          <span>Eligibility</span>
          <strong>${eligibility.eligible === true ? "Eligible" : eligibility.eligible === false ? "Not Eligible" : "Checked at request detail"}</strong>
          ${eligibility.blockers?.length ? `<div class="muted">${escapeHtml(eligibility.blockers.map((item) => item.message || item.code).join(" | "))}</div>` : ""}
        </div>
        ${periodHtml}
      </div>
      <div class="movement-item-list">
        <strong>Rehire Payload</strong>
        ${renderItems(rehire.items || [])}
      </div>
      <div class="movement-item-list">
        <strong>Integration Status</strong>
        ${renderIntegrationStatus(rehire.integration_status || {})}
      </div>
      <div class="movement-action-bar">${rehireActionButtons(rehire)}</div>
      ${rehire.apply_error ? `<div class="movement-message is-error">${escapeHtml(rehire.apply_error)}</div>` : ""}
      ${historyHtml}
    `;
  };

  const loadDetail = async (id) => {
    setMessage("Loading movement detail...");
    const movement = await requestJson(`${apiBase}/${id}`);
    cache.set(String(id), movement);
    renderDetail(movement);
    setMessage("");
  };

  const loadHistory = async (employeeId) => {
    const movement = Array.from(cache.values()).find((item) => String(item.employee_id) === String(employeeId));
    const history = await requestJson(`${historyBase}/${employeeId}/movements`);
    renderDetail(movement || history[0] || { employee_id: employeeId }, history);
  };

  const loadRehireDetail = async (id) => {
    setMessage("Loading rehire detail...");
    const rehire = await requestJson(`${rehireApiBase}/${id}`);
    rehireCache.set(String(id), rehire);
    renderRehireDetail(rehire);
    setMessage("");
  };

  const loadRehireHistory = async (employeeId) => {
    const rehire = Array.from(rehireCache.values()).find((item) => String(item.employee_id) === String(employeeId));
    const history = await requestJson(`${rehireHistoryBase}/${employeeId}/rehires`);
    renderRehireDetail(rehire || history[0] || { employee_id: employeeId }, history);
  };

  const openModal = (movement = null) => {
    if (!modal || !form) return;
    form.reset();
    form.elements.movement_id.value = movement?.id || "";
    form.elements.employee_id.value = movement?.employee_id || root.dataset.prefillEmployeeId || "";
    form.elements.movement_type.value = movement?.movement_type || "PROMOTION";
    form.elements.effective_date.value = (movement?.effective_date || new Date().toISOString().slice(0, 10)).slice(0, 10);
    form.elements.reason.value = movement?.reason || "";
    form.elements.notes.value = movement?.notes || "";
    form.elements.supporting_document_id.value = movement?.supporting_document_id || "";
    const firstItem = movement?.items?.[0] || {};
    form.elements.field_name.value = firstItem.field_name || "position_name";
    form.elements.after_value.value = firstItem.after_value || "";
    modal.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    form.querySelector("h3, #movement-form-title").textContent = movement ? "Edit Draft Movement" : "Create Movement";
    form.elements.employee_id.focus();
  };

  const closeModal = () => {
    if (!modal) return;
    modal.hidden = true;
    modal.setAttribute("aria-hidden", "true");
  };

  const openRehireModal = () => {
    if (!rehireModal || !rehireForm) return;
    rehireForm.reset();
    rehireForm.elements.employee_id.value = "";
    rehireForm.elements.rehire_date.value = new Date().toISOString().slice(0, 10);
    if (rehireLookupResults) {
      rehireLookupResults.innerHTML = '<div class="muted">Cari former employee untuk memilih profile lama.</div>';
    }
    rehireModal.hidden = false;
    rehireModal.setAttribute("aria-hidden", "false");
    rehireForm.elements.former_query.focus();
  };

  const closeRehireModal = () => {
    if (!rehireModal) return;
    rehireModal.hidden = true;
    rehireModal.setAttribute("aria-hidden", "true");
  };

  const parseKeyValuePayload = (value) => {
    const result = {};
    String(value || "").split(",").map((item) => item.trim()).filter(Boolean).forEach((item) => {
      const [key, ...rest] = item.split("=");
      if (key && rest.length) result[key.trim()] = rest.join("=").trim();
    });
    return result;
  };

  const searchFormerEmployees = async () => {
    if (!rehireForm || !rehireLookupResults) return;
    const query = rehireForm.elements.former_query.value.trim();
    if (query.length < 2) {
      setMessage("Keyword former employee minimal 2 karakter.", "error");
      return;
    }
    setMessage("Searching former employee...");
    const items = await requestJson(`${rehireFormerLookupUrl}?query=${encodeURIComponent(query)}`);
    rehireLookupResults.innerHTML = items.length ? items.map((item) => `
      <div class="rehire-lookup-card">
        <div>
          <strong>${escapeHtml(item.employee_number || item.nik || `Employee ${item.id}`)} - ${escapeHtml(item.name || "-")}</strong>
          <div class="muted">${escapeHtml(item.position_name || "-")} / ${escapeHtml(item.department_name || "-")}</div>
          <div class="muted">${item.eligibility?.eligible ? "Eligible" : "Not eligible"}</div>
        </div>
        <button class="btn secondary" type="button" data-rehire-select-former="${item.id}" ${item.eligibility?.eligible ? "" : "disabled"}>Select</button>
      </div>
    `).join("") : '<div class="muted">Former employee tidak ditemukan.</div>';
    setMessage("");
  };

  const submitForm = async (event) => {
    event.preventDefault();
    if (!form) return;
    const movementId = form.elements.movement_id.value;
    const supportingDocumentId = form.elements.supporting_document_id.value.trim();
    const payload = {
      employee_id: Number(form.elements.employee_id.value),
      movement_type: form.elements.movement_type.value,
      effective_date: form.elements.effective_date.value,
      reason: form.elements.reason.value.trim(),
      notes: form.elements.notes.value.trim(),
      items: [{
        field_name: form.elements.field_name.value,
        after_value: form.elements.after_value.value.trim(),
        after_display: form.elements.after_value.value.trim(),
        value_type: "text",
      }],
    };
    if (supportingDocumentId) payload.supporting_document_id = Number(supportingDocumentId);
    try {
      const data = await requestJson(movementId ? `${apiBase}/${movementId}` : apiBase, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      cache.set(String(data.id), data);
      closeModal();
      renderDetail(data);
      setMessage("Movement draft tersimpan. Refresh halaman untuk memperbarui posisi list.", "success");
    } catch (error) {
      setMessage(error.message, "error");
    }
  };

  const submitRehireForm = async (event) => {
    event.preventDefault();
    if (!rehireForm) return;
    const employeeId = Number(rehireForm.elements.employee_id.value);
    if (!employeeId) {
      setMessage("Pilih former employee dari lookup dulu.", "error");
      return;
    }
    const payrollHooks = String(rehireForm.elements.payroll_hooks.value || "")
      .split(",")
      .map((item) => item.trim().toLowerCase())
      .filter(Boolean);
    const payload = {
      employee_id: employeeId,
      rehire_date: rehireForm.elements.rehire_date.value,
      reason: rehireForm.elements.reason.value.trim(),
      notes: rehireForm.elements.notes.value.trim(),
      employment_type: rehireForm.elements.employment_type.value,
      department_name: rehireForm.elements.department_name.value.trim(),
      position_name: rehireForm.elements.position_name.value.trim(),
      job_level_name: rehireForm.elements.job_level_name.value.trim(),
      contract_number: rehireForm.elements.contract_number.value.trim(),
      contract_end_date: rehireForm.elements.contract_end_date.value,
      supporting_document_id: rehireForm.elements.supporting_document_id.value ? Number(rehireForm.elements.supporting_document_id.value) : "",
      assignment_payload: parseKeyValuePayload(rehireForm.elements.assignment_payload.value),
      reactivate_account: rehireForm.elements.reactivate_account.value === "1",
    };
    payrollHooks.forEach((key) => {
      if (["payroll", "benefit", "leave", "bpjs", "tax"].includes(key)) {
        payload[`${key}_payload`] = { requested_from_ui: true };
      }
    });
    Object.keys(payload).forEach((key) => {
      if (payload[key] === "" || (typeof payload[key] === "object" && payload[key] && !Object.keys(payload[key]).length)) delete payload[key];
    });
    try {
      const data = await requestJson(rehireApiBase, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      rehireCache.set(String(data.id), data);
      closeRehireModal();
      renderRehireDetail(data);
      setMessage("Rehire draft tersimpan. Refresh halaman untuk memperbarui posisi list.", "success");
    } catch (error) {
      setMessage(error.message, "error");
    }
  };

  const runAction = async (action, id) => {
    let body = {};
    if (action === "reject" || action === "cancel") {
      const reason = prompt(action === "reject" ? "Alasan reject" : "Alasan cancel");
      if (!reason) return;
      body = { reason };
    } else if (!confirm(`Process movement ${action}?`)) {
      return;
    }
    try {
      setMessage(`Processing ${action}...`);
      const data = await requestJson(`${apiBase}/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      cache.set(String(data.id), data);
      renderDetail(data);
      setMessage(`Movement ${action} berhasil.`, "success");
    } catch (error) {
      setMessage(error.message, "error");
    }
  };

  const runRehireAction = async (action, id) => {
    let body = {};
    if (action === "reject" || action === "cancel") {
      const reason = prompt(action === "reject" ? "Alasan reject rehire" : "Alasan cancel rehire");
      if (!reason) return;
      body = { reason };
    } else if (!confirm(`Process rehire ${action}?`)) {
      return;
    }
    try {
      setMessage(`Processing rehire ${action}...`);
      const data = await requestJson(`${rehireApiBase}/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      rehireCache.set(String(data.id), data);
      renderRehireDetail(data);
      setMessage(`Rehire ${action} berhasil.`, "success");
    } catch (error) {
      setMessage(error.message, "error");
    }
  };

  root.addEventListener("click", (event) => {
    const detailButton = event.target.closest("[data-movement-open-detail]");
    if (detailButton) {
      loadDetail(detailButton.dataset.movementOpenDetail).catch((error) => setMessage(error.message, "error"));
      return;
    }
    if (event.target.closest("[data-movement-open-create]")) {
      openModal();
      return;
    }
    if (event.target.closest("[data-rehire-open-create]")) {
      openRehireModal();
      return;
    }
    if (event.target.closest("[data-rehire-search-former]")) {
      searchFormerEmployees().catch((error) => setMessage(error.message, "error"));
      return;
    }
    const selectFormerButton = event.target.closest("[data-rehire-select-former]");
    if (selectFormerButton && rehireForm) {
      rehireForm.elements.employee_id.value = selectFormerButton.dataset.rehireSelectFormer;
      setMessage(`Former employee ${selectFormerButton.dataset.rehireSelectFormer} dipilih.`, "success");
      return;
    }
    const rehireDetailButton = event.target.closest("[data-rehire-open-detail]");
    if (rehireDetailButton) {
      loadRehireDetail(rehireDetailButton.dataset.rehireOpenDetail).catch((error) => setMessage(error.message, "error"));
      return;
    }
    const rehireActionButton = event.target.closest("[data-rehire-action]");
    if (rehireActionButton) {
      runRehireAction(rehireActionButton.dataset.rehireAction, rehireActionButton.dataset.rehireId);
      return;
    }
    const rehireHistoryButton = event.target.closest("[data-rehire-history]");
    if (rehireHistoryButton) {
      loadRehireHistory(rehireHistoryButton.dataset.rehireHistory).catch((error) => setMessage(error.message, "error"));
      return;
    }
    const editButton = event.target.closest("[data-movement-edit]");
    if (editButton) {
      const movement = cache.get(String(editButton.dataset.movementEdit));
      openModal(movement);
      return;
    }
    const actionButton = event.target.closest("[data-movement-action]");
    if (actionButton) {
      runAction(actionButton.dataset.movementAction, actionButton.dataset.movementId);
      return;
    }
    const historyButton = event.target.closest("[data-movement-history]");
    if (historyButton) {
      loadHistory(historyButton.dataset.movementHistory).catch((error) => setMessage(error.message, "error"));
    }
  });

  form?.addEventListener("submit", submitForm);
  rehireForm?.addEventListener("submit", submitRehireForm);
  root.querySelectorAll("[data-movement-close]").forEach((button) => button.addEventListener("click", closeModal));
  root.querySelectorAll("[data-rehire-close]").forEach((button) => button.addEventListener("click", closeRehireModal));
  modal?.addEventListener("click", (event) => {
    if (event.target === modal) closeModal();
  });
  rehireModal?.addEventListener("click", (event) => {
    if (event.target === rehireModal) closeRehireModal();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeModal();
      closeRehireModal();
    }
  });

  if (root.dataset.prefillEmployeeId) openModal();
})();
