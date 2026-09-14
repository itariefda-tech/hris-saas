// Geolocation shim: use Capacitor plugin when available, fallback to browser API.
const Geolocation = (() => {
  const capacitorGeo = window.Capacitor?.Plugins?.Geolocation;
  if (capacitorGeo) return capacitorGeo;
  const hasBrowserGeo = "geolocation" in navigator;
  return {
    async requestPermissions() {
      return { location: hasBrowserGeo ? "granted" : "denied" };
    },
    async checkPermissions() {
      return { location: hasBrowserGeo ? "granted" : "denied" };
    },
    async getCurrentPosition(options) {
      return new Promise((resolve, reject) => {
        if (!hasBrowserGeo) {
          reject(new Error("Geolocation not supported"));
          return;
        }
        navigator.geolocation.getCurrentPosition(resolve, reject, options);
      });
    },
  };
})();

const themeToggle = document.querySelector("[data-theme-toggle]");
const THEME_OPTIONS = Array.isArray(window.__GMI_ENABLED_THEMES)
  ? window.__GMI_ENABLED_THEMES
  : ["dark", "light"];
const clockHH = document.getElementById("clockHH");
const clockMM = document.getElementById("clockMM");
const clockColon = document.getElementById("clockColon");
const bodyEl = document.body;

function readLegacyCapabilities(){
  const node = document.getElementById("legacyCapabilities");
  try {
    const parsed = JSON.parse(node?.textContent || "{}");
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch (err) {
    return {};
  }
}

let legacyCapabilities = readLegacyCapabilities();
window.__employeeLegacyCapabilities = legacyCapabilities;

function hasLegacyCapability(name){
  return Boolean(legacyCapabilities && legacyCapabilities[name]);
}

const swipeTrack = document.getElementById("swipeTrack");
const swipeViewport = document.querySelector(".swipe-viewport");
const navButtons = Array.from(document.querySelectorAll(".nav-btn"));
const floatingNav = document.getElementById("floatingNav");
const navHandle = document.getElementById("navHandle");

const attMethod = document.getElementById("attMethod");
const modeChips = Array.from(document.querySelectorAll("#attendanceModeChips .chip"));
const btnLocation = document.getElementById("btnLocation");
const latEl = document.getElementById("lat");
const lonEl = document.getElementById("lon");
const presenceStatusTitle = document.getElementById("presenceStatusTitle");
const selfieFile = document.getElementById("selfieFile");
const selfiePreview = document.getElementById("selfiePreview");
const selfiePick = document.querySelector(".selfie-pick");
const selfieBlock = document.querySelector(".tool-selfie");
const btnScan = document.getElementById("btnScan");
const qrStatus = document.getElementById("qrStatus");
const qrVideo = document.getElementById("qrVideo");
const qrData = document.getElementById("qrData");
const qrBlock = document.querySelector(".tool-qr");
const btnCheckin = document.getElementById("btnCheckin");
const btnCheckout = document.getElementById("btnCheckout");
const btnBreakStart = document.getElementById("btnBreakStart");
const btnBreakEnd = document.getElementById("btnBreakEnd");
const legacyWorkContext = document.getElementById("legacyWorkContext");
const legacyTaskContext = document.getElementById("legacyTaskContext");
const legacyClientContext = document.getElementById("legacyClientContext");
const legacyGeneralContext = document.getElementById("legacyGeneralContext");
const attendanceButtons = { checkin: btnCheckin, checkout: btnCheckout, break_start: btnBreakStart, break_end: btnBreakEnd };
const attendanceEndpoints = {
  checkin: "/api/attendance/checkin", checkout: "/api/attendance/checkout",
  break_start: "/api/attendance/break-start", break_end: "/api/attendance/break-end",
};

function normalizeTheme(theme){
  return THEME_OPTIONS.includes(theme) ? theme : (THEME_OPTIONS.includes("dark") ? "dark" : THEME_OPTIONS[0] || "dark");
}

function getCsrfToken(){
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

function persistTheme(theme){
  const token = getCsrfToken();
  if (!token || typeof fetch !== "function") return;
  fetch("/api/user/theme", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": token,
    },
    body: JSON.stringify({ theme }),
  }).catch(() => {});
}
const checkinStatus = document.getElementById("checkinStatus");
const checkoutStatus = document.getElementById("checkoutStatus");
const attToast = document.getElementById("attToast");
const lastActionTime = document.getElementById("lastActionTime");
const lastActionBadge = document.getElementById("lastActionBadge");
const helpModal = document.getElementById("helpModal");
const btnHelp = document.getElementById("btnHelp");
const btnHelpClose = document.getElementById("btnHelpClose");
const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

const leaveType = document.getElementById("leaveType");
const leaveFrom = document.getElementById("leaveFrom");
const leaveTo = document.getElementById("leaveTo");
const leaveReason = document.getElementById("leaveReason");
const leaveAttachment = document.getElementById("leaveAttachment");
const btnLeave = document.getElementById("btnLeave");
const btnLeaveDraft = document.getElementById("btnLeaveDraft");
const leaveToast = document.getElementById("leaveToast");
const leaveStory = document.getElementById("leaveStory");
const leaveActionButtons = Array.from(document.querySelectorAll(".leave-action-btn"));
const leaveSheet = document.getElementById("leaveSheet");
const leaveTypeLabel = document.getElementById("leaveTypeLabel");
const leavePendingCount = document.getElementById("leavePendingCount");
const btnLeaveRefresh = document.getElementById("btnLeaveRefresh");
const leaveSheetClose = document.getElementById("leaveSheetClose");
const leaveDetailModal = document.getElementById("leaveDetailModal");
const leaveDetailClose = document.getElementById("leaveDetailClose");
const leaveDetailType = document.getElementById("leaveDetailType");
const leaveDetailRange = document.getElementById("leaveDetailRange");
const leaveDetailReason = document.getElementById("leaveDetailReason");
const leaveDetailNote = document.getElementById("leaveDetailNote");
const kpiLocationValue = document.getElementById("kpiLocationStatus");
const kpiLocationCoords = document.getElementById("kpiLocationCoords");
const kpiMasukValue = document.getElementById("kpiMasukValue");
const kpiMasukMeta = document.getElementById("kpiMasukMeta");
const presenceMethodLabel = document.getElementById("presenceMethodLabel");
const presenceMethodLabelTrack = presenceMethodLabel?.querySelector(".presence-method-label-track");
const netStatusBadge = document.getElementById("netStatusHeader");
const netStatusLabel = netStatusBadge?.querySelector(".network-label");
const netStatusAlert = document.getElementById("netStatusAlert");
const reportFieldEls = {
  present: document.querySelector(".report-item[data-field='present'] strong"),
  late: document.querySelector(".report-item[data-field='late'] strong"),
  izin: document.querySelector(".report-item[data-field='izin'] strong"),
  sakit: document.querySelector(".report-item[data-field='sakit'] strong"),
};
const dailyReportRows = document.getElementById("dailyReportRows");
const patrolRouteLabel = document.getElementById("patrolRouteLabel");
const patrolStatusBadge = document.getElementById("patrolStatusBadge");
const patrolProgressText = document.getElementById("patrolProgressText");
const patrolProgressPercent = document.getElementById("patrolProgressPercent");
const patrolProgressBar = document.getElementById("patrolProgressBar");
const patrolNextCheckpoint = document.getElementById("patrolNextCheckpoint");
const patrolSecurityMode = document.getElementById("patrolSecurityMode");
const patrolCheckpointList = document.getElementById("patrolCheckpointList");
const patrolCheckpointPagination = document.getElementById("patrolCheckpointPagination");
const patrolHistoryList = document.getElementById("patrolHistoryList");
const patrolToast = document.getElementById("patrolToast");
const btnPatrolStart = document.getElementById("btnPatrolStart");
const btnPatrolRefresh = document.getElementById("btnPatrolRefresh");
const btnPatrolScan = document.getElementById("btnPatrolScan");
const btnPatrolNfc = document.getElementById("btnPatrolNfc");
const btnPatrolSubmit = document.getElementById("btnPatrolSubmit");
const btnPatrolLocation = document.getElementById("btnPatrolLocation");
const patrolModeChips = Array.from(document.querySelectorAll(".patrol-mode-chip"));
const patrolScanPanelQr = document.getElementById("patrolScanPanelQr");
const patrolScanPanelNfc = document.getElementById("patrolScanPanelNfc");
const patrolScanStatus = document.getElementById("patrolScanStatus");
const patrolNfcStatus = document.getElementById("patrolNfcStatus");
const patrolQrVideo = document.getElementById("patrolQrVideo");
const patrolScanData = document.getElementById("patrolScanData");
const patrolGpsStatus = document.getElementById("patrolGpsStatus");
const patrolGpsCoords = document.getElementById("patrolGpsCoords");
const patrolSelfieFile = document.getElementById("patrolSelfieFile");
const patrolSelfiePreview = document.getElementById("patrolSelfiePreview");
const patrolSelfieHint = document.getElementById("patrolSelfieHint");
const patrolOpsForm = document.getElementById("patrolOpsForm");
const patrolOpsCategory = document.getElementById("patrolOpsCategory");
const patrolOpsEventType = document.getElementById("patrolOpsEventType");
const patrolOpsGateDirection = document.getElementById("patrolOpsGateDirection");
const patrolOpsVehiclePlate = document.getElementById("patrolOpsVehiclePlate");
const patrolOpsVehicleType = document.getElementById("patrolOpsVehicleType");
const patrolOpsIncidentSeverity = document.getElementById("patrolOpsIncidentSeverity");
const patrolOpsNote = document.getElementById("patrolOpsNote");
const patrolOpsPhoto = document.getElementById("patrolOpsPhoto");
const btnPatrolOpsSubmit = document.getElementById("btnPatrolOpsSubmit");
const patrolOpsHandoverChecklist = document.getElementById("patrolOpsHandoverChecklist");
const patrolOpsTimeline = document.getElementById("patrolOpsTimeline");
const patrolOpsToast = document.getElementById("patrolOpsToast");
const patrolOpsAlert = document.getElementById("patrolOpsAlert");
const patrolOpsQuickButtons = Array.from(document.querySelectorAll("[data-patrol-ops-quick]"));
const btnPatrolOpsEmergency = document.getElementById("btnPatrolOpsEmergency");

let qrStream = null;
let qrDetector = null;
let qrActive = false;
let qrLastValue = "";
let swipeIndex = 0;
let toastTimer = null;
let leaveToastTimer = null;
let lastAccuracy = "";
let lastDeviceTime = "";
let attendanceSelfieCapturedAt = "";
let locationActive = false;
let hasLocation = false;
let isOnline = navigator.onLine;
let hasCheckedIn = false;
let legacyAttendanceState = null;
let attendanceStateAvailable = false;
let attendanceStateRequestSequence = 0;
let attendanceSubmitting = false;
const attendanceAttemptKeys = {};
const leaveActionInFlight = new Set();
let patrolState = null;
let patrolMode = "qr";
let patrolAllowedModes = ["qr"];
let patrolQrStream = null;
let patrolQrDetector = null;
let patrolQrActive = false;
let patrolQrLastValue = "";
let patrolGpsLat = "";
let patrolGpsLng = "";
let patrolGpsAccuracy = "";
let patrolGpsDeviceTime = "";
let patrolToastTimer = null;
let patrolOpsToastTimer = null;
let patrolOpsLoading = false;
let patrolAutoRefreshTimer = null;
let patrolCheckpointPage = 1;
let patrolBound = false;
let patrolStarting = false;
let patrolSubmitting = false;
let patrolScanClientRequestId = "";
let patrolScanDraftAnnounced = false;
const PATROL_CHECKPOINT_PAGE_SIZE = 5;
const PATROL_SCAN_DRAFT_KEY = "gmi_patrol_scan_draft_v1";
const PATROL_SUBMIT_IDLE_LABEL = btnPatrolSubmit?.textContent?.trim() || "Kirim Checkpoint";
const PATROL_OPS_DRAFT_KEY = "gmi_patrol_ops_draft_v1";
const PATROL_OPS_PHOTO_COMPRESS_TIMEOUT_MS = 9000;
let patrolOpsRestoringDraft = false;
let patrolOpsSubmitting = false;
let patrolOpsBound = false;
let patrolOpsClientRequestId = "";
const PATROL_OPS_SUBMIT_IDLE_LABEL = btnPatrolOpsSubmit?.textContent?.trim() || "Kirim Aktivitas";
let patrolOpsEmergencyConfirmEl = null;
const attendanceModeStorage = {
  gps_selfie: "gmi_att_mode_gps_selfie",
  gps: "gmi_att_mode_gps",
  qr: "gmi_att_mode_qr",
};
const ownerDisplaySettings = window.__GMI_OWNER_DISPLAY_SETTINGS && typeof window.__GMI_OWNER_DISPLAY_SETTINGS === "object"
  ? window.__GMI_OWNER_DISPLAY_SETTINGS
  : {};
const ownerAttendanceModes = normalizeOwnerAttendanceModes(ownerDisplaySettings.attendanceModes || ownerDisplaySettings.attendance_modes);
const methodLabelMap = {
  gps_selfie: "GPS+SELFIE",
  gps: "GPS",
  qr: "SCAN QR",
};

function normalizeOwnerAttendanceModes(rawModes){
  const source = rawModes && typeof rawModes === "object" ? rawModes : {};
  const modes = {
    gps_selfie: typeof source.gps_selfie === "boolean" ? source.gps_selfie : null,
    gps: typeof source.gps === "boolean" ? source.gps : null,
    qr: typeof source.qr === "boolean" ? source.qr : null,
  };
  if (modes.gps_selfie === null && modes.gps === null && modes.qr === null){
    return null;
  }
  const normalized = {
    gps_selfie: modes.gps_selfie === null ? false : modes.gps_selfie,
    gps: modes.gps === null ? false : modes.gps,
    qr: modes.qr === null ? false : modes.qr,
  };
  if (normalized.gps_selfie && normalized.gps){
    normalized.gps_selfie = false;
  }
  if (!normalized.gps_selfie && !normalized.gps && !normalized.qr){
    normalized.gps_selfie = true;
  }
  return normalized;
}

function pad2(n){
  return String(n).padStart(2, "0");
}

function toIsoDate(value){
  const raw = (value || "").trim();
  if (!raw) return "";
  const match = raw.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if (match) {
    return `${match[3]}-${match[2]}-${match[1]}`;
  }
  return raw;
}

function parseIsoDate(value){
  const iso = toIsoDate(value);
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return { iso, date };
}

function appendCsrf(formData){
  if (!formData || !csrfToken) return;
  formData.append("csrf_token", csrfToken);
}

function updatePresenceReadiness(){
  const activeAction = legacyAttendanceState?.active_action || "checkin";
  const readiness = legacyAttendanceState?.readiness?.[activeAction] || null;
  const requirements = readiness?.requires || {};
  const hasSelfie = Boolean(selfieFile?.files?.length) && selfiePreview?.style?.display !== "none";
  const hasQr = Boolean(qrData?.value?.trim());
  const contextReady = legacyContextReady(readiness);
  const localEvidenceReady = Boolean(
    isOnline
    && (!requirements.location || (locationActive && hasLocation))
    && (!requirements.selfie || hasSelfie)
    && (!requirements.qr || hasQr)
  );
  const serverReady = Boolean(attendanceStateAvailable && readiness?.ready);
  const ready = serverReady && localEvidenceReady && contextReady && !attendanceSubmitting;
  const blocker = readiness?.blockers?.[0]?.message || "Status presensi belum dapat diverifikasi. Coba lagi.";

  if (presenceStatusTitle) {
    let label = "Memeriksa kesiapan presensi...";
    if (attendanceStateAvailable) {
      if (!serverReady) label = blocker;
      else if (!contextReady) label = "Lengkapi konteks kerja wajib terlebih dahulu.";
      else if (!localEvidenceReady) label = "Lengkapi bukti presensi terlebih dahulu.";
      else label = activeAction === "checkout" ? "Siap Pulang" : "Siap Masuk";
    }
    presenceStatusTitle.textContent = label;
    presenceStatusTitle.classList.toggle("is-ready", ready);
    presenceStatusTitle.classList.toggle("is-done", Boolean(legacyAttendanceState?.attendance_state?.checked_out));
    presenceStatusTitle.setAttribute("aria-label", label);
  }
  if (netStatusAlert) {
    netStatusAlert.textContent = attendanceStateAvailable && !serverReady ? blocker : "";
  }
  if (btnLocation) btnLocation.classList.toggle("is-warning", Boolean(requirements.location) && !hasLocation);
  const canCheckin = ready && activeAction === "checkin";
  const canCheckout = ready && activeAction === "checkout";
  if (btnCheckin) {
    btnCheckin.disabled = !canCheckin;
    btnCheckin.setAttribute("aria-disabled", canCheckin ? "false" : "true");
  }
  if (btnCheckout) {
    btnCheckout.disabled = !canCheckout;
    btnCheckout.setAttribute("aria-disabled", canCheckout ? "false" : "true");
  }
  ["break_start", "break_end"].forEach((action) => {
    const button = attendanceButtons[action];
    const decision = legacyAttendanceState?.readiness?.[action];
    const requirements = decision?.requires || {};
    const enabled = Boolean(attendanceStateAvailable && legacyAttendanceState?.break?.enabled
      && decision?.ready && isOnline && !attendanceSubmitting && legacyContextReady(decision)
      && (!requirements.location || (locationActive && hasLocation))
      && (!requirements.selfie || hasSelfie) && (!requirements.qr || hasQr));
    if (button) {
      button.disabled = !enabled;
      button.setAttribute("aria-disabled", String(!enabled));
    }
  });
}

