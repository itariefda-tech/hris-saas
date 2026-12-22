(() => {
  const root = document.querySelector("[data-wtex-root]");
  if (!root || root.dataset.wtexInitialized === "1") return;
  root.dataset.wtexInitialized = "1";

  const apiUrl = root.dataset.apiUrl || "/api/work-time/exceptions";
  const projectPeriod = JSON.parse(root.dataset.projectPeriod || "{}");
  const form = root.querySelector("[data-wtex-filter-form]");
  const list = document.querySelector("[data-wtex-list]");
  const detail = document.querySelector("[data-wtex-detail]");
  const status = document.querySelector("[data-wtex-status]");
  const more = document.querySelector("[data-wtex-more]");
  const refresh = root.querySelector("[data-wtex-refresh]");
  const clientSelect = form.elements.client_id;
  const siteSelect = form.elements.site_id;
  const state = {items: [], nextCursor: null, selectedKey: null, loading: false};

  const escapeHtml = (value) => String(value ?? "").replace(
    /[&<>"']/g,
    (char) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"}[char]),
  );
  const parseData = (name) => {
    try {
      const value = JSON.parse(root.dataset[name] || "[]");
      return Array.isArray(value) ? value : [];
    } catch (_error) {
      return [];
    }
  };
  const clients = parseData("clients");
  const sites = parseData("sites");
  const ownerLabels = {
    duty_coverage: "Duty Coverage",
    attendance: "Attendance",
    timesheet: "Timesheet",
    overtime_authorization: "Otorisasi Overtime",
    overtime_evidence: "Overtime Evidence",
    overtime_request: "Overtime Request",
    overtime_period: "Overtime Period",
    overtime: "Overtime",
    client_pic: "Client PIC",
    payroll: "Payroll",
    approval_routing: "Approval Routing",
  };
  const severityLabels = {
    BLOCKER: "Blocker",
    ACTION_REQUIRED: "Perlu tindakan",
    WARNING: "Warning",
  };

  function setStatus(message, tone = "") {
    status.textContent = message || "";
    status.classList.toggle("is-error", tone === "error");
    status.classList.toggle("is-ok", tone === "ok");
  }

  function populateScope() {
    if (!clientSelect || !siteSelect) return;
    clientSelect.innerHTML = '<option value="">Semua Client dalam scope</option>' + clients.map(
      (client) => `<option value="${escapeHtml(client.id)}">${escapeHtml(client.name || `Client #${client.id}`)}</option>`,
    ).join("");
    renderSites();
  }

  function renderSites() {
    if (!clientSelect || !siteSelect) return;
    const selected = siteSelect.value;
    const clientId = Number(clientSelect.value || 0);
    const visible = clientId ? sites.filter((site) => Number(site.client_id) === clientId) : sites;
    siteSelect.innerHTML = '<option value="">Semua Site dalam scope</option>' + visible.map(
      (site) => `<option value="${escapeHtml(site.id)}">${escapeHtml(site.name || `Site #${site.id}`)}</option>`,
    ).join("");
    if (visible.some((site) => String(site.id) === selected)) siteSelect.value = selected;
  }

  function dateLabel(item) {
    if (item.work_date) return item.work_date;
    if (item.period_start || item.period_end) return `${item.period_start || "?"} — ${item.period_end || "?"}`;
    return "Periode mengikuti source";
  }

  function ageLabel(value) {
    if (!value) return "Tidak tersedia";
    const parsed = new Date(String(value).replace(" ", "T"));
    if (Number.isNaN(parsed.getTime())) return String(value);
    const minutes = Math.max(0, Math.floor((Date.now() - parsed.getTime()) / 60000));
    if (minutes < 60) return `${minutes} menit`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours} jam`;
    return `${Math.floor(hours / 24)} hari`;
  }

  function renderKpis() {
    const values = {
      total: state.items.length,
      blocker: state.items.filter((item) => item.severity === "BLOCKER").length,
      action: state.items.filter((item) => item.severity === "ACTION_REQUIRED").length,
      overdue: state.items.filter((item) => item.sla_state === "OVERDUE").length,
    };
    Object.entries(values).forEach(([key, value]) => {
      const node = document.querySelector(`[data-wtex-kpi="${key}"]`);
      if (node) node.textContent = String(value);
    });
  }

  function renderList() {
    list.setAttribute("aria-busy", state.loading ? "true" : "false");
    if (!state.items.length) {
      list.innerHTML = '<div class="wtex-state"><strong>Tidak ada exception pada filter ini.</strong><span>Reload akan membaca ulang current state dari owner canonical.</span></div>';
      renderKpis();
      more.hidden = true;
      return;
    }
    list.innerHTML = state.items.map((item) => `
      <button class="wtex-item wtex-severity-${escapeHtml(item.severity)}${item.exception_key === state.selectedKey ? " is-selected" : ""}"
              type="button" data-wtex-key="${escapeHtml(item.exception_key)}"
              aria-pressed="${item.exception_key === state.selectedKey ? "true" : "false"}">
        <span class="wtex-item-head"><span><strong>${escapeHtml(item.title)}</strong><br><small>${escapeHtml(ownerLabels[item.owner_type] || item.owner_type)}</small></span><span class="tso-status is-${item.severity === "BLOCKER" ? "blocked" : "submitted"}">${escapeHtml(severityLabels[item.severity] || item.severity)}</span></span>
        <span>${escapeHtml(item.message)}</span>
        <span class="wtex-item-meta"><span>${escapeHtml(dateLabel(item))}</span><span>${escapeHtml(item.employee_name ? `${item.employee_name}${item.employee_nik ? ` (${item.employee_nik})` : ""}` : `Employee #${item.employee_id || "-"}`)}</span><span>${escapeHtml(item.site_name || `Site #${item.site_id || "-"}`)}</span>${item.sla_state === "OVERDUE" ? '<span>Overdue</span>' : ""}</span>
      </button>`).join("");
    renderKpis();
    more.hidden = !state.nextCursor;
  }

  function safeDeepLink(value) {
    let link = String(value || "");
    if (root.dataset.projectSiteId && link.startsWith("/dashboard/admin/")) {
      const target = new URL(link, location.origin);
      const modes = {"/dashboard/admin/timesheets": "timesheet", "/dashboard/admin/overtime": "overtime"};
      if (modes[target.pathname]) {
        target.pathname = "/dashboard/admin/projects/" + root.dataset.projectSiteId + "/work-time/" + modes[target.pathname];
        target.searchParams.delete("site_id");
        target.searchParams.delete("client_id");
        ["period_start", "period_end"].forEach((key) => target.searchParams.set(key, form.elements[key].value));
        link = target.pathname + target.search;
      }
    }
    return link.startsWith("/dashboard/") ? link : "";
  }

  function renderDetail(item, focus = false) {
    if (!item) {
      detail.innerHTML = '<div class="wtex-state">Exception tidak lagi tersedia. Refresh untuk membaca current state.</div>';
      return;
    }
    const deepLink = safeDeepLink(item.deep_link);
    let fallbackLink = "";
    const showManualFallback = item.owner_type === "overtime_evidence"
      || (item.owner_type === "overtime_authorization" && item.metadata?.allow_manual_fallback)
      || deepLink.includes("/overtime");
    if (deepLink && showManualFallback) {
      try {
        const fbUrl = new URL(deepLink, location.origin);
        fbUrl.searchParams.set("open_manual_fallback", "1");
        fallbackLink = fbUrl.pathname + fbUrl.search;
      } catch (_err) {}
    }
    const employeeLabel = item.employee_name
      ? `${item.employee_name}${item.employee_nik ? ` (${item.employee_nik})` : ""} · #${item.employee_id || "-"}`
      : `#${item.employee_id || "-"}`;
    const siteLabel = item.site_name
      ? `${item.site_name} (#${item.site_id || "-"})`
      : `#${item.client_id || "-"} / #${item.site_id || "-"}`;
    detail.innerHTML = `
      <div class="tso-card-head"><div><span class="muted">${escapeHtml(ownerLabels[item.owner_type] || item.owner_type)}</span><h3 id="wtexDetailTitle">${escapeHtml(item.title)}</h3></div><span class="tso-status is-${item.severity === "BLOCKER" ? "blocked" : "submitted"}">${escapeHtml(severityLabels[item.severity] || item.severity)}</span></div>
      <p>${escapeHtml(item.message)}</p>
      <div class="wtex-detail-grid">
        <div><span>Exception code</span><strong>${escapeHtml(item.exception_code)}</strong></div>
        <div><span>Lifecycle</span><strong>${escapeHtml(item.lifecycle)}</strong></div>
        <div><span>Source</span><strong>${escapeHtml(item.canonical_type)} #${escapeHtml(item.canonical_id)}</strong></div>
        <div><span>Source revision</span><strong>${escapeHtml(item.source_revision)}</strong></div>
        <div><span>Source updated / usia</span><strong>${escapeHtml(item.source_updated_at || "-")} · ${escapeHtml(ageLabel(item.source_updated_at))}</strong></div>
        <div><span>Exception key</span><strong>${escapeHtml(item.exception_key)}</strong></div>
        <div><span>Project / Site</span><strong>${escapeHtml(siteLabel)}</strong></div>
        <div><span>Employee / periode</span><strong>${escapeHtml(employeeLabel)} · ${escapeHtml(dateLabel(item))}</strong></div>
        <div><span>SLA</span><strong>${escapeHtml(item.sla_state)}${item.due_at ? ` · ${escapeHtml(item.due_at)}` : ""}</strong></div>
        <div><span>Escalation owner</span><strong>${escapeHtml(item.escalation_owner_type || "Tidak berlaku")}</strong></div>
        <div><span>Notification</span><strong>${escapeHtml(item.notification_delivery_state || "NOT_APPLICABLE")}</strong></div>
        <div><span>Next owner</span><strong>${escapeHtml(ownerLabels[item.next_owner_type] || item.next_owner_type)}</strong></div>
      </div>
      <div class="tso-source-card"><strong>Resolution contract</strong><span>Center tidak menyelesaikan exception. Perbaiki source pada owner canonical, lalu kembali dan Refresh.</span></div>
      <div class="tso-actions" style="margin-top:12px">${deepLink ? `<a class="btn primary" href="${escapeHtml(deepLink)}">Buka ${escapeHtml(ownerLabels[item.next_owner_type] || "owner canonical")}</a>` : '<span class="muted">Deep-link owner tidak tersedia.</span>'}${fallbackLink ? ` <a class="btn secondary" href="${escapeHtml(fallbackLink)}">Buka Fallback Manual</a>` : ""}</div>`;
    if (focus) detail.focus();
  }

  function selectItem(key, focus = false) {
    state.selectedKey = key;
    const item = state.items.find((candidate) => candidate.exception_key === key);
    renderList();
    renderDetail(item, focus);
    const url = new URL(window.location.href);
    if (key) url.searchParams.set("exception_key", key);
    else url.searchParams.delete("exception_key");
    history.replaceState({}, "", url);
  }

  function query(cursor = null) {
    const data = new FormData(form);
    const params = new URLSearchParams();
    for (const [key, value] of data.entries()) if (String(value).trim()) params.set(key, value);
    params.set("limit", "50");
    if (cursor) params.set("cursor", cursor);
    return params;
  }

  function syncFilterUrl() {
    const url = new URL(window.location.href);
    const data = new FormData(form);
    ["period_start", "period_end", "client_id", "site_id", "owner", "severity"].forEach((key) => {
      const value = String(data.get(key) || "").trim();
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    });
    history.replaceState({}, "", url);
  }

  async function load({append = false} = {}) {
    if (state.loading) return;
    state.loading = true;
    list.setAttribute("aria-busy", "true");
    if (!append) {
      syncFilterUrl();
      list.innerHTML = '<div class="wtex-state">Memuat exception…</div>';
      setStatus("Membaca current state dari owner canonical…");
    }
    try {
      const response = await fetch(`${apiUrl}?${query(append ? state.nextCursor : null)}`, {headers: {Accept: "application/json"}});
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || payload.ok === false) throw new Error(payload.message || `HTTP ${response.status}`);
      const data = payload.data || {};
      const incoming = Array.isArray(data.items) ? data.items : [];
      state.items = append ? [...state.items, ...incoming] : incoming;
      state.nextCursor = data.next_cursor || null;
      const requested = state.selectedKey || new URLSearchParams(location.search).get("exception_key");
      state.selectedKey = requested && state.items.some((item) => item.exception_key === requested) ? requested : null;
      renderList();
      renderDetail(state.selectedKey ? state.items.find((item) => item.exception_key === state.selectedKey) : null);
      setStatus(`${state.items.length} exception ditampilkan${state.nextCursor ? "; halaman berikutnya tersedia" : ""}.`, "ok");
    } catch (error) {
      if (!append) state.items = [];
      list.innerHTML = `<div class="wtex-state"><strong>Exception gagal dimuat</strong><span>${escapeHtml(error.message)}</span><button class="btn secondary" type="button" data-wtex-retry>Coba lagi</button></div>`;
      setStatus(error.message, "error");
    } finally {
      state.loading = false;
      list.setAttribute("aria-busy", "false");
    }
  }

  list.addEventListener("click", (event) => {
    const retry = event.target.closest("[data-wtex-retry]");
    if (retry) return load();
    const item = event.target.closest("[data-wtex-key]");
    if (item) selectItem(item.dataset.wtexKey, true);
  });
  detail.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !state.selectedKey) return;
    event.preventDefault();
    list.querySelector(`[data-wtex-key="${CSS.escape(state.selectedKey)}"]`)?.focus();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    state.selectedKey = null;
    state.nextCursor = null;
    load();
  });
  clientSelect?.addEventListener("change", () => {
    siteSelect.value = "";
    renderSites();
  });
  refresh.addEventListener("click", () => load());
  more.addEventListener("click", () => load({append: true}));

  const today = new Date();
  form.elements.period_end.value = today.toISOString().slice(0, 10);
  form.elements.period_start.value = new Date(today.getFullYear(), today.getMonth(), 1).toISOString().slice(0, 10);
  populateScope();
  const initial = new URLSearchParams(location.search);
  Object.entries(projectPeriod).forEach(([key, value]) => { if (!initial.get(key)) initial.set(key, value); });
  ["period_start", "period_end", "owner", "severity"].forEach((key) => {
    if (initial.get(key)) form.elements[key].value = initial.get(key);
  });
  if (clientSelect && initial.get("client_id") && clientSelect.options && [...clientSelect.options].some((option) => option.value === initial.get("client_id"))) {
    clientSelect.value = initial.get("client_id");
    renderSites();
  }
  if (siteSelect && initial.get("site_id")) {
    if (siteSelect.options) {
      if ([...siteSelect.options].some((option) => option.value === initial.get("site_id"))) {
        siteSelect.value = initial.get("site_id");
      }
    } else {
      siteSelect.value = initial.get("site_id");
    }
  }
  load();
})();
