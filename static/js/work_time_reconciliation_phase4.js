(() => {
  const root = document.querySelector("[data-wtrc-root]");
  if (!root || root.dataset.wtrcInitialized === "1") return;
  root.dataset.wtrcInitialized = "1";

  const apiUrl = root.dataset.apiUrl || "/api/work-time/reconciliation";
  const projectPeriod = JSON.parse(root.dataset.projectPeriod || "{}");
  const form = root.querySelector("[data-wtrc-filter-form]");
  const list = document.querySelector("[data-wtrc-list]");
  const detail = document.querySelector("[data-wtrc-detail]");
  const status = document.querySelector("[data-wtrc-status]");
  const more = document.querySelector("[data-wtrc-more]");
  const refresh = root.querySelector("[data-wtrc-refresh]");
  const exportLink = root.querySelector("[data-wtrc-export]");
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
  const labels = {
    BLOCKED: "Blocked",
    READY_FOR_PAYROLL: "Siap Payroll",
    PAYROLL_DRAFT: "Payroll Draft",
    PAYROLL_APPROVED_IMMUTABLE: "Approved immutable",
    PAYROLL_APPROVED_STALE_IMMUTABLE: "Approved stale · correction cycle",
  };

  function setStatus(message, tone = "") {
    status.textContent = message || "";
    status.classList.toggle("is-error", tone === "error");
    status.classList.toggle("is-ok", tone === "ok");
  }

  function populateScope() {
    if (!clientSelect || !siteSelect) return;
    clientSelect.innerHTML = '<option value="">Semua Client dalam scope</option>' + clients.map(
      (item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.name || `Client #${item.id}`)}</option>`,
    ).join("");
    renderSites();
  }

  function renderSites() {
    if (!clientSelect || !siteSelect) return;
    const selected = siteSelect.value;
    const clientId = Number(clientSelect.value || 0);
    const visible = clientId ? sites.filter((item) => Number(item.client_id) === clientId) : sites;
    siteSelect.innerHTML = '<option value="">Semua Site dalam scope</option>' + visible.map(
      (item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.name || `Site #${item.id}`)}</option>`,
    ).join("");
    if (visible.some((item) => String(item.id) === selected)) siteSelect.value = selected;
  }

  function query(cursor = null) {
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(form).entries()) if (String(value).trim()) params.set(key, value);
    params.set("limit", "50");
    if (cursor) params.set("cursor", cursor);
    return params;
  }

  function syncUrl() {
    const url = new URL(location.href);
    for (const [key, value] of new FormData(form).entries()) {
      if (String(value).trim()) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    if (state.selectedKey) url.searchParams.set("chain_key", state.selectedKey);
    else url.searchParams.delete("chain_key");
    history.replaceState({}, "", url);
    exportLink.href = `${apiUrl}/export.csv?${query()}`;
  }

  function renderKpis() {
    const values = {
      total: state.items.length,
      ready: state.items.filter((item) => item.authority_state === "READY_FOR_PAYROLL").length,
      approved: state.items.filter((item) => item.authority_state === "PAYROLL_APPROVED_IMMUTABLE").length,
      blocked: state.items.filter((item) => ["BLOCKED", "PAYROLL_APPROVED_STALE_IMMUTABLE"].includes(item.authority_state)).length,
    };
    Object.entries(values).forEach(([key, value]) => {
      const node = document.querySelector(`[data-wtrc-kpi="${key}"]`);
      if (node) node.textContent = String(value);
    });
  }

  function renderList() {
    if (!state.items.length) {
      list.innerHTML = `<div class="wtex-state"><strong>Belum ada chain yang cocok pada halaman ini.</strong><span>${state.nextCursor ? "Lanjutkan ke halaman berikutnya untuk menyelesaikan filter computed authority." : "Authority dibaca ulang langsung dari source canonical."}</span></div>`;
      renderKpis();
      more.hidden = !state.nextCursor;
      return;
    }
    list.innerHTML = state.items.map((item) => {
      const empTitle = item.employee_name
        ? `${item.employee_name}${item.employee_nik ? ` (${item.employee_nik})` : ""}`
        : `Employee #${item.employee_id}`;
      const oaSubmitted = Number(item.overtime?.authorization_submitted_count || 0);
      const oaConflict = Number(item.overtime?.authorization_conflict_count || 0);
      const oaAlert = oaConflict > 0
        ? `<span>${oaConflict} konflik OT</span>`
        : oaSubmitted > 0
          ? `<span>${oaSubmitted} tunggu PIC</span>`
          : "";
      return `
      <button class="wtex-item ${item.chain_key === state.selectedKey ? "is-selected" : ""}" type="button"
              data-wtrc-key="${escapeHtml(item.chain_key)}" aria-pressed="${item.chain_key === state.selectedKey}">
        <span class="wtex-item-head"><strong>${escapeHtml(empTitle)}</strong><span class="tso-status is-${item.authority_state.includes("BLOCKED") || item.authority_state.includes("STALE") ? "blocked" : "approved"}">${escapeHtml(labels[item.authority_state] || item.authority_state)}</span></span>
        <span>${escapeHtml(item.period_start)} — ${escapeHtml(item.period_end)}${item.site_name ? ` · ${escapeHtml(item.site_name)}` : ""}</span>
        <span class="wtex-item-meta"><span>Timesheet #${escapeHtml(item.timesheet.id)} v${escapeHtml(item.timesheet.version)}</span><span>OT lock #${escapeHtml(item.overtime.period_lock_id || "-")}</span><span>Payroll #${escapeHtml(item.payroll.id || "belum dibuat")}</span>${oaAlert}</span>
      </button>`;
    }).join("");
    more.hidden = !state.nextCursor;
    renderKpis();
  }

  function renderDetail(item, focus = false) {
    if (!item) {
      detail.innerHTML = '<div class="wtex-state">Pilih chain untuk melihat source authority dan rekonsiliasi Penggantian.</div>';
      return;
    }
    const coverage = item.duty_coverage_reconciliation;
    const scopeWarning = item.project_scope_blocker ? '<div class="tso-note is-error" role="alert">Payroll periode ini berada di luar konteks Project. Review melalui Payroll canonical; Project tidak menyatakan siap atau membuka data Payroll tersebut.</div>' : '';
    const history = Array.isArray(item.canonical_history) ? item.canonical_history : [];
    const historyHtml = history.length ? `<div class="tso-source-card"><strong>Riwayat canonical terbaru</strong>${history.map((event) =>
      `<span>${escapeHtml(event.created_at)} · ${escapeHtml(event.owner_type)} · ${escapeHtml(event.action)} · ${escapeHtml(event.from_status || "-")} → ${escapeHtml(event.to_status)}</span>`
    ).join("")}</div>` : '<div class="tso-source-card"><strong>Riwayat canonical</strong><span>Belum ada event history pada source.</span></div>';
    const coverageHtml = coverage ? `
      <div class="tso-source-card"><strong>Rekonsiliasi SO asal / pengganti</strong>
        <span>Case #${escapeHtml(coverage.case_id)} r${escapeHtml(coverage.case_revision)} · evidence #${escapeHtml(coverage.evidence_id)} · policy ${escapeHtml(coverage.policy_version)}</span>
        <span>SO asal #${escapeHtml(coverage.origin_employee_id)}: ${escapeHtml(coverage.origin_present_days)}/${escapeHtml(coverage.origin_scheduled_days)} hari, absent ${escapeHtml(coverage.origin_absent_days)}.</span>
        <span>SO pengganti #${escapeHtml(coverage.replacement_employee_id)}: ${escapeHtml(coverage.replacement_present_days)}/${escapeHtml(coverage.replacement_scheduled_days)} hari.</span>
        <span>Overtime #${escapeHtml(coverage.overtime_request_id)} · calculation v${escapeHtml(coverage.calculation_version)} · amount ${escapeHtml(coverage.approved_overtime_amount)}.</span>
        <span><strong>Tidak ada transfer gaji:</strong> salary_transfer=false; kompensasi tetap dimiliki Overtime.</span>
      </div>` : '<div class="tso-source-card"><strong>Duty Coverage</strong><span>Tidak ada evidence Penggantian pada Timesheet ini.</span></div>';
    const empHeading = item.employee_name
      ? `${item.employee_name}${item.employee_nik ? ` (${item.employee_nik})` : ""} · #${item.employee_id}`
      : `Employee #${item.employee_id}`;
    const oaSubmitted = Number(item.overtime?.authorization_submitted_count || 0);
    const oaConflict = Number(item.overtime?.authorization_conflict_count || 0);
    const oaUnmat = Number(item.overtime?.authorization_unmaterialized_count || 0);
    const oaStatusLine = (oaSubmitted || oaConflict || oaUnmat)
      ? `${oaSubmitted} tunggu PIC · ${oaConflict} konflik/blocked · ${oaUnmat} belum masuk klaim`
      : "Semua sinkron / nihil";
    detail.innerHTML = `
      <div class="tso-card-head"><div><span class="muted">${escapeHtml(item.contract_version)}${item.site_name ? ` · ${escapeHtml(item.site_name)}` : ""}</span><h3 id="wtrcDetailTitle">${escapeHtml(empHeading)}</h3></div><span class="tso-status is-${item.authority_state.includes("BLOCKED") || item.authority_state.includes("STALE") ? "blocked" : "approved"}">${escapeHtml(labels[item.authority_state] || item.authority_state)}</span></div>${scopeWarning}
      <div class="wtex-detail-grid">
        <div><span>Attendance</span><strong>${escapeHtml(item.attendance.state)} · ${escapeHtml(item.attendance.source_count)} source</strong></div>
        <div><span>Attendance IDs / contract</span><strong>${escapeHtml(item.attendance.source_ids.join(", ") || "-")} · ${escapeHtml(item.attendance.contract_version)}</strong></div>
        <div><span>Timesheet</span><strong>#${escapeHtml(item.timesheet.id)} v${escapeHtml(item.timesheet.version)} · ${escapeHtml(item.timesheet.status)}</strong></div>
        <div><span>Timesheet hari</span><strong>${escapeHtml(item.timesheet.summary.present_days)}/${escapeHtml(item.timesheet.summary.scheduled_work_days)} · absent ${escapeHtml(item.timesheet.summary.absent_days)}</strong></div>
        <div><span>Overtime lock</span><strong>#${escapeHtml(item.overtime.period_lock_id || "-")} v${escapeHtml(item.overtime.period_lock_version || "-")} · ${escapeHtml(item.overtime.period_status || "OPEN")}</strong></div>
        <div><span>Approved Overtime</span><strong>${escapeHtml(item.overtime.approved_request_count)} · amount ${escapeHtml(item.overtime.approved_amount)}</strong></div>
        <div><span>Otorisasi Auto-First</span><strong>${escapeHtml(oaStatusLine)}</strong></div>
        <div><span>Payroll</span><strong>#${escapeHtml(item.payroll.id || "-")} · ${escapeHtml(item.payroll.status || "belum dibuat")}</strong></div>
        <div><span>Payroll source</span><strong>${escapeHtml(item.payroll.official_source || "-")}</strong></div>
        <div><span>Authority snapshot</span><strong>${item.payroll.authority_snapshot_matches ? "MATCH" : "NOT_AVAILABLE_OR_STALE"}</strong></div>
        <div><span>Immutability / next action</span><strong>${item.payroll.immutable ? "IMMUTABLE" : "MUTABLE_DRAFT"} · ${escapeHtml(item.payroll.next_action)}</strong></div>
      </div>${coverageHtml}${historyHtml}`;
    if (focus) detail.focus();
  }

  function select(key, focus = false) {
    state.selectedKey = key;
    renderList();
    renderDetail(state.items.find((item) => item.chain_key === key), focus);
    syncUrl();
  }

  async function load({append = false} = {}) {
    if (state.loading) return;
    state.loading = true;
    list.setAttribute("aria-busy", "true");
    if (!append) {
      list.innerHTML = '<div class="wtex-state">Memuat rekonsiliasi…</div>';
      setStatus("Membaca authority canonical…");
    }
    try {
      const response = await fetch(`${apiUrl}?${query(append ? state.nextCursor : null)}`, {headers: {Accept: "application/json"}});
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || payload.ok === false) throw new Error(payload.message || `HTTP ${response.status}`);
      const data = payload.data || {};
      const incoming = Array.isArray(data.items) ? data.items : [];
      state.items = append ? [...state.items, ...incoming] : incoming;
      state.nextCursor = data.next_cursor || null;
      const requested = state.selectedKey || new URLSearchParams(location.search).get("chain_key");
      state.selectedKey = requested && state.items.some((item) => item.chain_key === requested) ? requested : null;
      renderList();
      renderDetail(state.items.find((item) => item.chain_key === state.selectedKey));
      syncUrl();
      setStatus(`${state.items.length} chain authority ditampilkan.`, "ok");
    } catch (error) {
      if (!append) state.items = [];
      list.innerHTML = `<div class="wtex-state"><strong>Rekonsiliasi gagal dimuat</strong><span>${escapeHtml(error.message)}</span><button class="btn secondary" type="button" data-wtrc-retry>Coba lagi</button></div>`;
      setStatus(error.message, "error");
    } finally {
      state.loading = false;
      list.setAttribute("aria-busy", "false");
    }
  }

  list.addEventListener("click", (event) => {
    if (event.target.closest("[data-wtrc-retry]")) return load();
    const item = event.target.closest("[data-wtrc-key]");
    if (item) select(item.dataset.wtrcKey, true);
  });
  detail.addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || !state.selectedKey) return;
    event.preventDefault();
    list.querySelector(`[data-wtrc-key="${CSS.escape(state.selectedKey)}"]`)?.focus();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    state.selectedKey = null;
    state.nextCursor = null;
    load();
  });
  clientSelect?.addEventListener("change", () => { siteSelect.value = ""; renderSites(); });
  refresh.addEventListener("click", () => load());
  more.addEventListener("click", () => load({append: true}));

  const today = new Date();
  form.elements.period_end.value = today.toISOString().slice(0, 10);
  form.elements.period_start.value = new Date(today.getFullYear(), today.getMonth(), 1).toISOString().slice(0, 10);
  populateScope();
  const initial = new URLSearchParams(location.search);
  Object.entries(projectPeriod).forEach(([key, value]) => { if (!initial.get(key)) initial.set(key, value); });
  ["period_start", "period_end", "authority_state"].forEach((key) => {
    if (initial.get(key)) form.elements[key].value = initial.get(key);
  });
  if (clientSelect && initial.get("client_id") && clientSelect.options && [...clientSelect.options].some((option) => option.value === initial.get("client_id"))) {
    clientSelect.value = initial.get("client_id");
    renderSites();
  }
  if (siteSelect && initial.get("site_id")) {
    if (siteSelect.options) {
      if ([...siteSelect.options].some((option) => option.value === initial.get("site_id"))) siteSelect.value = initial.get("site_id");
    } else {
      siteSelect.value = initial.get("site_id");
    }
  }
  load();
})();