function legacyContextReady(readiness){
  const requires = readiness?.requires || {};
  return (!requires.task_context || Boolean(legacyTaskContext?.value.trim() || legacyGeneralContext?.value.trim()))
    && (!requires.client_context || Boolean(legacyClientContext?.value.trim()));
}

function renderLegacyWorkContext(readiness){
  if (!legacyWorkContext) return;
  const requires = readiness?.requires || {};
  const summary = readiness?.work_plan_summary || {};
  const mode = summary.work_mode || readiness?.work_plan?.work_mode || "ONSITE";
  legacyWorkContext.hidden = !(requires.task_context || requires.client_context || mode !== "ONSITE");
  document.getElementById("legacyWorkModeLabel").textContent = `Konteks kerja · ${summary.work_mode_label || mode}`;
  document.getElementById("legacyTaskContextField").hidden = !requires.task_context;
  document.getElementById("legacyClientContextField").hidden = !requires.client_context;
  legacyTaskContext.required = Boolean(requires.task_context);
  legacyClientContext.required = Boolean(requires.client_context);
}

function appendLegacyWorkContext(formData, readiness){
  if (!legacyContextReady(readiness)) {
    const requires = readiness?.requires || {};
    const missingClient = requires.client_context && !legacyClientContext?.value.trim();
    (missingClient ? legacyClientContext : legacyTaskContext)?.focus();
    return false;
  }
  if (legacyWorkContext?.hidden) return true;
  if (!legacyTaskContext?.closest('[hidden]') && legacyTaskContext?.value.trim()) formData.append("mobile_task_context", legacyTaskContext.value.trim());
  if (!legacyClientContext?.closest('[hidden]') && legacyClientContext?.value.trim()) formData.append("client_visit_context", legacyClientContext.value.trim());
  if (legacyGeneralContext?.value.trim()) formData.append("work_context", legacyGeneralContext.value.trim());
  formData.append("work_context_enforced", "1");
  return true;
}

[legacyTaskContext, legacyClientContext, legacyGeneralContext].forEach((input) => {
  input?.addEventListener("input", updatePresenceReadiness);
});

function setLocationStatus(active){
  locationActive = active;
  updatePresenceReadiness();
  refreshLocationKpi();
}

function getMethodLabel(value){
  if (!value) {
    return methodLabelMap.gps_selfie;
  }
  return methodLabelMap[value] || value.replace(/_/g, " ").toUpperCase();
}

function refreshLocationKpi(){
  if (!kpiLocationValue) return;
  kpiLocationValue.textContent = locationActive ? "Aktif" : "Tidak aktif";
}

function refreshLocationCoords(){
  if (!kpiLocationCoords || !latEl || !lonEl) return;
  const lat = (latEl.value || "").trim();
  const lon = (lonEl.value || "").trim();
  if (lat && lon) {
    kpiLocationCoords.textContent = `${lat}, ${lon}`;
  } else {
    kpiLocationCoords.textContent = "Belum ada koordinat.";
  }
}

function refreshNetworkBadge(){
  if (!netStatusBadge) return;
  const statusText = isOnline ? "Online" : "Offline";
  netStatusBadge.classList.toggle("online", isOnline);
  netStatusBadge.classList.toggle("offline", !isOnline);
  netStatusBadge.setAttribute("aria-label", `${statusText} jaringan`);
  netStatusBadge.dataset.status = statusText.toLowerCase();
  if (netStatusLabel) {
    netStatusLabel.textContent = statusText;
  }
  if (netStatusAlert) {
    if (isOnline) {
      netStatusAlert.textContent = "";
      netStatusAlert.classList.remove("active");
    } else {
      netStatusAlert.textContent = "Segera periksa data/internet (wajib online)";
      netStatusAlert.classList.add("active");
    }
  }
}

function hideSelfiePreview(){
  if (!selfiePreview) return;
  selfiePreview.src = "";
  selfiePreview.style.display = "none";
}

function updateSelfiePickState(ready){
  if (!selfiePick) return;
  selfiePick.classList.toggle("is-ready", ready);
}

function resetSelfieSelection(){
  if (selfieFile) {
    selfieFile.value = "";
  }
  updateSelfiePickState(false);
  hideSelfiePreview();
  // Update presence readiness when selfie is reset
  updatePresenceReadiness();
}

function refreshMasukKpi(){
  const records = legacyAttendanceState?.records || [];
  const checkin = records.find((row) => row.action === "checkin");
  const checkout = records.find((row) => row.action === "checkout");
  if (kpiMasukValue) {
    kpiMasukValue.textContent = (checkin?.time || "--:--").slice(0, 5);
  }
  if (kpiMasukMeta) {
    const statusText = checkout ? "Pulang tercatat" : checkin ? "Masuk tercatat" : "Belum absen";
    kpiMasukMeta.textContent = `Status: ${statusText}`;
  }
}

function refreshAbsentKpi(){
  // Kept for legacy hooks; no KPI card to update.
}

async function requestLocationPermission() {
    try {
        const status = await Geolocation.requestPermissions();
        return status.location === 'granted';
    } catch (e) {
        console.error('Geolocation permission request failed.', e);
        return false;
    }
}

async function checkLocationStatus(){
  try {
    const status = await Geolocation.checkPermissions();
    setLocationStatus(status.location === 'granted');
  } catch (e) {
    console.error('Geolocation status check failed.', e);
    setLocationStatus(false);
  }
}

function setTheme(theme, options = {}){
  const normalized = normalizeTheme(theme);
  const shouldPersist = options.persist !== false;
  document.documentElement.setAttribute("data-theme", normalized);
  localStorage.setItem("gmi_theme", normalized);
  localStorage.setItem("theme", normalized);
  if (themeToggle) {
    themeToggle.classList.toggle("active", normalized === "light");
    themeToggle.setAttribute("data-current-theme", normalized);
    themeToggle.setAttribute("title", `Theme: ${normalized}`);
  }
  if (shouldPersist) persistTheme(normalized);
}

function initTheme(){
  const saved = normalizeTheme(document.documentElement.getAttribute("data-theme") || localStorage.getItem("theme") || localStorage.getItem("gmi_theme") || "dark");
  setTheme(saved, { persist: false });
}

function currentTheme(){
  return normalizeTheme(document.documentElement.getAttribute("data-theme") || "dark");
}

if (themeToggle) {
  themeToggle.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    setTheme(next);
  });
}

function tickClock(){
  if (document.hidden) return;
  const d = new Date();
  clockHH.textContent = pad2(d.getHours());
  clockMM.textContent = pad2(d.getMinutes());
  clockColon.classList.toggle("is-blink-off");
}

