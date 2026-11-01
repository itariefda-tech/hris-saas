(() => {
  const root = document.querySelector("[data-employee-movement]");
  if (!root) return;
  // BrowserSync can evaluate a page script again without replacing the current
  // DOM. Keep exactly one controller/listener set for this shell.
  if (root.dataset.movementUiInitialized === "true") return;
  root.dataset.movementUiInitialized = "true";

  const apiBase = root.dataset.apiBase || "";
  const historyBase = root.dataset.historyBase || "";
  const rehireApiBase = root.dataset.rehireApiBase || "";
  const rehireFormerLookupUrl = root.dataset.rehireFormerLookupUrl || "";
  const rehireHistoryBase = root.dataset.rehireHistoryBase || "";
  const csrfToken = root.dataset.csrfToken || "";
  const message = root.querySelector("[data-movement-message]");
  const movementListBody = root.querySelector("[data-movement-list-body]");
  const movementTotalLabel = root.querySelector("[data-movement-total]");
  const detailPanel = root.querySelector("[data-movement-detail-panel]");
  const movementParentBinder = root.querySelector("[data-movement-parent-binder]");
  const movementParentTabs = Array.from(root.querySelectorAll("[data-movement-parent-tab]"));
  const movementParentPanels = Array.from(root.querySelectorAll("[data-movement-parent-panel]"));
  const movementFormPanel = root.querySelector("[data-movement-form-panel]");
  const form = movementFormPanel?.querySelector("[data-movement-form]") || null;
  const modalMessage = movementFormPanel?.querySelector("[data-movement-modal-message]") || null;
  const movementSubmitButton = movementFormPanel?.querySelector("[data-movement-submit]") || null;
  const resignationForm = root.querySelector("[data-resignation-form]");
  const resignationUrlTemplate = root.dataset.resignationUrlTemplate || "";
  const resignationInfoModal = root.querySelector("[data-resignation-info-modal]");
  const resignationInfoTrigger = root.querySelector("[data-resignation-info-trigger]");
  const rehireDetailPanel = root.querySelector("[data-rehire-detail-panel]");
  const rehireModal = root.querySelector("[data-rehire-modal]");
  const rehireForm = root.querySelector("[data-rehire-form]");
  const rehireModalMessage = root.querySelector("[data-rehire-modal-message]");
  const rehireLookupResults = root.querySelector("[data-rehire-lookup-results]");
  const rehireListBody = root.querySelector("[data-rehire-list-body]");
  const rehireTotalLabel = root.querySelector("[data-rehire-total]");
  const actionModal = root.querySelector("[data-workflow-action-modal]");
  const actionForm = root.querySelector("[data-workflow-action-form]");
  const actionTitle = root.querySelector("[data-workflow-action-title]");
  const actionDescription = root.querySelector("[data-workflow-action-description]");
  const actionReasonRow = root.querySelector("[data-workflow-action-reason]");
  const actionError = root.querySelector("[data-workflow-action-error]");
  const actionSubmitButton = root.querySelector("[data-workflow-action-submit]");
  const inFlightActions = new Set();
  let pendingWorkflowAction = null;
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
  const movementMasterData = (() => {
    try {
      return JSON.parse(document.getElementById("movement-master-data")?.textContent || "{}");
    } catch (error) {
      return {};
    }
  })();
  const capabilities = (() => {
    try {
      return JSON.parse(document.getElementById("movement-capabilities")?.textContent || "{}");
    } catch (error) {
      return {};
    }
  })();
  const cache = new Map(initialData.map((item) => [String(item.id), item]));
  const rehireCache = new Map(rehireInitialData.map((item) => [String(item.id), item]));

  const activateMovementParentTab = (key, { focus = false, updateUrl = true } = {}) => {
    if (!["create", "list", "reprimand", "resign", "rehire"].includes(key)) return;
    movementParentTabs.forEach((tab) => {
      const active = tab.dataset.movementParentTab === key;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
      tab.tabIndex = active ? 0 : -1;
      if (active && focus) tab.focus();
    });
    movementParentPanels.forEach((panel) => {
      panel.hidden = panel.dataset.movementParentPanel !== key;
    });
    if (movementParentBinder) movementParentBinder.dataset.activeTab = key;
    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("movement_section", key);
      window.history.replaceState({}, "", `${url.pathname}${url.search}${url.hash}`);
    }
  };

  const setMessage = (text, type = "") => {
    if (!message) return;
    message.textContent = text || "";
    message.classList.toggle("is-error", type === "error");
    message.classList.toggle("is-success", type === "success");
  };

  const setModalMessage = (text = "") => {
    if (!modalMessage) return;
    modalMessage.textContent = text;
    modalMessage.hidden = !text;
    if (text) modalMessage.focus({ preventScroll: true });
  };

  const resignationNumber = (value) => {
    const normalized = String(value || "").replace(/[^0-9.-]/g, "");
    const parsed = Number(normalized);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 0;
  };

  const resignationLengthOfService = (joinValue, resignValue) => {
    const joinDate = new Date(`${String(joinValue || "").slice(0, 10)}T00:00:00`);
    const resignDate = new Date(`${String(resignValue || "").slice(0, 10)}T00:00:00`);
    if (Number.isNaN(joinDate.getTime()) || Number.isNaN(resignDate.getTime()) || resignDate < joinDate) return "-";
    const days = Math.floor((resignDate - joinDate) / 86400000);
    return `${days} hari`;
  };

  const syncResignationForm = () => {
    if (!resignationForm) return;
    const selected = resignationForm.elements.employee_id?.selectedOptions?.[0];
    const joinDate = selected?.dataset.joinDate || "";
    const resignDate = resignationForm.elements.exit_date?.value || "";
    if (resignationForm.elements.exit_date && !resignDate) {
      resignationForm.elements.exit_date.value = new Date().toISOString().slice(0, 10);
    }
    const currentResignDate = resignationForm.elements.exit_date?.value || "";
    resignationForm.querySelector("[data-resignation-job-level]").value = selected?.dataset.jobLevel || "";
    resignationForm.querySelector("[data-resignation-join-date]").value = joinDate;
    resignationForm.querySelector("[data-resignation-length]").value = resignationLengthOfService(joinDate, currentResignDate);
    const total = ["merit_pay", "severance", "compensation_pay"].reduce(
      (sum, name) => sum + resignationNumber(resignationForm.elements[name]?.value), 0,
    ) + (resignationNumber(resignationForm.elements.time_off_compensation?.value)
      * resignationNumber(resignationForm.elements.amount_per_day?.value));
    resignationForm.querySelector("[data-resignation-total]").value = String(Math.round(total));
  };

  const clearRehireErrors = () => {
    if (rehireModalMessage) {
      rehireModalMessage.textContent = "";
      rehireModalMessage.hidden = true;
    }
    rehireForm?.querySelectorAll('[aria-invalid="true"]').forEach((field) => field.removeAttribute("aria-invalid"));
  };

  const setRehireModalError = (error) => {
    if (!rehireModalMessage) return;
    const details = error?.payload?.details || {};
    const rawField = String(details.field || "");
    const fieldMap = {
      "assignment_payload.site_id": "rehire_site_id",
      site_id: "rehire_site_id",
      client_id: "rehire_client_id",
      employee_id: "former_query",
    };
    const fieldName = fieldMap[rawField] || rawField;
    const field = fieldName ? rehireForm?.elements?.namedItem(fieldName) : null;
    rehireModalMessage.textContent = `Rehire gagal: ${error?.message || "Request gagal."}`;
    rehireModalMessage.hidden = false;
    rehireModalMessage.focus({ preventScroll: true });
    if (field instanceof HTMLElement) {
      field.setAttribute("aria-invalid", "true");
      field.focus({ preventScroll: true });
      field.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  };

  const escapeHtml = (value) => String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");

  const title = (value) => String(value || "-").replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
  const badgeClass = (status) => `movement-badge is-${String(status || "").toLowerCase().replace(/_/g, "-")}`;

  const currentFilters = new URLSearchParams(window.location.search);
  const setListTotal = (body, label, value, suffix) => {
    if (!body) return;
    const total = Math.max(0, Number(value) || 0);
    body.dataset.total = String(total);
    if (label) label.textContent = `${total} ${suffix}`;
  };

  const movementMatchesView = (movement) => {
    const status = currentFilters.get("status") || "";
    const movementType = currentFilters.get("movement_type") || "";
    const employeeId = currentFilters.get("employee_id") || "";
    return (!status || String(movement.request_status || "") === status)
      && (!movementType || String(movement.movement_type || "") === movementType)
      && (!employeeId || String(movement.employee_id || "") === employeeId);
  };

  const rehireMatchesView = (rehire) => {
    const status = currentFilters.get("rehire_status") || "";
    const employeeId = currentFilters.get("rehire_employee_id") || currentFilters.get("employee_id") || "";
    const query = String(currentFilters.get("rehire_query") || "").trim().toLowerCase();
    const searchable = [rehire.movement_number, rehire.employee_name, rehire.employee_number, rehire.employee_nik, rehire.employee_email]
      .map((value) => String(value || "").toLowerCase()).join(" ");
    return (!status || String(rehire.request_status || "") === status)
      && (!employeeId || String(rehire.employee_id || "") === employeeId)
      && (!query || searchable.includes(query));
  };

  const movementRowHtml = (movement) => `
    <tr data-movement-row="${escapeHtml(movement.id)}">
      <td><strong>${escapeHtml(movement.movement_number || "-")}</strong><div class="muted">${escapeHtml(movement.created_at || "-")}</div></td>
      <td><div>${escapeHtml(movement.employee_name || "-")}</div><div class="muted">${escapeHtml(movement.employee_number || movement.employee_id || "-")}</div></td>
      <td>${escapeHtml(title(movement.movement_type))}</td>
      <td><span class="${badgeClass(movement.request_status)}">${escapeHtml(title(movement.request_status))}</span></td>
      <td>${escapeHtml(movement.effective_date || "-")}</td>
      <td><div>${escapeHtml(movement.current_position_name || "-")}</div><div class="muted">${escapeHtml(movement.current_department_name || "-")}</div></td>
      <td><button class="btn secondary" type="button" data-movement-open-detail="${escapeHtml(movement.id)}">Detail</button></td>
    </tr>`;

  const rehireRowHtml = (rehire) => `
    <tr data-rehire-row="${escapeHtml(rehire.id)}">
      <td><strong>${escapeHtml(rehire.movement_number || "-")}</strong><div class="muted">${escapeHtml(rehire.created_at || "-")}</div></td>
      <td><div>${escapeHtml(rehire.employee_name || "-")}</div><div class="muted">${escapeHtml(rehire.employee_number || rehire.employee_nik || rehire.employee_id || "-")}</div></td>
      <td><span class="${badgeClass(rehire.request_status)}">${escapeHtml(title(rehire.request_status))}</span></td>
      <td>${escapeHtml(rehire.effective_date || "-")}</td>
      <td><div>${escapeHtml(rehire.current_position_name || "-")}</div><div class="muted">${escapeHtml(rehire.current_department_name || "-")}</div></td>
      <td>${Object.keys(rehire.integration_status || {}).length ? '<span class="movement-badge is-scheduled">Integration Status</span>' : '<span class="muted">Belum ada status apply</span>'}</td>
      <td><button class="btn secondary" type="button" data-rehire-open-detail="${escapeHtml(rehire.id)}">Detail</button></td>
    </tr>`;

  const syncMovementRow = (movement) => {
    if (!movementListBody || !movement?.id) return;
    const existing = movementListBody.querySelector(`[data-movement-row="${movement.id}"]`);
    if (!movementMatchesView(movement)) {
      if (existing) {
        existing.remove();
        setListTotal(movementListBody, movementTotalLabel, Number(movementListBody.dataset.total) - 1, "request ditemukan");
      }
    } else if (existing) {
      existing.outerHTML = movementRowHtml(movement);
    } else {
      movementListBody.querySelector("[data-movement-empty]")?.remove();
      movementListBody.insertAdjacentHTML("afterbegin", movementRowHtml(movement));
      setListTotal(movementListBody, movementTotalLabel, Number(movementListBody.dataset.total) + 1, "request ditemukan");
    }
    if (!movementListBody.querySelector("[data-movement-row]")) {
      movementListBody.innerHTML = '<tr data-movement-empty><td colspan="7" class="muted">Belum ada movement request sesuai filter.</td></tr>';
    }
  };

  const syncRehireRow = (rehire) => {
    if (!rehireListBody || !rehire?.id) return;
    const existing = rehireListBody.querySelector(`[data-rehire-row="${rehire.id}"]`);
    if (!rehireMatchesView(rehire)) {
      if (existing) {
        existing.remove();
        setListTotal(rehireListBody, rehireTotalLabel, Number(rehireListBody.dataset.total) - 1, "rehire request ditemukan");
      }
    } else if (existing) {
      existing.outerHTML = rehireRowHtml(rehire);
    } else {
      rehireListBody.querySelector("[data-rehire-empty]")?.remove();
      rehireListBody.insertAdjacentHTML("afterbegin", rehireRowHtml(rehire));
      setListTotal(rehireListBody, rehireTotalLabel, Number(rehireListBody.dataset.total) + 1, "rehire request ditemukan");
    }
    if (!rehireListBody.querySelector("[data-rehire-row]")) {
      rehireListBody.innerHTML = '<tr data-rehire-empty><td colspan="7" class="muted">Belum ada rehire request sesuai filter.</td></tr>';
    }
  };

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
    return `<div class="rehire-integration-list">${cards.join("")}</div>`;
  };

  const formatWorkflowTime = (value) => {
    if (!value) return "-";
    const parsed = new Date(String(value).replace(" ", "T"));
    return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toLocaleString("id-ID");
  };

  const workflowTimeline = (record = {}) => {
    const events = [
      ["Draft dibuat", record.created_at, record.created_by_user_id],
      ["Diajukan requester", record.requested_at, record.requested_by_user_id],
      ["Disetujui approver", record.approved_at, record.approved_by_user_id],
      ["Ditolak approver", record.rejected_at, record.rejected_by_user_id, record.rejection_reason],
      ["Dibatalkan", record.cancelled_at, record.cancelled_by_user_id, record.cancellation_reason],
      ["Diterapkan applier", record.applied_at, record.applied_by_user_id],
    ].filter((event) => event[1]);
    if (record.request_status === "FAILED" && record.apply_error) {
      events.push(["Apply gagal", record.updated_at, record.updated_by_user_id, record.apply_error]);
    }
    return `
      <div class="movement-workflow-timeline">
        ${events.map(([label, timestamp, userId, note]) => `
          <div class="movement-timeline-event">
            <span class="movement-timeline-dot" aria-hidden="true"></span>
            <div><strong>${escapeHtml(label)}</strong><div class="muted">${escapeHtml(formatWorkflowTime(timestamp))}${userId ? ` · User #${escapeHtml(userId)}` : ""}</div>${note ? `<div class="muted">${escapeHtml(note)}</div>` : ""}</div>
          </div>`).join("") || '<div class="muted">Belum ada event workflow.</div>'}
      </div>`;
  };

  const actionButtons = (movement) => {
    const status = movement.request_status || "";
    const buttons = [];
    if (status === "DRAFT" && capabilities.request) {
      buttons.push(`<button class="btn secondary" type="button" data-movement-edit="${movement.id}">Edit Draft</button>`);
      buttons.push(`<button class="btn" type="button" data-movement-action="submit" data-movement-id="${movement.id}">Submit</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-movement-action="cancel" data-movement-id="${movement.id}">Cancel</button>`);
    }
    if (status === "PENDING_APPROVAL" && capabilities.approve) {
      buttons.push(`<button class="btn" type="button" data-movement-action="approve" data-movement-id="${movement.id}">Approve</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-movement-action="reject" data-movement-id="${movement.id}">Reject</button>`);
    }
    if ((status === "APPROVED" || status === "SCHEDULED" || status === "FAILED") && capabilities.apply) {
      buttons.push(`<button class="btn" type="button" data-movement-action="apply" data-movement-id="${movement.id}">${status === "FAILED" ? "Retry Apply" : "Apply"}</button>`);
    }
    if (!["APPLIED", "REJECTED", "CANCELLED", "FAILED"].includes(status) && capabilities.cancel && status !== "DRAFT") buttons.push(`<button class="btn secondary" type="button" data-movement-action="cancel" data-movement-id="${movement.id}">Cancel</button>`);
    buttons.push(`<button class="btn secondary" type="button" data-movement-history="${movement.employee_id}">History</button>`);
    return buttons.join("");
  };

  const rehireActionButtons = (rehire) => {
    const status = rehire.request_status || "";
    const buttons = [];
    if (status === "DRAFT" && capabilities.request) {
      buttons.push(`<button class="btn" type="button" data-rehire-action="submit" data-rehire-id="${rehire.id}">Submit</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-rehire-action="cancel" data-rehire-id="${rehire.id}">Cancel</button>`);
    }
    if (status === "PENDING_APPROVAL" && capabilities.approve) {
      buttons.push(`<button class="btn" type="button" data-rehire-action="approve" data-rehire-id="${rehire.id}">Approve</button>`);
      buttons.push(`<button class="btn secondary" type="button" data-rehire-action="reject" data-rehire-id="${rehire.id}">Reject</button>`);
    }
    if ((status === "APPROVED" || status === "SCHEDULED" || status === "FAILED") && capabilities.apply) {
      buttons.push(`<button class="btn" type="button" data-rehire-action="apply" data-rehire-id="${rehire.id}">${status === "FAILED" ? "Retry Apply" : "Apply"}</button>`);
    }
    if (!["APPLIED", "REJECTED", "CANCELLED", "FAILED"].includes(status) && capabilities.cancel && status !== "DRAFT") buttons.push(`<button class="btn secondary" type="button" data-rehire-action="cancel" data-rehire-id="${rehire.id}">Cancel</button>`);
    buttons.push(`<button class="btn secondary" type="button" data-rehire-history="${rehire.employee_id}">History</button>`);
    return buttons.join("");
  };

  const renderDetail = (movement, history = null) => {
    if (!detailPanel) return;
    const historyHtml = Array.isArray(history)
      ? `<div class="movement-item-list"><strong>Employee Movement History</strong>${history.length ? history.slice(0, 5).map((item) => `<div class="movement-item-card"><span>${escapeHtml(item.movement_number)}</span><strong>${escapeHtml(title(item.movement_type))} - ${escapeHtml(title(item.request_status))}</strong></div>`).join("") : '<div class="muted">Belum ada history.</div>'}</div>`
      : "";
    detailPanel.innerHTML = `
      <button class="movement-icon-btn movement-detail-close" type="button" data-movement-detail-close aria-label="Tutup detail movement">&times;</button>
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
      <div class="movement-item-list">
        <strong>Workflow Timeline</strong>
        ${workflowTimeline(movement)}
      </div>
      ${movement.request_status === "FAILED" ? `<div class="movement-operational-alert"><strong>Apply gagal</strong><span>${escapeHtml(movement.apply_error || "Periksa audit dan jalankan Retry Apply setelah penyebab diperbaiki.")}</span></div>` : ""}
      <div class="movement-action-bar">${actionButtons(movement)}</div>
      ${movement.apply_error ? `<div class="movement-message is-error">${escapeHtml(movement.apply_error)}</div>` : ""}
      ${historyHtml}
    `;
    if (typeof detailPanel.showModal === "function" && !detailPanel.open) detailPanel.showModal();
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
      <button class="movement-icon-btn movement-detail-close" type="button" data-rehire-detail-close aria-label="Tutup detail rehire">&times;</button>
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
      <div class="movement-item-list">
        <strong>Workflow Timeline</strong>
        ${workflowTimeline(rehire)}
      </div>
      ${rehire.request_status === "FAILED" ? `<div class="movement-operational-alert"><strong>Apply Rehire gagal</strong><span>${escapeHtml(rehire.apply_error || "Periksa audit dan jalankan Retry Apply setelah penyebab diperbaiki.")}</span></div>` : ""}
      <div class="movement-action-bar">${rehireActionButtons(rehire)}</div>
      ${rehire.apply_error ? `<div class="movement-message is-error">${escapeHtml(rehire.apply_error)}</div>` : ""}
      ${historyHtml}
    `;
    if (typeof rehireDetailPanel.showModal === "function" && !rehireDetailPanel.open) rehireDetailPanel.showModal();
  };

  const loadDetail = async (id) => {
    setMessage("Loading movement detail...");
    const movement = await requestJson(`${apiBase}/${id}`);
    cache.set(String(id), movement);
    syncMovementRow(movement);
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
    syncRehireRow(rehire);
    renderRehireDetail(rehire);
    setMessage("");
  };

  const loadRehireHistory = async (employeeId) => {
    const rehire = Array.from(rehireCache.values()).find((item) => String(item.employee_id) === String(employeeId));
    const history = await requestJson(`${rehireHistoryBase}/${employeeId}/rehires`);
    renderRehireDetail(rehire || history[0] || { employee_id: employeeId }, history);
  };

  const movementFieldOptions = {
    PROMOTION: [["position_id", "Position"], ["job_level_id", "Job Level"]],
    DEMOTION: [["position_id", "Position"], ["job_level_id", "Job Level"]],
    MUTATION: [["department_id", "Department"], ["position_id", "Position"], ["project_or_division_name", "Project/Division"]],
    ROTATION: [["department_id", "Department"], ["position_id", "Position"], ["project_or_division_name", "Project/Division"]],
    EMPLOYMENT_STATUS_CHANGE: [["employment_status", "Employment Status"]],
  };

  const movementMasterByField = {
    department_id: movementMasterData.departments || [],
    position_id: movementMasterData.positions || [],
    job_level_id: movementMasterData.job_levels || [],
  };

  const syncMovementValueEditor = (selectedValue = "") => {
    if (!form) return;
    const fieldName = form.elements.field_name.value;
    const masterRows = movementMasterByField[fieldName];
    const textInput = form.elements.after_value;
    const masterSelect = form.elements.after_master_value;
    const usesMaster = Array.isArray(masterRows);
    textInput.hidden = usesMaster;
    textInput.disabled = usesMaster;
    textInput.required = !usesMaster && form.elements.movement_type.value !== "CONTRACT_EXTENSION";
    masterSelect.hidden = !usesMaster;
    masterSelect.disabled = !usesMaster;
    masterSelect.required = usesMaster;
    if (!usesMaster) {
      textInput.value = selectedValue || textInput.value || "";
      return;
    }
    masterSelect.innerHTML = `<option value="">Select ${escapeHtml(title(fieldName))}</option>${masterRows.map((row) => `<option value="${escapeHtml(row.id)}">${escapeHtml(row.code ? `${row.code} - ${row.name}` : row.name)}</option>`).join("")}`;
    masterSelect.value = String(selectedValue || "");
  };

  const syncPlacementSites = (selectedSiteId = "") => {
    if (!form) return;
    const clientId = String(form.elements.placement_client_id.value || "");
    const siteSelect = form.elements.placement_site_id;
    const sites = (movementMasterData.sites || []).filter((site) => String(site.client_id || "") === clientId);
    siteSelect.innerHTML = `<option value="">Select site</option>${sites.map((site) => `<option value="${escapeHtml(site.id)}">${escapeHtml(site.name)}</option>`).join("")}`;
    siteSelect.disabled = !clientId;
    siteSelect.value = String(selectedSiteId || "");
  };

  const syncMovementSemanticFields = (preferredField = "") => {
    if (!form) return;
    const movementType = form.elements.movement_type.value;
    const isContract = movementType === "CONTRACT_EXTENSION";
    form.querySelectorAll("[data-movement-single-item]").forEach((row) => { row.hidden = isContract; });
    const contractFields = form.querySelector("[data-movement-contract-fields]");
    if (contractFields) contractFields.hidden = !isContract;
    const needsPlacement = ["MUTATION", "ROTATION"].includes(movementType);
    const placementFields = form.querySelector("[data-movement-placement-fields]");
    if (placementFields) placementFields.hidden = !needsPlacement;
    form.elements.placement_client_id.required = needsPlacement;
    form.elements.placement_site_id.required = needsPlacement;
    if (!needsPlacement) {
      form.elements.placement_client_id.value = "";
      syncPlacementSites();
    }
    form.elements.field_name.required = !isContract;
    form.elements.after_value.required = !isContract;
    form.elements.contract_end_date.required = isContract;
    if (isContract) {
      form.elements.after_value.disabled = true;
      form.elements.after_master_value.disabled = true;
      form.elements.after_master_value.required = false;
    }
    if (isContract) return;
    const options = movementFieldOptions[movementType] || [];
    form.elements.field_name.innerHTML = options
      .map(([value, label]) => `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`)
      .join("");
    form.elements.field_name.value = options.some(([value]) => value === preferredField) ? preferredField : (options[0]?.[0] || "");
    syncMovementValueEditor();
  };

  const openMovementForm = (movement = null) => {
    if (!movementFormPanel || !form) {
      setMessage("Form Create Movement tidak tersedia.", "error");
      return;
    }
    try {
      activateMovementParentTab("create");
      form.reset();
      setModalMessage("");
      form.elements.movement_id.value = movement?.id || "";
      form.elements.employee_id.value = movement?.employee_id || root.dataset.prefillEmployeeId || "";
      form.elements.movement_type.value = movement?.movement_type || "PROMOTION";
      form.elements.effective_date.value = (movement?.effective_date || new Date().toISOString().slice(0, 10)).slice(0, 10);
      form.elements.reason.value = movement?.reason || "";
      form.elements.notes.value = movement?.notes || "";
      form.elements.supporting_document_id.value = movement?.supporting_document_id || "";
      const items = movement?.items || [];
      const firstItem = items[0] || {};
      syncMovementSemanticFields(firstItem.field_name || "position_name");
      syncMovementValueEditor(firstItem.after_value || "");
      const itemMap = Object.fromEntries(items.map((item) => [item.field_name, item.after_value || ""]));
      ["contract_number", "contract_type", "contract_status", "contract_start_date", "contract_end_date", "contract_notes"].forEach((name) => {
        form.elements[name].value = itemMap[name] || (name === "contract_status" ? "active" : "");
      });
      let movementSnapshot = {};
      try { movementSnapshot = JSON.parse(movement?.after_snapshot_json || "{}"); } catch (error) { movementSnapshot = {}; }
      const assignmentPayload = movementSnapshot.assignment_payload || {};
      const selectedSite = (movementMasterData.sites || []).find((site) => String(site.id) === String(assignmentPayload.site_id || ""));
      form.elements.placement_client_id.value = selectedSite?.client_id || "";
      syncPlacementSites(assignmentPayload.site_id || "");
      form.querySelector("h3, #movement-form-title").textContent = movement ? "Edit Draft Movement" : "Create Movement";
      window.requestAnimationFrame(() => form.elements.employee_id.focus({ preventScroll: true }));
    } catch (error) {
      setMessage(`Form Create Movement gagal dibuka: ${error.message || "inisialisasi form gagal."}`, "error");
    }
  };

  const resetMovementForm = ({ showList = true } = {}) => {
    if (!form) return;
    setModalMessage("");
    form.reset();
    form.elements.movement_id.value = "";
    form.querySelector("h3, #movement-form-title").textContent = "Create Movement";
    syncMovementSemanticFields("position_id");
    if (showList) activateMovementParentTab("list");
  };

  const openRehireModal = () => {
    if (!rehireModal || !rehireForm) return;
    rehireForm.reset();
    clearRehireErrors();
    rehireForm.elements.employee_id.value = "";
    rehireForm.elements.rehire_date.value = new Date().toISOString().slice(0, 10);
    rehireForm.elements.account_policy.value = "KEEP_DISABLED";
    syncRehireSites();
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
    clearRehireErrors();
  };

  const syncRehireSites = () => {
    if (!rehireForm) return;
    const clientId = String(rehireForm.elements.rehire_client_id.value || "");
    const siteSelect = rehireForm.elements.rehire_site_id;
    const sites = (movementMasterData.sites || []).filter((site) => String(site.client_id || "") === clientId);
    siteSelect.innerHTML = `<option value="">Select site</option>${sites.map((site) => `<option value="${escapeHtml(site.id)}">${escapeHtml(site.name)}</option>`).join("")}`;
    siteSelect.disabled = !clientId;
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
    const movementType = form.elements.movement_type.value;
    const afterValue = form.elements.after_master_value.disabled ? form.elements.after_value.value.trim() : form.elements.after_master_value.value;
    const items = movementType === "CONTRACT_EXTENSION"
      ? ["contract_number", "contract_type", "contract_status", "contract_start_date", "contract_end_date", "contract_notes"]
        .map((fieldName) => ({
          field_name: fieldName,
          after_value: form.elements[fieldName].value.trim(),
          after_display: form.elements[fieldName].value.trim(),
          value_type: fieldName.includes("_date") ? "date" : "text",
        }))
        .filter((item) => item.after_value)
      : [{
        field_name: form.elements.field_name.value,
        after_value: afterValue,
        after_display: afterValue,
        value_type: form.elements.after_master_value.disabled ? "text" : "integer",
      }];
    const payload = {
      employee_id: Number(form.elements.employee_id.value),
      movement_type: movementType,
      effective_date: form.elements.effective_date.value,
      reason: form.elements.reason.value.trim(),
      notes: form.elements.notes.value.trim(),
      items,
    };
    if (["MUTATION", "ROTATION"].includes(movementType)) {
      payload.assignment_payload = { site_id: Number(form.elements.placement_site_id.value) };
    }
    if (supportingDocumentId) payload.supporting_document_id = Number(supportingDocumentId);
    try {
      setModalMessage("");
      if (movementSubmitButton) {
        movementSubmitButton.disabled = true;
        movementSubmitButton.textContent = "Menyimpan...";
      }
      const data = await requestJson(movementId ? `${apiBase}/${movementId}` : apiBase, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      cache.set(String(data.id), data);
      syncMovementRow(data);
      resetMovementForm();
      renderDetail(data);
      setMessage("Movement draft tersimpan dan daftar telah diperbarui.", "success");
    } catch (error) {
      const errorMessage = `Create Movement gagal: ${error.message || "Request gagal."}`;
      setModalMessage(errorMessage);
      setMessage(errorMessage, "error");
    } finally {
      if (movementSubmitButton) {
        movementSubmitButton.disabled = false;
        movementSubmitButton.textContent = "Save Draft";
      }
    }
  };

  const submitRehireForm = async (event) => {
    event.preventDefault();
    if (!rehireForm) return;
    const employeeId = Number(rehireForm.elements.employee_id.value);
    if (!employeeId) {
      setRehireModalError({ message: "Pilih former employee dari lookup dulu.", payload: { details: { field: "employee_id" } } });
      return;
    }
    clearRehireErrors();
    const payload = {
      employee_id: employeeId,
      rehire_date: rehireForm.elements.rehire_date.value,
      reason: rehireForm.elements.reason.value.trim(),
      notes: rehireForm.elements.notes.value.trim(),
      employment_type: rehireForm.elements.employment_type.value,
      department_id: rehireForm.elements.department_id.value ? Number(rehireForm.elements.department_id.value) : "",
      position_id: rehireForm.elements.position_id.value ? Number(rehireForm.elements.position_id.value) : "",
      job_level_id: rehireForm.elements.job_level_id.value ? Number(rehireForm.elements.job_level_id.value) : "",
      contract_number: rehireForm.elements.contract_number.value.trim(),
      contract_end_date: rehireForm.elements.contract_end_date.value,
      supporting_document_id: rehireForm.elements.supporting_document_id.value ? Number(rehireForm.elements.supporting_document_id.value) : "",
      assignment_payload: { site_id: Number(rehireForm.elements.rehire_site_id.value) },
      account_policy: rehireForm.elements.account_policy.value,
    };
    Object.keys(payload).forEach((key) => {
      if (payload[key] === "" || (typeof payload[key] === "object" && payload[key] && !Object.keys(payload[key]).length)) delete payload[key];
    });
    try {
      const data = await requestJson(rehireApiBase, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      rehireCache.set(String(data.id), data);
      syncRehireRow(data);
      closeRehireModal();
      renderRehireDetail(data);
      setMessage("Rehire draft tersimpan dan daftar telah diperbarui.", "success");
    } catch (error) {
      setRehireModalError(error);
      setMessage(error.message, "error");
    }
  };

  const closeResignationInfo = () => {
    if (!resignationInfoModal) return;
    resignationInfoModal.hidden = true;
    resignationInfoModal.setAttribute("aria-hidden", "true");
  };

  const openResignationInfo = () => {
    if (!resignationInfoModal) return;
    resignationInfoModal.hidden = false;
    resignationInfoModal.setAttribute("aria-hidden", "false");
  };

  const closeWorkflowAction = () => {
    if (!actionModal || inFlightActions.size) return;
    actionModal.hidden = true;
    actionModal.setAttribute("aria-hidden", "true");
    pendingWorkflowAction = null;
    actionForm?.reset();
    if (actionError) actionError.hidden = true;
  };

  const openWorkflowAction = (domain, action, id) => {
    if (!actionModal || !actionForm || !id) return;
    const needsReason = ["reject", "cancel"].includes(action);
    const idempotencyKey = window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    pendingWorkflowAction = { domain, action, id: String(id), idempotencyKey };
    actionForm.reset();
    if (actionTitle) actionTitle.textContent = `${title(action)} ${domain === "rehire" ? "Rehire" : "Movement"}`;
    if (actionDescription) {
      actionDescription.textContent = action === "apply"
        ? "Apply menjalankan perubahan operasional. Pastikan approval dan effective date sudah benar."
        : action === "approve"
          ? "Konfirmasi bahwa request sudah diperiksa dan layak disetujui."
          : action === "submit"
            ? "Draft akan dikirim ke Approver dan tidak dapat diedit selama menunggu approval."
            : `Konfirmasi proses ${title(action)} untuk request ini.`;
    }
    if (actionReasonRow) actionReasonRow.hidden = !needsReason;
    actionForm.elements.reason.required = needsReason;
    if (actionError) actionError.hidden = true;
    if (actionSubmitButton) actionSubmitButton.textContent = action === "apply" ? "Apply" : title(action);
    actionModal.hidden = false;
    actionModal.setAttribute("aria-hidden", "false");
    (needsReason ? actionForm.elements.reason : actionSubmitButton)?.focus();
  };

  const processWorkflowAction = async (event) => {
    event.preventDefault();
    if (!pendingWorkflowAction || !actionForm) return;
    const { domain, action, id, idempotencyKey } = pendingWorkflowAction;
    const actionKey = `${domain}:${id}:${action}`;
    if (inFlightActions.has(actionKey)) return;
    const reason = actionForm.elements.reason.value.trim();
    if (["reject", "cancel"].includes(action) && !reason) {
      if (actionError) {
        actionError.textContent = "Alasan wajib diisi agar keputusan dapat diaudit.";
        actionError.hidden = false;
      }
      actionForm.elements.reason.focus();
      return;
    }
    const api = domain === "rehire" ? rehireApiBase : apiBase;
    const actionSelector = domain === "rehire" ? `[data-rehire-action="${action}"][data-rehire-id="${id}"]` : `[data-movement-action="${action}"][data-movement-id="${id}"]`;
    const sourceButtons = Array.from(root.querySelectorAll(actionSelector));
    inFlightActions.add(actionKey);
    sourceButtons.forEach((button) => { button.disabled = true; button.setAttribute("aria-busy", "true"); });
    if (actionSubmitButton) {
      actionSubmitButton.disabled = true;
      actionSubmitButton.setAttribute("aria-busy", "true");
      actionSubmitButton.textContent = "Memproses...";
    }
    actionModal.querySelectorAll("[data-workflow-action-close]").forEach((button) => { button.disabled = true; });
    try {
      setMessage(`Memproses ${domain === "rehire" ? "Rehire" : "Movement"} ${action}...`);
      const data = await requestJson(`${api}/${id}/${action}`, {
        method: "POST",
        body: JSON.stringify(reason ? { reason } : {}),
        headers: { "Idempotency-Key": idempotencyKey },
      });
      if (domain === "rehire") {
        rehireCache.set(String(data.id), data);
        syncRehireRow(data);
        renderRehireDetail(data);
      } else {
        cache.set(String(data.id), data);
        syncMovementRow(data);
        renderDetail(data);
      }
      inFlightActions.delete(actionKey);
      closeWorkflowAction();
      if (domain === "rehire" && ["apply", "cancel", "reject"].includes(action)) {
        rehireDetailPanel?.close?.();
        activateMovementParentTab("list");
      }
      setMessage(`${domain === "rehire" ? "Rehire" : "Movement"} ${action} berhasil.`, "success");
    } catch (error) {
      if (actionError) {
        actionError.textContent = error.message || "Workflow gagal diproses.";
        actionError.hidden = false;
      }
      setMessage(error.message, "error");
    } finally {
      inFlightActions.delete(actionKey);
      sourceButtons.forEach((button) => { button.disabled = false; button.removeAttribute("aria-busy"); });
      if (actionSubmitButton) {
        actionSubmitButton.disabled = false;
        actionSubmitButton.removeAttribute("aria-busy");
      }
      actionModal.querySelectorAll("[data-workflow-action-close]").forEach((button) => { button.disabled = false; });
    }
  };

  root.addEventListener("click", (event) => {
    if (event.target.closest("[data-movement-detail-close]")) {
      detailPanel?.close?.();
      return;
    }
    if (event.target.closest("[data-rehire-detail-close]")) {
      rehireDetailPanel?.close?.();
      return;
    }
    const detailButton = event.target.closest("[data-movement-open-detail]");
    if (detailButton) {
      loadDetail(detailButton.dataset.movementOpenDetail).catch((error) => setMessage(error.message, "error"));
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
      openWorkflowAction("rehire", rehireActionButton.dataset.rehireAction, rehireActionButton.dataset.rehireId);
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
      openMovementForm(movement);
      return;
    }
    const actionButton = event.target.closest("[data-movement-action]");
    if (actionButton) {
      openWorkflowAction("movement", actionButton.dataset.movementAction, actionButton.dataset.movementId);
      return;
    }
    const historyButton = event.target.closest("[data-movement-history]");
    if (historyButton) {
      loadHistory(historyButton.dataset.movementHistory).catch((error) => setMessage(error.message, "error"));
    }
  });

  form?.addEventListener("submit", submitForm);
  resignationForm?.elements.employee_id?.addEventListener("change", syncResignationForm);
  resignationForm?.elements.exit_date?.addEventListener("change", syncResignationForm);
  resignationForm?.querySelectorAll("[data-resignation-money], [data-resignation-time-off]").forEach((field) => field.addEventListener("input", syncResignationForm));
  resignationForm?.addEventListener("submit", (event) => {
    const employeeId = resignationForm.elements.employee_id?.value;
    if (!employeeId || !resignationUrlTemplate) {
      event.preventDefault();
      setMessage("Pilih Employee sebelum memproses Employee Exit.", "error");
      return;
    }
    resignationForm.action = resignationUrlTemplate.replace("__EMPLOYEE_ID__", encodeURIComponent(employeeId));
  });
  form?.elements.movement_type?.addEventListener("change", () => syncMovementSemanticFields());
  form?.elements.field_name?.addEventListener("change", () => syncMovementValueEditor());
  form?.elements.placement_client_id?.addEventListener("change", () => syncPlacementSites());
  form?.addEventListener("invalid", () => {
    window.setTimeout(() => {
      const invalidFields = Array.from(form.querySelectorAll(":invalid"));
      const labels = invalidFields.map((field) => {
        const label = field.closest("label")?.querySelector("span")?.textContent;
        return String(label || field.name || "Field wajib").trim();
      }).filter((label, index, values) => label && values.indexOf(label) === index);
      setModalMessage(`Create Movement gagal. Lengkapi atau perbaiki: ${labels.join(", ")}.`);
    }, 0);
  }, true);
  form?.addEventListener("input", () => setModalMessage(""));
  rehireForm?.addEventListener("submit", submitRehireForm);
  actionForm?.addEventListener("submit", processWorkflowAction);
  rehireForm?.elements.rehire_client_id?.addEventListener("change", syncRehireSites);
  movementParentTabs.forEach((tab, index) => {
    tab.addEventListener("click", () => {
      const key = tab.dataset.movementParentTab;
      activateMovementParentTab(key);
      if (key === "create" && !form?.elements.movement_id.value) openMovementForm();
    });
    tab.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      event.preventDefault();
      const offset = event.key === "ArrowRight" ? 1 : -1;
      const next = movementParentTabs[(index + offset + movementParentTabs.length) % movementParentTabs.length];
      activateMovementParentTab(next.dataset.movementParentTab, { focus: true });
    });
  });
  movementFormPanel?.querySelector("[data-movement-cancel]")?.addEventListener("click", () => resetMovementForm());
  root.querySelectorAll("[data-rehire-close]").forEach((button) => button.addEventListener("click", closeRehireModal));
  root.querySelectorAll("[data-workflow-action-close]").forEach((button) => button.addEventListener("click", closeWorkflowAction));
  root.querySelectorAll("[data-resignation-info-close]").forEach((button) => button.addEventListener("click", closeResignationInfo));
  resignationInfoTrigger?.addEventListener("click", openResignationInfo);
  rehireModal?.addEventListener("click", (event) => {
    if (event.target === rehireModal) closeRehireModal();
  });
  actionModal?.addEventListener("click", (event) => {
    if (event.target === actionModal) closeWorkflowAction();
  });
  resignationInfoModal?.addEventListener("click", (event) => {
    if (event.target === resignationInfoModal) closeResignationInfo();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeRehireModal();
      closeWorkflowAction();
      closeResignationInfo();
    }
  });

  root.dataset.movementUiReady = "true";
  const initialParentTab = movementParentBinder?.dataset.activeTab || "create";
  activateMovementParentTab(initialParentTab, { updateUrl: false });
  if (initialParentTab === "create") openMovementForm();
  if (initialParentTab === "resign") syncResignationForm();
})();
