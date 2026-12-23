/* Dashboard Client v2: one project context, one approval inbox, one UI contract. */
(function () {
  "use strict";

  const body = document.body;
  if (!body || body.dataset.clientDashboardContract !== "v2") return;

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const pageButtons = Array.from(document.querySelectorAll("[data-client-nav]"));
  const pages = Array.from(document.querySelectorAll("[data-client-page]"));
  const pageByLegacyPane = { 0: "overview", 1: "work", 2: "people", 3: "attendance", 4: "modules", 5: "modules", 6: "settings" };
  let activePage = "overview";
  let overtimeRows = [];
  let overtimeHistoryRows = [];
  let overtimeAuthorizationRows = [];
  let overtimeLoaded = false;
  let overtimeHistoryLoaded = false;
  let overtimeAuthorizationsLoaded = false;
  let overtimeDecision = null;
  let overtimeSelectedId = null;

  const escapeHtml = (value) => String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");

  const notify = (message, kind = "info") => {
    const target = document.getElementById("clientFlash");
    if (!target) return;
    target.textContent = message || "";
    target.dataset.kind = kind;
    target.style.color = kind === "error" ? "var(--client-danger)" : kind === "success" ? "var(--client-success)" : "var(--client-muted)";
    if (message) window.setTimeout(() => { if (target.textContent === message) target.textContent = ""; }, 5000);
  };

  async function requestJson(url, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
    if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
    const response = await fetch(url, { ...options, headers });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false) {
      const error = new Error(payload.message || "Permintaan tidak dapat diproses.");
      error.code = payload.code || payload.reason || "request_failed";
      error.status = response.status;
      throw error;
    }
    return payload;
  }

  function openModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("modal-open");
    modal.querySelector("input, select, textarea, button")?.focus();
  }

  function closeModal(id) {
    const modal = document.getElementById(id);
    if (!modal) return;
    modal.setAttribute("aria-hidden", "true");
    if (!document.querySelector('.modal[aria-hidden="false"]')) document.body.classList.remove("modal-open");
  }

  function setActivePage(page, persist = true) {
    const validPage = pages.some((item) => item.dataset.clientPage === page) ? page : "overview";
    activePage = validPage;
    pages.forEach((item) => { item.hidden = item.dataset.clientPage !== validPage; });
    pageButtons.forEach((button) => {
      const isActive = button.dataset.clientNav === validPage;
      button.classList.toggle("is-active", isActive);
      if (isActive) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
    });
    if (persist) {
      try { window.localStorage.setItem("client_active_page", validPage); } catch (_) {}
    }
    if (validPage === "work" || validPage === "overview") loadOvertime(false);
  }

  function initNavigation() {
    pageButtons.forEach((button) => button.addEventListener("click", () => setActivePage(button.dataset.clientNav || "overview")));
    const initialPane = Number(body.dataset.initialTab || "0");
    const initialPage = pageByLegacyPane[initialPane] || "overview";
    setActivePage(initialPage, false);
  }

  function initModals() {
    document.querySelectorAll("[data-modal-open]").forEach((button) => button.addEventListener("click", () => openModal(button.dataset.modalOpen)));
    document.querySelectorAll("[data-modal-close]").forEach((button) => button.addEventListener("click", () => closeModal(button.dataset.modalClose)));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") document.querySelectorAll('.modal[aria-hidden="false"]').forEach((modal) => closeModal(modal.id));
    });
  }

  function initHeaderClock() {
    const headerTarget = document.getElementById("clientHeaderClock");
    const picTarget = document.getElementById("clientPicClock");
    if (!headerTarget && !picTarget) return;
    const update = () => {
      const now = new Date();
      if (headerTarget) headerTarget.textContent = new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeStyle: "short" }).format(now);
      if (picTarget) picTarget.textContent = new Intl.DateTimeFormat("id-ID", { hour: "2-digit", minute: "2-digit", hour12: false }).format(now);
    };
    update();
    window.setInterval(update, 30000);
  }

  function initLanguageSwitch() {
    const buttons = Array.from(document.querySelectorAll("[data-lang-value]"));
    if (!buttons.length) return;
    let current = "id";
    try { current = window.localStorage.getItem("client_language") || "id"; } catch (_) {}
    const render = () => buttons.forEach((button) => button.setAttribute("aria-pressed", button.dataset.langValue === current ? "true" : "false"));
    buttons.forEach((button) => button.addEventListener("click", () => {
      current = button.dataset.langValue || "id";
      try { window.localStorage.setItem("client_language", current); } catch (_) {}
      render();
    }));
    render();
  }

  function initEmployeeDirectory() {
    const search = document.getElementById("employeeSearch");
    const rows = Array.from(document.querySelectorAll("[data-employee-row]"));
    const result = document.getElementById("employeeResultCount");
    const activeTable = document.getElementById("employee-table");
    const pager = document.createElement("div");
    pager.className = "activity-pagination employee-pagination";
    pager.innerHTML = '<button class="icon-button" type="button" data-employee-page="prev" aria-label="Employee sebelumnya">‹</button><span data-employee-page-label></span><button class="icon-button" type="button" data-employee-page="next" aria-label="Employee berikutnya">›</button>';
    activeTable?.closest(".table-wrap")?.after(pager);
    let page = 0;
    let showInactive = false;
    const apply = () => {
      const query = String(search?.value || "").trim().toLowerCase();
      const matching = rows.filter((row) => {
        const active = row.dataset.employeeActive === "1";
        const haystack = [row.dataset.employeeName, row.dataset.employeeEmail, row.dataset.employeeNip].join(" ").toLowerCase();
        return (!query || haystack.includes(query)) && (showInactive || active);
      });
      const pageCount = Math.max(1, Math.ceil(matching.length / 5));
      page = Math.min(page, pageCount - 1);
      matching.forEach((row, index) => { row.hidden = Math.floor(index / 5) !== page; });
      rows.filter((row) => !matching.includes(row)).forEach((row) => { row.hidden = true; });
      pager.hidden = showInactive || matching.length <= 5;
      const label = pager.querySelector("[data-employee-page-label]");
      if (label) label.textContent = `${page + 1} / ${pageCount}`;
      pager.querySelector('[data-employee-page="prev"]')?.toggleAttribute("disabled", page === 0);
      pager.querySelector('[data-employee-page="next"]')?.toggleAttribute("disabled", page >= pageCount - 1);
      const visible = Math.min(5, matching.length - page * 5);
      if (result) result.textContent = `${visible} employee ditampilkan`;
    };
    pager.querySelector('[data-employee-page="prev"]')?.addEventListener("click", () => { page = Math.max(0, page - 1); apply(); });
    pager.querySelector('[data-employee-page="next"]')?.addEventListener("click", () => { page += 1; apply(); });
    search?.addEventListener("input", () => { page = 0; apply(); });
    document.querySelectorAll("[data-client-employee-filter]").forEach((button) => button.addEventListener("click", () => {
      showInactive = button.dataset.clientEmployeeFilter === "inactive";
      document.querySelectorAll("[data-client-employee-filter]").forEach((item) => item.classList.toggle("button-primary", item === button));
      apply();
    }));
    document.querySelector("[data-client-show-inactive]")?.addEventListener("click", () => {
      const section = document.getElementById("employees-inactive");
      if (section) section.hidden = false;
      showInactive = true;
      apply();
    });
    document.querySelector("[data-client-hide-inactive]")?.addEventListener("click", () => {
      const section = document.getElementById("employees-inactive");
      if (section) section.hidden = true;
      showInactive = false;
      apply();
    });
    document.querySelectorAll("[data-employee-action]").forEach((button) => button.addEventListener("click", () => {
      const row = button.closest("[data-employee-row]");
      if (!row) return;
      if (button.dataset.employeeAction === "profile") openEmployeeProfile(row);
      if (button.dataset.employeeAction === "edit") openEmployeeEdit(row);
    }));
    apply();
  }

  function openEmployeeProfile(row) {
    const values = { nip: row.dataset.employeeNip, name: row.dataset.employeeName, email: row.dataset.employeeEmail, phone: row.dataset.employeePhone, address: row.dataset.employeeAddress, gender: row.dataset.employeeGender, marital: row.dataset.employeeMarital, notes: row.dataset.employeeNotes, status: row.dataset.employeeStatus };
    Object.entries(values).forEach(([key, value]) => {
      const field = document.querySelector(`[data-profile-field="${key}"]`);
      if (field) field.textContent = value || "-";
    });
    const subtitle = document.getElementById("employeeProfileSubtitle");
    if (subtitle) subtitle.textContent = values.email || values.nip || "Employee project";
    openModal("employeeProfileModal");
  }

  function openEmployeeEdit(row) {
    const form = document.getElementById("employeeEditForm");
    if (!form) return;
    form.action = row.dataset.updateUrl || "";
    const fields = { employee_number: row.dataset.employeeNip, name: row.dataset.employeeName, email: row.dataset.employeeEmail, no_hp: row.dataset.employeePhone, address: row.dataset.employeeAddress, gender: row.dataset.employeeGender, status_nikah: row.dataset.employeeMarital, notes: row.dataset.employeeNotes };
    Object.entries(fields).forEach(([name, value]) => { const input = form.elements[name]; if (input) input.value = value || ""; });
    openModal("employeeEditModal");
  }

  function initAttendance() {
    const buttons = Array.from(document.querySelectorAll("[data-client-attendance-view]"));
    const pages = new Map();
    const renderPage = (view) => {
      const table = document.querySelector(`[data-attendance-table="${view}"]`);
      if (!table) return;
      const rows = Array.from(table.querySelectorAll("tbody tr:not(.empty-row)"));
      const pageCount = Math.max(1, Math.ceil(rows.length / 5));
      const page = Math.min(pages.get(view) || 0, pageCount - 1);
      pages.set(view, page);
      rows.forEach((row, index) => { row.hidden = Math.floor(index / 5) !== page; });
      let pager = table.nextElementSibling;
      if (!pager?.classList.contains("attendance-pagination")) {
        pager = document.createElement("div");
        pager.className = "activity-pagination attendance-pagination";
        table.after(pager);
      }
      pager.hidden = rows.length <= 5 || table.hidden;
      pager.innerHTML = `<button class="icon-button" type="button" data-attendance-page="prev" aria-label="Sebelumnya" ${page === 0 ? "disabled" : ""}>‹</button><span>${page + 1} / ${pageCount}</span><button class="icon-button" type="button" data-attendance-page="next" aria-label="Berikutnya" ${page >= pageCount - 1 ? "disabled" : ""}>›</button>`;
      pager.querySelector('[data-attendance-page="prev"]')?.addEventListener("click", () => { pages.set(view, Math.max(0, page - 1)); renderPage(view); });
      pager.querySelector('[data-attendance-page="next"]')?.addEventListener("click", () => { pages.set(view, Math.min(pageCount - 1, page + 1)); renderPage(view); });
    };
    ["present", "absent"].forEach(renderPage);
    buttons.forEach((button) => button.addEventListener("click", () => {
      const view = button.dataset.clientAttendanceView;
      buttons.forEach((item) => item.classList.toggle("is-active", item === button));
      document.querySelectorAll("[data-attendance-table]").forEach((table) => {
        table.hidden = table.dataset.attendanceTable !== view;
        if (table.nextElementSibling?.classList.contains("attendance-pagination")) table.nextElementSibling.hidden = table.hidden;
      });
      pages.set(view, 0);
      renderPage(view);
    }));
    const form = document.getElementById("attendance-range-form");
    const message = document.getElementById("attendance-range-message");
    const tableBody = document.querySelector("#attendance-range-table tbody");
    if (!form || !tableBody) return;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const from = form.elements.from?.value || "";
      const to = form.elements.to?.value || "";
      if (!from || !to) { if (message) message.textContent = "Rentang tanggal wajib diisi."; return; }
      if (message) message.textContent = "Memuat data attendance...";
      try {
        const response = await fetch(`/client/attendance/records?${new URLSearchParams({ from, to })}`, { headers: { Accept: "application/json" } });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok || !payload.ok) throw new Error(payload.message || "Gagal memuat data attendance.");
        const records = Array.isArray(payload.data) ? payload.data : [];
        tableBody.innerHTML = records.length ? records.map((row) => `<tr><td><strong>${escapeHtml(row.employee || "-")}</strong></td><td>${escapeHtml(row.date || "-")}</td><td>${escapeHtml(row.check_in || "-")} / ${escapeHtml(row.check_out || "-")}</td><td>${escapeHtml(row.risk_level || "low")} · ${escapeHtml(row.risk_score || 0)}</td><td>${escapeHtml(row.method || "-")}</td></tr>`).join("") : '<tr class="empty-row"><td colspan="5">Tidak ada data pada rentang ini.</td></tr>';
        if (message) message.textContent = `${records.length} baris attendance ditampilkan.`;
      } catch (error) {
        tableBody.innerHTML = '<tr class="empty-row"><td colspan="5">Data attendance tidak dapat dimuat.</td></tr>';
        if (message) message.textContent = error.message || "Gagal memuat data attendance.";
      }
    });
  }

  function overtimeStatus(status) {
    const key = String(status || "").toLowerCase();
    return { submitted: "Menunggu review", approved: "Approved", rejected: "Rejected", draft: "Draft", cancelled: "Cancelled" }[key] || key || "-";
  }

  function statusClass(status) {
    const key = String(status || "").toLowerCase();
    return key === "approved" ? "is-success" : key === "rejected" || key === "cancelled" ? "is-danger" : key === "submitted" ? "is-warning" : "is-muted";
  }

  function overtimeTypeLabel(row) {
    const category = String(row?.overtime_category || "").toLowerCase();
    const labels = {
      shift_extension: "Penambahan jam shift",
      off_day_hours: "Jam pada hari off",
      holiday_hours: "Jam pada hari libur",
      duty_replacement: "Duty · Pengganti",
      duty_reinforcement: "Duty · Personel tambahan",
      duty_holiday: "Duty · Hari libur"
    };
    if (labels[category]) return labels[category];
    return String(row?.overtime_type || "hours").toLowerCase() === "duty" ? "Duty personel" : "Penambahan jam kerja";
  }

  function overtimeMinutesLabel(value) {
    const minutes = Math.max(0, Number(value || 0));
    const hours = Math.floor(minutes / 60);
    const remainder = minutes % 60;
    if (hours && remainder) return `${hours} jam ${remainder} menit`;
    if (hours) return `${hours} jam`;
    return `${remainder} menit`;
  }

  function overtimeDurationLabel(row, useCalculation = false) {
    const minutes = useCalculation && row?.calculation?.eligible_minutes != null
      ? row.calculation.eligible_minutes
      : row?.requested_minutes;
    const duration = overtimeMinutesLabel(minutes);
    return String(row?.overtime_type || "hours").toLowerCase() === "duty"
      ? `1 personel · ${duration}`
      : duration;
  }

  function overtimeActionLabel(action) {
    return ({ CREATE: "Dibuat", SUBMIT: "Diajukan", APPROVE: "Disetujui", REJECT: "Ditolak", CANCEL: "Dibatalkan" })[String(action || "").toUpperCase()] || String(action || "Perubahan");
  }

  function overtimePeriodState(row) {
    return String(row?.overtime_period_status || "open").toLowerCase() === "locked"
      ? { label: "Siap Payroll", className: "is-success" }
      : { label: "Menunggu lock periode", className: "is-warning" };
  }

  function renderOvertimeStats() {
    const pending = overtimeRows.filter((row) => String(row.status).toLowerCase() === "submitted").length
      + overtimeAuthorizationRows.filter((row) => String(row.status).toLowerCase() === "submitted").length;
    const approved = overtimeRows.filter((row) => String(row.status).toLowerCase() === "approved").length
      + overtimeAuthorizationRows.filter((row) => String(row.status).toLowerCase() === "approved" && !row.claim_request_id).length;
    const rejected = overtimeRows.filter((row) => String(row.status).toLowerCase() === "rejected").length;
    const minutes = overtimeRows.reduce((sum, row) => sum + Number(row.requested_minutes || 0), 0)
      + overtimeAuthorizationRows.filter((row) => !row.claim_request_id).reduce((sum, row) => sum + Number(row.requested_minutes || 0), 0);
    [["overtimePendingCount", pending], ["overtimeApprovedCount", approved], ["overtimeRejectedCount", rejected], ["overtimeMinutesCount", minutes], ["navOvertimeCount", pending], ["mobileOvertimeCount", pending], ["picOvertimeCount", pending]].forEach(([id, value]) => {
      document.querySelectorAll(`#${id}, [data-kpi-mirror-for="${id}"]`).forEach((target) => { target.textContent = value; });
    });
  }

  function initSiteCoordinates() {
    const longitude = document.getElementById("site-longitude");
    const latitude = document.getElementById("site-latitude");
    if (!longitude || !latitude || document.getElementById("clientUseCurrentLocation")) return;
    const row = document.createElement("div");
    row.className = "form-field form-field--full location-picker-row";
    row.innerHTML = '<button class="button button-secondary" type="button" id="clientUseCurrentLocation">Ambil koordinat di sini</button><span class="inline-message" id="clientLocationMessage" role="status"></span>';
    longitude.closest(".form-field")?.after(row);
    const button = row.querySelector("button");
    const message = row.querySelector(".inline-message");
    button?.addEventListener("click", () => {
      if (!navigator.geolocation) { if (message) message.textContent = "Geolocation tidak tersedia di perangkat ini."; return; }
      if (button) button.disabled = true;
      if (message) message.textContent = "Mengambil koordinat...";
      navigator.geolocation.getCurrentPosition((position) => {
        latitude.value = position.coords.latitude.toFixed(6);
        longitude.value = position.coords.longitude.toFixed(6);
        if (message) message.textContent = "Koordinat berhasil diambil.";
        if (button) button.disabled = false;
      }, (error) => {
        if (message) message.textContent = error.code === 1 ? "Izin lokasi ditolak." : "Koordinat tidak dapat diambil.";
        if (button) button.disabled = false;
      }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 });
    });
  }

  function initClientPhoto() {
    const modal = document.getElementById("clientPhotoModal");
    const cameraInput = document.getElementById("clientPhotoCameraInput");
    const fileInput = document.getElementById("clientPhotoFileInput");
    if (!modal || !cameraInput || !fileInput) return;
    document.querySelectorAll("[data-client-photo-open]").forEach((button) => button.addEventListener("click", () => openModal("clientPhotoModal")));
    document.querySelector("[data-client-photo-camera]")?.addEventListener("click", () => cameraInput.click());
    document.querySelector("[data-client-photo-file]")?.addEventListener("click", () => fileInput.click());
    const handleFile = async (event) => {
      const file = event.target?.files?.[0];
      if (!file) return;
      const formData = new FormData();
      if (csrfToken) formData.append("csrf_token", csrfToken);
      formData.append("avatar", file);
      try {
        const response = await fetch("/api/user/profile_photo", { method: "POST", body: formData });
        const payload = await response.json().catch(() => ({}));
        if (!response.ok || !payload.ok) throw new Error(payload.message || "Upload foto gagal.");
        const path = payload.path || URL.createObjectURL(file);
        document.querySelectorAll(".client-pic-avatar, #userAvatar").forEach((element) => { element.style.backgroundImage = `url('${path}')`; });
        closeModal("clientPhotoModal");
        notify("Foto profile berhasil diperbarui.", "success");
      } catch (error) {
        notify(error.message || "Upload foto gagal.", "error");
      } finally {
        cameraInput.value = "";
        fileInput.value = "";
      }
    };
    cameraInput.addEventListener("change", handleFile);
    fileInput.addEventListener("change", handleFile);
  }

  function initKpiMarquee() {
    document.querySelectorAll(".client-kpi-marquee .client-kpi-track").forEach((track) => {
      const source = track.querySelector(".client-kpi-grid");
      if (!source || track.dataset.marqueeReady) return;
      const clone = source.cloneNode(true);
      clone.classList.add("client-kpi-grid--clone");
      clone.setAttribute("aria-hidden", "true");
      clone.querySelectorAll("[id]").forEach((element) => {
        element.dataset.kpiMirrorFor = element.id;
        element.removeAttribute("id");
      });
      track.append(clone);
      track.dataset.marqueeReady = "1";
      const pause = () => { track.style.animationPlayState = "paused"; };
      const resume = () => { track.style.animationPlayState = "running"; };
      track.addEventListener("pointerenter", pause);
      track.addEventListener("pointerleave", resume);
      track.addEventListener("touchstart", pause, { passive: true });
      track.addEventListener("touchend", () => window.setTimeout(resume, 900), { passive: true });
    });
  }

  function initActivityPagination() {
    const list = document.getElementById("clientActivityList") || document.querySelector(".content-grid--overview-lower .compact-list");
    if (!list) return;
    const rows = Array.from(list.querySelectorAll(".compact-list-row"));
    if (rows.length <= 4) return;
    let pagination = document.getElementById("clientActivityPagination");
    if (!pagination) {
      pagination = document.createElement("div");
      pagination.id = "clientActivityPagination";
      pagination.className = "activity-pagination";
      pagination.setAttribute("aria-label", "Halaman activity");
      pagination.innerHTML = '<button class="icon-button" type="button" data-activity-page="prev" aria-label="Activity sebelumnya">‹</button><span id="clientActivityPageLabel"></span><button class="icon-button" type="button" data-activity-page="next" aria-label="Activity berikutnya">›</button>';
      list.after(pagination);
    }
    let page = 0;
    const pageCount = Math.ceil(rows.length / 4);
    const label = document.getElementById("clientActivityPageLabel");
    const render = () => {
      rows.forEach((row, index) => { row.hidden = Math.floor(index / 4) !== page; });
      if (label) label.textContent = `${page + 1} / ${pageCount}`;
      document.querySelector('[data-activity-page="prev"]')?.toggleAttribute("disabled", page === 0);
      document.querySelector('[data-activity-page="next"]')?.toggleAttribute("disabled", page >= pageCount - 1);
    };
    document.querySelector('[data-activity-page="prev"]')?.addEventListener("click", () => { page = Math.max(0, page - 1); render(); });
    document.querySelector('[data-activity-page="next"]')?.addEventListener("click", () => { page = Math.min(pageCount - 1, page + 1); render(); });
    render();
  }

  function renderOvertimeRows() {
    const target = document.getElementById("clientOvertimeRows");
    if (!target) return;
    const filter = String(document.getElementById("overtimeStatusFilter")?.value || "").toLowerCase();
    const rows = filter ? overtimeRows.filter((row) => String(row.status || "").toLowerCase() === filter) : overtimeRows;
    if (!rows.length) {
      target.innerHTML = '<tr class="empty-row"><td colspan="6">Tidak ada request lembur pada filter ini.</td></tr>';
      return;
    }
    target.innerHTML = rows.map((row) => {
      const actions = row.allowed_actions || {};
      const decisionButtons = [
        actions.approve ? `<button class="button button-primary button-status" type="button" data-overtime-decision="approve" data-overtime-id="${Number(row.id)}">Approve</button>` : "",
        actions.reject ? `<button class="button button-ghost button-status" type="button" data-overtime-decision="reject" data-overtime-id="${Number(row.id)}">Reject</button>` : ""
      ].join("");
      const actionMessage = actions.approval_routing_active
        ? "Diproses melalui Approval Routing"
        : ({ submitted: "Menunggu approver", draft: "Draft · belum diajukan", approved: "Sudah disetujui", rejected: "Ditolak", cancelled: "Dibatalkan" })[String(row.status || "").toLowerCase()] || "Tidak ada aksi";
      const actionButtons = decisionButtons || `<span class="muted">${escapeHtml(actionMessage)}</span>`;
      return `<tr data-overtime-row="${Number(row.id)}"><td><strong>${escapeHtml(row.employee_name || row.employee_email || "Employee")}</strong><small>${escapeHtml(row.employee_nip || "-")}</small></td><td>${escapeHtml(row.work_date || "-")}</td><td>${escapeHtml(overtimeTypeLabel(row))}</td><td>${escapeHtml(overtimeDurationLabel(row))}</td><td><span class="status-badge ${statusClass(row.status)}">${escapeHtml(overtimeStatus(row.status))}</span></td><td class="table-actions">${actionButtons}</td></tr>`;
    }).join("");
    target.querySelectorAll("[data-overtime-row]").forEach((rowElement) => rowElement.addEventListener("click", (event) => {
      if (event.target.closest("button")) return;
      const item = overtimeRows.find((row) => Number(row.id) === Number(rowElement.dataset.overtimeRow));
      if (item) renderOvertimeDetail(item);
    }));
    target.querySelectorAll("[data-overtime-decision]").forEach((button) => button.addEventListener("click", () => {
      const item = overtimeRows.find((row) => Number(row.id) === Number(button.dataset.overtimeId));
      if (item) openOvertimeDecision(item, button.dataset.overtimeDecision);
    }));
  }

  function renderOvertimeHistory() {
    const target = document.getElementById("overtimeHistoryList");
    if (!target) return;
    if (!overtimeHistoryRows.length) {
      target.innerHTML = '<div class="empty-state">Belum ada pengajuan lembur yang disetujui pada project ini.</div>';
      return;
    }
    target.innerHTML = overtimeHistoryRows.map((row) => {
      const periodState = overtimePeriodState(row);
      return `<button class="overtime-history-item" type="button" data-overtime-history-id="${Number(row.id)}"><span class="overtime-history-item__main"><strong>${escapeHtml(row.employee_name || row.employee_email || "Employee")}</strong><small>${escapeHtml(row.work_date || "-")} · ${escapeHtml(overtimeTypeLabel(row))}</small></span><span class="overtime-history-item__meta"><strong>${escapeHtml(overtimeDurationLabel(row, true))}</strong><span class="status-badge is-success">Approved</span><span class="status-badge ${periodState.className}">${periodState.label}</span></span></button>`;
    }).join("");
    target.querySelectorAll("[data-overtime-history-id]").forEach((button) => button.addEventListener("click", () => {
      const item = overtimeHistoryRows.find((row) => Number(row.id) === Number(button.dataset.overtimeHistoryId));
      if (item) renderOvertimeDetail(item);
    }));
  }

  function overtimeAuthorizationStatus(row) {
    const status = String(row?.status || "").toLowerCase();
    const live = String(row?.live_status || row?.lifecycle_stage || "").toLowerCase();
    const isPostDuty = row?.authorization_type === "duty" && String(row?.approval_timing || "").toLowerCase() === "post_checkout";
    if (status === "submitted") return isPostDuty ? "Duty darurat menunggu PIC" : "Menunggu PIC Client";
    if (row?.authorization_type === "duty" && live === "claim_created") return "Duty tercatat · menunggu payroll";
    if (isPostDuty && status === "approved") return "Post-Duty disetujui · tunggu Timesheet";
    if (row?.authorization_type === "duty" && status === "approved") return "Roster duty dibuat";
    if (live === "in_progress") return "Overtime berjalan";
    if (live === "over_cap") return "Plafon terlampaui · check-out";
    if (live === "claim_created") return "Klaim terkirim ke Admin";
    if (live === "claim_conflict") return "Konflik klaim · cek Admin";
    if (live === "policy_blocked") return "Terblokir aturan Policy";
    if (live === "checkout_recorded") return "Check-out tercatat";
    if (live === "no_overtime") return "Tidak ada kelebihan jam";
    if (status === "approved") return "Approved · aktif";
    return status || "-";
  }

  function renderOvertimeAuthorizations() {
    const target = document.getElementById("clientOvertimeAuthorizationRows");
    const postCheckoutTarget = document.getElementById("clientOvertimePostCheckoutRows");
    const postCheckoutRows = overtimeAuthorizationRows.filter((row) => String(row.approval_timing || "pre_checkout").toLowerCase() === "post_checkout");
    const preCheckoutRows = overtimeAuthorizationRows.filter((row) => String(row.approval_timing || "pre_checkout").toLowerCase() !== "post_checkout");
    if (postCheckoutTarget) {
      const visiblePc = postCheckoutRows.filter((row) => ["submitted", "approved", "rejected"].includes(String(row.status || "").toLowerCase()));
      const pcMeta = document.getElementById("overtimePostCheckoutMeta");
      const pendingPc = postCheckoutRows.filter((row) => String(row.status || "").toLowerCase() === "submitted").length;
      if (pcMeta) pcMeta.textContent = `${pendingPc} menunggu · ${postCheckoutRows.length} total`;
      if (!visiblePc.length) {
        postCheckoutTarget.innerHTML = '<tr class="empty-row"><td colspan="6">Tidak ada pengajuan lembur aktual atau duty darurat pada Site ini.</td></tr>';
      } else {
        const channelMap = { verbal: "Verbal", whatsapp: "WhatsApp", email: "Email", memo: "Memo", lainnya: "Lainnya" };
        postCheckoutTarget.innerHTML = visiblePc.map((row) => {
          const isPostDuty = row.authorization_type === "duty";
          const actions = row.allowed_actions || {};
          const approveLabel = isPostDuty ? "Approve 1 Duty" : "Approve penuh";
          const actionButtons = [
            actions.approve ? `<button class="button button-primary button-status" type="button" data-overtime-authorization-decision="approve" data-overtime-authorization-id="${Number(row.id)}">${approveLabel}</button>` : "",
            actions.reject ? `<button class="button button-ghost button-status" type="button" data-overtime-authorization-decision="reject" data-overtime-authorization-id="${Number(row.id)}">Reject</button>` : "",
          ].join("");
          const actualMinutes = Number(row.observed_minutes || row.actual_minutes || row.requested_minutes || 0);
          const checkinAt = row.source_snapshot?.checkin_at || "-";
          const checkoutAt = row.checkout_at || row.source_snapshot?.checkout_at || "-";
          const maxBadge = row.exceeds_policy_max ? `<span class="overtime-max-warning">Melebihi Cap Policy (${escapeHtml(overtimeMinutesLabel(row.policy_max_minutes || 0))})</span>` : "";
          const overdueBadge = row.is_overdue ? `<span class="overtime-sla-overdue">Overdue SLA (${escapeHtml(String(row.sla_hours || 48))}j)</span>` : "";
          const instr = `${escapeHtml(row.instructed_by_name || "-")} · ${escapeHtml(row.instructed_by_role || "-")} (${escapeHtml(channelMap[String(row.instruction_channel || "").toLowerCase()] || row.instruction_channel || "-")})`;
          const statusLabel = row.status === "rejected" ? "Ditolak PIC" : overtimeAuthorizationStatus(row);
          const badgeClass = row.status === "submitted" ? "is-warning" : row.status === "rejected" ? "is-danger" : "is-success";
          const policyInfo = row.policy_version ? `<small>Policy ${escapeHtml(row.policy_version)}</small>` : "";
          const rejectNote = row.status === "rejected" && row.rejection_reason ? `<small class="overtime-cap-warning">Alasan: ${escapeHtml(row.rejection_reason)}</small>` : "";
          const contextLine = isPostDuty
            ? `<span class="status-badge is-warning" style="font-size:10px;display:inline-block;margin-bottom:2px;">DARURAT / POST-DUTY</span><small>${escapeHtml(row.duty_mode_label || "1 hari duty")}${row.duty_shift_name ? ` · Ref: ${escapeHtml(row.duty_shift_name)} (${escapeHtml(row.scheduled_start || "--:--")}–${escapeHtml(row.scheduled_end || "--:--")})` : " · Pilih shift acuan saat approve"}</small><small>Tol. ${escapeHtml(String(row.duty_shortfall_tolerance_minutes ?? 90))}m · Cap ${escapeHtml(overtimeMinutesLabel(row.duty_maximum_minutes || 720))}</small>`
            : `<small>${escapeHtml(row.scheduled_start || "--:--")}–${escapeHtml(row.scheduled_end || "--:--")}${row.is_overnight ? " (+1)" : ""}</small>`;
          const incidentLine = row.incident_reference ? `<small>Ref insiden: ${escapeHtml(row.incident_reference)}</small>` : "";
          const replaceLine = isPostDuty && row.replacement_employee_name ? `<small>Menggantikan: ${escapeHtml(row.replacement_employee_name)}</small>` : "";
          return `<tr><td><strong>${escapeHtml(row.employee_name || row.employee_email || "Employee")}</strong><small>${escapeHtml(row.employee_nip || "-")}</small></td><td>${escapeHtml(row.work_date || "-")}${contextLine}</td><td><small>In: ${escapeHtml(checkinAt)}</small><small>Out: ${escapeHtml(checkoutAt)}</small></td><td><strong>${escapeHtml(overtimeMinutesLabel(actualMinutes))}</strong>${maxBadge}${policyInfo}</td><td><strong>${instr}</strong>${incidentLine}${replaceLine}<small>${escapeHtml(row.reason || "-")}</small>${rejectNote}</td><td><span class="status-badge ${badgeClass}">${escapeHtml(statusLabel)}</span>${overdueBadge}<div class="table-actions">${actionButtons || `<span class="muted">${escapeHtml(statusLabel)}</span>`}</div></td></tr>`;
        }).join("");
        postCheckoutTarget.querySelectorAll("[data-overtime-authorization-decision]").forEach((button) => button.addEventListener("click", () => {
          const item = overtimeAuthorizationRows.find((row) => Number(row.id) === Number(button.dataset.overtimeAuthorizationId));
          if (item) openOvertimeDecision(item, button.dataset.overtimeAuthorizationDecision, "authorization");
        }));
      }
    }
    if (!target) return;
    const visible = preCheckoutRows.filter((row) => ["submitted", "approved"].includes(String(row.status || "").toLowerCase()));
    if (!visible.length) {
      target.innerHTML = '<tr class="empty-row"><td colspan="5">Tidak ada otorisasi lembur aktif pada Site ini.</td></tr>';
      return;
    }
    target.innerHTML = visible.map((row) => {
      const actions = row.allowed_actions || {};
      const actionButtons = [
        actions.approve ? `<button class="button button-primary button-status" type="button" data-overtime-authorization-decision="approve" data-overtime-authorization-id="${Number(row.id)}">Approve</button>` : "",
        actions.reject ? `<button class="button button-ghost button-status" type="button" data-overtime-authorization-decision="reject" data-overtime-authorization-id="${Number(row.id)}">Reject</button>` : "",
      ].join("");
      const requestCap = Number(row.requested_minutes || 0);
      const approvedCap = Number(row.approved_minutes || 0);
      const actual = row.checkout_at ? Number(row.actual_minutes || 0) : Number(row.live_overtime_minutes || 0);
      const capLabel = row.status === "approved" ? `${overtimeMinutesLabel(approvedCap)} disetujui` : `${overtimeMinutesLabel(requestCap)} diminta`;
      const overtimeLive = row.status === "approved" ? overtimeMinutesLabel(actual) : "Menunggu approval";
      const overCap = Number(row.live_over_cap_minutes || row.over_cap_minutes || 0);
      const capWarning = overCap > 0 ? `<small class="overtime-cap-warning">Melebihi plafon ${escapeHtml(overtimeMinutesLabel(overCap))}; bagian ini tidak dihitung sebagai overtime disetujui.</small>` : "";
      const statusLabel = overtimeAuthorizationStatus(row);
      const badgeClass = row.status === "submitted" ? "is-warning" : row.live_status === "over_cap" ? "is-danger" : "is-success";
      const routeNote = actions.approval_routing_active ? "Diproses melalui Approval Routing" : "";
      const buttons = actionButtons || `<span class="muted">${escapeHtml(routeNote || statusLabel)}</span>`;
      return `<tr><td><strong>${escapeHtml(row.employee_name || row.employee_email || "Employee")}</strong><small>${escapeHtml(row.employee_nip || "-")}</small></td><td>${escapeHtml(row.work_date || "-")}<small>${escapeHtml(row.scheduled_start || "--:--")}–${escapeHtml(row.scheduled_end || "--:--")}</small></td><td>${escapeHtml(capLabel)}</td><td><strong>${escapeHtml(overtimeLive)}</strong>${capWarning}</td><td><span class="status-badge ${badgeClass}">${escapeHtml(statusLabel)}</span><div class="table-actions">${buttons}</div></td></tr>`;
    }).join("");
    target.querySelectorAll("tr").forEach((tr, index) => {
      const row = visible[index];
      if (!row || row.authorization_type !== "duty") return;
      const cells = tr.querySelectorAll("td");
      const mode = row.duty_mode_label || (row.duty_mode === "replacement" ? "Penggantian" : "Penambahan personel");
      if (cells[1]?.querySelector("small")) cells[1].querySelector("small").textContent = row.duty_shift_name
        ? row.duty_shift_name + " " + (row.duty_shift_start || "") + "–" + (row.duty_shift_end || "")
        : "Shift ditetapkan PIC saat approval";
      if (cells[2]) cells[2].textContent = "1 hari duty · " + mode;
      if (cells[3]) cells[3].textContent = row.generated_roster_id
        ? "Roster #" + Number(row.generated_roster_id) + " dibuat"
        : "Menunggu pilihan PIC";
    });
    target.querySelectorAll("[data-overtime-authorization-decision]").forEach((button) => button.addEventListener("click", () => {
      const item = overtimeAuthorizationRows.find((row) => Number(row.id) === Number(button.dataset.overtimeAuthorizationId));
      if (item) openOvertimeDecision(item, button.dataset.overtimeAuthorizationDecision, "authorization");
    }));
  }

  function renderOvertimeDetail(row) {
    const target = document.getElementById("clientOvertimeDetail");
    if (!target) return;
    overtimeSelectedId = Number(row.id);
    const history = Array.isArray(row.history) ? row.history : [];
    const historyText = history.length ? history.map((item) => `<div><span>${escapeHtml(overtimeActionLabel(item.action || item.status))}</span><strong>${escapeHtml(item.created_at || "-")}</strong></div>`).join("") : '<div><span>Histori</span><strong>Belum ada catatan</strong></div>';
    const calculation = row.calculation || {};
    const approvedCalculation = String(row.status || "").toLowerCase() === "approved" && calculation.eligible_minutes != null
      ? `<div><span>Durasi hasil kalkulasi</span><strong>${escapeHtml(overtimeMinutesLabel(calculation.eligible_minutes))}</strong></div>`
      : "";
    const actions = row.allowed_actions || {};
    const routingMessage = actions.approval_routing_active
      ? '<p class="approval-routing-note">Keputusan dilakukan melalui Approval Routing yang aktif.</p>'
      : "";
    const periodState = overtimePeriodState(row);
    const periodDetail = String(row.status || "").toLowerCase() === "approved"
      ? `<div><span>Periode Overtime</span><strong>${periodState.label}</strong></div>`
      : "";
    target.innerHTML = `<span class="eyebrow">Request #${Number(row.id)}</span><h3>${escapeHtml(row.employee_name || row.employee_email || "Employee")}</h3><p>${escapeHtml(row.reason || "Tidak ada alasan yang dicatat.")}</p><div class="detail-list"><div><span>Tanggal kerja</span><strong>${escapeHtml(row.work_date || "-")}</strong></div><div><span>Jenis</span><strong>${escapeHtml(overtimeTypeLabel(row))}</strong></div><div><span>Durasi / personel</span><strong>${escapeHtml(overtimeDurationLabel(row))}</strong></div><div><span>Status</span><strong>${escapeHtml(overtimeStatus(row.status))}</strong></div><div><span>Timesheet</span><strong>#${escapeHtml(row.timesheet_id || "-")}</strong></div>${approvedCalculation}${periodDetail}${historyText}</div>${routingMessage}<div class="approval-actions" data-detail-actions></div>`;
    const actionTarget = target.querySelector("[data-detail-actions]");
    if (actions.approve) actionTarget.insertAdjacentHTML("beforeend", `<button class="button button-primary button-status" type="button" data-overtime-decision="approve" data-overtime-id="${Number(row.id)}">Approve</button>`);
    if (actions.reject) actionTarget.insertAdjacentHTML("beforeend", `<button class="button button-ghost button-status" type="button" data-overtime-decision="reject" data-overtime-id="${Number(row.id)}">Reject</button>`);
    actionTarget.querySelectorAll("[data-overtime-decision]").forEach((button) => button.addEventListener("click", () => openOvertimeDecision(row, button.dataset.overtimeDecision)));
  }

  async function loadOvertime(force = false) {
    if (overtimeLoaded && overtimeHistoryLoaded && overtimeAuthorizationsLoaded && !force) return;
    const rowsTarget = document.getElementById("clientOvertimeRows");
    if (!rowsTarget) return;
    const historyTarget = document.getElementById("overtimeHistoryList");
    const authorizationTarget = document.getElementById("clientOvertimeAuthorizationRows");
    const loadInbox = force || !overtimeLoaded;
    const loadHistory = force || !overtimeHistoryLoaded;
    const loadAuthorizations = force || !overtimeAuthorizationsLoaded;
    if (loadInbox) rowsTarget.innerHTML = '<tr class="empty-row"><td colspan="6">Memuat request lembur...</td></tr>';
    if (loadHistory && historyTarget) historyTarget.innerHTML = '<div class="empty-state">Memuat riwayat lembur...</div>';
    if (loadAuthorizations && authorizationTarget) authorizationTarget.innerHTML = '<tr class="empty-row"><td colspan="5">Memuat otorisasi lembur...</td></tr>';
    const results = await Promise.allSettled([
      loadInbox ? requestJson("/api/overtime/requests?limit=200") : Promise.resolve(null),
      loadHistory ? requestJson("/api/overtime/requests?status=approved&limit=8") : Promise.resolve(null),
      loadAuthorizations ? requestJson("/api/overtime/authorizations?limit=100") : Promise.resolve(null)
    ]);
    const [inboxResult, historyResult, authorizationResult] = results;
    if (loadInbox && inboxResult.status === "fulfilled") {
      overtimeRows = Array.isArray(inboxResult.value?.data) ? inboxResult.value.data : [];
      overtimeLoaded = true;
      renderOvertimeStats();
      renderOvertimeRows();
      const meta = document.getElementById("overtimeListMeta");
      if (meta) meta.textContent = `${overtimeRows.length} request · project aktif`;
    } else if (loadInbox) {
      const error = inboxResult.reason;
      overtimeLoaded = false;
      rowsTarget.innerHTML = `<tr class="empty-row"><td colspan="6">${escapeHtml(error.message || "Gagal memuat request lembur.")}</td></tr>`;
      const meta = document.getElementById("overtimeListMeta");
      if (meta) meta.textContent = "Sinkronisasi gagal.";
    }
    if (loadHistory && historyTarget && historyResult.status === "fulfilled") {
      overtimeHistoryRows = Array.isArray(historyResult.value?.data) ? historyResult.value.data : [];
      overtimeHistoryLoaded = true;
      renderOvertimeHistory();
      const historyMeta = document.getElementById("overtimeHistoryMeta");
      if (historyMeta) historyMeta.textContent = `${overtimeHistoryRows.length} approved terbaru`;
    } else if (loadHistory && historyTarget) {
      overtimeHistoryLoaded = false;
      historyTarget.innerHTML = `<div class="empty-state">${escapeHtml(historyResult.reason?.message || "Riwayat lembur gagal dimuat.")}</div>`;
      const historyMeta = document.getElementById("overtimeHistoryMeta");
      if (historyMeta) historyMeta.textContent = "Sinkronisasi gagal.";
    }
    if (loadAuthorizations && authorizationTarget && authorizationResult.status === "fulfilled") {
      overtimeAuthorizationRows = Array.isArray(authorizationResult.value?.data) ? authorizationResult.value.data : [];
      overtimeAuthorizationsLoaded = true;
      renderOvertimeAuthorizations();
      renderOvertimeStats();
      const meta = document.getElementById("overtimeAuthorizationMeta");
      const preCount = overtimeAuthorizationRows.filter((row) => String(row.approval_timing || "pre_checkout").toLowerCase() !== "post_checkout").length;
      if (meta) meta.textContent = `${preCount} otorisasi · Site aktif`;
    } else if (loadAuthorizations && authorizationTarget) {
      overtimeAuthorizationsLoaded = false;
      authorizationTarget.innerHTML = `<tr class="empty-row"><td colspan="5">${escapeHtml(authorizationResult.reason?.message || "Otorisasi overtime gagal dimuat.")}</td></tr>`;
      const meta = document.getElementById("overtimeAuthorizationMeta");
      if (meta) meta.textContent = "Sinkronisasi gagal.";
    }
    if (overtimeSelectedId) {
      const selected = overtimeRows.find((row) => Number(row.id) === overtimeSelectedId)
        || overtimeHistoryRows.find((row) => Number(row.id) === overtimeSelectedId);
      if (selected) renderOvertimeDetail(selected);
    }
  }

  function openOvertimeDecision(row, action, kind = "request") {
    overtimeDecision = { id: Number(row.id), action, kind, row };
    const subtitle = document.getElementById("overtimeDecisionSubtitle");
    const title = document.getElementById("overtimeDecisionTitle");
    const policyNote = document.getElementById("overtimeDecisionPolicyNote");
    const submit = document.getElementById("overtimeDecisionSubmit");
    if (title) title.textContent = action === "approve" ? "Setujui pengajuan lembur" : "Tolak pengajuan lembur";
    if (policyNote) policyNote.textContent = action === "approve"
      ? kind === "authorization"
        ? "Persetujuan menetapkan durasi maksimum. Jam aktual dicatat dari Attendance checkout dan klaim Payroll dibentuk setelah Timesheet approved."
        : "Approve menjalankan kalkulasi Overtime sesuai policy tenant; Payroll menunggu periode Overtime dikunci."
      : "Alasan penolakan wajib diisi dan akan masuk ke histori keputusan.";
    if (subtitle) subtitle.textContent = kind === "authorization"
      ? `${row.employee_name || row.employee_email || "Employee"} · ${row.work_date || "-"} · batas ${overtimeMinutesLabel(row.requested_minutes)}`
      : `${row.employee_name || row.employee_email || "Employee"} · ${row.work_date || "-"} · ${overtimeTypeLabel(row)} · ${overtimeDurationLabel(row)}`;
    if (submit) { submit.textContent = action === "approve" ? "Approve request" : "Reject request"; submit.classList.toggle("button-primary", action === "approve"); }
    const note = document.getElementById("overtimeDecisionNote");
    if (note) { note.value = ""; note.required = action === "reject"; }
    const dutyFields = document.getElementById("overtimeDutyApprovalFields");
    const dutySelect = document.getElementById("overtimeDutyApprovalTarget");
    const dutyLabel = document.getElementById("overtimeDutyApprovalLabel");
    const dutyHelp = document.getElementById("overtimeDutyApprovalHelp");
    const isPostCheckout = kind === "authorization" && String(row.approval_timing || "pre_checkout").toLowerCase() === "post_checkout";
    const isPostDuty = kind === "authorization" && row.authorization_type === "duty" && isPostCheckout;
    const isDutyApproval = kind === "authorization" && row.authorization_type === "duty" && action === "approve";
    if (dutyFields) dutyFields.hidden = !isDutyApproval;
    if (dutySelect) {
      dutySelect.disabled = !isDutyApproval;
      dutySelect.required = isDutyApproval;
      const candidates = row.duty_options?.replacement_candidates || [];
      const shifts = row.duty_options?.site_shifts || [];
      if (row.duty_mode === "replacement" && (candidates.length > 0 || !isPostDuty)) {
        dutySelect.dataset.dutySelection = "replacement";
        if (dutyLabel) dutyLabel.textContent = "Pegawai yang roster/shift-nya digantikan";
        if (dutyHelp) dutyHelp.textContent = isPostDuty
          ? "Shift pemohon mengikuti roster pegawai ini (atau pilih Shift acuan bila perlu); roster historis tidak diubah."
          : "Shift requester mengikuti roster pegawai ini; ketidakhadirannya tetap dicatat terpisah.";
        if (dutyHelp && !candidates.length) dutyHelp.textContent = "Tidak ada roster Employee yang dapat dipilih pada tanggal ini. Pengajuan perlu ditinjau sebelum approval.";
        dutySelect.innerHTML = '<option value="">Pilih pegawai dengan roster aktif</option>' + candidates.map((item) =>
          '<option value="' + Number(item.employee_id) + '">' + escapeHtml(item.name) + ' (' + escapeHtml(item.nip || "-") + ') · ' + escapeHtml(item.shift_name) + ' ' + escapeHtml(item.start_time || "") + "–" + escapeHtml(item.end_time || "") + '</option>'
        ).join("");
      } else {
        dutySelect.dataset.dutySelection = "shift";
        if (dutyLabel) dutyLabel.textContent = isPostDuty ? "Shift Site acuan durasi 1 hari duty" : "Shift Site untuk penambahan personel";
        if (dutyHelp) dutyHelp.textContent = isPostDuty
          ? `Pilih Shift Site sebagai acuan target jam duty (toleransi ${row.duty_shortfall_tolerance_minutes ?? 90} menit, cap ${overtimeMinutesLabel(row.duty_maximum_minutes || 720)}). Roster historis tidak diubah.`
          : "Roster tambahan pemohon dibuat pada tanggal duty setelah approval.";
        if (dutyHelp && !shifts.length) dutyHelp.textContent = "Tidak ada Shift Site aktif yang tersedia untuk tanggal ini.";
        dutySelect.innerHTML = '<option value="">Pilih Shift Site aktif</option>' + shifts.map((item) =>
          '<option value="' + Number(item.id) + '">' + escapeHtml(item.name) + ' · ' + escapeHtml(item.start_time || "") + "–" + escapeHtml(item.end_time || "") + '</option>'
        ).join("");
      }
    }
    const presetsEl = document.getElementById("overtimeRejectPresets");
    if (presetsEl) presetsEl.hidden = !(isPostCheckout && action === "reject");
    if (isPostDuty) {
      const actualMin = Number(row.observed_minutes || row.actual_minutes || row.requested_minutes || 0);
      if (title) title.textContent = action === "approve" ? "Setujui 1 hari duty susulan / darurat" : "Tolak duty darurat";
      if (subtitle) subtitle.textContent = `${row.employee_name || row.employee_email || "Employee"} · ${row.work_date || "-"} · hadir ${overtimeMinutesLabel(actualMin)} · ${row.duty_mode_label || "Duty"}`;
      if (policyNote) policyNote.textContent = action === "approve"
        ? `Pilih Shift Site acuan untuk menetapkan target jam duty. Bukti absensi (${overtimeMinutesLabel(actualMin)}) dievaluasi di Timesheet dengan toleransi ${row.duty_shortfall_tolerance_minutes ?? 90} menit (perubahan bukti akan memblokir approval). Roster historis tidak diubah.`
        : "Pilih alasan cepat atau tulis alasan penolakan manual. Keputusan dicatat ke histori audit.";
    } else if (isPostCheckout) {
      const actualMin = Number(row.observed_minutes || row.actual_minutes || row.requested_minutes || 0);
      if (title) title.textContent = action === "approve" ? "Setujui lembur aktual (penuh)" : "Tolak lembur aktual";
      if (subtitle) subtitle.textContent = `${row.employee_name || row.employee_email || "Employee"} · ${row.work_date || "-"} · aktual ${overtimeMinutesLabel(actualMin)} (all-or-nothing)`;
      if (policyNote) policyNote.textContent = action === "approve"
        ? `Durasi aktual penuh (${overtimeMinutesLabel(actualMin)}) dikunci dari bukti absensi. ${row.exceeds_policy_max ? "Catatan: durasi melebihi batas harian policy; perhitungan akhir tetap mengikuti policy Overtime. " : ""}Perubahan bukti absensi akan memblokir approval secara otomatis.`
        : "Pilih alasan cepat atau tulis alasan penolakan manual. Pengajuan akan tercatat dalam histori audit.";
    } else if (kind === "authorization" && row.authorization_type === "duty") {
      if (subtitle) subtitle.textContent = (row.employee_name || row.employee_email || "Employee") + " · " + (row.work_date || "-") + " · " + (row.duty_mode_label || "1 hari duty");
      if (policyNote) policyNote.textContent = action === "approve"
        ? (row.duty_mode === "replacement"
          ? "Pilih pegawai yang memiliki roster pada tanggal tersebut. Shift pemohon mengikuti shift roster itu; pegawai yang absen tetap tidak diubah."
          : "Pilih Shift Site aktif. Setelah approval, sistem membuat roster satu hari untuk pemohon.")
        : "Alasan penolakan wajib diisi dan tercatat pada histori otorisasi duty.";
    }
    openModal("overtimeDecisionModal");
  }

  function initOvertime() {
    document.getElementById("overtimeRefresh")?.addEventListener("click", () => loadOvertime(true));
    document.getElementById("overtimeReload")?.addEventListener("click", () => loadOvertime(true));
    document.getElementById("overtimeHistoryReload")?.addEventListener("click", () => loadOvertime(true));
    document.getElementById("overtimeAuthorizationReload")?.addEventListener("click", () => loadOvertime(true));
    document.getElementById("overtimePostCheckoutReload")?.addEventListener("click", () => loadOvertime(true));
    document.querySelectorAll("[data-ot-reject-preset]").forEach((btn) => btn.addEventListener("click", () => {
      const note = document.getElementById("overtimeDecisionNote");
      if (note) { note.value = btn.dataset.otRejectPreset || ""; note.focus(); }
    }));
    document.getElementById("overtimeHistoryViewAll")?.addEventListener("click", () => {
      const filter = document.getElementById("overtimeStatusFilter");
      if (filter) filter.value = "approved";
      renderOvertimeRows();
      document.getElementById("clientOvertimeTable")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    document.getElementById("overtimeStatusFilter")?.addEventListener("change", renderOvertimeRows);
    document.getElementById("overtimeDecisionForm")?.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!overtimeDecision) return;
      const button = document.getElementById("overtimeDecisionSubmit");
      const note = document.getElementById("overtimeDecisionNote")?.value || "";
      if (overtimeDecision.action === "reject" && !note.trim()) {
        document.getElementById("overtimeDecisionNote")?.focus();
        notify("Alasan penolakan wajib diisi.", "error");
        return;
      }
      if (button) button.disabled = true;
      try {
        const payload = { note };
        const dutyTarget = document.getElementById("overtimeDutyApprovalTarget");
        if (overtimeDecision.kind === "authorization" && overtimeDecision.row?.authorization_type === "duty" && overtimeDecision.action === "approve") {
          if (!dutyTarget?.value) {
            dutyTarget?.focus();
            notify("Pilih pegawai pengganti atau Shift Site untuk duty ini.", "error");
            if (button) button.disabled = false;
            return;
          }
          if (dutyTarget.dataset.dutySelection === "replacement") payload.duty_target_employee_id = Number(dutyTarget.value);
          else payload.duty_shift_id = Number(dutyTarget.value);
        }
        const base = overtimeDecision.kind === "authorization" ? "/api/overtime/authorizations" : "/api/overtime/requests";
        await requestJson(`${base}/${overtimeDecision.id}/${overtimeDecision.action}`, { method: "POST", body: JSON.stringify(payload) });
        closeModal("overtimeDecisionModal");
        notify("Keputusan overtime berhasil disimpan.", "success");
        overtimeDecision = null;
        await loadOvertime(true);
      } catch (error) {
        notify(error.code === "approval_routing_required" ? "Request ini wajib diputuskan melalui Approval Routing." : (error.message || "Keputusan overtime gagal disimpan."), "error");
      } finally {
        if (button) button.disabled = false;
      }
    });
  }

  function initCapabilityForm() {
    const form = document.getElementById("clientCapabilityForm");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const message = document.getElementById("clientCapabilityMessage");
      const button = document.getElementById("clientCapabilitySaveBtn");
      const capabilities = {};
      form.querySelectorAll("[data-client-cap-toggle]").forEach((input) => { if (input.name) capabilities[input.name] = Boolean(input.checked); });
      if (button) button.disabled = true;
      if (message) message.textContent = "Menyimpan Employee Capability...";
      try {
        const payload = await requestJson("/api/admin/employee-capabilities/settings", { method: "POST", body: JSON.stringify({ scope_type: "SITE", site_id: Number(form.dataset.siteId || body.dataset.siteId || 0), effective_from: form.dataset.effectiveFrom || "", status: "active", capabilities, expected_revision: form.dataset.revision ? Number(form.dataset.revision) : null }) });
        if (payload.data?.revision !== undefined) form.dataset.revision = String(payload.data.revision);
        if (message) { message.textContent = payload.message || "Employee Capability berhasil disimpan."; message.className = "inline-message is-success"; }
      } catch (error) {
        if (message) { message.textContent = error.message || "Employee Capability gagal disimpan."; message.className = "inline-message is-error"; }
      } finally { if (button) button.disabled = false; }
    });
  }

  function initPasswordForm() {
    const form = document.getElementById("changePasswordForm");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const message = document.getElementById("changePasswordMessage");
      const data = Object.fromEntries(new FormData(form).entries());
      if (data.new_password !== data.new_password2) { if (message) message.textContent = "Konfirmasi password baru tidak sama."; return; }
      try {
        const payload = await requestJson("/api/auth/change_password", { method: "POST", body: JSON.stringify(data) });
        if (message) { message.textContent = payload.message || "Password berhasil diperbarui."; message.className = "inline-message is-success"; }
        form.reset();
      } catch (error) {
        if (message) { message.textContent = error.message || "Password gagal diperbarui."; message.className = "inline-message is-error"; }
      }
    });
  }

  /* Compatibility-only archival shape: no Payroll calculation is executed by Client Dashboard v2.
     Canonical Timesheet + Overtime remains the only official source for downstream Payroll. */
  function payrollDryRunDetail(record) {
    const officialSource = "approved_timesheet_and_overtime"; // Official Source
    const workPlan = record?.work_plan || {};
    return { official_source: officialSource, label: "Work Plan Working", under_minimum_work_days: Number(workPlan.under_minimum_work_days || 0), deduction_label: "Potongan Kurang Minimum" };
  }

  function init() {
    initNavigation();
    initModals();
    initHeaderClock();
    initSiteCoordinates();
    initClientPhoto();
    initKpiMarquee();
    initActivityPagination();
    initLanguageSwitch();
    initEmployeeDirectory();
    initAttendance();
    initOvertime();
    initCapabilityForm();
    initPasswordForm();
    document.querySelectorAll("[data-client-work-tab]").forEach((button) => button.addEventListener("click", () => {
      const tab = button.dataset.clientWorkTab;
      document.querySelectorAll("[data-client-work-tab]").forEach((item) => { item.classList.toggle("is-active", item === button); item.setAttribute("aria-selected", item === button ? "true" : "false"); });
      document.querySelectorAll("[data-client-work-panel]").forEach((panel) => { panel.hidden = panel.dataset.clientWorkPanel !== tab; });
    }));
    window.ClientDashboard = { setPage: setActivePage, refreshOvertime: () => loadOvertime(true), payrollDryRunDetail };
  }

  document.addEventListener("DOMContentLoaded", init, { once: true });
})();