function initProfile(){
  const email = bodyEl.dataset.email || "";
  const key = `gmi_profile_${email.toLowerCase()}`;
  const stored = localStorage.getItem(key);
  const img = document.getElementById("profilePhoto");
  if (!img) return;
  const svg = encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80" viewBox="0 0 80 80">
      <rect width="80" height="80" rx="40" fill="#1f2937"/>
      <circle cx="40" cy="30" r="14" fill="#9fb2d0"/>
      <path d="M16 68c6-12 17-18 24-18s18 6 24 18" fill="#9fb2d0"/>
    </svg>`
  );
  const fallbackSrc = stored || `data:image/svg+xml,${svg}`;
  img.addEventListener("error", () => {
    if (img.src !== fallbackSrc) img.src = fallbackSrc;
  }, { once: true });
  if (img.complete && img.naturalWidth === 0) {
    img.src = fallbackSrc;
    return;
  }
  if (!img.getAttribute("src")) {
    img.src = fallbackSrc;
  }
}

function showPresenceToast(msg, type = "ok"){
  showToast(type === "error" ? "error" : "success", msg, { target: attToast });
}

function showLeaveToast(msg, type = "ok"){
  showToast(type === "error" ? "error" : "success", msg, { target: leaveToast });
}

function showToast(type, message, opts = {}){
  const target = opts.target || attToast;
  if (!target) return;
  const tone = type === "error" ? "error" : type === "info" ? "info" : "ok";
  const timeoutMs = typeof opts.timeoutMs === "number" ? opts.timeoutMs : 3200;
  target.textContent = message;
  target.classList.remove("ok", "error", "info", "show");
  target.classList.add(tone, "show");
  if (target === leaveToast) {
    if (leaveToastTimer) window.clearTimeout(leaveToastTimer);
    if (!opts.persist) {
      leaveToastTimer = window.setTimeout(() => {
        target.classList.remove("show");
      }, timeoutMs);
    }
    return;
  }
  if (toastTimer) window.clearTimeout(toastTimer);
  if (!opts.persist) {
    toastTimer = window.setTimeout(() => {
      target.classList.remove("show");
    }, timeoutMs);
  }
}

async function safeFetch(url, options = {}){
  let res = null;
  try {
    res = await fetch(url, options);
  } catch (err) {
    return { ok: false, data: null, message: "Koneksi bermasalah. Coba lagi.", networkError: true };
  }
  let data = null;
  try {
    data = await res.json();
  } catch (err) {
    data = null;
  }
  const ok = res.ok && data?.ok !== false;
  const message = data?.message || (ok ? "Berhasil." : "Permintaan gagal.");
  return { ok, data, message, status: res.status, networkError: false };
}

async function fetchAttendanceProof(action, method, businessDate){
  if (method === "qr") return "";
  const params = new URLSearchParams({ action, method });
  if (businessDate) params.set("date", businessDate);
  const result = await safeFetch(`/api/attendance/proof?${params.toString()}`);
  if (!result.ok) {
    throw new Error(result.message || "Bukti presensi tidak tersedia.");
  }
  return result.data?.data?.attendance_proof || result.data?.attendance_proof || "";
}

function buildAttendanceDeviceMeta(){
  const width = Math.max(window.screen?.width || 0, window.screen?.height || 0);
  const screenBucket = width >= 1200 ? "desktop" : width >= 768 ? "tablet" : "mobile";
  return {
    platform: navigator.platform || "",
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "",
    language: navigator.language || "",
    screen_bucket: screenBucket,
    app_mode: window.Capacitor ? "capacitor" : "web",
  };
}

async function captureLiveAttendanceSelfie(){
  if (!navigator.mediaDevices?.getUserMedia) return null;
  let stream = null;
  const video = document.createElement("video");
  video.setAttribute("playsinline", "true");
  video.muted = true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" }, audio: false });
    video.srcObject = stream;
    await video.play();
    await new Promise((resolve) => {
      if (video.videoWidth && video.videoHeight) {
        resolve();
        return;
      }
      video.onloadedmetadata = resolve;
      window.setTimeout(resolve, 1200);
    });
    const width = video.videoWidth || 720;
    const height = video.videoHeight || 960;
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.drawImage(video, 0, 0, width, height);
    const capturedAt = new Date().toISOString();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.88));
    if (!blob) return null;
    return {
      blob,
      capturedAt,
      mode: "live_capture",
      filename: `attendance-selfie-${Date.now()}.jpg`,
    };
  } catch (err) {
    return null;
  } finally {
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
    }
  }
}

async function resolveAttendanceSelfiePayload(){
  const liveCapture = await captureLiveAttendanceSelfie();
  if (liveCapture) {
    return liveCapture;
  }
  const file = selfieFile?.files?.[0];
  if (!file) return null;
  return {
    blob: file,
    capturedAt: attendanceSelfieCapturedAt || new Date().toISOString(),
    mode: "file_input_capture_hint",
    filename: file.name || `attendance-selfie-${Date.now()}.jpg`,
  };
}

function safeInit(name, fn, options = {}){
  try {
    fn();
    return true;
  } catch (err) {
    console.error(`${name} init gagal.`, err);
    if (typeof options.onError === "function") {
      options.onError(err);
    }
    return false;
  }
}

function updateReportField(field, value){
  const el = reportFieldEls[field];
  if (!el) return;
  const numeric = Number.isFinite(value) ? value : Number(value);
  el.textContent = Number.isFinite(numeric) ? String(Math.max(0, numeric)) : "0";
}

function formatPayrollScheduleLabel(schedule){
  return schedule === "MID_MONTH" ? "Tengah Bulan" : "Akhir Bulan";
}

function updateAttendanceSummaryMeta(data){
  const meta = document.getElementById("attendanceSummaryMeta");
  if (!meta) return;
  const start = data?.period_start || "-";
  const end = data?.period_end || "-";
  const schedule = formatPayrollScheduleLabel(data?.payroll_schedule);
  meta.textContent = `${start} - ${end} | ${schedule}`;
}

async function loadMonthlySummary(){
  try {
    const result = await safeFetch("/api/attendance/summary");
    if (!result.ok) return;
    const data = result.data?.data || {};
    updateReportField("present", data.present ?? 0);
    updateReportField("late", data.late ?? 0);
    updateReportField("izin", data.izin ?? 0);
    updateReportField("sakit", data.sakit ?? 0);
    updateAttendanceSummaryMeta(data);
  } catch (err) {
    console.error("Failed to load monthly summary", err);
  }
}

function formatDateDisplay(value){
  if (!value) return "-";
  const parts = value.split("-");
  if (parts.length !== 3) return value;
  return `${parts[2]}/${parts[1]}`;
}

function createMethodBadge(method) {
  const methodName = (method || "N/A").toUpperCase().replace(/_/g, " + ");
  let badgeClass = "secondary";
  if (method === "gps_selfie") {
    badgeClass = "primary";
  } else if (method === "qr") {
    badgeClass = "success";
  } else if (method === "gps") {
    badgeClass = "info";
  } else if (method === "manual") {
    badgeClass = "warning";
  }
  return `<span class="badge ${badgeClass}">${methodName}</span>`;
}

function renderDailyReport(records){
  if (!dailyReportRows) return;
  dailyReportRows.innerHTML = "";
  if (!records.length){
    const rowEl = document.createElement("div");
    rowEl.className = "daily-report-row empty";
    rowEl.innerHTML = `<div class="muted">Belum ada</div>`;
    dailyReportRows.appendChild(rowEl);
    return;
  }
  records.forEach((row) => {
    const rowEl = document.createElement("div");
    rowEl.className = "daily-report-row";
    const statusLabel = { checkin: "Hadir", checkout: "Pulang", break_start: "Break In", break_end: "Break Out" }[row.action] || "Presensi";
    const methodBadge = createMethodBadge(row.method);
    const timeText = row.time ? row.time.slice(0,5) : "-";
    rowEl.innerHTML = `
      <div>${formatDateDisplay(row.date)}<div class="muted">${timeText}</div></div>
      <div>${statusLabel}</div>
      <div>${methodBadge}</div>
    `;
    dailyReportRows.appendChild(rowEl);
  });
}

async function loadDailyReport(){
  if (!dailyReportRows) return;
  if (!attendanceStateAvailable) {
    dailyReportRows.innerHTML = '<div class="daily-report-row empty"><div class="muted">Status presensi belum dapat dimuat.</div></div>';
    return;
  }
  renderDailyReport(legacyAttendanceState?.records || []);
}

function showPatrolToast(type, message, opts = {}){
  showToast(type, message, { target: patrolToast, ...opts });
}

function showPatrolOpsToast(type, message, opts = {}){
  showToast(type, message, { target: patrolOpsToast, ...opts });
}

function showPatrolOpsAlert(type, message){
  if (!patrolOpsAlert) return;
  const tone = ["success", "error", "warning", "info"].includes(type) ? type : "info";
  patrolOpsAlert.textContent = message;
  patrolOpsAlert.classList.remove("success", "error", "warning", "info", "is-hidden");
  patrolOpsAlert.classList.add(tone);
}

function clearPatrolOpsAlert(){
  if (!patrolOpsAlert) return;
  patrolOpsAlert.textContent = "";
  patrolOpsAlert.classList.add("is-hidden");
  patrolOpsAlert.classList.remove("success", "error", "warning", "info");
}

function reportPatrolOpsValidation(message, focusTarget = null){
  showPatrolOpsAlert("error", message);
  showPatrolOpsToast("error", message, { timeoutMs: 4200 });
  if (focusTarget && typeof focusTarget.focus === "function") {
    focusTarget.focus({ preventScroll: true });
  }
}

function patrolOpsOperationalMessage(kind){
  const messages = {
    activity_empty: "Belum ada isi laporan. Pilih jenis aktivitas, tulis catatan singkat, atau lampirkan foto.",
    gate_empty: "Gate log belum lengkap. Pilih arah masuk/keluar dan isi plat nomor kendaraan.",
    incident_empty: "Deskripsi insiden wajib diisi agar atasan tahu kondisi lapangan.",
    handover_empty: "Serah terima belum lengkap. Pilih checklist, isi catatan, atau lampirkan foto.",
    duplicate_submit: "Aktivitas masih diproses. Tunggu sampai status kirim selesai.",
    validating: "Memeriksa data Patroli Ops...",
    preparing_photo: "Menyiapkan foto sebelum dikirim...",
    compressing_photo: "Mengompres foto agar upload lebih ringan...",
    sending: "Mengirim aktivitas ke server...",
    saved: "Aktivitas Patroli Ops tersimpan. Data sudah masuk ke laporan.",
    saved_known: "Aktivitas Patroli Ops sudah tersimpan sebelumnya. Data aman.",
    saved_timeline_pending: "Aktivitas tersimpan. Timeline belum bisa diperbarui, tarik ulang halaman saat sinyal stabil.",
    connection_error: "Koneksi bermasalah. Draft disimpan, coba kirim ulang saat sinyal stabil.",
    server_validation: "Data belum valid. Periksa lagi isian Patroli Ops.",
    submit_failed: "Gagal mengirim aktivitas. Draft disimpan, coba lagi.",
    timeline_failed: "Timeline belum bisa dimuat. Data submit tetap aman jika sudah ada pesan tersimpan.",
    emergency_confirm: "Kirim sinyal emergency sekarang?",
    emergency_sending: "Mengirim sinyal emergency...",
    emergency_saved: "Emergency terkirim. Admin sudah menerima critical incident.",
    emergency_photo_hint: "Jika kondisi aman, tambahkan catatan/foto lanjutan sebagai bukti tambahan.",
    critical_gps: "Mengambil GPS untuk bukti critical incident...",
    critical_gps_failed: "GPS belum tersedia. Laporan tetap dikirim dengan alasan GPS tidak tersedia.",
  };
  return messages[kind] || "";
}

function patrolOpsIsEmergencyMode(){
  return (patrolOpsCategory?.value || "") === "incident"
    && (patrolOpsEventType?.value || "") === "emergency";
}

function patrolOpsIdleSubmitLabel(){
  if (patrolOpsIsEmergencyMode()) return "Kirim Emergency";
  if ((patrolOpsCategory?.value || "") === "incident" && (patrolOpsIncidentSeverity?.value || "") === "critical") {
    return "Kirim Insiden Critical";
  }
  return PATROL_OPS_SUBMIT_IDLE_LABEL;
}

function setPatrolOpsSubmitState(isSubmitting, label = ""){
  patrolOpsSubmitting = Boolean(isSubmitting);
  if (!btnPatrolOpsSubmit) return;
  btnPatrolOpsSubmit.disabled = patrolOpsSubmitting;
  btnPatrolOpsSubmit.setAttribute("aria-disabled", patrolOpsSubmitting ? "true" : "false");
  btnPatrolOpsSubmit.setAttribute("aria-busy", patrolOpsSubmitting ? "true" : "false");
  btnPatrolOpsSubmit.textContent = patrolOpsSubmitting
    ? (label || "Mengirim...")
    : patrolOpsIdleSubmitLabel();
}

function getPatrolOpsChecklistValues(){
  return Array.from(patrolOpsHandoverChecklist?.querySelectorAll("input:checked") || [])
    .map((input) => input.value);
}

function createPatrolOpsClientRequestId(){
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }
  const randomPart = Math.random().toString(36).slice(2, 12);
  return `patrol-${Date.now().toString(36)}-${randomPart}`;
}

function ensurePatrolOpsClientRequestId(){
  if (!patrolOpsClientRequestId) {
    patrolOpsClientRequestId = createPatrolOpsClientRequestId();
  }
  return patrolOpsClientRequestId;
}

function getPatrolOpsDraftPayload(){
  return {
    category: patrolOpsCategory?.value || "activity",
    event_type: patrolOpsEventType?.value || "",
    direction: patrolOpsGateDirection?.value || "",
    vehicle_plate: patrolOpsVehiclePlate?.value || "",
    vehicle_type: patrolOpsVehicleType?.value || "",
    severity: patrolOpsIncidentSeverity?.value || "",
    note: patrolOpsNote?.value || "",
    checklist: getPatrolOpsChecklistValues(),
    client_request_id: patrolOpsClientRequestId || "",
    saved_at: new Date().toISOString(),
  };
}

function hasPatrolOpsDraftValue(draft){
  if (!draft) return false;
  return Boolean(
    draft.category !== "activity" ||
    draft.event_type ||
    draft.direction ||
    draft.vehicle_plate ||
    draft.vehicle_type ||
    draft.severity ||
    draft.note ||
    (Array.isArray(draft.checklist) && draft.checklist.length)
  );
}

function savePatrolOpsDraft(){
  if (!patrolOpsForm || patrolOpsRestoringDraft) return;
  const draft = getPatrolOpsDraftPayload();
  try {
    if (hasPatrolOpsDraftValue(draft)) {
      localStorage.setItem(PATROL_OPS_DRAFT_KEY, JSON.stringify(draft));
    } else {
      localStorage.removeItem(PATROL_OPS_DRAFT_KEY);
    }
  } catch (err) {
    console.warn("Patroli Ops draft gagal disimpan.", err);
  }
}

function clearPatrolOpsDraft(){
  try {
    localStorage.removeItem(PATROL_OPS_DRAFT_KEY);
    patrolOpsClientRequestId = "";
  } catch (err) {
    console.warn("Patroli Ops draft gagal dibersihkan.", err);
  }
}

function restorePatrolOpsDraft(){
  if (!patrolOpsForm) return;
  let draft = null;
  try {
    draft = JSON.parse(localStorage.getItem(PATROL_OPS_DRAFT_KEY) || "null");
  } catch (err) {
    draft = null;
  }
  if (!draft || !hasPatrolOpsDraftValue(draft)) return;
  patrolOpsRestoringDraft = true;
  patrolOpsClientRequestId = draft.client_request_id || "";
  setPatrolOpsCategory(draft.category || "activity");
  if (patrolOpsEventType) patrolOpsEventType.value = draft.event_type || "";
  if (patrolOpsGateDirection) patrolOpsGateDirection.value = draft.direction || "";
  if (patrolOpsVehiclePlate) patrolOpsVehiclePlate.value = draft.vehicle_plate || "";
  if (patrolOpsVehicleType) patrolOpsVehicleType.value = draft.vehicle_type || "";
  if (patrolOpsIncidentSeverity) patrolOpsIncidentSeverity.value = draft.severity || "";
  if (patrolOpsNote) patrolOpsNote.value = draft.note || "";
  const checklist = new Set(Array.isArray(draft.checklist) ? draft.checklist : []);
  patrolOpsHandoverChecklist?.querySelectorAll("input").forEach((input) => {
    input.checked = checklist.has(input.value);
  });
  patrolOpsRestoringDraft = false;
  showPatrolOpsToast("info", "Draft Patroli Ops dipulihkan.", { timeoutMs: 2600 });
}

function compressPatrolOpsPhoto(file){
  if (!file || !file.type || !file.type.startsWith("image/")) {
    return Promise.resolve({ file, fallback: false, reason: "" });
  }
  if (file.type === "image/gif" || file.size < 750 * 1024) {
    return Promise.resolve({ file, fallback: true, reason: "Foto dikirim tanpa kompres karena ukuran/format sudah sesuai." });
  }
  return new Promise((resolve) => {
    let settled = false;
    const done = (payload) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeoutId);
      resolve(payload);
    };
    const timeoutId = window.setTimeout(() => {
      done({ file, fallback: true, reason: "Kompres foto terlalu lama. Mengirim foto asli." });
    }, PATROL_OPS_PHOTO_COMPRESS_TIMEOUT_MS);
    const reader = new FileReader();
    const image = new Image();
    reader.onerror = () => done({ file, fallback: true, reason: "Foto gagal dibaca. Mengirim file asli." });
    image.onerror = () => done({ file, fallback: true, reason: "Foto gagal dikompres. Mengirim file asli." });
    image.onload = () => {
      const maxSide = 1600;
      const scale = Math.min(1, maxSide / Math.max(image.width || maxSide, image.height || maxSide));
      const width = Math.max(1, Math.round((image.width || maxSide) * scale));
      const height = Math.max(1, Math.round((image.height || maxSide) * scale));
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      if (!ctx || !canvas.toBlob) {
        done({ file, fallback: true, reason: "Browser tidak mendukung kompres foto. Mengirim file asli." });
        return;
      }
      ctx.drawImage(image, 0, 0, width, height);
      canvas.toBlob((blob) => {
        if (!blob || blob.size >= file.size) {
          done({ file, fallback: true, reason: "Foto asli sudah lebih efisien. Mengirim file asli." });
          return;
        }
        try {
          const baseName = (file.name || "patrol-ops.jpg").replace(/\.[^.]+$/, "");
          done({ file: new File([blob], `${baseName}.jpg`, { type: "image/jpeg", lastModified: Date.now() }), fallback: false, reason: "" });
        } catch (err) {
          blob.name = file.name || "patrol-ops.jpg";
          done({ file: blob, fallback: false, reason: "" });
        }
      }, "image/jpeg", 0.72);
    };
    reader.onload = () => {
      image.src = String(reader.result || "");
    };
    reader.readAsDataURL(file);
  });
}

function wait(ms){
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function submitPatrolOpsFormData(formData){
  const result = await safeFetch("/api/patrol_ops/create", {
    method: "POST",
    body: formData,
  });
  if (result.ok || result.status) return result;
  await wait(900);
  return safeFetch("/api/patrol_ops/create", {
    method: "POST",
    body: formData,
  });
}

function confirmPatrolOpsEmergency(){
  return new Promise((resolve) => {
    if (patrolOpsEmergencyConfirmEl) {
      patrolOpsEmergencyConfirmEl.remove();
      patrolOpsEmergencyConfirmEl = null;
    }
    const panel = document.createElement("div");
    panel.className = "patrol-ops-alert warning patrol-ops-emergency-confirm";
    panel.setAttribute("role", "alertdialog");
    panel.innerHTML = `
      <div>${patrolOpsOperationalMessage("emergency_confirm")}</div>
      <div class="patrol-ops-quick-actions">
        <button class="btn danger" type="button" data-emergency-confirm="yes">Kirim Emergency</button>
        <button class="btn secondary" type="button" data-emergency-confirm="no">Batal</button>
      </div>
    `;
    const finish = (value) => {
      panel.remove();
      if (patrolOpsEmergencyConfirmEl === panel) patrolOpsEmergencyConfirmEl = null;
      resolve(value);
    };
    panel.addEventListener("click", (event) => {
      const button = event.target.closest("[data-emergency-confirm]");
      if (!button) return;
      finish(button.dataset.emergencyConfirm === "yes");
    });
    patrolOpsForm?.insertBefore(panel, patrolOpsAlert?.nextSibling || patrolOpsForm.firstChild);
    patrolOpsEmergencyConfirmEl = panel;
  });
}

function patrolOpsCategoryLabel(category){
  const normalized = String(category || "").toLowerCase();
  if (normalized === "gate") return "Gate Log";
  if (normalized === "incident") return "Insiden";
  if (normalized === "handover") return "Handover";
  return "Catatan";
}

function patrolOpsStatusLabel(status){
  const normalized = String(status || "").toLowerCase();
  if (normalized === "reviewed") return "Reviewed";
  if (normalized === "resolved") return "Resolved";
  return "Open";
}

function setPatrolOpsQuickState(category, emergencyMode = false){
  patrolOpsQuickButtons.forEach((button) => {
    const active = !emergencyMode && (button.dataset.patrolOpsQuick || "activity") === category;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", active ? "true" : "false");
  });
  if (btnPatrolOpsEmergency) {
    btnPatrolOpsEmergency.classList.toggle("is-active", Boolean(emergencyMode));
    btnPatrolOpsEmergency.setAttribute("aria-pressed", emergencyMode ? "true" : "false");
  }
}

function setPatrolOpsCategory(category, options = {}){
  const normalized = ["activity", "gate", "incident", "handover"].includes(category)
    ? category
    : "activity";
  const emergencyMode = Boolean(options.emergency);
  if (patrolOpsCategory) patrolOpsCategory.value = normalized;
  patrolOpsGateDirection?.classList.toggle("is-hidden", normalized !== "gate");
  patrolOpsVehiclePlate?.classList.toggle("is-hidden", normalized !== "gate");
  patrolOpsVehicleType?.classList.toggle("is-hidden", normalized !== "gate");
  patrolOpsIncidentSeverity?.classList.toggle("is-hidden", normalized !== "incident");
  patrolOpsHandoverChecklist?.classList.toggle("is-hidden", normalized !== "handover");
  patrolOpsEventType?.classList.toggle("is-hidden", normalized === "handover");
  if (normalized === "handover" && patrolOpsEventType) {
    patrolOpsEventType.value = "";
  }
  setPatrolOpsQuickState(normalized, emergencyMode);
  if (patrolOpsNote) {
    const placeholders = {
      activity: "Tulis catatan singkat",
      gate: "Catatan kendaraan atau tamu",
      incident: "Deskripsikan insiden",
      handover: "Catatan tambahan serah terima",
    };
    patrolOpsNote.placeholder = placeholders[normalized] || placeholders.activity;
  }
  const label = patrolOpsCategoryLabel(normalized);
  showPatrolOpsAlert("info", `${label} dipilih. Lengkapi data utama lalu tekan Kirim Aktivitas.`);
  setPatrolOpsSubmitState(false);
}

function focusPatrolOpsNote(){
  if (patrolOpsNote) {
    patrolOpsNote.focus({ preventScroll: true });
  }
}

function renderPatrolOpsTimeline(rows){
  if (!patrolOpsTimeline) return;
  patrolOpsTimeline.innerHTML = "";
  const items = Array.isArray(rows) ? rows : [];
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "Belum ada aktivitas patroli ops.";
    patrolOpsTimeline.appendChild(empty);
    return;
  }
  items.slice(0, 30).forEach((row) => {
    const item = document.createElement("div");
    item.className = `story-item patrol-note-story severity-${row.severity || "low"}`;
    const top = document.createElement("div");
    top.className = "story-row";
    const label = document.createElement("span");
    label.textContent = patrolOpsCategoryLabel(row.category);
    const status = document.createElement("span");
    status.className = `patrol-history-badge status-${row.status || "open"}`;
    status.textContent = patrolOpsStatusLabel(row.status);
    top.append(label, status);

    const meta = document.createElement("div");
    meta.className = "muted";
    const gate = row.vehicle_plate ? ` - ${row.vehicle_plate}` : "";
    const severity = row.category === "incident" ? ` - ${String(row.severity || "warning").toUpperCase()}` : "";
    meta.textContent = `${formatPatrolDateTime(row.created_at)}${gate}${severity}`;

    const note = document.createElement("div");
    note.className = "patrol-note-text";
    note.textContent = row.note || row.event_type || (Array.isArray(row.checklist) ? row.checklist.join(", ") : "") || "-";
    item.append(top, meta, note);
    patrolOpsTimeline.appendChild(item);
  });
}

async function loadPatrolOpsTimeline(options = {}){
  if (!hasLegacyCapability("patrol_ops")) return false;
  const showFailureAlert = Boolean(options.showFailureAlert);
  if (!patrolOpsTimeline) return false;
  if (patrolOpsLoading) return false;
  patrolOpsLoading = true;
  try {
    const result = await safeFetch("/api/patrol_ops/timeline");
    if (!result.ok) {
      if (showFailureAlert) {
        showPatrolOpsAlert("warning", result.message || patrolOpsOperationalMessage("timeline_failed"));
      }
      return false;
    }
    renderPatrolOpsTimeline(result.data?.data || []);
    return true;
  } catch (err) {
    console.error("Timeline Patroli Ops gagal dimuat.", err);
    if (showFailureAlert) {
      showPatrolOpsAlert("warning", patrolOpsOperationalMessage("timeline_failed"));
    }
    return false;
  } finally {
    patrolOpsLoading = false;
  }
}

async function preparePatrolOpsCriticalGps(formData){
  showPatrolOpsAlert("info", patrolOpsOperationalMessage("critical_gps"));
  try {
    const loc = await capturePatrolLocation();
    formData.set("lat", loc.lat);
    formData.set("lng", loc.lon);
    formData.set("gps_accuracy", loc.accuracy || patrolGpsAccuracy || "");
    formData.set("device_time", loc.deviceTime || patrolGpsDeviceTime || new Date().toISOString());
    return true;
  } catch (err) {
    const hasExistingLocation = Boolean((patrolGpsLat && patrolGpsLng) || (latEl?.value && lonEl?.value));
    if (hasExistingLocation) {
      const latValue = patrolGpsLat || latEl?.value || "";
      const lngValue = patrolGpsLng || lonEl?.value || "";
      formData.set("lat", latValue);
      formData.set("lng", lngValue);
      formData.set("gps_accuracy", patrolGpsAccuracy || lastAccuracy || "");
      formData.set("device_time", patrolGpsDeviceTime || lastDeviceTime || new Date().toISOString());
      return true;
    }
    formData.set("gps_unavailable_reason", err?.message ? String(err.message).slice(0, 160) : "gps_unavailable");
    formData.set("device_time", new Date().toISOString());
    showPatrolOpsAlert("warning", patrolOpsOperationalMessage("critical_gps_failed"));
    return false;
  }
}

async function submitPatrolOps(event, options = {}){
  event?.preventDefault();
  if (!patrolOpsForm) return;
  if (patrolOpsSubmitting) {
    showPatrolOpsAlert("warning", patrolOpsOperationalMessage("duplicate_submit"));
    return;
  }
  showPatrolOpsAlert("info", patrolOpsOperationalMessage("validating"));
  const category = patrolOpsCategory?.value || "activity";
  const photo = patrolOpsPhoto?.files?.[0];
  const noteValue = patrolOpsNote?.value?.trim() || "";
  const eventTypeValue = patrolOpsEventType?.value || "";
  const directionValue = patrolOpsGateDirection?.value || "";
  const vehiclePlateValue = patrolOpsVehiclePlate?.value?.trim() || "";
  const checklistValues = getPatrolOpsChecklistValues();
  const isEmergencySubmit = Boolean(options.emergency)
    || (category === "incident" && eventTypeValue === "emergency");
  const isCriticalSubmit = isEmergencySubmit
    || (category === "incident" && (patrolOpsIncidentSeverity?.value || "") === "critical");
  if (category === "activity" && !eventTypeValue && !noteValue && !photo) {
    reportPatrolOpsValidation(patrolOpsOperationalMessage("activity_empty"), patrolOpsEventType || patrolOpsNote);
    return;
  }
  if (category === "gate" && (!directionValue || !vehiclePlateValue)) {
    reportPatrolOpsValidation(patrolOpsOperationalMessage("gate_empty"), !directionValue ? patrolOpsGateDirection : patrolOpsVehiclePlate);
    return;
  }
  if (category === "incident" && !noteValue && !isEmergencySubmit) {
    reportPatrolOpsValidation(patrolOpsOperationalMessage("incident_empty"), patrolOpsNote);
    return;
  }
  if (category === "handover" && !checklistValues.length && !noteValue && !photo) {
    reportPatrolOpsValidation(patrolOpsOperationalMessage("handover_empty"), patrolOpsNote);
    return;
  }
  setPatrolOpsSubmitState(true, isEmergencySubmit ? "Mengirim emergency..." : photo ? "Menyiapkan foto..." : "Mengirim...");
  showPatrolOpsAlert("info", isEmergencySubmit ? patrolOpsOperationalMessage("emergency_sending") : photo ? patrolOpsOperationalMessage("preparing_photo") : patrolOpsOperationalMessage("sending"));
  showPatrolOpsToast("info", isEmergencySubmit ? patrolOpsOperationalMessage("emergency_sending") : photo ? patrolOpsOperationalMessage("compressing_photo") : patrolOpsOperationalMessage("sending"), { persist: true });
  try {
    const clientRequestId = ensurePatrolOpsClientRequestId();
    const formData = new FormData();
    appendCsrf(formData);
    formData.append("client_request_id", clientRequestId);
    formData.append("category", category);
    formData.append("event_type", isEmergencySubmit ? "emergency" : category === "handover" ? "" : eventTypeValue);
    formData.append("is_emergency", isEmergencySubmit ? "1" : "0");
    formData.append("direction", directionValue);
    formData.append("vehicle_plate", vehiclePlateValue);
    formData.append("vehicle_type", patrolOpsVehicleType?.value || "");
    formData.append("severity", isEmergencySubmit ? "critical" : category === "incident" ? (patrolOpsIncidentSeverity?.value || "warning") : "low");
    formData.append("note", isEmergencySubmit && !noteValue ? "Emergency signal from field" : noteValue);
    formData.append("device_time", new Date().toISOString());
    if (patrolGpsLat && patrolGpsLng) {
      formData.append("lat", patrolGpsLat);
      formData.append("lng", patrolGpsLng);
      formData.append("gps_accuracy", patrolGpsAccuracy || "");
      formData.append("device_time", patrolGpsDeviceTime || new Date().toISOString());
    } else if (latEl?.value && lonEl?.value) {
      formData.append("lat", latEl.value);
      formData.append("lng", lonEl.value);
      formData.append("gps_accuracy", lastAccuracy || "");
    }
    if (isCriticalSubmit) {
      await preparePatrolOpsCriticalGps(formData);
    }
    if (category === "handover") {
      formData.append("checklist", JSON.stringify(checklistValues));
    }
    if (photo) {
      setPatrolOpsSubmitState(true, "Mengompres foto...");
      showPatrolOpsAlert("info", patrolOpsOperationalMessage("compressing_photo"));
      const uploadPhotoResult = await compressPatrolOpsPhoto(photo);
      if (uploadPhotoResult.fallback && uploadPhotoResult.reason) {
        showPatrolOpsAlert("info", uploadPhotoResult.reason);
      }
      const uploadPhoto = uploadPhotoResult.file || photo;
      formData.append("photo", uploadPhoto, uploadPhoto.name || photo.name || "patrol-ops.jpg");
    }
    setPatrolOpsSubmitState(true, "Mengirim...");
    showPatrolOpsAlert("info", patrolOpsOperationalMessage("sending"));
    const result = await submitPatrolOpsFormData(formData);
    const fallbackMessage = result.ok
      ? "Aktivitas diproses."
      : result.status
        ? patrolOpsOperationalMessage("server_validation")
        : patrolOpsOperationalMessage("connection_error");
    showPatrolOpsToast(result.ok ? "success" : "error", result.message || fallbackMessage);
    if (result.ok) {
      clearPatrolOpsDraft();
      patrolOpsForm.reset();
      setPatrolOpsCategory("activity");
      const successMessage = isEmergencySubmit
        ? patrolOpsOperationalMessage("emergency_saved")
        : result.data?.data?.idempotent
        ? patrolOpsOperationalMessage("saved_known")
        : patrolOpsOperationalMessage("saved");
      showPatrolOpsAlert("success", successMessage);
      if (isEmergencySubmit && !photo) {
        showPatrolOpsToast("info", patrolOpsOperationalMessage("emergency_photo_hint"), { timeoutMs: 5200 });
      }
      const timelineUpdated = await loadPatrolOpsTimeline({ showFailureAlert: true });
      if (!timelineUpdated) {
        showPatrolOpsAlert("warning", patrolOpsOperationalMessage("saved_timeline_pending"));
      }
    } else {
      showPatrolOpsAlert("error", result.message || fallbackMessage);
      savePatrolOpsDraft();
    }
  } catch (err) {
    console.error("Patroli Ops submit gagal.", err);
    savePatrolOpsDraft();
    showPatrolOpsAlert("error", patrolOpsOperationalMessage("submit_failed"));
    showPatrolOpsToast("error", patrolOpsOperationalMessage("submit_failed"));
  } finally {
    setPatrolOpsSubmitState(false);
  }
}

function patrolStatusClass(status){
  const value = (status || "").toLowerCase();
  if (value === "completed") return "status-completed";
  if (value === "invalid") return "status-invalid";
  if (value === "incomplete") return "status-incomplete";
  if (value === "ongoing") return "status-ongoing";
  return "status-idle";
}

function patrolStatusLabel(status){
  const value = (status || "").toLowerCase();
  if (value === "completed") return "completed";
  if (value === "invalid") return "invalid";
  if (value === "incomplete") return "incomplete";
  if (value === "ongoing") return "ongoing";
  return "idle";
}

function formatPatrolDateTime(value){
  if (!value) return "-";
  const date = new Date(String(value).replace(" ", "T"));
  if (Number.isNaN(date.getTime())) return value;
  const dd = pad2(date.getDate());
  const mm = pad2(date.getMonth() + 1);
  const hh = pad2(date.getHours());
  const mi = pad2(date.getMinutes());
  return `${dd}/${mm} ${hh}:${mi}`;
}

function clearPatrolScanValue(){
  if (patrolScanData) {
    patrolScanData.value = "";
  }
}

function normalizePatrolMode(mode){
  return String(mode || "").toLowerCase() === "nfc" ? "nfc" : "qr";
}

function patrolModeLabel(mode){
  return normalizePatrolMode(mode) === "nfc" ? "NFC Tag" : "Barcode";
}

function setPatrolAllowedModes(modes){
  const source = Array.isArray(modes) ? modes : [];
  const normalized = source.map((mode) => normalizePatrolMode(mode))
    .filter((mode, index, arr) => arr.indexOf(mode) === index);
  patrolAllowedModes = normalized.length ? normalized : ["qr"];
  patrolModeChips.forEach((chip) => {
    const chipMode = normalizePatrolMode(chip.dataset.patrolMode || "qr");
    const allowed = patrolAllowedModes.includes(chipMode);
    chip.classList.toggle("is-hidden", !allowed);
    chip.disabled = !allowed;
    chip.setAttribute("aria-disabled", allowed ? "false" : "true");
  });
}

function setPatrolMode(mode){
  const normalized = normalizePatrolMode(mode);
  patrolMode = patrolAllowedModes.includes(normalized)
    ? normalized
    : (patrolAllowedModes[0] || "qr");
  patrolModeChips.forEach((chip) => {
    const active = chip.dataset.patrolMode === patrolMode && !chip.disabled;
    chip.classList.toggle("active", active);
    chip.setAttribute("aria-pressed", active ? "true" : "false");
  });
  patrolScanPanelQr?.classList.toggle("is-hidden", patrolMode !== "qr");
  patrolScanPanelNfc?.classList.toggle("is-hidden", patrolMode !== "nfc");
  if (patrolMode !== "qr") {
    stopPatrolQrScan();
  }
}

function updatePatrolGpsView(active){
  if (patrolGpsStatus) {
    patrolGpsStatus.textContent = active ? "GPS aktif" : "GPS tidak tersedia";
  }
  if (patrolGpsCoords) {
    patrolGpsCoords.textContent =
      patrolGpsLat && patrolGpsLng
        ? `${patrolGpsLat}, ${patrolGpsLng}`
        : "Koordinat belum tersedia.";
  }
}

async function capturePatrolLocation(){
  if (patrolGpsCoords) {
    patrolGpsCoords.textContent = "Mengambil lokasi...";
  }
  const loc = await ensureLocation();
  patrolGpsLat = loc.lat;
  patrolGpsLng = loc.lon;
  patrolGpsAccuracy = loc.accuracy || "";
  patrolGpsDeviceTime = loc.deviceTime || new Date().toISOString();
  updatePatrolGpsView(true);
  return loc;
}

function renderPatrolCheckpointList(rows){
  if (!patrolCheckpointList) return;
  patrolCheckpointList.innerHTML = "";
  const checkpointRows = Array.isArray(rows) ? rows : [];
  if (!checkpointRows.length) {
    patrolCheckpointPage = 1;
    if (patrolCheckpointPagination) {
      patrolCheckpointPagination.style.display = "none";
    }
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "Belum ada data checkpoint.";
    patrolCheckpointList.appendChild(empty);
    return;
  }
  const totalPages = Math.max(1, Math.ceil(checkpointRows.length / PATROL_CHECKPOINT_PAGE_SIZE));
  if (patrolCheckpointPage > totalPages) patrolCheckpointPage = totalPages;
  if (patrolCheckpointPage < 1) patrolCheckpointPage = 1;
  const start = (patrolCheckpointPage - 1) * PATROL_CHECKPOINT_PAGE_SIZE;
  const pageRows = checkpointRows.slice(start, start + PATROL_CHECKPOINT_PAGE_SIZE);

  if (patrolCheckpointPagination) {
    const prevBtn = patrolCheckpointPagination.querySelector("[data-page='prev']");
    const nextBtn = patrolCheckpointPagination.querySelector("[data-page='next']");
    const info = patrolCheckpointPagination.querySelector("[data-page-info]");
    if (totalPages <= 1) {
      patrolCheckpointPagination.style.display = "none";
    } else {
      patrolCheckpointPagination.style.display = "flex";
      if (info) info.textContent = `Page ${patrolCheckpointPage} of ${totalPages}`;
      if (prevBtn) prevBtn.disabled = patrolCheckpointPage <= 1;
      if (nextBtn) nextBtn.disabled = patrolCheckpointPage >= totalPages;
    }
  }

  pageRows.forEach((row) => {
    const item = document.createElement("article");
    const status = (row.status || "pending").toLowerCase();
    item.className = `patrol-checkpoint-item is-${status}`;

    const seq = document.createElement("span");
    seq.className = "patrol-checkpoint-seq";
    seq.textContent = String(row.sequence_no || "-");

    const body = document.createElement("div");
    body.className = "patrol-checkpoint-body";

    const name = document.createElement("div");
    name.className = "patrol-checkpoint-name";
    name.textContent = row.name || "-";

    const meta = document.createElement("div");
    meta.className = "patrol-checkpoint-meta";
    const markerRaw = (row.marker_type || "").toLowerCase();
    const marker = markerRaw
      ? `Marker: ${markerRaw === "nfc" ? "NFC" : "BARCODE"}`
      : "Marker: -";
    const markerReady = row.marker_ready === false ? " (belum diset)" : "";
    const scanned = row.scanned_at ? ` • ${formatPatrolDateTime(row.scanned_at)}` : "";
    meta.textContent = `${marker}${markerReady}${scanned}`;

    body.append(name, meta);
    item.append(seq, body);
    patrolCheckpointList.appendChild(item);
  });
}

function renderPatrolHistory(rows){
  if (!patrolHistoryList) return;
  patrolHistoryList.innerHTML = "";
  if (!rows || !rows.length) {
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "Belum ada riwayat guard tour.";
    patrolHistoryList.appendChild(empty);
    return;
  }
  rows.forEach((row) => {
    const item = document.createElement("div");
    item.className = "story-item";

    const top = document.createElement("div");
    top.className = "story-row";
    const title = document.createElement("span");
    title.textContent = `Route #${row.route_id || "-"}`;
    const status = document.createElement("span");
    status.className = `patrol-history-badge ${patrolStatusClass(row.status)}`;
    status.textContent = patrolStatusLabel(row.status);
    top.append(title, status);

    const bottom = document.createElement("div");
    bottom.className = "muted";
    const progressLabel = `${row.completed_checkpoints || 0}/${row.total_checkpoints || 0}`;
    bottom.textContent = `${row.date || "-"} • ${progressLabel} • ${formatPatrolDateTime(row.started_at)} - ${formatPatrolDateTime(row.ended_at)}`;

    item.append(top, bottom);
    patrolHistoryList.appendChild(item);
  });
}

