(function(){
function init(){
  const pageRoot = document.querySelector("[data-v2-page]");
  if (!pageRoot) return;
  if (pageRoot.dataset.v2PageInitialized === "1") return;
  pageRoot.dataset.v2PageInitialized = "1";

  const pageKey = pageRoot.dataset.v2Page || "";
  initDatePickers();
  const data = window.__EMPLOYEE_DASHBOARD_V2__ || {};
  const sharedUtils = window.EmployeeV2Utils || {};
  const api = window.EmployeeV2Api || {};
  const lifecycle = window.EmployeeV2Lifecycle || {};
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const networkBanner = document.querySelector("[data-v2-network-banner]");
  const lsk = "employee_v2_attendance_live_selfie";
  const pak = "employee_v2_attendance_pending_action";
  const MAX_ATTENDANCE_SELFIE_EDGE = 960;
  const ATTENDANCE_ENTRY_LOADING_MAX_MS = 15_000;
  const ATTENDANCE_SELFIE_HANDOFF_MIN_MS = 5_000;
  const grk = "employee_v2_guardtour_parent_route_id";
  const gsp = ["guardtur_map", "guardtur_scanner", "guardtur_report"];
  const A = pageKey === "selfie" || pageKey.startsWith("attendance");
  const O = pageKey === "emergency" || pageKey.startsWith("patrol");
  const G = pageKey.startsWith("guardtur");
  const P = pageKey.startsWith("personal");
  const STATUS_LABELS = {
    approved: "Approved",
    available: "Available",
    clear: "Clear",
    disabled: "Disabled",
    done: "Done",
    draft: "Draft",
    empty: "Empty",
    missed: "Missed",
    open: "Open",
    pending: "Pending",
    queued: "Queued",
    rejected: "Rejected",
    resolved: "Resolved",
    verified: "Verified",
    wait: "Wait",
  };
  let lastPosition = null;
  const attendanceReadinessByAction = {};
  let cameraStream = null;
  let qrStream = null;
  let cameraFacing = "user";
  function qs(selector){
    return window.EmployeeV2GroupShell?.qs?.(selector) || document.querySelector(selector);
  }

  function qsa(selector){
    return window.EmployeeV2GroupShell?.qsa?.(selector) || Array.from(document.querySelectorAll(selector));
  }

  function isoToDisplayDate(value){
    const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    return match ? `${match[3]}-${match[2]}-${match[1]}` : "";
  }

  function displayToIsoDate(value){
    const raw = String(value || "").trim();
    const display = raw.match(/^(\d{2})-(\d{2})-(\d{4})$/);
    if (display) {
      const candidate = `${display[3]}-${display[2]}-${display[1]}`;
      const parsed = new Date(`${candidate}T00:00:00Z`);
      return parsed.getUTCFullYear() === Number(display[3])
        && parsed.getUTCMonth() + 1 === Number(display[2])
        && parsed.getUTCDate() === Number(display[1]) ? candidate : "";
    }
    return /^\d{4}-\d{2}-\d{2}$/.test(raw) ? raw : "";
  }

  function formatDatePickerInput(input){
    const digits = String(input.value || "").replace(/\D/g, "").slice(0, 8);
    const parts = [];
    if (digits.length > 0) parts.push(digits.slice(0, 2));
    if (digits.length > 2) parts.push(digits.slice(2, 4));
    if (digits.length > 4) parts.push(digits.slice(4, 8));
    input.value = parts.join("-");
  }

  function initDatePickers(){
    qsa("[data-date-picker]").forEach((field) => {
      if (field.dataset.datePickerInitialized === "1") return;
      const display = field.querySelector("[data-date-picker-display]");
      const native = field.querySelector("[data-date-picker-native]");
      const trigger = field.querySelector("[data-date-picker-trigger]");
      if (!display || !native || !trigger) return;
      field.dataset.datePickerInitialized = "1";
      const syncValidity = () => {
        const value = displayToIsoDate(display.value);
        display.setCustomValidity(display.value.trim() && !value ? "Gunakan format DD-MM-YYYY yang valid." : "");
        field.classList.toggle("is-invalid", Boolean(display.value.trim() && !value));
        if (value) native.value = value;
      };
      display.addEventListener("input", () => {
        formatDatePickerInput(display);
        syncValidity();
      });
      display.addEventListener("blur", syncValidity);
      native.addEventListener("change", () => {
        display.value = isoToDisplayDate(native.value);
        syncValidity();
      });
      trigger.addEventListener("click", () => {
        syncValidity();
        if (typeof native.showPicker === "function") native.showPicker();
        else native.click();
      });
    });
  }

  function syncDatePickerForm(form){
    let valid = true;
    form.querySelectorAll("[data-date-picker]").forEach((field) => {
      const display = field.querySelector("[data-date-picker-display]");
      const native = field.querySelector("[data-date-picker-native]");
      if (!display || !native) return;
      const iso = displayToIsoDate(display.value);
      display.setCustomValidity(display.value.trim() && !iso ? "Gunakan format DD-MM-YYYY yang valid." : "");
      field.classList.toggle("is-invalid", Boolean(display.value.trim() && !iso));
      if (iso) native.value = iso;
      if (display.value.trim() && !iso) valid = false;
    });
    return valid;
  }

  function setText(selector, value){
    qsa(selector).forEach((node) => {
      node.textContent = value == null || value === "" ? "-" : String(value);
    });
  }

  function setDutyState(status){
    const isOn = String(status || "").toUpperCase() === "ON DUTY";
    qsa("[data-v2-duty-status]").forEach((node) => {
      node.textContent = isOn ? "ON Duty" : "OFF Duty";
      node.classList.toggle("is-on", isOn);
      node.classList.toggle("is-off", !isOn);
    });
  }

  function setStatus(node, message, ok){
    if (sharedUtils.setStatus) {
      sharedUtils.setStatus(node, message, ok);
      return;
    }
    if (node) node.textContent = message || "";
  }

  function escapeHtml(value){
    return sharedUtils.escapeHtml ? sharedUtils.escapeHtml(value) : String(value == null ? "" : value);
  }

  function startHeroClock(){
    const clock = qs("[data-v2-hero-clock]");
    if (!clock) return;
    const hourNode = clock.querySelector("[data-v2-clock-hour]");
    const minuteNode = clock.querySelector("[data-v2-clock-minute]");
    const secondNode = clock.querySelector("[data-v2-clock-second]");
    const render = () => {
      const now = new Date();
      const parts = new Intl.DateTimeFormat("id-ID", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      }).formatToParts(now).reduce((acc, part) => {
        acc[part.type] = part.value;
        return acc;
      }, {});
      if (hourNode) hourNode.textContent = parts.hour || "00";
      if (minuteNode) minuteNode.textContent = parts.minute || "00";
      if (secondNode) secondNode.textContent = parts.second || "00";
      clock.setAttribute("datetime", now.toISOString());
    };
    render();
    const intervalId = window.setInterval(render, 1000);
    lifecycle.registerMediaCleanup?.(() => window.clearInterval(intervalId));
  }

  async function safeFetch(url, options = {}){
    if (api.request) return api.request(url, options);
    if (sharedUtils.safeFetch) return sharedUtils.safeFetch(url, options);
    return { ok: false, status: 0, message: "Network helper belum siap.", data: null };
  }

  function appendCsrf(formData){
    if (sharedUtils.appendCsrf) {
      sharedUtils.appendCsrf(formData, csrfToken);
      return;
    }
    if (csrfToken) formData.append("csrf_token", csrfToken);
  }

  const DEFAULT_ATTENDANCE_MARQUEE = "Tetap fokus, bekerja aman, dan selesaikan tugas terbaikmu hari ini.";

  function attendanceAnnouncementsAvailable(){
    return Boolean(data.capabilities?.communication_announcement);
  }

  function setAttendanceAnnouncementMarquee(item){
    const title = String(item?.title || "").trim();
    const message = String(item?.message || "").trim();
    const text = title && message ? `${title} — ${message}` : (message || title || DEFAULT_ATTENDANCE_MARQUEE);
    const marquee = qs("[data-v2-attendance-announcement-text]");
    if (marquee) marquee.textContent = text;
  }

  function setAttendanceAnnouncementBadge(unreadCount){
    const badge = qs("[data-v2-announcement-badge]");
    const openButton = qs("[data-v2-announcement-open]");
    if (badge) {
      badge.hidden = unreadCount < 1;
      badge.textContent = unreadCount > 99 ? "99+" : String(unreadCount);
    }
    if (openButton) {
      openButton.setAttribute(
        "aria-label",
        unreadCount ? `${unreadCount} pengumuman belum dibaca. Buka pengumuman.` : "Buka pengumuman"
      );
    }
  }

  async function markAttendanceAnnouncementRead(announcementId){
    if (!announcementId) return false;
    const result = await safeFetch("/api/announcement/read", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
      body: JSON.stringify({ announcement_id: announcementId }),
    });
    return result.ok;
  }

  function renderAttendanceAnnouncements(items){
    const list = qs("[data-v2-announcement-list]");
    if (!list) return;
    list.replaceChildren();
    if (!items.length) {
      const empty = document.createElement("p");
      empty.textContent = "Belum ada pengumuman aktif.";
      list.append(empty);
      return;
    }
    items.forEach((item) => {
      const entry = document.createElement("button");
      entry.type = "button";
      entry.className = `attendance-announcement-item${item.read_at ? "" : " is-unread"}`;
      const title = document.createElement("strong");
      title.textContent = String(item.title || "Pengumuman");
      const message = document.createElement("span");
      message.textContent = String(item.message || "");
      const meta = document.createElement("small");
      meta.textContent = String(item.created_at || "");
      entry.append(title, message, meta);
      entry.addEventListener("click", async () => {
        if (!item.read_at) await markAttendanceAnnouncementRead(Number(item.id || 0));
        await loadAttendanceAnnouncements();
      });
      list.append(entry);
    });
  }

  async function loadAttendanceAnnouncements(){
    if (!attendanceAnnouncementsAvailable()) {
      setAttendanceAnnouncementMarquee(null);
      return;
    }
    const result = await safeFetch("/api/announcement/list", {
      method: "GET",
      cache: false,
      abortKey: "attendance_announcements",
    });
    if (!result.ok) return;
    const items = Array.isArray(result.data) ? result.data : [];
    const unreadItems = items.filter((item) => !item.read_at);
    setAttendanceAnnouncementMarquee(unreadItems[0] || items[0] || null);
    setAttendanceAnnouncementBadge(unreadItems.length);
    renderAttendanceAnnouncements(items);
  }

  function initAttendanceAnnouncements(){
    const openButton = qs("[data-v2-announcement-open]");
    const sheet = qs("[data-v2-announcement-sheet]");
    if (!openButton || !sheet || !attendanceAnnouncementsAvailable()) {
      setAttendanceAnnouncementMarquee(null);
      return;
    }
    const panel = sheet.querySelector(".attendance-announcement-panel");
    const close = () => {
      sheet.hidden = true;
      openButton.setAttribute("aria-expanded", "false");
      openButton.focus();
    };
    openButton.onclick = () => {
      sheet.hidden = false;
      openButton.setAttribute("aria-expanded", "true");
      panel?.focus();
    };
    qsa("[data-v2-announcement-close]").forEach((button) => { button.onclick = close; });
    sheet.onclick = (event) => { if (event.target === sheet) close(); };
    sheet.onkeydown = (event) => { if (event.key === "Escape") close(); };
    void loadAttendanceAnnouncements();
    const pollId = window.setInterval(() => { void loadAttendanceAnnouncements(); }, 30_000);
    lifecycle.registerMediaCleanup?.(() => window.clearInterval(pollId));
  }

  function readLiveSelfie(){
    try {
      const raw = window.sessionStorage?.getItem(lsk);
      if (!raw) return null;
      const payload = JSON.parse(raw);
      if (!payload?.dataUrl || !payload?.capturedAt) return null;
      const ageMs = Date.now() - Date.parse(payload.capturedAt);
      if (!Number.isFinite(ageMs) || ageMs > 20 * 60 * 1000) {
        window.sessionStorage?.removeItem(lsk);
        return null;
      }
      return payload;
    } catch (err) {
      return null;
    }
  }

  function readPendingAttendanceAction(){
    try {
      const action = window.sessionStorage?.getItem(pak) || "";
      return ["checkin", "checkout", "break_start", "break_end"].includes(action) ? action : "";
    } catch (err) {
      return "";
    }
  }

  function attendanceActionLabel(action){
    const labels = {
      checkin: "Masuk",
      checkout: "Pulang",
      break_start: "Break In",
      break_end: "Break Out",
    };
    return labels[String(action || "").toLowerCase()] || "Attendance";
  }

  function syncSelfieCameraControls(messageMode){
    if (!["selfie", "attendance_selfie"].includes(pageKey)) return;
    const pendingAction = readPendingAttendanceAction();
    const hasCamera = Boolean(cameraStream);
    const startButton = qs("[data-v2-camera-start]");
    const captureButton = qs("[data-v2-camera-capture]");
    const switchButton = qs("[data-v2-camera-switch]");
    const confirmButton = qs("[data-v2-confirm-selfie]");
    if (startButton) startButton.disabled = !pendingAction;
    if (captureButton) captureButton.disabled = !pendingAction || !hasCamera;
    if (switchButton) switchButton.disabled = !pendingAction || !hasCamera;
    if (confirmButton) confirmButton.disabled = !pendingAction || !readLiveSelfie();
    const status = qs("[data-v2-camera-message]");
    if (messageMode === "init") {
      setStatus(
        status,
        pendingAction
          ? `Camera siap dipakai untuk submit ${attendanceActionLabel(pendingAction)}.`
          : "Buka live selfie dari tombol attendance.",
        Boolean(pendingAction)
      );
    }
  }

  function dataUrlToBlob(dataUrl){
    const [meta, base64] = String(dataUrl || "").split(",");
    const mime = /data:([^;]+);base64/i.exec(meta || "")?.[1] || "image/jpeg";
    const binary = window.atob(base64 || "");
    const bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index += 1) {
      bytes[index] = binary.charCodeAt(index);
    }
    return new Blob([bytes], { type: mime });
  }

  function renderLiveSelfieReady(){
    const payload = readLiveSelfie();
    const ready = qs("[data-v2-live-selfie-ready]");
    if (!ready) return;
    ready.hidden = !payload;
    const preview = ready.querySelector("[data-v2-live-selfie-preview]");
    if (preview) {
      preview.hidden = !payload;
      if (payload) preview.src = payload.dataUrl;
      else preview.removeAttribute("src");
    }
    const meta = ready.querySelector("[data-v2-live-selfie-meta]");
    if (payload && meta) {
      const captured = new Date(payload.capturedAt);
      meta.textContent = `Capture ${captured.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" })}, berlaku untuk submit attendance.`;
    }
  }

  function requestId(prefix){
    if (window.crypto?.randomUUID) return window.crypto.randomUUID();
    return `${prefix || "v2"}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }

  function deviceMeta(){
    const width = Math.max(window.screen?.width || 0, window.screen?.height || 0);
    return {
      platform: navigator.platform || "",
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "",
      language: navigator.language || "",
      screen_bucket: width >= 1200 ? "desktop" : width >= 768 ? "tablet" : "mobile",
      app_mode: window.Capacitor ? "capacitor" : "web",
      experience: "employee_dashboard_enterprise",
    };
  }

  function updateReadiness(){
    setText("[data-v2-readiness-net]", navigator.onLine ? "Online" : "Offline");
    setText("[data-v2-readiness-time]", "Sync");
    setText("[data-v2-readiness-gps]", lastPosition ? "Ready" : "Menunggu");
    updateNetworkBanner();
  }

  function attendanceReadinessMessage(item){
    const code = String(item?.code || "").toLowerCase();
    const message = item?.message || item?.code || "Presensi belum siap.";
    const copy = {
      assignment_missing: "Belum ada penempatan aktif. Hubungi HR/admin agar assignment dibuat atau diperbaiki dari Employee readiness.",
      site_missing: "Site penempatan tidak ditemukan. Hubungi HR/admin untuk cek assignment dan site.",
      site_inactive: "Site penempatan sedang nonaktif. HR/admin perlu mengaktifkan site sebelum presensi.",
      site_coordinate_missing: "Koordinat/radius site belum lengkap. HR/admin perlu mengisi lokasi site agar GPS bisa divalidasi.",
      tenant_policy_missing: "Policy attendance akun bisnis/site belum aktif; sistem memakai default sementara. HR/admin sebaiknya membuat policy aktif hari ini.",
      tenant_policy_gap: "Kebijakan presensi belum aktif untuk lokasi/pegawai ini. Hubungi HR agar policy pengganti diaktifkan.",
      gps_not_allowed: "Metode GPS tidak diizinkan oleh policy aktif. Pilih metode lain atau minta HR/admin cek policy attendance.",
      qr_not_allowed: "Metode QR tidak diizinkan oleh policy aktif. Pilih GPS atau minta HR/admin cek policy attendance.",
      checkin_missing: "Belum ada check-in hari ini. Lakukan check-in sebelum pulang.",
      already_checked_in: "Check-in hari ini sudah tercatat.",
      already_checked_out: "Check-out hari ini sudah tercatat.",
      break_not_event_based: "Break In/Out hanya aktif untuk Break Management event based pada scope ini.",
      break_already_open: "Break In sudah tercatat. Lakukan Break Out terlebih dahulu.",
      break_start_missing: "Belum ada Break In yang aktif.",
      employee_missing: "Data master pegawai belum lengkap. Hubungi HR/admin agar akun ditautkan ke data employee.",
      employee_inactive: "Data pegawai belum aktif. Hubungi HR/admin untuk aktivasi.",
      work_plan_missing: "Jadwal kerja hari ini belum lengkap. Minta HR menetapkan Shift dan Work Mode pada Roster.",
      site_coordinate_fallback: "Geofence site belum lengkap. GPS memakai fallback sampai lokasi site dilengkapi.",
      off_day: "Hari ini Off Day di roster kerja.",
    };
    const resolved = copy[code] || message;
    return code ? `[${code}] ${resolved}` : resolved;
  }

  function workModeLabel(value){
    const mode = String(value || "ONSITE").toUpperCase();
    if (mode === "CLIENT_VISIT") return "Visit";
    if (mode === "REMOTE") return "Remote";
    return "Office";
  }

  function renderWorkPlanSummary(readiness){
    const card = qs("[data-v2-work-plan-card]");
    if (!card) return;
    const summary = readiness?.work_plan_summary || data.attendance?.work_plan || {};
    card.dataset.workMode = String(summary.work_mode || "ONSITE").toUpperCase();
    const shift = card.querySelector("[data-v2-work-plan-shift]");
    const time = card.querySelector("[data-v2-work-plan-time]");
    const radius = card.querySelector("[data-v2-work-plan-radius]");
    const status = card.querySelector("[data-v2-work-plan-status]");
    if (shift) shift.textContent = summary.shift_name || "Belum ada shift";
    if (time) time.textContent = summary.time_label || "-";
    if (radius) radius.textContent = summary.radius_label || (summary.radius_meters ? `${summary.radius_meters} m` : "-");
    if (status) {
      status.textContent = summary.is_off_day ? "Off Day" : summary.ready ? "Ready" : "Review";
    }
  }

  function renderAttendanceReadiness(action, readiness){
    const panel = qs("[data-v2-attendance-readiness-panel]");
    const title = qs("[data-v2-attendance-readiness-title]");
    const list = qs("[data-v2-attendance-readiness-list]");
    if (!panel || !title || !list || !readiness) return;
    const blockers = Array.isArray(readiness.blockers) ? readiness.blockers : [];
    const warnings = Array.isArray(readiness.warnings) ? readiness.warnings : [];
    const ready = Boolean(readiness.ready);
    panel.hidden = false;
    panel.setAttribute("aria-hidden", "false");
    panel.dataset.v2ReadinessRendered = "1";
    panel.classList.toggle("is-ready", ready);
    panel.classList.toggle("is-blocked", !ready);
    title.textContent = ready
      ? `${attendanceActionLabel(action)} siap dipakai`
      : attendanceReadinessMessage(blockers[0]);
    const chips = [];
    if (ready) chips.push({ cls: "is-ok", text: "Penempatan aktif" });
    if (readiness.site?.name) chips.push({ cls: "is-ok", text: `Site: ${readiness.site.name}` });
    const workPlan = readiness.work_plan_summary || readiness.work_plan || {};
    if (workPlan.shift_name) chips.push({ cls: "is-ok", text: `Shift: ${workPlan.shift_name}` });
    if (workPlan.work_mode_label || workPlan.work_mode) {
      const version = workPlan.work_mode_policy_version_id || workPlan.work_mode_contract?.policy_version_id;
      const source = workPlan.source || workPlan.snapshot_source || "roster";
      chips.push({ cls: "is-ok", text: `Work mode: ${workPlan.work_mode_label || workModeLabel(workPlan.work_mode)} · ${source}${version ? ` · version #${version}` : ""}` });
    }
    if (readiness.location_validation?.message) chips.push({ cls: readiness.location_validation.requires_site_geofence ? "is-ok" : "is-warning", text: readiness.location_validation.message });
    if (readiness.policy?.source) chips.push({ cls: readiness.policy.locked ? "is-ok" : "is-warning", text: `Policy: ${String(readiness.policy.source).replaceAll("_", " ")}` });
    blockers.forEach((item) => chips.push({ cls: "is-blocker", text: attendanceReadinessMessage(item) }));
    warnings.forEach((item) => chips.push({ cls: "is-warning", text: attendanceReadinessMessage(item) }));
    if (!chips.length) chips.push({ cls: "", text: "Menunggu status readiness." });
    list.innerHTML = chips.map((chip) => `<span class="${chip.cls}">${escapeHtml(chip.text)}</span>`).join("");
    renderWorkPlanSummary(readiness);
    renderWorkContext(readiness);
  }

  function bindAttendanceReadinessCollapse(){
    const panel = qs("[data-v2-attendance-readiness-panel]");
    const toggle = qs("[data-v2-attendance-readiness-toggle]");
    const content = qs("[data-v2-attendance-readiness-content]");
    if (!panel || !toggle || !content || toggle.dataset.v2CollapseBound === "1") return;
    toggle.dataset.v2CollapseBound = "1";
    const apply = (expanded) => {
      toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
      toggle.setAttribute("aria-label", expanded ? "Tutup detail Status Kesiapan Absensi" : "Buka detail Status Kesiapan Absensi");
      content.hidden = !expanded;
      panel.classList.toggle("is-collapsed", !expanded);
    };
    apply(false);
    toggle.addEventListener("click", () => apply(toggle.getAttribute("aria-expanded") !== "true"));
  }

  function renderWorkContext(readiness){
    const panel = qs("[data-v2-work-context-panel]");
    if (!panel) return;
    const workPlan = readiness?.work_plan || {};
    const summary = readiness?.work_plan_summary || {};
    const policy = workPlan.work_mode_policy || {};
    const mode = String(summary.work_mode || workPlan.work_mode || policy.key || "ONSITE").toUpperCase();
    const needsTask = Boolean(summary.requires_task_context) || Boolean(policy.requires_task_context) || ["CLIENT_VISIT", "REMOTE"].includes(mode);
    const needsClient = Boolean(summary.requires_client_context) || Boolean(policy.requires_client_context) || mode === "CLIENT_VISIT";
    panel.hidden = !(needsTask || needsClient || mode !== "ONSITE");
    panel.dataset.workMode = mode;
    const label = panel.querySelector("[data-v2-work-mode-label]");
    if (label) label.textContent = summary.work_mode_label || workModeLabel(mode);
    const clientInput = panel.querySelector("[data-v2-client-visit-context]");
    const taskInput = panel.querySelector("[data-v2-mobile-task-context]");
    const generalInput = panel.querySelector("[data-v2-work-context]");
    if (clientInput) {
      clientInput.hidden = !needsClient;
      clientInput.required = needsClient;
    }
    if (taskInput) {
      taskInput.hidden = !needsTask;
      taskInput.required = needsTask;
    }
    if (generalInput) {
      generalInput.placeholder = mode === "CLIENT_VISIT"
        ? "Ringkasan agenda kunjungan"
        : mode === "REMOTE"
          ? "Lokasi kerja remote"
          : "Catatan konteks kerja";
    }
  }

  function appendWorkContext(formData, readiness, status){
    const panel = qs("[data-v2-work-context-panel]");
    if (!panel || panel.hidden) return true;
    const workPlan = readiness?.work_plan || {};
    const summary = readiness?.work_plan_summary || {};
    const policy = workPlan.work_mode_policy || {};
    const mode = String(summary.work_mode || workPlan.work_mode || policy.key || panel.dataset.workMode || "ONSITE").toUpperCase();
    const needsTask = Boolean(summary.requires_task_context) || Boolean(policy.requires_task_context) || ["CLIENT_VISIT", "REMOTE"].includes(mode);
    const needsClient = Boolean(summary.requires_client_context) || Boolean(policy.requires_client_context) || mode === "CLIENT_VISIT";
    const clientValue = (panel.querySelector("[data-v2-client-visit-context]")?.value || "").trim();
    const taskValue = (panel.querySelector("[data-v2-mobile-task-context]")?.value || "").trim();
    const workValue = (panel.querySelector("[data-v2-work-context]")?.value || "").trim();
    if (needsClient && !clientValue) {
      setStatus(status, "Isi client atau tujuan kunjungan terlebih dahulu.", false);
      panel.querySelector("[data-v2-client-visit-context]")?.focus();
      return false;
    }
    if (needsTask && !taskValue) {
      setStatus(status, "Isi catatan tugas lapangan terlebih dahulu.", false);
      panel.querySelector("[data-v2-mobile-task-context]")?.focus();
      return false;
    }
    if (workValue) formData.append("work_context", workValue);
    if (taskValue) formData.append("mobile_task_context", taskValue);
    if (clientValue) formData.append("client_visit_context", clientValue);
    formData.append("work_context_enforced", "1");
    return true;
  }

  function applyAttendanceActionLocks(){
    const method = qs("[data-v2-att-method]")?.value || "gps_selfie";
    const hasQrPayload = Boolean((qs("[data-v2-qr-data]")?.value || "").trim());
    qsa("[data-v2-attendance-action]").forEach((button) => {
      const action = button.dataset.v2AttendanceAction || "checkin";
      const readiness = attendanceReadinessByAction[action];
      const qrLocked = method === "qr" && !hasQrPayload;
      const readinessLocked = readiness ? !readiness.ready : false;
      const locked = qrLocked || readinessLocked;
      button.disabled = locked;
      button.classList.toggle("is-locked", locked);
      if (readinessLocked) {
        const firstBlocker = attendanceReadinessMessage(readiness.blockers?.[0]);
        button.title = firstBlocker;
      } else if (qrLocked) {
        button.title = "Scan QR terlebih dahulu.";
      } else {
        button.removeAttribute("title");
      }
    });
  }

  async function loadAttendanceReadiness(action = "checkin", render = true){
    const method = qs("[data-v2-att-method]")?.value || "gps_selfie";
    const params = new URLSearchParams({ action, method });
    const result = await safeFetch(`/api/attendance/readiness?${params.toString()}`, { cache: "no-store" });
    const readiness = result.data?.data || result.data || null;
    if (readiness) {
      attendanceReadinessByAction[action] = readiness;
      if (render) renderAttendanceReadiness(action, readiness);
      applyAttendanceActionLocks();
      return readiness;
    }
    if (render) {
      renderAttendanceReadiness(action, {
        ready: false,
        blockers: [{ message: result.message || "Gagal memuat readiness presensi." }],
        warnings: [],
      });
    }
    applyAttendanceActionLocks();
    return null;
  }

  function refreshAttendanceReadiness(preferredAction = "checkin", options = {}){
    const actions = qsa("[data-v2-attendance-action]")
      .map((button) => button.dataset.v2AttendanceAction || "")
      .filter(Boolean);
    const ordered = [
      preferredAction,
      ...actions.filter((item) => item !== preferredAction),
    ].filter((item, index, list) => item && list.indexOf(item) === index);
    const primaryReadiness = loadAttendanceReadiness(ordered[0] || "checkin", true);
    if (typeof options.onPrimarySettled === "function") {
      primaryReadiness.then(options.onPrimarySettled, options.onPrimarySettled);
    }
    return Promise.all([
      primaryReadiness,
      ...ordered.slice(1).map((item) => loadAttendanceReadiness(item, false)),
    ]);
  }

  function setAttendanceEntryLoading(isLoading){
    const loader = qs("[data-v2-attendance-entry-loader]");
    if (!loader) return;
    loader.hidden = !isLoading;
    loader.setAttribute("aria-busy", isLoading ? "true" : "false");
  }

  function setAttendanceSelfieHandoffLoading(isLoading){
    const loader = qs("[data-v2-attendance-transition-loader]");
    if (!loader) return;
    loader.hidden = !isLoading;
    loader.setAttribute("aria-busy", isLoading ? "true" : "false");
  }

  async function prepareAttendanceEntry(){
    const readinessPanel = qs("[data-v2-attendance-readiness-panel]");
    const statusAlreadyRendered = Boolean(
      readinessPanel
      && !readinessPanel.hidden
      && readinessPanel.dataset.v2ReadinessRendered === "1"
    );
    let timeoutId = null;
    let statusRendered = null;
    const readinessStatus = new Promise((resolve) => { statusRendered = resolve; });
    // Each entry refreshes readiness. The loader is only a first-render aid:
    // once a visible status already exists, refresh silently instead of
    // replaying the floating animation on later visits to this panel.
    const readiness = refreshAttendanceReadiness("checkin", { onPrimarySettled: statusRendered });
    if (statusAlreadyRendered) {
      setAttendanceEntryLoading(false);
      void readiness.catch(() => null);
      return;
    }
    setAttendanceEntryLoading(true);
    const fallback = new Promise((resolve) => {
      timeoutId = window.setTimeout(resolve, ATTENDANCE_ENTRY_LOADING_MAX_MS);
    });
    try {
      void readiness.catch(() => statusRendered?.());
      await Promise.race([readinessStatus, fallback]);
    } finally {
      if (timeoutId) window.clearTimeout(timeoutId);
      setAttendanceEntryLoading(false);
    }
  }

  function updateNetworkBanner(){
    if (!networkBanner) return;
    networkBanner.hidden = navigator.onLine !== false;
  }

  async function capturePosition(){
    const line = qs("[data-v2-coordinate-line]");
    if (!("geolocation" in navigator)) {
      lastPosition = { unavailable: "geolocation_not_supported" };
      updateReadiness();
      if (line) line.textContent = "GPS tidak tersedia di perangkat ini.";
      return lastPosition;
    }
    if (line) line.textContent = "Mengambil GPS...";
    const result = await new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (position) => resolve({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
          accuracy: position.coords.accuracy,
          device_time: new Date().toISOString(),
        }),
        () => resolve({ unavailable: "gps_unavailable" }),
        { enableHighAccuracy: true, timeout: 8000, maximumAge: 12000 }
      );
    });
    lastPosition = result;
    updateReadiness();
    if (line) {
      line.textContent = result.lat != null
        ? `${Number(result.lat).toFixed(6)}, ${Number(result.lng).toFixed(6)} / acc ${Math.round(result.accuracy || 0)}m`
        : "GPS unavailable. Submit tetap menandai GPS unavailable.";
    }
    return result;
  }

  async function attendanceProof(action, method){
    if (method === "qr") return "";
    const params = new URLSearchParams({ action, method });
    const result = await safeFetch(`/api/attendance/proof?${params.toString()}`);
    if (!result.ok) throw new Error(result.message || "Bukti presensi tidak tersedia.");
    return result.data?.attendance_proof || result.data?.data?.attendance_proof || "";
  }

  async function submitAttendance(action){
    const form = qs("[data-v2-attendance-form]");
    const status = qs("[data-v2-attendance-status-line]");
    if (!form) return;
    const method = qs("[data-v2-att-method]")?.value || "gps_selfie";
    const endpointByAction = {
      checkin: "/api/attendance/checkin",
      checkout: "/api/attendance/checkout",
      break_start: "/api/attendance/break-start",
      break_end: "/api/attendance/break-end",
    };
    const endpoint = endpointByAction[action] || endpointByAction.checkin;
    const selfie = null;
    const liveSelfie = readLiveSelfie();

    const readiness = await loadAttendanceReadiness(action, true);
    if (readiness && !readiness.ready) {
      setStatus(status, readiness.blockers?.[0]?.message || "Presensi belum siap.", false);
      return;
    }

    if (method === "gps_selfie" && !selfie && !liveSelfie) {
      setStatus(status, `Menyiapkan GPS dan membuka Selfie Validation untuk ${attendanceActionLabel(action)}...`, null);
      setAttendanceSelfieHandoffLoading(true);
      const handoffDelay = new Promise((resolve) => window.setTimeout(resolve, ATTENDANCE_SELFIE_HANDOFF_MIN_MS));
      const position = lastPosition?.lat != null ? Promise.resolve(lastPosition) : capturePosition();
      await Promise.all([position, handoffDelay]);
      try {
        window.sessionStorage?.setItem(pak, action);
      } catch (err) {
        setAttendanceSelfieHandoffLoading(false);
        setStatus(status, "Browser tidak bisa menyiapkan live selfie untuk attendance.", false);
        return;
      }
      const selfieUrl = window.__EMPLOYEE_V2_PAGE__?.attendance_selfie_url || "/dashboard/pegawai-enterprise/attendance/selfie";
      window.location.href = selfieUrl;
      return;
    }

    const formData = new FormData();
    appendCsrf(formData);
    formData.append("method", method);
    formData.append("device_meta_json", JSON.stringify(deviceMeta()));
    if (!appendWorkContext(formData, readiness, status)) return;

    if (method === "qr") {
      const qrData = (qs("[data-v2-qr-data]")?.value || "").trim();
      if (!qrData) {
        setStatus(status, "Scan QR terlebih dahulu.", false);
        return;
      }
      formData.append("qr_data", qrData);
    } else {
      const position = lastPosition?.lat != null ? lastPosition : await capturePosition();
      if (position.lat == null || position.lng == null) {
        setStatus(status, "GPS wajib aktif untuk attendance.", false);
        return;
      }
      formData.append("lat", String(position.lat));
      formData.append("lng", String(position.lng));
      formData.append("accuracy", String(Math.round(position.accuracy || 0)));
      formData.append("device_time", position.device_time || new Date().toISOString());
      try {
        const proof = await attendanceProof(action, method);
        if (proof) formData.append("attendance_proof", proof);
      } catch (err) {
        setStatus(status, err.message, false);
        return;
      }
    }

    if (selfie) {
      formData.append("selfie", selfie);
      formData.append("selfie_capture_mode", "file_input_capture_hint");
      formData.append("selfie_captured_at", new Date().toISOString());
    } else if (liveSelfie) {
      formData.append("selfie", dataUrlToBlob(liveSelfie.dataUrl), `attendance-live-selfie-${Date.now()}.jpg`);
      formData.append("selfie_capture_mode", "live_capture");
      formData.append("selfie_captured_at", liveSelfie.capturedAt);
    }

    setStatus(status, `Mengirim ${attendanceActionLabel(action)}...`, null);
    const result = await safeFetch(endpoint, { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) {
      if (action === "checkout") setDutyState("OFF DUTY");
      if (action === "checkin") setDutyState("ON DUTY");
      if (liveSelfie && !selfie) window.sessionStorage?.removeItem(lsk);
      window.sessionStorage?.removeItem(pak);
      renderLiveSelfieReady();
      await loadAttendanceToday();
      await refreshAttendanceReadiness(action === "checkin" ? "checkout" : action);
      void window.EmployeeV2GroupShell?.reloadPanel?.("attendance_selfie_bank");
    }
  }

  async function loadAttendanceToday(){
    const list = qs("[data-v2-attendance-list]");
    if (!list) return;
    const result = api.attendance?.today ? await api.attendance.today() : await safeFetch("/api/attendance/today");
    if (!result.ok) return;
    const readiness = result.readiness || result.data?.readiness;
    if (readiness) {
      attendanceReadinessByAction[readiness.action || "checkin"] = readiness;
      renderAttendanceReadiness(readiness.action || "checkin", readiness);
      applyAttendanceActionLocks();
    }
    const rows = Array.isArray(result.data) ? result.data : [];
    list.innerHTML = "";
    if (!rows.length) {
      list.innerHTML = '<div class="muted-line">Belum ada record attendance hari ini.</div>';
      return;
    }
    rows.forEach((row) => {
      const item = document.createElement("div");
      item.className = "timeline-item";
      item.innerHTML = `<strong>${escapeHtml(String(row.action || "-").toUpperCase())}</strong><span>${escapeHtml(row.time || "-")} / ${escapeHtml(row.method || "-")}</span>`;
      list.appendChild(item);
    });
  }

  async function submitOps(form){
    const status = form.querySelector("[data-v2-ops-status]") || qs("[data-v2-ops-status]");
    const formData = new FormData(form);
    appendCsrf(formData);
    formData.append("client_request_id", requestId("ops"));
    if (pageKey === "emergency") {
      formData.set("category", "incident");
    }
    const severity = String(formData.get("severity") || "").toLowerCase();
    if (severity === "critical" || pageKey === "emergency") {
      const position = lastPosition?.lat != null ? lastPosition : await capturePosition();
      if (position.lat != null && position.lng != null) {
        formData.set("lat", String(position.lat));
        formData.set("lng", String(position.lng));
        formData.set("gps_accuracy", String(Math.round(position.accuracy || 0)));
      } else {
        formData.set("gps_unavailable_reason", position.unavailable || "gps_unavailable");
      }
    }
    if (!formData.get("event_type")) {
      formData.set("event_type", String(formData.get("category") || "activity"));
    }
    setStatus(status, "Mengirim aktivitas...", null);
    const result = await safeFetch("/api/patrol_ops/create", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) {
      form.reset();
      await loadOpsTimeline();
    }
  }

  async function submitLeave(form){
    const status = qs("[data-v2-leave-status]");
    initDatePickers();
    if (!syncDatePickerForm(form)) {
      setStatus(status, "Periksa tanggal. Gunakan format DD-MM-YYYY.", false);
      return;
    }
    const formData = new FormData(form);
    form.querySelectorAll("[data-date-picker]").forEach((field) => {
      const display = field.querySelector("[data-date-picker-display]");
      if (display?.name) formData.set(display.name, displayToIsoDate(display.value));
    });
    appendCsrf(formData);
    formData.set("request_action", form.dataset.submitAction || "submit");
    setStatus(status, "Mengirim pengajuan...", null);
    const result = await safeFetch("/api/leave/request", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) {
      form.reset();
      await loadLeaveHistory();
    }
  }

  function renderRegularizationRows(rows){
    const list = qs("[data-v2-regularization-list]");
    if (!list) return;
    const items = Array.isArray(rows) ? rows : [];
    list.innerHTML = "";
    if (!items.length) {
      list.innerHTML = '<div class="permission-empty"><strong>Belum ada regularization</strong><p>Draft dan submitted attendance regularization akan muncul di sini.</p></div>';
      return;
    }
    items.slice(0, 12).forEach((row) => {
      const item = document.createElement("article");
      item.className = `permission-history-item is-${escapeHtml(row.status || "draft")}`;
      item.dataset.regularizationId = String(row.id || "");
      const submit = row.can_submit
        ? `<button class="small-action" type="button" data-v2-regularization-submit="${escapeHtml(row.id || "")}">Submit</button>`
        : "";
      const cancel = row.can_cancel
        ? `<button class="small-action" type="button" data-v2-regularization-cancel="${escapeHtml(row.id || "")}">Cancel</button>`
        : "";
      item.innerHTML = `
        <div>
          <strong>${escapeHtml(row.type_label || row.regularization_type || "Regularization")}</strong>
          <span>${escapeHtml(row.work_date || "-")} / ${escapeHtml(row.time || "-")}</span>
        </div>
        <em>${escapeHtml(row.status_label || row.status || "Draft")}</em>
        <p>${escapeHtml(row.reason || "-")}</p>
        <small>${escapeHtml(row.created_at || "-")}</small>
        ${submit}
        ${cancel}
      `;
      list.appendChild(item);
      item.querySelector("[data-v2-regularization-submit]")?.addEventListener("click", (event) => {
        submitRegularizationDraft(event.currentTarget);
      });
      item.querySelector("[data-v2-regularization-cancel]")?.addEventListener("click", (event) => {
        cancelRegularization(event.currentTarget);
      });
    });
  }

  async function loadRegularizations(){
    const list = qs("[data-v2-regularization-list]");
    if (!list) return;
    const result = await safeFetch("/api/attendance/regularizations", { cache: false });
    if (!result.ok) {
      list.innerHTML = `<div class="muted-line">${escapeHtml(result.message || "Regularization gagal dimuat.")}</div>`;
      return;
    }
    renderRegularizationRows(Array.isArray(result.data) ? result.data : []);
  }

  async function submitRegularization(form, submitter){
    const status = qs("[data-v2-regularization-status]");
    const formData = new FormData(form);
    appendCsrf(formData);
    formData.set("request_action", submitter?.value || "submit");
    setStatus(status, "Mengirim regularization...", null);
    const result = await safeFetch("/api/attendance/regularizations", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) {
      form.reset();
      await loadRegularizations();
    }
  }

  async function submitRegularizationDraft(button){
    const id = button?.dataset.v2RegularizationSubmit || "";
    if (!id) return;
    const status = qs("[data-v2-regularization-status]");
    button.disabled = true;
    setStatus(status, "Submit draft regularization...", null);
    const formData = new FormData();
    appendCsrf(formData);
    const result = await safeFetch(`/api/attendance/regularizations/${encodeURIComponent(id)}/submit`, { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) await loadRegularizations();
    else button.disabled = false;
  }

  async function cancelRegularization(button){
    const id = button?.dataset.v2RegularizationCancel || "";
    if (!id) return;
    const status = qs("[data-v2-regularization-status]");
    button.disabled = true;
    setStatus(status, "Membatalkan regularization...", null);
    const formData = new FormData();
    appendCsrf(formData);
    const result = await safeFetch(`/api/attendance/regularizations/${encodeURIComponent(id)}/cancel`, { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) await loadRegularizations();
    else button.disabled = false;
  }

  async function loadLeaveHistory(){
    const list = qs("[data-v2-leave-list]");
    if (!list) return;
    const result = api.leave?.mine
      ? await api.leave.mine({ cache: false })
      : await safeFetch("/api/leave/my", { cache: false });
    if (!result.ok) {
      list.innerHTML = `<div class="muted-line">${escapeHtml(result.message)}</div>`;
      return;
    }
    const rows = Array.isArray(result.data) ? result.data : [];
    list.innerHTML = "";
    if (!rows.length) {
      list.innerHTML = '<div class="muted-line">Belum ada pengajuan izin.</div>';
      return;
    }
    rows.slice(0, 12).forEach((row) => {
      const item = document.createElement("article");
      item.className = `permission-history-item is-${escapeHtml(row.status || "draft")}`;
      const submit = row.can_submit
        ? `<button class="small-action" type="button" data-v2-leave-submit="${escapeHtml(row.id || "")}">Submit</button>`
        : "";
      const cancel = row.can_cancel
        ? `<button class="small-action" type="button" data-v2-leave-cancel="${escapeHtml(row.id || "")}">Cancel</button>`
        : "";
      item.innerHTML = `
        <div>
          <strong>${escapeHtml(row.type_label || row.leave_type || row.type || "izin")}</strong>
          <span>${escapeHtml(row.date_from || "-")} - ${escapeHtml(row.date_to || "-")}</span>
        </div>
        <em>${escapeHtml(row.status_label || row.status || "Draft")}</em>
        <p>${escapeHtml(row.reason || "-")}</p>
        <small>${escapeHtml(row.created_at || "-")}</small>
        ${submit}
        ${cancel}
      `;
      list.appendChild(item);
      item.querySelector("[data-v2-leave-submit]")?.addEventListener("click", (event) => {
        submitLeaveDraft(event.currentTarget);
      });
      item.querySelector("[data-v2-leave-cancel]")?.addEventListener("click", (event) => {
        cancelLeaveRequest(event.currentTarget);
      });
    });
  }

  async function submitLeaveDraft(button){
    const id = button?.dataset.v2LeaveSubmit || "";
    if (!id) return;
    const status = qs("[data-v2-leave-status]");
    button.disabled = true;
    setStatus(status, "Submit draft izin...", null);
    const formData = new FormData();
    appendCsrf(formData);
    const result = await safeFetch(`/api/leave/requests/${encodeURIComponent(id)}/submit`, { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) await loadLeaveHistory();
    else button.disabled = false;
  }

  async function cancelLeaveRequest(button){
    const id = button?.dataset.v2LeaveCancel || "";
    if (!id) return;
    const status = qs("[data-v2-leave-status]");
    button.disabled = true;
    setStatus(status, "Membatalkan izin...", null);
    const formData = new FormData();
    appendCsrf(formData);
    const result = await safeFetch(`/api/leave/requests/${encodeURIComponent(id)}/cancel`, { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) await loadLeaveHistory();
    else button.disabled = false;
  }

  async function submitProfilePhoto(form){
    const status = qs("[data-v2-profile-status]");
    const formData = new FormData(form);
    const avatar = formData.get("avatar");
    if (!avatar || !avatar.name) {
      setStatus(status, "Pilih foto profil terlebih dahulu.", false);
      return;
    }
    appendCsrf(formData);
    setStatus(status, "Mengunggah foto...", null);
    const result = sharedUtils.uploadProfilePhoto
      ? await sharedUtils.uploadProfilePhoto(formData, csrfToken)
      : await safeFetch("/api/user/profile_photo", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok && result.data?.path) {
      const profile = { ...(data.profile || {}), photo_url: result.data.path };
      window.EmployeeV2Api?.state?.setDashboardPayload?.({ profile });
      window.EmployeeV2Api?.cache?.invalidate?.("dashboard-v2");
      window.EmployeeV2Shell?.renderProfilePhoto?.(profile);
    }
  }

  async function loadOpsTimeline(){
    const list = qs("[data-v2-ops-timeline]");
    if (!list) return;
    const result = api.patrolOps?.timeline ? await api.patrolOps.timeline() : await safeFetch("/api/patrol_ops/timeline");
    list.innerHTML = "";
    if (!result.ok) {
      list.innerHTML = `<div class="muted-line">${escapeHtml(result.message)}</div>`;
      return;
    }
    const rows = Array.isArray(result.data) ? result.data : [];
    if (!rows.length) {
      list.innerHTML = '<div class="muted-line">Belum ada aktivitas hari ini.</div>';
      return;
    }
    rows.slice(0, 30).forEach((row) => {
      const item = document.createElement("div");
      item.className = "timeline-item";
      item.innerHTML = `<strong>${escapeHtml(row.category || "activity")} / ${escapeHtml(row.status || "open")}</strong><span>${escapeHtml(row.created_at || "-")} - ${escapeHtml(row.note || row.event_type || "-")}</span>`;
      list.appendChild(item);
    });
  }

  async function loadPatrolStatus(){
    const routeId = selectedPatrolRouteId();
    const statusUrl = routeId ? `/api/patrol/status?route_id=${encodeURIComponent(routeId)}` : "/api/patrol/status";
    const result = api.patrol?.status
      ? await api.patrol.status({ routeId, cache: false })
      : await safeFetch(statusUrl);
    if (!result.ok) return result;
    if (api.state?.setDashboardPayload) {
      api.state.setDashboardPayload({ patrol: result.data });
    } else {
      window.__EMPLOYEE_DASHBOARD_V2__ = window.__EMPLOYEE_DASHBOARD_V2__ || {};
      window.__EMPLOYEE_DASHBOARD_V2__.patrol = result.data;
    }
    syncPatrolRouteSelection(result.data?.route);
    setText("[data-v2-patrol-status]", statusLabel(result.data?.status || "disabled"));
    setText("[data-v2-patrol-route]", result.data?.route?.name || "Rute belum aktif");
    setText("[data-v2-patrol-progress]", result.data?.progress?.label || "0/0");
    setText("[data-v2-patrol-progress-percent]", `${Number(result.data?.progress?.percent || 0)}%`);
    renderPatrolReport(result.data);
    renderPatrolMap(result.data);
    syncPatrolScanner();
    return result;
  }

  function titleCase(value){
    return String(value || "")
      .replace(/[_-]+/g, " ")
      .replace(/\w\S*/g, (part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase());
  }

  function statusLabel(value){
    const key = String(value || "").trim().toLowerCase().replace(/\s+/g, "_");
    return STATUS_LABELS[key] || titleCase(key);
  }

  function compactGuardSetupSyncLabel(value){
    const label = String(value || "Ready").trim() || "Ready";
    return label.toLowerCase() === "waiting approval" ? "waiting" : label;
  }

  function renderGuardSetupSummary(payload = window.__EMPLOYEE_DASHBOARD_V2__ || {}){
    const summary = payload.guard_setup_requests || {};
    const items = Array.isArray(summary.items) ? summary.items : [];
    const latest = items[0] || null;
    const pending = Number(summary.pending || 0);
    const scope = payload.profile?.scope || {};
    const approvalActor = scope.show_client === false ? "Koordinator Site / admin operasional" : "Client Admin";
    setText("[data-v2-setup-kpi-title]", latest?.checkpoint_name || "Belum ada checkpoint draft");
    setText(
      "[data-v2-setup-kpi-note]",
      pending > 0
        ? `Checkpoint terakhir tersimpan sebagai draft database dan menunggu keputusan approval Manager Operasional atau ${approvalActor}.`
        : latest
          ? `Tidak ada approval yang sedang menunggu. Status terakhir: ${latest.status_label || statusLabel(latest.status || "selesai")}.`
          : "Belum ada request setup guard tour dari akun ini."
    );
    setText("[data-v2-setup-kpi-approval]", pending > 0 ? "Wait" : "Clear");
    setText("[data-v2-setup-kpi-method]", latest?.scan_mode || payload.patrol?.route?.scan_mode?.toUpperCase?.() || "-");
    setText("[data-v2-setup-kpi-sync]", compactGuardSetupSyncLabel(latest?.status_label || "Ready"));
  }

  async function refreshGuardSetupSummary(){
    const api = document.querySelector("[data-dashboard-api]")?.dataset.dashboardApi || "/api/employee/dashboard-v2";
    const result = window.EmployeeV2Api?.dashboard ? await window.EmployeeV2Api.dashboard({ cache: false }) : await safeFetch(api);
    if (!result.ok) return result;
    const nextPayload = window.EmployeeV2Api?.state?.setDashboardPayload
      ? window.EmployeeV2Api.state.setDashboardPayload(result.data || {})
      : {
        ...(window.__EMPLOYEE_DASHBOARD_V2__ || {}),
        ...(result.data || {}),
      };
    if (!window.EmployeeV2Api?.state?.setDashboardPayload) window.__EMPLOYEE_DASHBOARD_V2__ = nextPayload;
    renderGuardSetupSummary(nextPayload);
    return result;
  }

  function syncGuardApprovalPager(){
    const board = qs("[data-v2-guard-approval-board]");
    if (!board) return;
    const cards = qsa("[data-v2-guard-approval-card]");
    const pageSize = Math.max(1, Number(board.dataset.pageSize || 5));
    const pageCount = Math.max(1, Math.ceil(cards.length / pageSize));
    const current = Math.min(pageCount, Math.max(1, Number(board.dataset.currentPage || 1)));
    board.dataset.currentPage = String(current);
    cards.forEach((card, index) => {
      card.hidden = index < (current - 1) * pageSize || index >= current * pageSize;
    });
    const pager = qs("[data-v2-guard-approval-pager]");
    const label = qs("[data-v2-approval-page-label]");
    const prev = qs("[data-v2-approval-prev]");
    const next = qs("[data-v2-approval-next]");
    if (pager) pager.hidden = cards.length <= pageSize;
    if (label) label.textContent = `${current}/${pageCount}`;
    if (prev) prev.disabled = current <= 1;
    if (next) next.disabled = current >= pageCount;
  }

  async function clearRejectedSetupRequest(button){
    const requestId = button?.dataset.requestId || "";
    if (!requestId) return;
    const status = qs("[data-v2-guard-approval-status]");
    button.disabled = true;
    setStatus(status, "Membersihkan rejected approval...", null);
    const result = await safeFetch(`/api/employee/guard_tour/setup/request/${encodeURIComponent(requestId)}/clear-rejected`, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      },
      body: JSON.stringify({}),
    });
    if (!result.ok) {
      button.disabled = false;
      setStatus(status, result.message || "Rejected approval gagal dibersihkan.", false);
      return;
    }
    button.closest("[data-v2-guard-approval-card]")?.remove();
    if (!qsa("[data-v2-guard-approval-card]").length) {
      const board = qs("[data-v2-guard-approval-board]");
      if (board) board.innerHTML = '<div class="muted-line">Belum ada pengajuan setup route atau checkpoint.</div>';
    }
    syncGuardApprovalPager();
    await refreshGuardSetupSummary();
    setStatus(status, result.message || "Rejected approval dibersihkan.", true);
  }

  async function startPatrol(){
    const status = qs("[data-v2-patrol-status-line]");
    const routeId = selectedPatrolRouteId();
    if (!routeId) {
      setStatus(status, "Pilih route guard tour terlebih dahulu.", false);
      return;
    }
    const formData = new FormData();
    appendCsrf(formData);
    formData.append("route_id", routeId);
    formData.append("client_request_id", requestId("patrol-start"));
    setStatus(status, "Memulai patrol...", null);
    const result = await safeFetch("/api/patrol/start", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) await loadPatrolStatus();
  }

  async function submitPatrolScan(form){
    const status = qs("[data-v2-patrol-status-line]");
    const patrol = window.__EMPLOYEE_DASHBOARD_V2__?.patrol || data.patrol || {};
    const tourId = patrol.tour?.id;
    const method = normalizePatrolScanMode(patrol.route?.scan_mode || qs("[data-v2-patrol-method]")?.value || "qr");
    const scanInput = qs("[data-v2-patrol-scan-data]");
    let scanValue = (scanInput?.value || "").trim();
    if (!selectedPatrolRouteId()) {
      setStatus(status, "Pilih route guard tour terlebih dahulu.", false);
      return;
    }
    if (!tourId) {
      setStatus(status, "Mulai Guard Tour terlebih dahulu.", false);
      return;
    }
    let position = lastPosition?.lat != null ? lastPosition : null;
    if (method === "gps" && !scanValue) {
      position = await capturePosition();
      if (position?.lat != null && position?.lng != null) {
        scanValue = `GPS-${Number(position.lat).toFixed(6)}-${Number(position.lng).toFixed(6)}`;
        if (scanInput) scanInput.value = scanValue;
      }
    }
    if (!scanValue) {
      setStatus(status, "Marker checkpoint wajib diisi.", false);
      return;
    }
    const formData = new FormData(form);
    appendCsrf(formData);
    formData.set("method", method);
    formData.set("tour_id", String(tourId));
    formData.set("scan_data", scanValue);
    formData.set("client_request_id", requestId("patrol-scan"));
    if (patrol.scan_proof?.value) formData.set("scan_proof", patrol.scan_proof.value);
    position = position?.lat != null ? position : await capturePosition();
    if (position.lat != null && position.lng != null) {
      formData.set("lat", String(position.lat));
      formData.set("lng", String(position.lng));
      formData.set("accuracy", String(Math.round(position.accuracy || 0)));
      formData.set("device_time", position.device_time || new Date().toISOString());
    }
    setStatus(status, "Mengirim checkpoint...", null);
    const result = await safeFetch("/api/patrol/scan", { method: "POST", body: formData });
    setStatus(status, result.message, result.ok);
    if (result.ok) {
      form.reset();
      syncPatrolScanner();
      await loadPatrolStatus();
    }
  }

  async function startCamera(){
    const video = qs("[data-v2-selfie-video]");
    const status = qs("[data-v2-camera-message]");
    if (!readPendingAttendanceAction()) {
      setStatus(status, "Camera hanya aktif setelah tombol Masuk atau Pulang.", false);
      syncSelfieCameraControls();
      return;
    }
    if (!video || !navigator.mediaDevices?.getUserMedia) {
      setStatus(status, "Kamera tidak tersedia di browser ini.", false);
      return;
    }
    stopCamera();
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: cameraFacing }, audio: false });
      video.srcObject = cameraStream;
      await video.play();
      setText("[data-v2-camera-status]", "Ready");
      setStatus(status, "Kamera aktif. Posisikan wajah di frame.", true);
      syncSelfieCameraControls();
    } catch (err) {
      setText("[data-v2-camera-status]", "Blocked");
      setStatus(status, "Izin kamera ditolak atau kamera tidak tersedia.", false);
      syncSelfieCameraControls();
    }
  }

  function stopCamera(){
    if (cameraStream) {
      cameraStream.getTracks().forEach((track) => track.stop());
      cameraStream = null;
    }
    syncSelfieCameraControls();
  }

  function cancelAttendanceSelfie(){
    const status = qs("[data-v2-camera-message]");
    try {
      window.sessionStorage?.removeItem(lsk);
      window.sessionStorage?.removeItem(pak);
    } catch (err) {
      setStatus(status, "Gagal membersihkan sesi selfie di browser.", false);
      return;
    }
    stopCamera();
    const result = qs("[data-v2-selfie-result]");
    const resultCard = qs("[data-v2-selfie-result-card]");
    if (result) {
      result.removeAttribute("src");
    }
    if (resultCard) resultCard.hidden = true;
    setStatus(status, "Attendance dibatalkan. Kembali ke Masuk/Pulang...", null);
    const attendanceUrl = window.__EMPLOYEE_V2_PAGE__?.attendance_check_url || "/dashboard/pegawai-enterprise/attendance";
    window.location.href = attendanceUrl;
  }

  function confirmAttendanceSelfie(){
    const status = qs("[data-v2-camera-message]");
    if (!readLiveSelfie() || !readPendingAttendanceAction()) {
      setStatus(status, "Ambil selfie terlebih dahulu sebelum kembali ke Attendance.", false);
      syncSelfieCameraControls();
      return;
    }
    stopCamera();
    const attendanceUrl = window.__EMPLOYEE_V2_PAGE__?.attendance_check_url || "/dashboard/pegawai-enterprise/attendance";
    if (window.EmployeeV2GroupShell?.navigateToUrl?.(attendanceUrl)) return;
    window.location.href = attendanceUrl;
  }

  function stopQrScanner(){
    if (qrStream) {
      qrStream.getTracks().forEach((track) => track.stop());
      qrStream = null;
    }
  }

  function syncQrActionState(){
    applyAttendanceActionLocks();
  }

  function normalizePatrolScanMode(value){
    const mode = String(value || "").trim().toLowerCase();
    if (mode === "nfc") return "nfc";
    if (mode === "gps") return "gps";
    return "qr";
  }

  function nextPatrolCheckpoint(patrol){
    const rows = Array.isArray(patrol?.checkpoints) ? patrol.checkpoints : [];
    return rows.find((row) => String(row.status || "").toLowerCase() === "next")
      || rows.find((row) => String(row.status || "").toLowerCase() === "pending")
      || null;
  }

  function routeScopedUrl(baseUrl, routeId){
    const base = String(baseUrl || "");
    if (!base) return "";
    try {
      const url = new URL(base, window.location.href);
      if (routeId) url.searchParams.set("route_id", routeId);
      else url.searchParams.delete("route_id");
      return url.origin === window.location.origin
        ? `${url.pathname}${url.search}${url.hash}`
        : url.href;
    } catch (err) {
      return base;
    }
  }

  function currentPatrolPayload(){
    return window.__EMPLOYEE_DASHBOARD_V2__?.patrol || data.patrol || {};
  }

  function readRouteIdFromLocation(){
    try {
      const value = new URLSearchParams(window.location.search).get("route_id") || "";
      return /^\d+$/.test(value) ? value : "";
    } catch (err) {
      return "";
    }
  }

  function readStoredPatrolRouteId(){
    try {
      const value = window.localStorage?.getItem(grk) || "";
      return /^\d+$/.test(value) ? value : "";
    } catch (err) {
      return "";
    }
  }

  function storeParentPatrolRoute(routeId){
    try {
      if (routeId) window.localStorage?.setItem(grk, String(routeId));
      else window.localStorage?.removeItem(grk);
    } catch (err) {}
  }

  function routeById(routeId, patrol = currentPatrolPayload()){
    const normalized = String(routeId || "");
    if (!normalized) return null;
    const routes = Array.isArray(patrol?.routes) ? patrol.routes : [];
    return routes.find((item) => String(item?.id || "") === normalized)
      || (String(patrol?.route?.id || "") === normalized ? patrol.route : null)
      || null;
  }

  function syncPatrolRouteLinks(routeId = selectedPatrolRouteId()){
    qsa("[data-v2-route-link]").forEach((link) => {
      const base = link.dataset.baseHref || link.getAttribute("href") || "";
      if (!link.dataset.baseHref) link.dataset.baseHref = base.split("?")[0];
      link.setAttribute("href", routeScopedUrl(link.dataset.baseHref, routeId));
    });
  }

  function syncInitialPatrolRouteScope(){
    if (pageKey !== "guardtur" && !gsp.includes(pageKey)) return "";
    const patrol = currentPatrolPayload();
    const urlRouteId = readRouteIdFromLocation();
    const storedRouteId = gsp.includes(pageKey) ? readStoredPatrolRouteId() : "";
    const payloadRouteId = patrol?.route?.id ? String(patrol.route.id) : "";
    const routeId = urlRouteId || storedRouteId || selectedPatrolRouteId() || payloadRouteId;
    const input = qs("[data-v2-patrol-route-id]");
    if (input && routeId) input.value = routeId;
    const route = routeById(routeId, patrol);
    if (route) syncPatrolRouteSelection(route);
    else syncPatrolRouteLinks(routeId);
    return routeId;
  }

  function syncPatrolRouteSelection(route){
    if (!route?.id) return;
    const routeId = String(route.id);
    const input = qs("[data-v2-patrol-route-id]");
    if (input) input.value = routeId;
    qsa("[data-v2-patrol-route-choice]").forEach((item) => {
      const active = String(item.dataset.routeId || "") === routeId;
      item.classList.toggle("is-active", active);
      const radio = item.querySelector("[data-v2-patrol-route-radio]");
      if (radio) radio.checked = active;
    });
    qsa("[data-v2-patrol-route-label]").forEach((label) => {
      label.textContent = route.name || "Pilih route";
    });
    syncPatrolRouteLinks(routeId);
  }

  function renderPatrolMap(patrol){
    const stage = qs("[data-v2-map-stage]");
    const list = qs("[data-v2-map-checkpoints]");
    if (!stage && !list) return;
    const checkpoints = Array.isArray(patrol?.checkpoints) ? patrol.checkpoints : [];
    const route = patrol?.route || null;
    const routeId = route?.id || selectedPatrolRouteId();
    const nextCheckpoint = nextPatrolCheckpoint(patrol);

    setText("[data-v2-map-route-name]", route?.name || "Rute belum aktif");
    setText("[data-v2-map-route-method]", route
      ? `${String(route.scan_mode || "qr").toUpperCase()}${route.require_gps ? " + GPS" : ""}${route.require_selfie ? " + Selfie" : ""}${route.strict_mode ? " + Strict" : ""}`
      : "-");
    setText("[data-v2-map-tour-status]", statusLabel(patrol?.status || "disabled"));
    setText("[data-v2-map-next-name]", nextCheckpoint
      ? `#${nextCheckpoint.sequence_no || "-"} ${nextCheckpoint.name || "Checkpoint"}`
      : "Belum ada checkpoint aktif");
    syncPatrolRouteLinks(routeId);

    if (stage) {
      stage.innerHTML = "";
      if (!checkpoints.length) {
        stage.innerHTML = '<span class="map-empty">Belum ada checkpoint</span>';
      } else {
        checkpoints.slice(0, 8).forEach((checkpoint, index) => {
          const point = document.createElement("span");
          const status = String(checkpoint.status || "pending").toLowerCase().replace(/[^a-z_-]/g, "") || "pending";
          point.className = `map-point status-${status}`;
          point.style.setProperty("--x", `${12 + (index % 6) * 14}%`);
          point.style.setProperty("--y", `${26 + (index % 3) * 19}%`);
          point.textContent = checkpoint.sequence_no || index + 1;
          stage.appendChild(point);
        });
      }
    }

    if (list) {
      if (!checkpoints.length) {
        const scope = (window.__EMPLOYEE_DASHBOARD_V2__ || {}).profile?.scope || {};
        const approvalActor = scope.show_client === false ? "Koordinator Site / admin operasional" : "Client Admin";
        list.innerHTML = `<div class="muted-line">Checkpoint belum tersedia. Ajukan dari Setup atau tunggu ${escapeHtml(approvalActor)} mengaktifkan route.</div>`;
      } else {
        list.innerHTML = checkpoints.slice(0, 10).map((checkpoint) => {
          const status = String(checkpoint.status || "pending").toLowerCase().replace(/[^a-z_-]/g, "") || "pending";
          const marker = checkpoint.marker_ready ? "Marker ready" : "Marker belum ada";
          const href = status === "next"
            ? routeScopedUrl(window.__EMPLOYEE_V2_PAGE__?.guardtur_scanner_url || "", routeId)
            : routeScopedUrl(window.__EMPLOYEE_V2_PAGE__?.guardtur_report_url || "", routeId);
          return `<a class="guard-map-checkpoint is-${escapeHtml(status)}" href="${escapeHtml(href)}" data-v2-route-link><strong>#${escapeHtml(checkpoint.sequence_no || "-")} ${escapeHtml(checkpoint.name || "Checkpoint")}</strong><span>${escapeHtml(statusLabel(status))} / ${escapeHtml(marker)}</span></a>`;
        }).join("");
      }
    }
  }

  function renderPatrolReport(patrol){
    const progress = patrol?.progress || {};
    setText("[data-v2-report-total]", Number(progress.total || 0));
    setText("[data-v2-report-completed]", Number(progress.completed || 0));
    setText("[data-v2-report-missed]", Number(progress.missed || 0));
    setText("[data-v2-report-completion]", `${Number(progress.percent || 0)}%`);
  }

  function selectedPatrolRouteId(){
    const inputValue = (qs("[data-v2-patrol-route-id]")?.value || "").trim();
    if (inputValue) return inputValue;
    const urlRouteId = readRouteIdFromLocation();
    if (urlRouteId && pageKey !== "guardtur_setup") return urlRouteId;
    if (gsp.includes(pageKey)) {
      const storedRouteId = readStoredPatrolRouteId();
      if (storedRouteId) return storedRouteId;
    }
    const patrol = currentPatrolPayload();
    return patrol?.route?.id ? String(patrol.route.id) : "";
  }

  function selectedPatrolRoute(patrol){
    const routeId = selectedPatrolRouteId();
    const routes = Array.isArray(patrol?.routes) ? patrol.routes : [];
    return routes.find((item) => String(item?.id || "") === routeId)
      || patrol?.route
      || routes[0]
      || null;
  }

  function selectPatrolRoute(choice){
    const selectedChoice = choice?.closest?.("[data-v2-patrol-route-choice]") || choice;
    if (!selectedChoice) return;
    qsa("[data-v2-patrol-route-choice]").forEach((item) => {
      const active = item === selectedChoice;
      item.classList.toggle("is-active", active);
      const radio = item.querySelector("[data-v2-patrol-route-radio]");
      if (radio) radio.checked = active;
    });
    const input = qs("[data-v2-patrol-route-id]");
    if (input) input.value = selectedChoice.dataset.routeId || "";
    qsa("[data-v2-patrol-route-label]").forEach((label) => {
      label.textContent = selectedChoice.dataset.routeName || selectedChoice.querySelector("strong")?.textContent || "Pilih route";
    });
    selectedChoice.closest("[data-v2-patrol-route-selector]")?.removeAttribute("open");
    if (pageKey === "guardtur") storeParentPatrolRoute(selectedChoice.dataset.routeId || "");
    syncPatrolRouteLinks(selectedChoice.dataset.routeId || "");
    syncPatrolScanner();
    if (["guardtur", "guardtur_map", "guardtur_scanner", "guardtur_report"].includes(pageKey)) loadPatrolStatus();
  }

  function selectedSetupRouteId(form){
    return (form?.querySelector("[data-v2-setup-route-id]")?.value || "").trim();
  }

  function selectedSetupRouteName(form){
    const routeId = selectedSetupRouteId(form);
    const selected = qsa("[data-v2-setup-route-choice]").find((item) => String(item.dataset.routeId || "") === routeId);
    return selected?.dataset.routeName || selected?.querySelector("strong")?.textContent || "ROUTE";
  }

  function selectSetupRoute(choice){
    const selectedChoice = choice?.closest?.("[data-v2-setup-route-choice]") || choice;
    if (!selectedChoice) return;
    const selector = selectedChoice.closest("[data-v2-setup-route-selector]");
    selector?.querySelectorAll("[data-v2-setup-route-choice]").forEach((item) => {
      item.classList.toggle("is-active", item === selectedChoice);
    });
    const form = selectedChoice.closest("[data-v2-checkpoint-setup-form]");
    const input = form?.querySelector("[data-v2-setup-route-id]");
    if (input) input.value = selectedChoice.dataset.routeId || "";
    const label = selector?.querySelector("[data-v2-setup-route-label]");
    if (label) label.textContent = selectedChoice.dataset.routeName || selectedChoice.querySelector("strong")?.textContent || "Pilih route";
    selector?.removeAttribute("open");
    syncCheckpointSetup();
  }

  async function scanQrPayload(){
    const status = qs("[data-v2-qr-status]");
    const input = qs("[data-v2-qr-data]");
    const video = qs("[data-v2-qr-video]");
    if (!input || !video) return;
    if (!("BarcodeDetector" in window)) {
      setStatus(status, "Scanner QR belum didukung browser ini.", false);
      return;
    }
    try {
      setStatus(status, "Membuka kamera QR...", null);
      stopQrScanner();
      qrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      video.srcObject = qrStream;
      video.hidden = false;
      await video.play();
      const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
      const started = Date.now();
      const tick = async () => {
        if (!qrStream) return;
        const codes = await detector.detect(video).catch(() => []);
        const value = codes?.[0]?.rawValue || "";
        if (value) {
          input.value = value;
          setStatus(status, "QR payload terbaca. Tombol MASUK/PULANG aktif.", true);
          stopQrScanner();
          video.hidden = true;
          syncQrActionState();
          return;
        }
        if (Date.now() - started > 15000) {
          setStatus(status, "QR belum terbaca. Coba scan ulang.", false);
          stopQrScanner();
          video.hidden = true;
          return;
        }
        window.requestAnimationFrame(tick);
      };
      tick();
    } catch (err) {
      setStatus(status, "Kamera QR tidak tersedia atau izin ditolak.", false);
      stopQrScanner();
      video.hidden = true;
    }
  }

  function syncPatrolScanner(){
    const form = qs("[data-v2-patrol-scan-form]");
    if (!form) return;
    const patrol = window.__EMPLOYEE_DASHBOARD_V2__?.patrol || data.patrol || {};
    const route = selectedPatrolRoute(patrol);
    const method = normalizePatrolScanMode(route?.scan_mode || qs("[data-v2-patrol-method]")?.value || "qr");
    const needsGps = Boolean(route?.require_gps || method === "gps");
    const methodInput = qs("[data-v2-patrol-method]");
    if (methodInput) methodInput.value = method === "gps" ? "qr" : method;
    const routeInput = qs("[data-v2-patrol-route-id]");
    if (routeInput && route?.id && !routeInput.value) routeInput.value = String(route.id);
    qs("[data-v2-patrol-qr-panel]")?.toggleAttribute("hidden", method !== "qr");
    qs("[data-v2-patrol-nfc-panel]")?.toggleAttribute("hidden", method !== "nfc");
    qs("[data-v2-patrol-gps-panel]")?.toggleAttribute("hidden", !needsGps);

    const indicator = qs("[data-v2-patrol-method-indicator]");
    if (indicator) {
      const strong = indicator.querySelector("strong");
      const note = indicator.querySelector("em");
      if (strong) strong.textContent = route ? method.toUpperCase() : "-";
      if (note) note.textContent = route
        ? `${route.name || "Route aktif"}${needsGps ? " / GPS verification aktif" : ""}`
        : "Belum ada route tersimpan";
    }

    const selfiePanel = qs("[data-v2-patrol-selfie-panel]");
    const selfieInput = qs("[data-v2-patrol-selfie]");
    const showSelfie = Boolean(route?.require_selfie);
    if (selfiePanel) selfiePanel.hidden = !showSelfie;
    if (selfieInput) selfieInput.disabled = !showSelfie;

    const verifyTool = qs("[data-v2-patrol-verify-tool]");
    const nextCheckpoint = nextPatrolCheckpoint(patrol);
    if (verifyTool) {
      verifyTool.textContent = "";
      verifyTool.hidden = true;
      verifyTool.classList.remove("is-warning");
    }

    const scanInput = qs("[data-v2-patrol-scan-data]");
    const submitButton = form.querySelector('button[type="submit"]');
    if (submitButton) submitButton.disabled = !Boolean(route);
    if (method === "nfc") {
      const nfcValue = (qs("[data-v2-patrol-nfc-data]")?.value || "").trim();
      if (scanInput) scanInput.value = nfcValue;
      const nfcLine = qs("[data-v2-patrol-nfc-result]");
      if (nfcLine) nfcLine.textContent = nfcValue ? `NFC marker: ${nfcValue}` : "NFC tag belum terbaca.";
    } else if (method === "qr") {
      const result = qs("[data-v2-patrol-scan-result]");
      if (result) result.textContent = scanInput?.value ? `QR marker: ${scanInput.value}` : "QR belum discan.";
    } else if (method === "gps") {
      const gpsLine = qs("[data-v2-patrol-gps-result]");
      if (gpsLine) gpsLine.textContent = nextCheckpoint
        ? `Target GPS: ${nextCheckpoint.name}`
        : "Nama checkpoint akan tampil setelah geolocation sesuai.";
    }
  }

  async function scanPatrolQrPayload(){
    const status = qs("[data-v2-patrol-status-line]");
    const resultLine = qs("[data-v2-patrol-scan-result]");
    const input = qs("[data-v2-patrol-scan-data]");
    const video = qs("[data-v2-patrol-qr-video]");
    if (!input || !video) return;
    if (!("BarcodeDetector" in window)) {
      setStatus(status, "Scanner QR belum didukung browser ini. Isi marker manual lewat NFC/QR fallback admin.", false);
      return;
    }
    try {
      setStatus(status, "Membuka kamera scanner checkpoint...", null);
      stopQrScanner();
      qrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      video.srcObject = qrStream;
      video.hidden = false;
      await video.play();
      const detector = new window.BarcodeDetector({ formats: ["qr_code", "code_128", "code_39"] });
      const started = Date.now();
      const tick = async () => {
        if (!qrStream) return;
        const codes = await detector.detect(video).catch(() => []);
        const value = (codes?.[0]?.rawValue || "").trim();
        if (value) {
          input.value = value;
          if (resultLine) resultLine.textContent = `QR marker: ${value}`;
          setStatus(status, "QR checkpoint terbaca.", true);
          stopQrScanner();
          video.hidden = true;
          syncPatrolScanner();
          return;
        }
        if (Date.now() - started > 15000) {
          setStatus(status, "QR checkpoint belum terbaca. Coba scan ulang.", false);
          stopQrScanner();
          video.hidden = true;
          return;
        }
        window.requestAnimationFrame(tick);
      };
      tick();
    } catch (err) {
      setStatus(status, "Kamera scanner tidak tersedia atau izin ditolak.", false);
      stopQrScanner();
      video.hidden = true;
    }
  }

  async function captureSelfie(){
    const video = qs("[data-v2-selfie-video]");
    const canvas = qs("[data-v2-selfie-canvas]");
    const result = qs("[data-v2-selfie-result]");
    const status = qs("[data-v2-camera-message]");
    if (!readPendingAttendanceAction()) {
      setStatus(status, "Capture hanya aktif setelah tombol Masuk atau Pulang.", false);
      syncSelfieCameraControls();
      return;
    }
    if (!cameraStream) {
      setStatus(status, "Aktifkan camera terlebih dahulu.", false);
      syncSelfieCameraControls();
      return;
    }
    if (!video || !canvas || !video.videoWidth) {
      setStatus(status, "Aktifkan camera terlebih dahulu.", false);
      return;
    }
    const scale = Math.min(1, MAX_ATTENDANCE_SELFIE_EDGE / Math.max(video.videoWidth, video.videoHeight));
    canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
    canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", .78);
    const capturedAt = new Date().toISOString();
    try {
      window.sessionStorage?.setItem(lsk, JSON.stringify({ dataUrl, capturedAt }));
    } catch (err) {
      setStatus(status, "Selfie belum tersimpan di browser. Tutup tab lain lalu capture ulang.", false);
      return;
    }
    if (result) {
      result.src = dataUrl;
    }
    const resultCard = qs("[data-v2-selfie-result-card]");
    if (resultCard) {
      resultCard.hidden = false;
      window.requestAnimationFrame(() => resultCard.scrollIntoView({ behavior: "smooth", block: "center" }));
    }
    setStatus(status, "Selfie siap. Tekan OK untuk kembali ke Masuk / Pulang.", true);
    syncSelfieCameraControls();
  }

  function switchCamera(){
    const status = qs("[data-v2-camera-message]");
    if (!readPendingAttendanceAction()) {
      setStatus(status, "Switch Camera hanya aktif setelah tombol Masuk atau Pulang.", false);
      syncSelfieCameraControls();
      return;
    }
    if (!cameraStream) {
      setStatus(status, "Aktifkan camera terlebih dahulu.", false);
      syncSelfieCameraControls();
      return;
    }
    cameraFacing = cameraFacing === "user" ? "environment" : "user";
    startCamera();
  }

  function syncAttendanceReportFilter(){
    const period = qs("[data-v2-report-period]");
    const dateInputs = qsa("[data-v2-report-date]");
    if (!period || !dateInputs.length) return;
    const allowCustomDates = period.value === "custom";
    dateInputs.forEach((input) => {
      input.disabled = !allowCustomDates;
      input.setAttribute("aria-disabled", allowCustomDates ? "false" : "true");
    });
  }

  function setupMarkerDay(){
    return String(new Date().getDate()).padStart(2, "0");
  }

  function setupCoordinatePair(value){
    const digits = String(value || "").replace(/\D/g, "");
    return (digits + "00000").slice(3, 5);
  }

  function setupLastFiveCode(value, fallback){
    const normalized = String(value || fallback)
      .trim()
      .toUpperCase()
      .replace(/[^A-Z0-9]+/g, "");
    return (normalized || fallback).slice(-5).padStart(5, "0");
  }

  function renderSetupQr(code){
    const payload = code || "ROUTE-CHECK-00-0000";
    const fallbackUrl = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&margin=8&data=${encodeURIComponent(payload)}`;
    qsa("[data-v2-setup-qr-caption]").forEach((caption) => {
      caption.textContent = payload;
    });
    qsa("[data-v2-setup-qr-image]").forEach((image) => {
      image.alt = `QR checkpoint ${payload}`;
      if (!window.QRCode?.toDataURL) {
        image.src = fallbackUrl;
        return;
      }
      window.QRCode.toDataURL(payload, {
        errorCorrectionLevel: "M",
        margin: 1,
        scale: 7,
        color: {
          dark: "#111827",
          light: "#ffffff",
        },
      }, (error, url) => {
        image.src = !error && url ? url : fallbackUrl;
      });
    });
  }

  function currentCheckpointSetupAction(form){
    return form?.querySelector("[data-v2-setup-action]:checked")?.value || "route";
  }

  function setAutoSetupRadius(input, accuracy){
    if (!input) return;
    const meters = Math.max(35, Math.min(150, Math.ceil(Number(accuracy || 0) + 15) || 35));
    input.value = String(meters);
  }

  function syncCheckpointSetup(){
    const form = qs("[data-v2-checkpoint-setup-form]");
    if (!form) return;
    const action = currentCheckpointSetupAction(form);
    form.querySelectorAll("[data-v2-setup-panel]").forEach((panel) => {
      panel.hidden = panel.dataset.v2SetupPanel !== action;
    });
    const method = normalizePatrolScanMode(form.querySelector("[data-v2-setup-method]:checked")?.value || "qr");
    qsa("[data-v2-setup-marker-mode]").forEach((node) => {
      node.textContent = method.toUpperCase();
    });

    const selfie = qs("[data-v2-setup-selfie]");
    if (selfie && method === "qr") selfie.checked = true;

    const routeName = action === "checkpoint"
      ? selectedSetupRouteName(form)
      : (form.querySelector("[data-v2-setup-route]")?.value || "ROUTE");
    const checkpointName = action === "checkpoint"
      ? (form.querySelector("[data-v2-setup-existing-checkpoint]")?.value || "CHECK")
      : (form.querySelector("[data-v2-setup-checkpoint]")?.value || "CHECK");
    const latValue = action === "checkpoint"
      ? form.querySelector("[data-v2-setup-existing-lat]")?.value
      : form.querySelector("[data-v2-setup-lat]")?.value;
    const lngValue = action === "checkpoint"
      ? form.querySelector("[data-v2-setup-existing-lng]")?.value
      : form.querySelector("[data-v2-setup-lng]")?.value;
    const route = setupLastFiveCode(routeName, "ROUTE");
    const checkpoint = setupLastFiveCode(checkpointName, "CHECK");
    const lat = setupCoordinatePair(latValue);
    const lng = setupCoordinatePair(lngValue);
    const code = `${route}-${checkpoint}-${setupMarkerDay()}-${lat}${lng}`;
    const codeNode = qs("[data-v2-setup-marker-code]");
    if (codeNode) codeNode.textContent = code;
    renderSetupQr(code);
  }

  function captureCheckpointSetupLocation(scope = ""){
    const form = qs("[data-v2-checkpoint-setup-form]");
    const status = qs("[data-v2-checkpoint-setup-form] .inline-status");
    if (!navigator.geolocation) {
      setStatus(status, "GPS browser tidak tersedia. Isi koordinat checkpoint manual.", false);
      return;
    }
    setStatus(status, "Mengambil koordinat checkpoint...", null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const isExisting = scope === "existing" || currentCheckpointSetupAction(form) === "checkpoint";
        const lat = qs(isExisting ? "[data-v2-setup-existing-lat]" : "[data-v2-setup-lat]");
        const lng = qs(isExisting ? "[data-v2-setup-existing-lng]" : "[data-v2-setup-lng]");
        const radius = qs(isExisting ? "[data-v2-setup-existing-radius]" : "[data-v2-setup-radius]");
        if (lat) lat.value = position.coords.latitude.toFixed(6);
        if (lng) lng.value = position.coords.longitude.toFixed(6);
        setAutoSetupRadius(radius, position.coords.accuracy);
        setStatus(status, "Koordinat checkpoint berhasil diset.", true);
        syncCheckpointSetup();
      },
      () => {
        setStatus(status, "Gagal mengambil GPS. Pastikan izin lokasi aktif atau isi manual.", false);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 },
    );
  }

  async function submitCheckpointSetupRequest(form){
    if (!form) return;
    if (form.dataset.v2SetupSubmitting === "1") return;
    const status = form.querySelector(".inline-status");
    const method = normalizePatrolScanMode(form.querySelector("[data-v2-setup-method]:checked")?.value || "qr");
    const action = currentCheckpointSetupAction(form);
    const routeName = (form.querySelector("[data-v2-setup-route]")?.value || "").trim();
    const selectedRouteId = selectedSetupRouteId(form);
    const checkpointName = action === "checkpoint"
      ? (form.querySelector("[data-v2-setup-existing-checkpoint]")?.value || "").trim()
      : (form.querySelector("[data-v2-setup-checkpoint]")?.value || "").trim();
    if ((action === "route" && !routeName) || !checkpointName) {
      setStatus(status, "Nama route dan checkpoint wajib diisi.", false);
      return;
    }
    if (action === "checkpoint" && !selectedRouteId) {
      setStatus(status, "Pilih route tujuan sebelum meminta approval.", false);
      return;
    }
    const latSelector = action === "checkpoint" ? "[data-v2-setup-existing-lat]" : "[data-v2-setup-lat]";
    const lngSelector = action === "checkpoint" ? "[data-v2-setup-existing-lng]" : "[data-v2-setup-lng]";
    const radiusSelector = action === "checkpoint" ? "[data-v2-setup-existing-radius]" : "[data-v2-setup-radius]";
    const button = form.querySelector("button[type='submit']");
    form.dataset.v2SetupSubmitting = "1";
    if (button) button.disabled = true;
    setStatus(status, "Mengirim request setup ke admin...", null);
    const result = await safeFetch("/api/employee/guard_tour/setup/request", {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      },
      body: JSON.stringify({
        setup_action: action,
        route_id: selectedRouteId,
        route_name: routeName,
        checkpoint_name: checkpointName,
        scan_mode: method === "nfc" ? "nfc" : "qr",
        require_selfie: form.querySelector("[data-v2-setup-selfie]")?.checked ? 1 : 0,
        require_gps: form.querySelector("[data-v2-setup-gps]")?.checked || form.querySelector(latSelector)?.value || form.querySelector(lngSelector)?.value ? 1 : 0,
        strict_mode: form.querySelector("[data-v2-setup-strict]")?.checked ? 1 : 0,
        min_scan_interval_seconds: (form.querySelector("[data-v2-setup-interval]")?.value || "").trim(),
        latitude: (form.querySelector(latSelector)?.value || "").trim(),
        longitude: (form.querySelector(lngSelector)?.value || "").trim(),
        radius_meters: (form.querySelector(radiusSelector)?.value || "").trim(),
        notes: (form.querySelector("textarea")?.value || "").trim(),
      }),
    });
    if (!result.ok) {
      setStatus(status, result.message || "Request setup gagal dikirim.", false);
      form.dataset.v2SetupSubmitting = "0";
      if (button) button.disabled = false;
      return;
    }
    form.reset();
    syncCheckpointSetup();
    await refreshGuardSetupSummary();
    setStatus(status, result.message || "Request setup dikirim untuk approval admin.", true);
    form.dataset.v2SetupSubmitting = "0";
    if (button) button.disabled = false;
  }

  function clampSetupTolerance(input){
    if (!input) return;
    const digits = String(input.value || "").replace(/\D/g, "").slice(0, 2);
    if (!digits) {
      input.value = "";
      return;
    }
    input.value = String(Math.min(Number(digits), 99));
  }

  if (A || O || G) qsa("[data-v2-capture-gps]").forEach((button) => button.addEventListener("click", async () => {
    const position = await capturePosition();
    const patrol = window.__EMPLOYEE_DASHBOARD_V2__?.patrol || data.patrol || {};
    const method = normalizePatrolScanMode(patrol.route?.scan_mode || qs("[data-v2-patrol-method]")?.value || "qr");
    if (button.hasAttribute("data-v2-patrol-gps-proof") && method === "gps" && position?.lat != null && position?.lng != null) {
      const scanInput = qs("[data-v2-patrol-scan-data]");
      if (scanInput) scanInput.value = `GPS-${Number(position.lat).toFixed(6)}-${Number(position.lng).toFixed(6)}`;
    }
    const gpsLine = qs("[data-v2-patrol-gps-result]");
    const nextCheckpoint = nextPatrolCheckpoint(patrol);
    if (gpsLine && position?.lat != null && position?.lng != null) {
      gpsLine.textContent = nextCheckpoint
        ? `GPS captured untuk ${nextCheckpoint.name}. Lanjut submit setelah marker ${method.toUpperCase()} valid.`
        : "GPS captured. Tidak ada checkpoint berikutnya.";
    }
    syncPatrolScanner();
  }));
  if (A) qs("[data-v2-scan-qr]")?.addEventListener("click", scanQrPayload);
  if (A) qs("[data-v2-qr-data]")?.addEventListener("input", syncQrActionState);
  if (A) qsa("[data-v2-attendance-action]").forEach((button) => {
    button.addEventListener("click", () => submitAttendance(button.dataset.v2AttendanceAction));
  });
  if (A) qs("[data-v2-load-attendance]")?.addEventListener("click", loadAttendanceToday);
  if (A) bindAttendanceReadinessCollapse();
  if (O || G) qsa("[data-v2-ops-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      submitOps(form);
    });
  });
  if (A || P) qs("[data-v2-leave-form]")?.addEventListener("submit", (event) => {
    if (event.currentTarget.dataset.v2LeaveBound === "1") return;
    event.preventDefault();
    event.currentTarget.dataset.submitAction = event.submitter?.value || "submit";
    submitLeave(event.currentTarget);
  });
  if (A || P) qsa("[data-v2-leave-submit]").forEach((button) => {
    button.addEventListener("click", () => submitLeaveDraft(button));
  });
  if (A || P) qsa("[data-v2-leave-cancel]").forEach((button) => {
    button.addEventListener("click", () => cancelLeaveRequest(button));
  });
  if (A) qs("[data-v2-regularization-form]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    submitRegularization(event.currentTarget, event.submitter);
  });
  if (A) qsa("[data-v2-regularization-cancel]").forEach((button) => {
    button.addEventListener("click", () => cancelRegularization(button));
  });
  if (A) qsa("[data-v2-regularization-submit]").forEach((button) => {
    button.addEventListener("click", () => submitRegularizationDraft(button));
  });
  if (P) qs("[data-v2-profile-photo-form]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    submitProfilePhoto(event.currentTarget);
  });
  if (O) qs("[data-v2-load-ops]")?.addEventListener("click", loadOpsTimeline);
  if (O) qs("[data-v2-patrol-start]")?.addEventListener("click", startPatrol);
  if (G) qs("[data-v2-patrol-scan-form]")?.addEventListener("submit", (event) => {
    event.preventDefault();
    submitPatrolScan(event.currentTarget);
  });
  if (G) qs("[data-v2-load-patrol]")?.addEventListener("click", loadPatrolStatus);
  const checkpointSetupForm = G ? qs("[data-v2-checkpoint-setup-form]") : null;
  if (checkpointSetupForm && checkpointSetupForm.dataset.v2SetupBound !== "1") {
    checkpointSetupForm.dataset.v2SetupBound = "1";
    checkpointSetupForm.addEventListener("submit", (event) => {
      event.preventDefault();
      submitCheckpointSetupRequest(event.currentTarget);
    });
  }
  if (G) qsa("[data-v2-patrol-route-choice]").forEach((choice) => {
    choice.addEventListener("click", () => selectPatrolRoute(choice));
  });
  if (G) qsa("[data-v2-patrol-route-radio]").forEach((input) => {
    input.addEventListener("change", () => selectPatrolRoute(input));
  });
  if (G) qsa("[data-v2-setup-route-choice]").forEach((choice) => {
    choice.addEventListener("click", () => selectSetupRoute(choice));
  });
  if (G) qs("[data-v2-patrol-nfc-data]")?.addEventListener("input", syncPatrolScanner);
  if (G) qs("[data-v2-patrol-scan-qr]")?.addEventListener("click", scanPatrolQrPayload);
  if (A) qs("[data-v2-camera-start]")?.addEventListener("click", startCamera);
  if (A) qs("[data-v2-camera-capture]")?.addEventListener("click", captureSelfie);
  if (A) qs("[data-v2-camera-switch]")?.addEventListener("click", switchCamera);
  if (A) qs("[data-v2-confirm-selfie]")?.addEventListener("click", confirmAttendanceSelfie);
  if (A) qs("[data-v2-cancel-selfie]")?.addEventListener("click", cancelAttendanceSelfie);
  if (A) qs("[data-v2-report-period]")?.addEventListener("change", syncAttendanceReportFilter);
  if (G) qsa("[data-v2-setup-action], [data-v2-setup-method]").forEach((input) => input.addEventListener("change", syncCheckpointSetup));
  if (G) qs("[data-v2-setup-selfie]")?.addEventListener("change", syncCheckpointSetup);
  if (G) qsa("[data-v2-setup-route], [data-v2-setup-checkpoint], [data-v2-setup-lat], [data-v2-setup-lng], [data-v2-setup-existing-checkpoint], [data-v2-setup-existing-lat], [data-v2-setup-existing-lng]").forEach((input) => {
    input.addEventListener("input", syncCheckpointSetup);
  });
  if (G) qsa("[data-v2-setup-location]").forEach((button) => {
    button.addEventListener("click", () => captureCheckpointSetupLocation(button.dataset.v2SetupLocation || ""));
  });
  if (G) qsa("[data-v2-clear-rejected-setup]").forEach((button) => {
    button.addEventListener("click", () => clearRejectedSetupRequest(button));
  });
  if (G) qs("[data-v2-approval-prev]")?.addEventListener("click", () => {
    const board = qs("[data-v2-guard-approval-board]");
    if (!board) return;
    board.dataset.currentPage = String(Math.max(1, Number(board.dataset.currentPage || 1) - 1));
    syncGuardApprovalPager();
  });
  if (G) qs("[data-v2-approval-next]")?.addEventListener("click", () => {
    const board = qs("[data-v2-guard-approval-board]");
    if (!board) return;
    board.dataset.currentPage = String(Number(board.dataset.currentPage || 1) + 1);
    syncGuardApprovalPager();
  });
  if (G) qs("[data-v2-setup-tolerance]")?.addEventListener("input", (event) => clampSetupTolerance(event.currentTarget));
  lifecycle.on?.(window, "online", updateReadiness);
  lifecycle.on?.(window, "offline", updateReadiness);
  const cleanupMedia = () => {
    stopCamera();
    stopQrScanner();
  };
  if (lifecycle.registerMediaCleanup) lifecycle.registerMediaCleanup(cleanupMedia);
  if (lifecycle.on) {
    lifecycle.on(window, "pagehide", cleanupMedia, { once: true });
    lifecycle.on(window, "employeev2:before-swap", cleanupMedia, { once: true });
  } else {
    window.addEventListener("pagehide", cleanupMedia, { once: true });
    window.addEventListener("employeev2:before-swap", cleanupMedia, { once: true });
  }

  updateNetworkBanner();
  startHeroClock();
  setDutyState(data.profile?.duty_status || data.attendance?.duty_status);
  updateReadiness();
  if (A) syncQrActionState();
  if (A) syncSelfieCameraControls("init");
  if (A) syncAttendanceReportFilter();
  if (G) renderGuardSetupSummary(data);
  if (G) syncGuardApprovalPager();
  if (G) syncCheckpointSetup();
  const initialPatrolRouteId = G ? syncInitialPatrolRouteScope() : "";
  if (pageKey === "guardtur" && initialPatrolRouteId) storeParentPatrolRoute(initialPatrolRouteId);
  if (G) syncPatrolScanner();
  if (A) initAttendanceAnnouncements();
  if (A) renderLiveSelfieReady();
  if (pageKey === "attendance_check") prepareAttendanceEntry();
  if (O) loadOpsTimeline();
  if (["guardtur_map", "guardtur_scanner", "guardtur_report"].includes(pageKey)) loadPatrolStatus();
  if (pageKey === "personal") loadLeaveHistory();
  if (pageKey === "attendance_permission") loadRegularizations();
  window.dispatchEvent(new CustomEvent("employeev2:after-init", { detail: { pageKey } }));
}

window.EmployeeV2Pages = { init };
init();
})();