function makePatrolClientRequestId(prefix = "patrol-scan"){
  if (window.crypto?.randomUUID) {
    return `${prefix}:${window.crypto.randomUUID()}`;
  }
  return `${prefix}:${Date.now()}:${Math.random().toString(36).slice(2, 10)}`;
}

function getPatrolScanClientRequestId(){
  if (!patrolScanClientRequestId) {
    patrolScanClientRequestId = makePatrolClientRequestId();
  }
  return patrolScanClientRequestId;
}

function clearPatrolScanDraft(){
  patrolScanClientRequestId = "";
  patrolScanDraftAnnounced = false;
  try {
    window.localStorage.removeItem(PATROL_SCAN_DRAFT_KEY);
  } catch (err) {
    // Storage may be blocked on some hardened mobile browsers.
  }
}

function savePatrolScanDraft(){
  if (!patrolState?.tour?.id) return;
  const scanValue = (patrolScanData?.value || "").trim();
  if (!scanValue) return;
  const draft = {
    tour_id: patrolState.tour.id,
    method: patrolMode,
    scan_data: scanValue,
    lat: patrolGpsLat || "",
    lng: patrolGpsLng || "",
    accuracy: patrolGpsAccuracy || "",
    device_time: patrolGpsDeviceTime || "",
    client_request_id: getPatrolScanClientRequestId(),
    saved_at: new Date().toISOString(),
  };
  try {
    window.localStorage.setItem(PATROL_SCAN_DRAFT_KEY, JSON.stringify(draft));
  } catch (err) {
    showPatrolToast("error", "Scan belum terkirim dan draft lokal gagal disimpan.");
  }
}

function restorePatrolScanDraft(){
  if (!patrolState?.tour?.id) return;
  let draft = null;
  try {
    draft = JSON.parse(window.localStorage.getItem(PATROL_SCAN_DRAFT_KEY) || "null");
  } catch (err) {
    draft = null;
  }
  if (!draft || String(draft.tour_id || "") !== String(patrolState.tour.id || "")) return;
  if (patrolScanData && draft.scan_data) {
    patrolScanData.value = draft.scan_data;
  }
  patrolScanClientRequestId = draft.client_request_id || patrolScanClientRequestId;
  patrolGpsLat = draft.lat || patrolGpsLat;
  patrolGpsLng = draft.lng || patrolGpsLng;
  patrolGpsAccuracy = draft.accuracy || patrolGpsAccuracy;
  patrolGpsDeviceTime = draft.device_time || patrolGpsDeviceTime;
  if (draft.lat && draft.lng) updatePatrolGpsView(true);
  if (!patrolScanDraftAnnounced) {
    patrolScanDraftAnnounced = true;
    showPatrolToast("error", "Ada scan checkpoint tertunda. Tekan kirim lagi saat koneksi stabil.");
  }
}

function updatePatrolSubmitLabel(nextCheckpoint, canScan){
  if (!btnPatrolSubmit) return;
  if (patrolSubmitting) {
    btnPatrolSubmit.textContent = "Mengirim checkpoint...";
    return;
  }
  if (canScan && nextCheckpoint) {
    btnPatrolSubmit.textContent = `Kirim Checkpoint #${nextCheckpoint.sequence_no || "-"}`;
    return;
  }
  btnPatrolSubmit.textContent = PATROL_SUBMIT_IDLE_LABEL;
}

function renderPatrolState(data){
  patrolState = data || null;
  const route = data?.route || null;
  const checkpoints = Array.isArray(data?.checkpoints) ? data.checkpoints : [];
  const progress = data?.progress || {};
  const constraints = data?.constraints || {};
  const allowed = data?.allowed || {};
  const status = patrolStatusLabel(data?.status);
  const routeScanMode = normalizePatrolMode(route?.scan_mode || constraints.scan_mode || patrolMode);
  const scanModes = Array.isArray(data?.scan_modes) && data.scan_modes.length
    ? data.scan_modes
    : [routeScanMode];
  setPatrolAllowedModes(scanModes);
  setPatrolMode(routeScanMode);

  if (patrolRouteLabel) {
    patrolRouteLabel.textContent = route
      ? `${route.name || "Route"}${data?.site_name ? ` • ${data.site_name}` : ""}`
      : "Belum ada rute aktif.";
  }
  if (patrolStatusBadge) {
    patrolStatusBadge.textContent = status;
    patrolStatusBadge.className = `patrol-status-badge ${patrolStatusClass(status)}`;
  }
  if (patrolProgressText) {
    patrolProgressText.textContent = `${progress.completed || 0}/${progress.total || 0} checkpoint`;
  }
  if (patrolProgressPercent) {
    patrolProgressPercent.textContent = `${progress.percent || 0}%`;
  }
  if (patrolProgressBar) {
    patrolProgressBar.style.width = `${progress.percent || 0}%`;
  }
  if (patrolSecurityMode) {
    const modeTags = [patrolModeLabel(routeScanMode)];
    if (constraints.strict_mode) modeTags.push("Strict Sequence");
    if (constraints.require_gps) modeTags.push("GPS");
    if (constraints.require_selfie) modeTags.push("Selfie");
    patrolSecurityMode.textContent = modeTags.length ? modeTags.join(" + ") : "Standard";
  }
  if (patrolSelfieHint) {
    if (routeScanMode === "qr") {
      patrolSelfieHint.textContent = "Selfie wajib karena mode Barcode aktif.";
    } else {
      patrolSelfieHint.textContent = constraints.require_selfie
        ? "Selfie wajib di setiap checkpoint."
        : "Selfie opsional pada mode NFC.";
    }
  }

  let nextText = "-";
  const nextCp = checkpoints.find((cp) => (cp.status || "").toLowerCase() === "next");
  if (nextCp) {
    nextText = `#${nextCp.sequence_no || "-"} ${nextCp.name || "-"}`;
  } else if (status === "completed") {
    nextText = "Semua checkpoint selesai";
  }
  if (patrolNextCheckpoint) {
    patrolNextCheckpoint.textContent = nextText;
  }
  if (patrolScanStatus && allowed.can_scan && nextCp) {
    patrolScanStatus.textContent = `Siap scan checkpoint #${nextCp.sequence_no || "-"} ${nextCp.name || ""}.`;
  }
  updatePatrolSubmitLabel(nextCp, Boolean(allowed.can_scan));

  if (btnPatrolStart) {
    btnPatrolStart.disabled = patrolStarting || !Boolean(allowed.can_start);
  }
  if (btnPatrolSubmit) {
    btnPatrolSubmit.disabled = patrolSubmitting || !Boolean(allowed.can_scan);
  }
  if (btnPatrolScan) {
    btnPatrolScan.disabled = patrolSubmitting || !Boolean(allowed.can_scan) || patrolMode !== "qr";
  }
  if (btnPatrolNfc) {
    btnPatrolNfc.disabled = patrolSubmitting || !Boolean(allowed.can_scan) || patrolMode !== "nfc";
  }
  if (!allowed.can_scan) {
    stopPatrolQrScan();
  }

  renderPatrolCheckpointList(checkpoints);
  renderPatrolHistory(data?.history || []);
}

async function loadPatrolStatus(opts = {}){
  if (!hasLegacyCapability("guard_tour")) return false;
  if (!patrolRouteLabel) return;
  const silent = Boolean(opts.silent);
  try {
    const result = await safeFetch("/api/patrol/status");
    if (!result.ok) {
      if (!silent) {
        showPatrolToast("error", result.message || "Gagal memuat status guard tour.");
      }
      return false;
    }
    const payload = result.data?.data || null;
    renderPatrolState(payload);
    restorePatrolScanDraft();
    return true;
  } catch (err) {
    if (!silent) {
      showPatrolToast("error", "Status Guard Tour gagal dimuat. Refresh halaman atau coba lagi.");
    }
    return false;
  }
}

async function startPatrolTour(){
  if (!btnPatrolStart || patrolStarting) return;
  patrolStarting = true;
  btnPatrolStart.disabled = true;
  try {
    const formData = new FormData();
    appendCsrf(formData);
    formData.append("client_request_id", makePatrolClientRequestId("patrol-start"));
    const result = await safeFetch("/api/patrol/start", {
      method: "POST",
      body: formData,
    });
    showPatrolToast(result.ok ? "success" : "error", result.message || "Selesai.");
    if (result.data?.data) {
      renderPatrolState(result.data.data);
    } else {
      await loadPatrolStatus({ silent: true });
    }
  } catch (err) {
    showPatrolToast("error", "Guard Tour gagal dimulai. Cek koneksi lalu coba lagi.");
  } finally {
    patrolStarting = false;
    if (btnPatrolStart) {
      btnPatrolStart.disabled = !Boolean(patrolState?.allowed?.can_start);
    }
  }
}

async function startPatrolQrScan(){
  if (patrolQrActive) {
    stopPatrolQrScan();
    if (patrolScanStatus) patrolScanStatus.textContent = "Scan dihentikan.";
    return;
  }
  if (!("mediaDevices" in navigator) || !navigator.mediaDevices.getUserMedia) {
    if (patrolScanStatus) patrolScanStatus.textContent = "Kamera tidak tersedia.";
    return;
  }
  if (!("BarcodeDetector" in window)) {
    if (patrolScanStatus) patrolScanStatus.textContent = "Browser tidak mendukung scan QR. Ketik kode marker checkpoint dari supervisor.";
    if (patrolScanData) {
      patrolScanData.readOnly = false;
      patrolScanData.focus();
    }
    return;
  }
  try {
    patrolQrDetector = new BarcodeDetector({ formats: ["qr_code", "code_128", "code_39"] });
    if (patrolScanStatus) patrolScanStatus.textContent = "Memulai kamera...";
    patrolQrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    if (patrolQrVideo) {
      patrolQrVideo.srcObject = patrolQrStream;
      patrolQrVideo.style.display = "block";
      await patrolQrVideo.play();
    }
    patrolQrActive = true;
    patrolQrLoop();
  } catch (err) {
    if (patrolScanStatus) patrolScanStatus.textContent = "Gagal akses kamera.";
    stopPatrolQrScan();
  }
}

async function patrolQrLoop(){
  if (!patrolQrActive || !patrolQrDetector || !patrolQrVideo) return;
  try {
    const barcodes = await patrolQrDetector.detect(patrolQrVideo);
    if (barcodes.length) {
      const rawValue = (barcodes[0].rawValue || "").trim();
      if (rawValue && rawValue !== patrolQrLastValue) {
        patrolQrLastValue = rawValue;
        if (patrolScanData) patrolScanData.value = rawValue;
        if (patrolScanStatus) patrolScanStatus.textContent = "Checkpoint terdeteksi.";
        stopPatrolQrScan();
        return;
      }
    }
  } catch (err) {
    if (patrolScanStatus) patrolScanStatus.textContent = "Gagal scan QR.";
  }
  requestAnimationFrame(patrolQrLoop);
}

function stopPatrolQrScan(){
  patrolQrActive = false;
  patrolQrLastValue = "";
  if (patrolQrStream) {
    patrolQrStream.getTracks().forEach((track) => track.stop());
    patrolQrStream = null;
  }
}

async function startPatrolNfcScan(){
  if (!patrolNfcStatus) return;
  if (!("NDEFReader" in window)) {
    patrolNfcStatus.textContent = "Device ini belum mendukung Web NFC. Gunakan mode Barcode.";
    return;
  }
  try {
    const ndef = new NDEFReader();
    await ndef.scan();
    patrolNfcStatus.textContent = "Dekatkan device ke NFC tag checkpoint...";
    ndef.onreading = (event) => {
      let payload = event.serialNumber || "";
      if (!payload && event.message?.records?.length) {
        const firstRecord = event.message.records[0];
        if (firstRecord.recordType === "text") {
          const decoder = new TextDecoder(firstRecord.encoding || "utf-8");
          payload = decoder.decode(firstRecord.data);
        }
      }
      payload = (payload || "").trim();
      if (payload) {
        if (patrolScanData) patrolScanData.value = payload;
        patrolNfcStatus.textContent = "NFC checkpoint terdeteksi.";
      }
    };
    ndef.onreadingerror = () => {
      patrolNfcStatus.textContent = "Tag terbaca tetapi data NFC tidak valid.";
    };
  } catch (err) {
    patrolNfcStatus.textContent = "Scan NFC dibatalkan atau gagal diakses.";
  }
}

async function submitPatrolCheckpoint(){
  if (patrolSubmitting) return;
  if (!patrolState?.tour?.id) {
    showPatrolToast("error", "Mulai guard tour terlebih dahulu.");
    return;
  }
  if (!patrolState?.allowed?.can_scan) {
    showPatrolToast("error", "Guard tour tidak dapat di-scan saat ini.");
    return;
  }
  const activeMode = patrolAllowedModes.includes(patrolMode)
    ? patrolMode
    : (patrolAllowedModes[0] || "qr");
  if (activeMode !== patrolMode) {
    setPatrolMode(activeMode);
  }
  const scanValue = (patrolScanData?.value || "").trim();
  if (!scanValue) {
    showPatrolToast("error", "Lakukan scan checkpoint terlebih dahulu.");
    return;
  }
  if (patrolState?.constraints?.require_gps) {
    try {
      await capturePatrolLocation();
    } catch (err) {
      showPatrolToast("error", "GPS wajib aktif untuk validasi checkpoint.");
      return;
    }
  }
  const selfie = patrolSelfieFile?.files?.[0];
  if (patrolState?.constraints?.require_selfie && !selfie) {
    showPatrolToast("error", "Selfie wajib di setiap checkpoint.");
    return;
  }

  const formData = new FormData();
  appendCsrf(formData);
  formData.append("tour_id", String(patrolState.tour.id));
  formData.append("method", activeMode);
  formData.append("scan_data", scanValue);
  formData.append("client_request_id", getPatrolScanClientRequestId());
  if (patrolState?.scan_proof?.value) {
    formData.append("scan_proof", patrolState.scan_proof.value);
  }
  if (patrolGpsLat && patrolGpsLng) {
    formData.append("lat", patrolGpsLat);
    formData.append("lng", patrolGpsLng);
    formData.append("accuracy", patrolGpsAccuracy || "");
    formData.append("device_time", patrolGpsDeviceTime || new Date().toISOString());
  }
  if (selfie) {
    formData.append("selfie", selfie);
  }

  patrolSubmitting = true;
  if (btnPatrolSubmit) btnPatrolSubmit.disabled = true;
  updatePatrolSubmitLabel(null, false);
  if (btnPatrolScan) btnPatrolScan.disabled = true;
  if (btnPatrolNfc) btnPatrolNfc.disabled = true;
  try {
    const result = await safeFetch("/api/patrol/scan", {
      method: "POST",
      body: formData,
    });
    showPatrolToast(result.ok ? "success" : "error", result.message || "Scan selesai.");
    if (result.data?.data) {
      renderPatrolState(result.data.data);
    } else {
      await loadPatrolStatus({ silent: true });
    }
    if (result.ok) {
      clearPatrolScanValue();
      clearPatrolScanDraft();
      if (patrolSelfieFile) patrolSelfieFile.value = "";
      if (patrolSelfiePreview) {
        patrolSelfiePreview.src = "";
        patrolSelfiePreview.style.display = "none";
      }
    } else if (result.status) {
      clearPatrolScanDraft();
    } else {
      savePatrolScanDraft();
    }
  } catch (err) {
    savePatrolScanDraft();
    showPatrolToast("error", "Scan belum terkirim. Draft disimpan untuk dicoba ulang.");
  } finally {
    patrolSubmitting = false;
    updatePatrolSubmitLabel(
      patrolState?.checkpoints?.find((cp) => (cp.status || "").toLowerCase() === "next"),
      Boolean(patrolState?.allowed?.can_scan),
    );
    if (btnPatrolSubmit) btnPatrolSubmit.disabled = !Boolean(patrolState?.allowed?.can_scan);
    if (btnPatrolScan) btnPatrolScan.disabled = !Boolean(patrolState?.allowed?.can_scan) || patrolMode !== "qr";
    if (btnPatrolNfc) btnPatrolNfc.disabled = !Boolean(patrolState?.allowed?.can_scan) || patrolMode !== "nfc";
  }
}

function initPatrolSelfie(){
  patrolSelfieFile?.addEventListener("change", (event) => {
    const file = event.target.files?.[0];
    if (!file) {
      if (patrolSelfiePreview) {
        patrolSelfiePreview.src = "";
        patrolSelfiePreview.style.display = "none";
      }
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (patrolSelfiePreview) {
        patrolSelfiePreview.src = reader.result || "";
        patrolSelfiePreview.style.display = "block";
      }
    };
    reader.readAsDataURL(file);
  });
}

function initPatrol(){
  if (!hasLegacyCapability("guard_tour")) return false;
  if (!patrolRouteLabel) return;
  if (patrolBound) return;
  patrolBound = true;
  setPatrolAllowedModes(["qr", "nfc"]);
  setPatrolMode("qr");
  if (patrolCheckpointPagination) {
    const prevBtn = patrolCheckpointPagination.querySelector("[data-page='prev']");
    const nextBtn = patrolCheckpointPagination.querySelector("[data-page='next']");
    prevBtn?.addEventListener("click", () => {
      if (patrolCheckpointPage <= 1) return;
      patrolCheckpointPage -= 1;
      renderPatrolCheckpointList(patrolState?.checkpoints || []);
    });
    nextBtn?.addEventListener("click", () => {
      patrolCheckpointPage += 1;
      renderPatrolCheckpointList(patrolState?.checkpoints || []);
    });
  }
  patrolModeChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      if (chip.disabled) return;
      setPatrolMode(chip.dataset.patrolMode || "qr");
    });
  });
  btnPatrolRefresh?.addEventListener("click", () => loadPatrolStatus());
  btnPatrolStart?.addEventListener("click", () => startPatrolTour());
  btnPatrolScan?.addEventListener("click", () => startPatrolQrScan());
  btnPatrolNfc?.addEventListener("click", () => startPatrolNfcScan());
  btnPatrolSubmit?.addEventListener("click", () => submitPatrolCheckpoint());
  btnPatrolLocation?.addEventListener("click", async () => {
    try {
      await capturePatrolLocation();
    } catch (err) {
      updatePatrolGpsView(false);
      showPatrolToast("error", "Gagal mendapatkan lokasi checkpoint.");
    }
  });
  initPatrolSelfie();
  loadPatrolStatus({ silent: true }).catch(() => {
    showPatrolToast("error", "Guard Tour gagal siap. Refresh halaman atau hubungi admin.");
  });
  if (patrolAutoRefreshTimer) window.clearInterval(patrolAutoRefreshTimer);
  patrolAutoRefreshTimer = window.setInterval(() => {
    if (!document.hidden) {
      loadPatrolStatus({ silent: true });
    }
  }, 25000);
}

function handlePatrolOpsQuickClick(event){
  const button = event.currentTarget;
  setPatrolOpsCategory(button?.dataset?.patrolOpsQuick || "activity");
  savePatrolOpsDraft();
  focusPatrolOpsNote();
}

async function handlePatrolOpsEmergencyClick(){
  if (patrolOpsSubmitting) {
    showPatrolOpsAlert("warning", patrolOpsOperationalMessage("duplicate_submit"));
    return;
  }
  setPatrolOpsCategory("incident", { emergency: true });
  if (patrolOpsIncidentSeverity) patrolOpsIncidentSeverity.value = "critical";
  if (patrolOpsEventType) patrolOpsEventType.value = "emergency";
  if (patrolOpsNote && !patrolOpsNote.value.trim()) patrolOpsNote.value = "";
  savePatrolOpsDraft();
  setPatrolOpsSubmitState(false);
  showPatrolOpsAlert("warning", "Mode Emergency aktif. Konfirmasi untuk mengirim panic alert sekarang.");
  const confirmed = await confirmPatrolOpsEmergency();
  if (!confirmed) {
    showPatrolOpsAlert("info", "Emergency dibatalkan. Form tetap dalam mode Insiden Critical.");
    return;
  }
  await submitPatrolOps(null, { emergency: true });
}

function handlePatrolOpsSubmitClick(event){
  event.preventDefault();
  submitPatrolOps(event);
}

function handlePatrolOpsSubmitPointerDown(){
  showPatrolOpsAlert("info", patrolOpsOperationalMessage("validating"));
}

function addPatrolOpsListener(target, type, handler){
  if (!target || typeof target.addEventListener !== "function") return false;
  target.addEventListener(type, handler);
  return true;
}

function initPatrolOps(){
  if (!hasLegacyCapability("patrol_ops")) return false;
  if (!patrolOpsForm) {
    showPatrolOpsAlert("error", "Form Patroli Ops tidak ditemukan. Refresh halaman atau hubungi admin.");
    return false;
  }
  if (patrolOpsBound) return true;
  patrolOpsQuickButtons.forEach((button) => {
    addPatrolOpsListener(button, "click", handlePatrolOpsQuickClick);
  });
  addPatrolOpsListener(btnPatrolOpsEmergency, "click", handlePatrolOpsEmergencyClick);
  addPatrolOpsListener(patrolOpsForm, "submit", submitPatrolOps);
  addPatrolOpsListener(btnPatrolOpsSubmit, "click", handlePatrolOpsSubmitClick);
  addPatrolOpsListener(btnPatrolOpsSubmit, "pointerdown", handlePatrolOpsSubmitPointerDown);
  addPatrolOpsListener(patrolOpsForm, "input", savePatrolOpsDraft);
  addPatrolOpsListener(patrolOpsForm, "change", savePatrolOpsDraft);
  patrolOpsBound = true;
  setPatrolOpsCategory(patrolOpsCategory?.value || "activity");
  restorePatrolOpsDraft();
  loadPatrolOpsTimeline();
  return true;
}

function scrollActivePaneToTop(){
  const activePane = document.querySelector(`.swipe-pane[data-pane="${swipeIndex}"]`);
  if (activePane) activePane.scrollTop = 0;
  if (swipeViewport) swipeViewport.scrollTop = 0;
  const targetTop = document.querySelector(".employee-shell")?.offsetTop || 0;
  window.requestAnimationFrame(() => {
    window.scrollTo({ top: targetTop, left: 0, behavior: "auto" });
    document.documentElement.scrollTop = targetTop;
    document.body.scrollTop = targetTop;
  });
}

function go(index, options = {}){
  const panes = Array.from(document.querySelectorAll(".swipe-pane:not([hidden])"));
  if (!panes.length || !swipeTrack) return;
  const requested = panes.find((pane) => Number(pane.dataset.pane) === Number(index));
  const activePane = requested || panes[0];
  swipeIndex = Number(activePane.dataset.pane || 0);
  const offset = panes.indexOf(activePane) * 100;
  swipeTrack.style.transform = `translateX(-${offset}%)`;
  if (!options.preserveScroll) scrollActivePaneToTop();
  navButtons.forEach((btn) => {
    const tab = parseInt(btn.dataset.tab, 10);
    if (Number.isNaN(tab)) return;
    btn.classList.toggle("active", tab === swipeIndex);
    if (tab === swipeIndex) btn.setAttribute("aria-current", "page");
    else btn.removeAttribute("aria-current");
  });
  if (swipeIndex !== 1) {
    closeLeaveSheet();
    closeLeaveDetail();
  }
  if (swipeIndex === 2 && !options.preserveScroll) {
    if (!patrolBound) initPatrol();
    loadPatrolStatus({ silent: true });
  }
  if (swipeIndex === 3 && !options.preserveScroll) {
    if (!patrolOpsBound) initPatrolOps();
    loadPatrolOpsTimeline();
  }
}

navButtons.forEach((btn) => {
  if (!btn.dataset.tab) return;
  btn.addEventListener("click", () => go(parseInt(btn.dataset.tab, 10)));
});

function initSwipe(){
  if (!swipeViewport) return;
  let startX = 0;
  let startY = 0;
  let moved = false;

  swipeViewport.addEventListener("touchstart", (e) => {
    const touch = e.touches[0];
    startX = touch.clientX;
    startY = touch.clientY;
    moved = false;
  }, { passive: true });

  swipeViewport.addEventListener("touchmove", (e) => {
    const touch = e.touches[0];
    const dx = touch.clientX - startX;
    const dy = touch.clientY - startY;
    if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 10) {
      moved = true;
      e.preventDefault();
    }
  }, { passive: false });

  swipeViewport.addEventListener("touchend", (e) => {
    if (!moved) return;
    const touch = e.changedTouches[0];
    const dx = touch.clientX - startX;
    const dy = touch.clientY - startY;
    if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 50) {
      const panes = Array.from(document.querySelectorAll(".swipe-pane:not([hidden])"));
      const current = panes.findIndex((pane) => Number(pane.dataset.pane) === swipeIndex);
      const next = panes[current + (dx < 0 ? 1 : -1)];
      if (next) go(Number(next.dataset.pane));
    }
  });
}

function initNavPosition(){
  if (!floatingNav) return;
  if (floatingNav.classList.contains("bottom-nav-floating")) return;
  floatingNav.style.left = "0";
  floatingNav.style.top = "0";
  floatingNav.style.bottom = "auto";
  const navRect = floatingNav.getBoundingClientRect();
  const x = Math.round((window.innerWidth - navRect.width) / 2);
  const y = Math.round(window.innerHeight - navRect.height - 16);
  floatingNav.style.transform = `translate3d(${x}px, ${y}px, 0)`;
  floatingNav.dataset.x = x;
  floatingNav.dataset.y = y;
}

function initNavDrag(){
  if (!floatingNav || !navHandle) return;
  if (floatingNav.classList.contains("bottom-nav-floating")) return;
  let startX = 0;
  let startY = 0;
  let originX = 0;
  let originY = 0;
  let dragging = false;

  navHandle.addEventListener("pointerdown", (e) => {
    dragging = true;
    navHandle.setPointerCapture(e.pointerId);
    startX = e.clientX;
    startY = e.clientY;
    originX = parseFloat(floatingNav.dataset.x || "0");
    originY = parseFloat(floatingNav.dataset.y || "0");
  });

  navHandle.addEventListener("pointermove", (e) => {
    if (!dragging) return;
    const dx = e.clientX - startX;
    const dy = e.clientY - startY;
    const navRect = floatingNav.getBoundingClientRect();
    const maxX = window.innerWidth - navRect.width;
    const maxY = window.innerHeight - navRect.height;
    let nextX = Math.min(Math.max(originX + dx, 0), maxX);
    let nextY = Math.min(Math.max(originY + dy, 0), maxY);
    floatingNav.style.transform = `translate3d(${nextX}px, ${nextY}px, 0)`;
    floatingNav.dataset.x = nextX;
    floatingNav.dataset.y = nextY;
  });

  navHandle.addEventListener("pointerup", () => {
    dragging = false;
  });
}

async function getLocation(){
    const permission = await requestLocationPermission();
    if (!permission) {
        setLocationStatus(false);
        throw new Error("Izin lokasi ditolak.");
    }

    try {
        const pos = await Geolocation.getCurrentPosition({ enableHighAccuracy: true, timeout: 12000 });
        setLocationStatus(true);
        hasLocation = true;
        updatePresenceReadiness();
        return pos;
    } catch (err) {
        setLocationStatus(false);
        hasLocation = Boolean(latEl?.value && lonEl?.value);
        updatePresenceReadiness();
        throw err;
    }
}

function validateQrPayload(value){
  const payload = (value || "").trim();
  if (!payload) return { ok: false, message: "QR code wajib di-scan." };
  if (payload.includes("|")) {
    const parts = payload.split("|");
    if (![4, 5, 6].includes(parts.length)) {
      return { ok: false, message: "QR tidak valid." };
    }
    if (parts[0].toUpperCase() !== "GMI") {
      return { ok: false, message: "QR tidak dikenali." };
    }
    if (!/^\d+$/.test(parts[1] || "")) {
      return { ok: false, message: "QR tidak valid." };
    }
    return { ok: true, message: "ok" };
  }
  if (payload.toUpperCase().startsWith("GMI-")) {
    return { ok: true, message: "ok" };
  }
  return { ok: false, message: "QR tidak dikenali." };
}

btnLocation?.addEventListener("click", async () => {
  try {
    if (kpiLocationCoords) {
      kpiLocationCoords.textContent = "Mengambil lokasi...";
    }
    const pos = await getLocation();
    latEl.value = pos.coords.latitude.toFixed(6);
    lonEl.value = pos.coords.longitude.toFixed(6);
    lastAccuracy = String(pos.coords.accuracy || "");
    lastDeviceTime = new Date().toISOString();
    hasLocation = true;
    refreshLocationCoords();
    btnLocation?.classList.add("is-ready");
    updatePresenceReadiness();
  } catch (err) {
    if (kpiLocationCoords) {
      kpiLocationCoords.textContent = "Gagal ambil lokasi.";
    }
    btnLocation?.classList.remove("is-ready");
    hasLocation = Boolean(latEl?.value && lonEl?.value);
    updatePresenceReadiness();
  }
});

if (btnLocation) {
  window.addEventListener("load", () => {
    btnLocation.click();
  });
}

selfieFile?.addEventListener("change", (e) => {
  const file = e.target.files?.[0];
  if (!file) {
    resetSelfieSelection();
    attendanceSelfieCapturedAt = "";
    return;
  }
  attendanceSelfieCapturedAt = new Date().toISOString();
  updateSelfiePickState(true);
  const reader = new FileReader();
  reader.onload = () => {
    selfiePreview.src = reader.result || "";
    selfiePreview.style.display = "block";
    // Update presence readiness when selfie is selected
    updatePresenceReadiness();
  };
  reader.readAsDataURL(file);
});

selfiePreview?.addEventListener("click", () => {
  if (!selfieFile || selfiePreview.style.display === "none") return;
  resetSelfieSelection();
  selfieFile.click();
});

async function startScan(){
  if (!("mediaDevices" in navigator) || !navigator.mediaDevices.getUserMedia) {
    qrStatus.textContent = "Kamera tidak tersedia.";
    return;
  }
  if (!("BarcodeDetector" in window)) {
    qrStatus.textContent = "Browser tidak mendukung scan QR.";
    return;
  }
  try {
    qrDetector = new BarcodeDetector({ formats: ["qr_code", "code_128", "code_39"] });
    qrStatus.textContent = "Memulai kamera...";
    qrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
    qrVideo.srcObject = qrStream;
    qrVideo.style.display = "block";
    await qrVideo.play();
    qrActive = true;
    scanLoop();
  } catch (err) {
    qrStatus.textContent = "Gagal akses kamera.";
    stopScan();
  }
}

async function scanLoop(){
  if (!qrActive || !qrDetector) return;
  try {
    const barcodes = await qrDetector.detect(qrVideo);
    if (barcodes.length) {
      const rawValue = barcodes[0].rawValue || "";
      if (rawValue === qrLastValue) {
        requestAnimationFrame(scanLoop);
        return;
      }
      qrLastValue = rawValue;
      const validation = validateQrPayload(rawValue);
      if (!validation.ok) {
        qrStatus.textContent = validation.message;
        requestAnimationFrame(scanLoop);
        return;
      }
      qrData.value = rawValue;
      qrStatus.textContent = "QR terdeteksi.";
      stopScan();
      return;
    }
  } catch (err) {
    qrStatus.textContent = "Gagal scan QR.";
  }
  requestAnimationFrame(scanLoop);
}

function stopScan(){
  qrActive = false;
  qrLastValue = "";
  if (qrStream) {
    qrStream.getTracks().forEach((t) => t.stop());
    qrStream = null;
  }
}

btnScan?.addEventListener("click", () => {
  if (qrActive) {
    stopScan();
    qrStatus.textContent = "Scan dihentikan.";
    return;
  }
  startScan();
});

leaveAttachment?.addEventListener("change", () => {
  const file = leaveAttachment?.files?.[0];
  if (!file) return;
});

function setPresenceLoading(activeBtn, isLoading){
  Object.values(attendanceButtons).forEach((btn) => {
    if (!btn) return;
    const label = btn.querySelector(".btn-label");
    if (label) {
      if (!btn.dataset.label) {
        btn.dataset.label = label.textContent || "";
      }
      label.textContent = isLoading && btn === activeBtn ? "Memproses..." : (btn.dataset.label || label.textContent);
    }
    btn.disabled = isLoading;
    btn.classList.toggle("is-loading", isLoading && btn === activeBtn);
    btn.setAttribute("aria-busy", isLoading && btn === activeBtn ? "true" : "false");
  });
}

function updateLastAction(badgeText){
  const now = new Date();
  if (lastActionTime) {
    lastActionTime.textContent = `${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
  }
  if (lastActionBadge) {
    lastActionBadge.textContent = badgeText;
    lastActionBadge.classList.toggle("in", badgeText === "IN");
    lastActionBadge.classList.toggle("out", badgeText === "OUT");
  }
  refreshMasukKpi();
  refreshAbsentKpi();
}

async function ensureLocation(){
  const lat = latEl.value;
  const lon = lonEl.value;
  if (lat && lon) {
    setLocationStatus(true);
    hasLocation = true;
    btnLocation?.classList.add("is-ready");
    refreshLocationCoords();
    updatePresenceReadiness();
    return { lat, lon, accuracy: lastAccuracy, deviceTime: lastDeviceTime };
  }
  const pos = await getLocation();
  const nextLat = pos.coords.latitude.toFixed(6);
  const nextLon = pos.coords.longitude.toFixed(6);
  latEl.value = nextLat;
  lonEl.value = nextLon;
  lastAccuracy = String(pos.coords.accuracy || "");
  lastDeviceTime = new Date().toISOString();
  refreshLocationCoords();
  hasLocation = true;
  setLocationStatus(true);
  btnLocation?.classList.add("is-ready");
  updatePresenceReadiness();
  return { lat: nextLat, lon: nextLon, accuracy: lastAccuracy, deviceTime: lastDeviceTime };
}

function setLegacyCapabilities(capabilities){
  const focusedElement = document.activeElement;
  legacyCapabilities = capabilities && typeof capabilities === "object" ? capabilities : {};
  window.__employeeLegacyCapabilities = legacyCapabilities;
  const featureMap = {
    guard_tour: ["2"],
    patrol_ops: ["3"],
  };
  Object.entries(featureMap).forEach(([feature, paneIds]) => {
    const enabled = hasLegacyCapability(feature);
    paneIds.forEach((paneId) => {
      document.querySelector(`.swipe-pane[data-pane="${paneId}"]`)?.toggleAttribute("hidden", !enabled);
      document.querySelector(`.nav-btn[data-tab="${paneId}"]`)?.toggleAttribute("hidden", !enabled);
    });
  });
  const communicationEnabled = hasLegacyCapability("chat") || hasLegacyCapability("announcement") || hasLegacyCapability("incident");
  document.querySelector('.swipe-pane[data-pane="4"]')?.toggleAttribute("hidden", !communicationEnabled);
  document.querySelector('.nav-btn[data-tab="4"]')?.toggleAttribute("hidden", !communicationEnabled);
  document.querySelectorAll("[data-legacy-feature]").forEach((node) => {
    node.toggleAttribute("hidden", !hasLegacyCapability(node.dataset.legacyFeature));
  });
  // Hiding an earlier pane changes the track offset even if the active pane stays.
  go(swipeIndex, { preserveScroll: true });
  if (focusedElement?.closest('[hidden]')) {
    document.querySelector(`.nav-btn[data-tab="${swipeIndex}"]`)?.focus();
  }
}

function renderLegacyAttendanceState(state){
  legacyAttendanceState = state || null;
  // A lost HTTP response may still have persisted the break. Retire its attempt
  // key after server reconciliation so a later workday gets a fresh key.
  const confirmedBreak = state?.break?.latest_break_action;
  if (confirmedBreak) delete attendanceAttemptKeys[confirmedBreak];
  hasCheckedIn = Boolean(state?.attendance_state?.checked_in && !state?.attendance_state?.checked_out);
  const records = Array.isArray(state?.records) ? state.records : [];
  const checkin = records.find((row) => row.action === "checkin");
  const checkout = records.find((row) => row.action === "checkout");
  if (checkinStatus) checkinStatus.textContent = `Check-in: ${checkin?.time || "-"}`;
  if (checkoutStatus) checkoutStatus.textContent = `Check-out: ${checkout?.time || "-"}`;
  if (lastActionBadge) {
    const badge = checkout ? "OUT" : checkin ? "IN" : "-";
    lastActionBadge.textContent = badge;
    lastActionBadge.classList.toggle("in", badge === "IN");
    lastActionBadge.classList.toggle("out", badge === "OUT");
  }
  if (lastActionTime) lastActionTime.textContent = (checkout || checkin)?.time || "--:--";
  renderLegacyWorkContext(state?.readiness?.[state?.active_action]);
  const planDetails = document.getElementById("legacyWorkPlanDetails");
  if (planDetails) {
    const plan = state?.readiness?.[state?.active_action]?.work_plan_summary || {};
    const facts = [
      ["Tanggal", plan.date || "-"],
      ["Shift", plan.shift_name || "Belum ada shift"],
      ["Jam kerja", plan.time_label || "-"],
      ["Mode kerja", plan.work_mode_label || "-"],
      ["Sumber jadwal", plan.source_label || "-"],
      ["Lokasi", plan.requires_site_geofence ? `Radius ${plan.radius_label || "-"}` : (plan.geofence_label || "-")],
      ["Status", plan.is_off_day ? "Hari libur" : plan.ready ? "Rencana kerja tersedia" : "Rencana kerja belum siap"],
    ];
    planDetails.replaceChildren(...facts.flatMap(([label, value]) => {
      const term = document.createElement("dt");
      const detail = document.createElement("dd");
      term.textContent = label;
      detail.textContent = value;
      return [term, detail];
    }));
  }
  const breakControls = document.getElementById("legacyBreakControls");
  if (breakControls) breakControls.hidden = !state?.break?.enabled;
  const breakStatus = document.getElementById("legacyBreakStatus");
  if (breakStatus) {
    const action = state?.break?.break_open ? "break_end" : "break_start";
    const decision = state?.readiness?.[action];
    breakStatus.textContent = decision?.ready
      ? (state?.break?.break_open ? "Istirahat berlangsung. Pilih Break Out setelah selesai." : "Siap memulai istirahat.")
      : (decision?.blockers?.[0]?.message || "Status istirahat belum tersedia.");
  }
  renderDailyReport(records);
  refreshMasukKpi();
  updatePresenceReadiness();
}

async function refreshLegacyDashboardState(options = {}){
  const sequence = ++attendanceStateRequestSequence;
  const selectedMethod = attMethod?.value || "";
  const params = new URLSearchParams();
  if (selectedMethod) params.set("method", selectedMethod);
  const result = await safeFetch(`/api/employee/legacy-state?${params.toString()}`);
  if (sequence !== attendanceStateRequestSequence) return false;
  if (!result.ok || !result.data?.data) {
    attendanceStateAvailable = false;
    updatePresenceReadiness();
    if (!options.silent) showToast("error", result.message || "Status presensi belum dapat dimuat.", { target: attToast, persist: true });
    return false;
  }
  const state = result.data.data;
  attendanceStateAvailable = true;
  const activeReadiness = state.readiness?.[state.active_action] || {};
  const allowedMethods = Array.isArray(activeReadiness.allowed_methods) ? activeReadiness.allowed_methods : [];
  if (allowedMethods.length && attMethod && !allowedMethods.includes(attMethod.value) && !options.methodReconciled) {
    setMethod(allowedMethods[0], { refresh: false });
    return refreshLegacyDashboardState({ ...options, methodReconciled: true, silent: true });
  }
  setLegacyCapabilities(state.capabilities || legacyCapabilities);
  renderLegacyAttendanceState(state);
  return true;
}

function attendanceIdempotencyKey(action){
  if (!attendanceAttemptKeys[action]) {
    const unique = window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    attendanceAttemptKeys[action] = `legacy-${action}-${unique}`;
  }
  return attendanceAttemptKeys[action];
}

async function submitAttendance(url, labelEl, action){
  const readiness = legacyAttendanceState?.readiness?.[action];
  if (!attendanceStateAvailable || !readiness?.ready) {
    return { ok: false, message: "Status presensi belum siap. Tarik ulang data terlebih dahulu." };
  }
  applyAttendanceModes();
  const enabledModes = getEnabledAttendanceModes();
  let method = attMethod?.value || "gps_selfie";
  if (!enabledModes.includes(method)) {
    method = enabledModes[0];
    if (attMethod) attMethod.value = method;
  }
  const requirements = readiness.requires || {};
  const formData = new FormData();
  appendCsrf(formData);
  if (!appendLegacyWorkContext(formData, readiness)) {
    return { ok: false, message: "Lengkapi konteks kerja wajib terlebih dahulu." };
  }

  // Validate method-specific requirements
  let locationData = null;
  let selfiePayload = null;
  
  if (method === "qr") {
    // QR mode: validate QR data
    if (requirements.qr && !qrData?.value?.trim()) {
      showToast("error", "QR code wajib di-scan.", { target: attToast });
      return { ok: false };
    }
    const validation = validateQrPayload(qrData?.value || "");
    if (!validation.ok) {
      showToast("error", validation.message, { target: attToast });
      return { ok: false };
    }
  } else {
    // GPS and GPS+Selfie modes: require location
    if (requirements.location) {
      try {
        locationData = await ensureLocation();
      } catch (err) {
        showToast("error", "Lokasi GPS wajib diisi.", { target: attToast });
        return { ok: false };
      }
    }

    // The attendance decision, rather than the label, owns selfie requirement.
    if (requirements.selfie) {
      showToast("info", "Mengambil selfie live...", { target: attToast });
      selfiePayload = await resolveAttendanceSelfiePayload();
      if (!selfiePayload) {
        showToast("error", "Selfie wajib untuk presensi.", { target: attToast });
        return { ok: false };
      }
    }
  }

  formData.append("method", method);
  formData.append("device_meta_json", JSON.stringify(buildAttendanceDeviceMeta()));
  try {
    const proof = await fetchAttendanceProof(action, method, readiness.date || legacyAttendanceState?.date);
    if (proof) {
      formData.append("attendance_proof", proof);
    }
  } catch (err) {
    showToast("error", err.message || "Bukti presensi tidak tersedia.", { target: attToast });
    return { ok: false };
  }
  
  // Only append location data for GPS-based methods
  if (method !== "qr" && locationData) {
    formData.append("lat", locationData.lat);
    formData.append("lng", locationData.lon);
    formData.append("accuracy", locationData.accuracy || "");
    formData.append("device_time", locationData.deviceTime || new Date().toISOString());
  }
  
  // Append selfie if present
  if (selfiePayload) {
    formData.append("selfie", selfiePayload.blob, selfiePayload.filename);
    formData.append("selfie_capture_mode", selfiePayload.mode);
    formData.append("selfie_captured_at", selfiePayload.capturedAt);
  }
  
  // Append QR data if present
  if (qrData?.value?.trim()) {
    formData.append("qr_data", qrData.value.trim());
  }

  const result = await safeFetch(url, {
    method: "POST",
    headers: { "Idempotency-Key": attendanceIdempotencyKey(action) },
    body: formData,
  });
  return result;
}

async function handleAttendanceLegacy(action){
  const isCheckin = action === "checkin";
  const url = isCheckin ? "/api/attendance/checkin" : "/api/attendance/checkout";
  const labelEl = isCheckin ? checkinStatus : checkoutStatus;
  const activeBtn = isCheckin ? btnCheckin : btnCheckout;
  const badgeText = isCheckin ? "IN" : "OUT";
  if (!activeBtn) return;
  
  if (isCheckin && presenceStatusTitle?.textContent === "Belum siap Absen") {
    showToast("error", "Belum siap absen. Pastikan lokasi aktif dan internet tersambung.", { target: attToast });
    return;
  }
  if (!isCheckin && !hasCheckedIn) {
    showToast("error", "Belum check-in. Silakan Masuk terlebih dahulu.", { target: attToast });
    return;
  }
  if (!isCheckin) {
    const confirmText = window.prompt('Ketik "yes" untuk konfirmasi pulang');
    if (!confirmText || confirmText.trim().toLowerCase() !== "yes") {
      showToast("error", "Konfirmasi dibatalkan.", { target: attToast });
      return;
    }
  }
  const start = Date.now();
  setPresenceLoading(activeBtn, true);
  const result = await submitAttendance(url, labelEl, action);
  const elapsed = Date.now() - start;
  if (elapsed < 2000) {
    await new Promise((resolve) => setTimeout(resolve, 2000 - elapsed));
  }
  setPresenceLoading(activeBtn, false);
  if (result.ok) {
    hasCheckedIn = isCheckin;
    updateLastAction(badgeText);
    updatePresenceReadiness();
    
    // UBAH BUTTON STATE KE SUCCESS
    activeBtn.classList.add("is-success");
    activeBtn.disabled = true;
    
    // Ubah text button
    const btnLabel = activeBtn.querySelector(".btn-label");
    if (btnLabel) {
      btnLabel.textContent = isCheckin ? "✓ Sudah Masuk" : "✓ Sudah Pulang";
    }
    
    // Update status badge
    if (presenceStatusTitle) {
      presenceStatusTitle.textContent = isCheckin ? "Siap Absen Pulang" : "✓ Sudah Pulang";
      presenceStatusTitle.classList.remove("is-ready");
      presenceStatusTitle.classList.add("is-done");
    }
    
    // Update KPI Card dengan jam checkin/checkout
    if (isCheckin && (kpiMasukValue || kpiMasukMeta)) {
      const now = new Date();
      const hours = String(now.getHours()).padStart(2, "0");
      const minutes = String(now.getMinutes()).padStart(2, "0");
      const waktuCheckin = `${hours}:${minutes}`;
      
      if (kpiMasukValue) {
        kpiMasukValue.textContent = waktuCheckin;
      }
      if (kpiMasukMeta) {
        kpiMasukMeta.textContent = `Status: ✓ Sudah Checkin (${waktuCheckin})`;
      }
      
      // Add success class ke KPI card
      const kpiCard = document.querySelector('[data-card="masuk"]');
      if (kpiCard) {
        kpiCard.classList.add("is-success");
      }
    }
  }
}

async function handleAttendance(action){
  const isCheckin = action === "checkin";
  const url = attendanceEndpoints[action];
  const labelEl = isCheckin ? checkinStatus : checkoutStatus;
  const activeBtn = attendanceButtons[action];
  if (!activeBtn || attendanceSubmitting) return;
  attendanceSubmitting = true;
  updatePresenceReadiness();
  const current = await refreshLegacyDashboardState({ silent: true });
  if (!current || !legacyAttendanceState?.readiness?.[action]?.ready) {
    attendanceSubmitting = false;
    updatePresenceReadiness();
    showToast("error", "Status presensi berubah atau belum dapat diverifikasi. Coba lagi.", { target: attToast });
    return;
  }
  if (action === "checkout") {
    const confirmText = window.prompt('Ketik "yes" untuk konfirmasi pulang');
    if (!confirmText || confirmText.trim().toLowerCase() !== "yes") {
      attendanceSubmitting = false;
      updatePresenceReadiness();
      showToast("error", "Konfirmasi dibatalkan.", { target: attToast });
      return;
    }
  }
  setPresenceLoading(activeBtn, true);
  try {
    const result = await submitAttendance(url, labelEl, action);
    if (result.ok) {
      delete attendanceAttemptKeys[action];
      showToast("success", result.message || "Presensi tercatat.", { target: attToast });
    } else if (result.networkError) {
      showToast("info", "Status kirim belum pasti. Sistem memeriksa catatan server...", { target: attToast, persist: true });
    } else {
      delete attendanceAttemptKeys[action];
      showToast("error", result.message || "Presensi gagal dikirim.", { target: attToast });
    }
    await refreshLegacyDashboardState({ silent: !result.networkError });
  } finally {
    attendanceSubmitting = false;
    setPresenceLoading(activeBtn, false);
    updatePresenceReadiness();
  }
}

btnCheckin?.addEventListener("click", () => handleAttendance("checkin"));
btnCheckout?.addEventListener("click", () => handleAttendance("checkout"));
btnBreakStart?.addEventListener("click", () => handleAttendance("break_start"));
btnBreakEnd?.addEventListener("click", () => handleAttendance("break_end"));

/**
 * Restore attendance state dari server setelah login
 * Fitur: Jika user sudah checkin, state tetap persisted meskipun logout
 */
async function restoreAttendanceStateLegacy(){
  try {
    const result = await safeFetch("/api/attendance/today");
    console.log("[RESTORE] API response:", result);
    if (!result.ok || !result.data) {
      console.log("[RESTORE] Skipped: API not ok or no data");
      return;
    }
    const records = result.data.data || [];
    console.log("[RESTORE] Records from API:", records, "Count:", records.length);
    if (records.length === 0) {
      console.log("[RESTORE] No records found");
      return;
    }
    if (records.length > 0) {
      console.log("[RESTORE] First record structure:", Object.keys(records[0]));
      console.log("[RESTORE] First record sample:", records[0]);
    }
    // Sort by created_at ascending untuk proper sequence check
    try {
      records.sort((a, b) => {
        const aDate = a.created_at ? new Date(a.created_at) : new Date(0);
        const bDate = b.created_at ? new Date(b.created_at) : new Date(0);
        if (isNaN(aDate.getTime())) {
          console.warn("[RESTORE] Invalid date for A:", a);
        }
        if (isNaN(bDate.getTime())) {
          console.warn("[RESTORE] Invalid date for B:", b);
        }
        return aDate - bDate;
      });
      console.log("[RESTORE] Sort successful");
    } catch (sortErr) {
      console.error("[RESTORE] Sort error, using original order:", sortErr);
    }
    console.log("[RESTORE] Sorted records:", records);
    // Cek sequence: checkin diikuti checkout atau belum
    let hasCheckinToday = false;
    let hasCheckoutToday = false;
    let lastCheckinTime = null;
    let checkinFound = false;
    for (const record of records) {
      console.log("[RESTORE] Processing record:", record);
      if (record.action === "checkin") {
        hasCheckinToday = true;
        checkinFound = true;
        lastCheckinTime = record.time;
        hasCheckoutToday = false; // Reset checkout flag untuk checkin baru
        console.log("[RESTORE] Found checkin:", record);
      }
      if (record.action === "checkout" && checkinFound) {
        hasCheckoutToday = true;
        console.log("[RESTORE] Found checkout:", record);
      }
    }
    console.log("[RESTORE] Final state:", {hasCheckinToday, hasCheckoutToday, lastCheckinTime});
    // Log DOM elements
    console.log("[RESTORE] DOM kpiMasukValue:", kpiMasukValue);
    console.log("[RESTORE] DOM kpiMasukMeta:", kpiMasukMeta);
    console.log("[RESTORE] DOM btnCheckin:", btnCheckin);
    console.log("[RESTORE] DOM presenceStatusTitle:", presenceStatusTitle);
    // Update state variable
    hasCheckedIn = hasCheckinToday && !hasCheckoutToday;
    console.log("[RESTORE] hasCheckedIn global:", hasCheckedIn);
    // Restore button state jika sudah checkin
    if (hasCheckinToday && !hasCheckoutToday) {
      console.log("[RESTORE] Restoring checkin state...");
      if (btnCheckin) {
        console.log("[RESTORE] btnCheckin found, adding is-success class");
        btnCheckin.classList.add("is-success");
        btnCheckin.disabled = true;
        const btnLabel = btnCheckin.querySelector(".btn-label");
        if (btnLabel) {
          btnLabel.textContent = "✓ Sudah Masuk";
        } else {
          console.log("[RESTORE] btnLabel not found inside btnCheckin");
        }
      } else {
        console.log("[RESTORE] WARNING: btnCheckin is null/undefined");
      }
      if (presenceStatusTitle) {
        console.log("[RESTORE] Updating presenceStatusTitle");
        presenceStatusTitle.textContent = "Siap Absen Pulang";
        presenceStatusTitle.classList.remove("is-ready");
        presenceStatusTitle.classList.add("is-done");
      } else {
        console.log("[RESTORE] WARNING: presenceStatusTitle is null/undefined");
      }
      if (lastCheckinTime && (kpiMasukValue || kpiMasukMeta)) {
        console.log("[RESTORE] Updating KPI card with time:", lastCheckinTime);
        if (kpiMasukValue) {
          kpiMasukValue.textContent = lastCheckinTime;
        } else {
          console.log("[RESTORE] kpiMasukValue is null/undefined");
        }
        if (kpiMasukMeta) {
          kpiMasukMeta.textContent = `Status: ✓ Sudah Checkin (${lastCheckinTime})`;
        } else {
          console.log("[RESTORE] kpiMasukMeta is null/undefined");
        }
        const kpiCard = document.querySelector('[data-card="masuk"]');
        if (kpiCard) {
          kpiCard.classList.add("is-success");
        } else {
          console.log("[RESTORE] kpiCard [data-card=masuk] not found");
        }
      } else {
        console.log("[RESTORE] WARNING: KPI elements missing or no checkinTime", {lastCheckinTime, kpiMasukValue: !!kpiMasukValue, kpiMasukMeta: !!kpiMasukMeta});
      }
      if (checkinStatus) {
        checkinStatus.textContent = `Check-in: ${lastCheckinTime}`;
      } else {
        console.log("[RESTORE] checkinStatus is null/undefined");
      }
    }
    if (hasCheckoutToday) {
      console.log("[RESTORE] Restoring checkout state...");
      if (btnCheckout) {
        btnCheckout.classList.add("is-success");
        btnCheckout.disabled = true;
        const btnLabel = btnCheckout.querySelector(".btn-label");
        if (btnLabel) {
          btnLabel.textContent = "✓ Sudah Pulang";
        } else {
          console.log("[RESTORE] btnLabel not found inside btnCheckout");
        }
      }
      if (presenceStatusTitle) {
        presenceStatusTitle.textContent = "✓ Sudah Pulang";
        presenceStatusTitle.classList.remove("is-ready");
        presenceStatusTitle.classList.add("is-done");
      }
    }
  } catch (err) {
    console.error("[RESTORE] ERROR:", err);
  }
}

async function restoreAttendanceState(){
  return refreshLegacyDashboardState({ silent: false });
}

async function loadLeaveStory(){
  if (!leaveStory) return;
  try {
    leaveStory.innerHTML = '<div class="muted">Memuat data...</div>';
    const result = await safeFetch("/api/leave/my");
    if (!result.ok) {
      showToast("error", result.message || "Gagal memuat data", { target: leaveToast });
      leaveStory.innerHTML = '<div class="muted">Gagal memuat data.</div>';
      return;
    }
    const rows = result.data?.data || [];
    const pendingCount = rows.filter((r) => r.status === "pending").length;
    if (leavePendingCount) {
      leavePendingCount.textContent = `Menunggu: ${pendingCount}`;
      leavePendingCount.classList.toggle("is-pending", pendingCount > 0);
    }
    leaveStory.innerHTML = "";
    if (!rows.length) {
      const empty = document.createElement("div");
      empty.className = "muted";
      empty.textContent = "Belum ada pengajuan.";
      leaveStory.appendChild(empty);
      return;
    }
    rows.forEach((r) => {
      const range = `${r.date_from} s/d ${r.date_to}`;
      const rawType = (r.type || "").toLowerCase();
      const typeLabel = rawType === "izin" ? "Izin" : (r.type || "").toUpperCase();
      const status = (r.status || "pending").toLowerCase();
      const statusClass = status === "approved" ? "badge-approved" : status === "rejected" ? "badge-rejected" : "badge-pending";

      const item = document.createElement("div");
      item.className = "story-item";
      item.dataset.reason = r.reason || "-";
      item.dataset.note = r.note || "-";
      item.dataset.type = typeLabel || "-";
      item.dataset.typeRaw = rawType || "";
      item.dataset.range = range;

      const rowTop = document.createElement("div");
      rowTop.className = "story-row";
      const typeBadge = document.createElement("span");
      typeBadge.className = "badge";
      typeBadge.textContent = typeLabel || "-";
      if (rawType) {
        typeBadge.dataset.leaveType = rawType;
      }
      const dateSpan = document.createElement("span");
      dateSpan.className = "story-date";
      dateSpan.textContent = range;
      rowTop.append(typeBadge, dateSpan);

      const rowBottom = document.createElement("div");
      rowBottom.className = "story-row";
      const statusBadge = document.createElement("span");
      statusBadge.className = `badge ${statusClass}`;
      statusBadge.textContent = status;
      const meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = "Tap untuk detail";
      rowBottom.append(statusBadge, meta);

      let actionRow = null;
      if (r.can_submit || r.can_cancel) {
        actionRow = document.createElement("div");
        actionRow.className = "story-row";
        if (r.can_submit) {
          const submit = document.createElement("button");
          submit.type = "button";
          submit.className = "btn secondary";
          submit.textContent = "Kirim draft";
          submit.addEventListener("click", (event) => {
            event.stopPropagation();
            transitionLeaveRequest(Number(r.id || 0), "submit", submit);
          });
          actionRow.appendChild(submit);
        }
        if (r.can_cancel) {
          const cancel = document.createElement("button");
          cancel.type = "button";
          cancel.className = "btn secondary";
          cancel.textContent = "Batalkan";
          cancel.addEventListener("click", (event) => {
            event.stopPropagation();
            transitionLeaveRequest(Number(r.id || 0), "cancel", cancel);
          });
          actionRow.appendChild(cancel);
        }
      }

      item.append(rowTop, rowBottom);
      if (actionRow) item.appendChild(actionRow);
      leaveStory.appendChild(item);
    });
  } catch (err) {
    showToast("error", "Gagal memuat data", { target: leaveToast });
  }
}

async function transitionLeaveRequest(requestId, action, button){
  if (!requestId || leaveActionInFlight.has(requestId)) return;
  leaveActionInFlight.add(requestId);
  if (button) button.disabled = true;
  try {
    const result = await safeFetch(`/api/leave/requests/${requestId}/${action}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
      },
      body: JSON.stringify({}),
    });
    showToast(result.ok ? "success" : "error", result.message || "Pengajuan izin belum dapat diperbarui.", { target: leaveToast });
    if (result.ok) await loadLeaveStory();
  } finally {
    leaveActionInFlight.delete(requestId);
    if (button) button.disabled = false;
  }
}

async function submitLegacyLeave(requestAction) {
  if (btnLeave?.disabled || btnLeaveDraft?.disabled || !leaveType?.value) return;
  if (!leaveFrom.value || !leaveTo.value) {
    showToast("error", "Tanggal mulai dan akhir wajib diisi.", { target: leaveToast });
    return;
  }
  const parsedFrom = parseIsoDate(leaveFrom.value);
  const parsedTo = parseIsoDate(leaveTo.value);
  if (!parsedFrom || !parsedTo) {
    showToast("error", "Tanggal tidak valid.", { target: leaveToast });
    return;
  }
  if (parsedTo.date < parsedFrom.date) {
    showToast("error", "Tanggal akhir harus setelah tanggal mulai.", { target: leaveToast });
    return;
  }
  if (leaveReason.value.trim().length < 5) {
    showToast("error", "Alasan minimal 5 karakter.", { target: leaveToast });
    return;
  }
  const file = leaveAttachment?.files?.[0];
  if (file) {
    const maxSize = 2 * 1024 * 1024;
    if (file.size > maxSize) {
      showToast("error", "Lampiran maksimal 2MB.", { target: leaveToast });
      return;
    }
    const isImage = file.type.startsWith("image/");
    const isPdf = file.type === "application/pdf";
    if (!isImage && !isPdf) {
      showToast("error", "Lampiran harus gambar atau PDF.", { target: leaveToast });
      return;
    }
  }
  const formData = new FormData();
  appendCsrf(formData);
  formData.append("type", leaveType.selectedOptions[0].dataset.legacyType);
  formData.append("permission_type", leaveType.value);
  formData.append("request_action", requestAction);
  formData.append("date_from", parsedFrom.iso);
  formData.append("date_to", parsedTo.iso);
  formData.append("reason", leaveReason.value.trim());
  if (file) {
    formData.append("attachment", file);
  }
  btnLeave.disabled = true;
  if (btnLeaveDraft) btnLeaveDraft.disabled = true;
  const activeButton = requestAction === "draft" ? btnLeaveDraft : btnLeave;
  const idleLabel = activeButton.textContent;
  activeButton.textContent = requestAction === "draft" ? "Menyimpan..." : "Mengirim...";
  try {
    const result = await safeFetch("/api/leave/request", {
      method: "POST",
      body: formData,
    });
    showToast(result.ok ? "success" : "error", result.message || "Selesai.", { target: leaveToast });
    if (result.ok) {
      leaveReason.value = "";
      leaveAttachment.value = "";
      closeLeaveSheet();
      await loadLeaveStory();
    }
  } catch (error) {
    showToast("error", "Pengajuan belum terkonfirmasi. Periksa riwayat sebelum mencoba lagi.", { target: leaveToast });
  } finally {
    btnLeave.disabled = false;
    if (btnLeaveDraft) btnLeaveDraft.disabled = false;
    activeButton.textContent = idleLabel;
  }
}
btnLeave?.addEventListener("click", () => submitLegacyLeave("submit"));
btnLeaveDraft?.addEventListener("click", () => submitLegacyLeave("draft"));

function initStatusLabels(){
  if (checkinStatus) checkinStatus.dataset.label = "Check-in";
  if (checkoutStatus) checkoutStatus.dataset.label = "Check-out";
}

function setMethod(value, options = {}){
  if (!attMethod) return;
  attMethod.value = value;
  const label = getMethodLabel(value);
  modeChips.forEach((chip) => {
    const isActive = chip.dataset.mode === value;
    chip.classList.toggle("active", isActive);
    chip.setAttribute("aria-pressed", isActive ? "true" : "false");
  });
  const chipsContainer = document.getElementById("attendanceModeChips");
  if (chipsContainer) {
    chipsContainer.dataset.activeMode = value;
  }
  if (selfieBlock) selfieBlock.classList.toggle("is-hidden", value !== "gps_selfie");
  if (qrBlock) qrBlock.classList.toggle("is-hidden", value !== "qr");
  if (value !== "qr") {
    stopScan();
    if (qrVideo) qrVideo.style.display = "none";
  }
  if (presenceMethodLabelTrack) {
    presenceMethodLabelTrack.textContent = `Metode ${label}`;
  } else if (presenceMethodLabel) {
    presenceMethodLabel.textContent = `Metode ${label}`;
  }
  refreshAbsentKpi();
  // Update presence readiness status when method changes
  if (options.refresh !== false) updatePresenceReadiness();
}

function isAttendanceModeEnabled(mode){
  const activeReadiness = legacyAttendanceState?.readiness?.[legacyAttendanceState?.active_action] || {};
  return Array.isArray(activeReadiness.allowed_methods) && activeReadiness.allowed_methods.includes(mode);
}

function getEnabledAttendanceModes(){
  const activeReadiness = legacyAttendanceState?.readiness?.[legacyAttendanceState?.active_action] || {};
  return Array.isArray(activeReadiness.allowed_methods) ? activeReadiness.allowed_methods : [];
}

function applyAttendanceModes(){
  if (!attMethod) return;
  const enabled = getEnabledAttendanceModes();
  if (!enabled.length) return;
  const current = attMethod.value || enabled[0];
  const next = enabled.includes(current) ? current : enabled[0];
  setMethod(next, { refresh: false });
}

function initMethodChips(){
  if (!attMethod || !modeChips.length) return;
  setMethod(attMethod.value || "gps_selfie", { refresh: false });
  
  // The effective method is server-owned. Chips remain informational only.
  modeChips.forEach((chip) => {
    chip.style.pointerEvents = "none";
    chip.style.opacity = "0.6";
    chip.removeEventListener("click", null); // Remove any previous click handlers
    chip.setAttribute("disabled", "true");
    chip.setAttribute("aria-disabled", "true");
  });
  
  // Also disable attMethod input
  if (attMethod) {
    attMethod.disabled = true;
    attMethod.style.opacity = "0.6";
  }
}

function updateOnlineStatus(){
  isOnline = navigator.onLine;
  refreshNetworkBadge();
  updatePresenceReadiness();
}

function initHelpModal(){
  if (!helpModal || !btnHelp || !btnHelpClose) return;
  btnHelp.addEventListener("click", () => {
    helpModal.classList.add("active");
    helpModal.setAttribute("aria-hidden", "false");
  });
  btnHelpClose.addEventListener("click", () => {
    helpModal.classList.remove("active");
    helpModal.setAttribute("aria-hidden", "true");
  });
  helpModal.addEventListener("click", (e) => {
    if (e.target === helpModal) {
      helpModal.classList.remove("active");
      helpModal.setAttribute("aria-hidden", "true");
    }
  });
}

function openLeaveSheet(type){
  if (!leaveSheet || !leaveType) return;
  leaveType.value = type;
  if (!leaveType.value) return;
  if (leaveTypeLabel) {
    leaveTypeLabel.textContent = leaveType.selectedOptions[0].textContent;
  }
  leaveSheet.classList.add("leave-sheet-open");
  leaveSheet.setAttribute("aria-hidden", "false");
  leaveSheet.scrollIntoView({ behavior: "smooth", block: "start" });
}

function closeLeaveSheet(){
  if (!leaveSheet) return;
  leaveSheet.classList.remove("leave-sheet-open");
  leaveSheet.setAttribute("aria-hidden", "true");
}

function initLeaveActions(){
  leaveActionButtons.forEach((btn) => {
    btn.addEventListener("click", () => openLeaveSheet(btn.dataset.type || "izin"));
  });
  btnLeaveRefresh?.addEventListener("click", () => loadLeaveStory());
  leaveType?.addEventListener("change", () => {
    if (leaveTypeLabel) leaveTypeLabel.textContent = leaveType.selectedOptions[0]?.textContent || "Izin dan cuti";
  });
  leaveSheetClose?.addEventListener("click", () => closeLeaveSheet());
}

function openLeaveDetail(item){
  if (!leaveDetailModal) return;
  if (leaveDetailType) {
    const rawType = item.dataset.typeRaw || "";
    const label = rawType === "izin" ? "Izin" : (item.dataset.type || "-");
    leaveDetailType.textContent = label;
    if (rawType) {
      leaveDetailType.dataset.leaveType = rawType;
    } else {
      delete leaveDetailType.dataset.leaveType;
    }
  }
  if (leaveDetailRange) leaveDetailRange.textContent = item.dataset.range || "-";
  if (leaveDetailReason) leaveDetailReason.textContent = item.dataset.reason || "-";
  if (leaveDetailNote) leaveDetailNote.textContent = item.dataset.note || "-";
  leaveDetailModal.classList.add("active");
  leaveDetailModal.setAttribute("aria-hidden", "false");
}

function closeLeaveDetail(){
  if (!leaveDetailModal) return;
  leaveDetailModal.classList.remove("active");
  leaveDetailModal.setAttribute("aria-hidden", "true");
}

function initLeaveDetail(){
  leaveStory?.addEventListener("click", (e) => {
    const target = e.target.closest(".story-item");
    if (!target) return;
    openLeaveDetail(target);
  });
  leaveDetailClose?.addEventListener("click", closeLeaveDetail);
  leaveDetailModal?.addEventListener("click", (e) => {
    if (e.target === leaveDetailModal) closeLeaveDetail();
  });
}

let clockTimer = null;
function startClock(){
  if (clockTimer) window.clearInterval(clockTimer);
  tickClock();
  clockTimer = window.setInterval(tickClock, 1000);
}

document.addEventListener("DOMContentLoaded", async () => {
  initTheme();
  initProfile();
  startClock();
  initSwipe();
  initNavPosition();
  initNavDrag();
  initStatusLabels();
  initMethodChips();
  initHelpModal();
  updateOnlineStatus();
  checkLocationStatus();
  hasLocation = Boolean(latEl?.value && lonEl?.value);
  await restoreAttendanceState();
  if (hasLegacyCapability("patrol_ops")) {
    safeInit("Patroli Ops", initPatrolOps, {
      onError: () => showPatrolOpsAlert("error", "Modul Patroli Ops gagal siap. Refresh halaman atau hubungi admin."),
    });
  }
  if (hasLegacyCapability("guard_tour")) {
    safeInit("Guard Tour", initPatrol, {
      onError: () => showPatrolToast("error", "Modul Guard Tour gagal siap. Refresh halaman atau hubungi admin."),
    });
  }
  initLeaveActions();
  document.querySelectorAll("[data-legacy-section]").forEach((button) => {
    button.addEventListener("click", () => {
      const target = document.getElementById(button.dataset.legacySection);
      if (!target) return;
      if (target.tagName === "DETAILS") target.open = true;
      go(1, { preserveScroll: true });
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
  initLeaveDetail();
  loadLeaveStory();
  loadMonthlySummary();

  const showingReport = document.body.dataset.initialPane === "1";
  go(showingReport ? 1 : 0, { preserveScroll: showingReport });
  if (showingReport) document.getElementById("legacyAttendanceReport")?.scrollIntoView({ block: "start" });
  refreshLocationKpi();
  refreshLocationCoords();
  refreshMasukKpi();
  refreshAbsentKpi();
});

let navResizeTimer = null;
window.addEventListener("resize", () => {
  if (navResizeTimer) window.clearTimeout(navResizeTimer);
  navResizeTimer = window.setTimeout(initNavPosition, 150);
});
window.addEventListener("online", () => {
  updateOnlineStatus();
  refreshLegacyDashboardState({ silent: true });
});
window.addEventListener("offline", updateOnlineStatus);
window.addEventListener("pagehide", () => {
  stopScan();
  stopPatrolQrScan();
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    stopScan();
    stopPatrolQrScan();
    if (clockTimer) window.clearInterval(clockTimer);
  } else {
    startClock();
    refreshLegacyDashboardState({ silent: true });
  }
});
