/* ==========================================================================
   DSBEV1 Mobile App Controller — Tab Stage, Attendance, Leave & Bottom Sheets
   ========================================================================== */
(function () {
  "use strict";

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

  const THEME_OPTIONS = Array.isArray(window.__GMI_ENABLED_THEMES)
    ? window.__GMI_ENABLED_THEMES
    : ["dark", "light"];
  const bodyEl = document.body;
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  function readLegacyCapabilities() {
    const node = document.getElementById("legacyCapabilities");
    try {
      const parsed = JSON.parse(node?.textContent || "{}");
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch (_err) {
      return {};
    }
  }

  let legacyCapabilities = readLegacyCapabilities();
  window.__employeeLegacyCapabilities = legacyCapabilities;

  function hasLegacyCapability(name) {
    return Boolean(legacyCapabilities && legacyCapabilities[name]);
  }

  const themeToggle = document.querySelector("[data-theme-toggle]");
  const clockHH = document.getElementById("clockHH");
  const clockMM = document.getElementById("clockMM");
  const clockColon = document.getElementById("clockColon");
  const tabbarEl = document.getElementById("floatingNav");
  const tabOrbEl = tabbarEl?.querySelector("[data-dsbev1-nav-orb]") || null;
  const getNavButtons = () => Array.from(document.querySelectorAll("#floatingNav .nav-btn[data-tab]"));
  const getTabBadgeEl = (key) => document.querySelector(`#floatingNav [data-tab-badge="${key}"]`);

  const attMethod = document.getElementById("attMethod");
  const modeChips = Array.from(document.querySelectorAll("#attendanceModeChips .chip"));
  const btnLocation = document.getElementById("btnLocation");
  const latEl = document.getElementById("lat");
  const lonEl = document.getElementById("lon");
  const presenceStatusTitle = document.getElementById("presenceStatusTitle");
  const selfieFile = document.getElementById("selfieFile");
  const selfiePreview = document.getElementById("selfiePreview");
  const selfiePick = document.querySelector(".selfie-pick");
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
  const attendanceButtons = {
    checkin: btnCheckin,
    checkout: btnCheckout,
    break_start: btnBreakStart,
    break_end: btnBreakEnd,
  };
  const attendanceEndpoints = {
    checkin: "/api/attendance/checkin",
    checkout: "/api/attendance/checkout",
    break_start: "/api/attendance/break-start",
    break_end: "/api/attendance/break-end",
  };

  const checkinStatus = document.getElementById("checkinStatus");
  const checkoutStatus = document.getElementById("checkoutStatus");
  const attToast = document.getElementById("attToast");
  const lastActionBadge = document.getElementById("lastActionBadge");
  const helpModal = document.getElementById("helpModal");
  const btnHelp = document.getElementById("btnHelp");
  const btnHelpClose = document.getElementById("btnHelpClose");
  const btnHelpConfirm = document.getElementById("btnHelpConfirm");

  const leaveType = document.getElementById("leaveType");
  const leaveFrom = document.getElementById("leaveFrom");
  const leaveTo = document.getElementById("leaveTo");
  const leaveReason = document.getElementById("leaveReason");
  const leaveAttachment = document.getElementById("leaveAttachment");
  const btnLeave = document.getElementById("btnLeave");
  const btnLeaveDraft = document.getElementById("btnLeaveDraft");
  const leaveToast = document.getElementById("leaveToast");
  const leaveSheetToast = document.getElementById("leaveSheetToast");
  const leaveStory = document.getElementById("leaveStory");
  const btnOpenLeaveSheet = document.getElementById("btnOpenLeaveSheet");
  const btnBulkAttendanceLink = document.getElementById("btnBulkAttendanceLink");
  const leavePolicyNotice = document.getElementById("leavePolicyNotice");
  const leaveSheet = document.getElementById("leaveSheet");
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

  let qrStream = null;
  let qrDetector = null;
  let qrActive = false;
  let qrLastValue = "";
  let swipeIndex = bodyEl?.dataset?.initialPane === "1" ? 1 : 0;
  let userSelectedTab = false;
  let orbPos = null;
  let orbAnim = null;
  let orbResizeFrame = 0;
  let toastTimer = null;
  let leaveToastTimer = null;
  let clockTimer = null;
  let lastAccuracy = "";
  let lastDeviceTime = "";
  let attendanceSelfieCapturedAt = "";
  let locationActive = false;
  let hasLocation = false;
  let isOnline = navigator.onLine;
  let legacyAttendanceState = null;
  let attendanceStateAvailable = false;
  let attendanceStateRequestSequence = 0;
  let attendanceSubmitting = false;
  const attendanceAttemptKeys = {};
  const leaveActionInFlight = new Set();

  const methodLabelMap = {
    gps_selfie: "GPS+SELFIE",
    gps: "GPS",
    qr: "SCAN QR",
  };

  function pad2(n) {
    return String(n).padStart(2, "0");
  }

  function normalizeTheme(theme) {
    return THEME_OPTIONS.includes(theme)
      ? theme
      : THEME_OPTIONS.includes("dark")
        ? "dark"
        : THEME_OPTIONS[0] || "dark";
  }

  function persistTheme(theme) {
    if (!csrfToken || typeof fetch !== "function") return;
    fetch("/api/user/theme", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
      },
      body: JSON.stringify({ theme }),
    }).catch(() => {});
  }

  function setTheme(theme, options = {}) {
    const normalized = normalizeTheme(theme);
    const shouldPersist = options.persist !== false;
    document.documentElement.setAttribute("data-theme", normalized);
    try {
      localStorage.setItem("gmi_theme", normalized);
      localStorage.setItem("theme", normalized);
    } catch (_err) {}
    if (themeToggle) {
      themeToggle.classList.toggle("active", normalized === "light");
      themeToggle.setAttribute("aria-pressed", normalized === "light" ? "true" : "false");
      themeToggle.setAttribute("data-current-theme", normalized);
      themeToggle.setAttribute("title", `Theme: ${normalized}`);
    }
    if (shouldPersist) persistTheme(normalized);
  }

  function initTheme() {
    let saved = document.documentElement.getAttribute("data-theme");
    if (!saved) {
      try {
        saved = localStorage.getItem("theme") || localStorage.getItem("gmi_theme");
      } catch (_err) {
        saved = null;
      }
    }
    setTheme(normalizeTheme(saved || "dark"), { persist: false });
  }

  themeToggle?.addEventListener("click", () => {
    const current = normalizeTheme(document.documentElement.getAttribute("data-theme") || "dark");
    setTheme(current === "dark" ? "light" : "dark");
  });

  function tickClock() {
    if (document.hidden || !clockHH || !clockMM) return;
    const d = new Date();
    const hh = pad2(d.getHours());
    const mm = pad2(d.getMinutes());
    const ss = pad2(d.getSeconds());
    clockHH.textContent = hh;
    clockMM.textContent = mm;
    clockColon?.classList.toggle("is-blink-off");
    const pHH = document.getElementById("presenceClockHH");
    const pMM = document.getElementById("presenceClockMM");
    const pSS = document.getElementById("presenceClockSS");
    if (pHH) pHH.textContent = hh;
    if (pMM) pMM.textContent = mm;
    if (pSS) pSS.textContent = ss;
  }

  function startClock() {
    if (clockTimer) window.clearInterval(clockTimer);
    tickClock();
    clockTimer = window.setInterval(tickClock, 1000);
  }

  function initProfile() {
    const email = bodyEl.dataset.email || "";
    const key = `gmi_profile_${email.toLowerCase()}`;
    let stored = null;
    try {
      stored = localStorage.getItem(key);
    } catch (_err) {}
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
    } else if (!img.getAttribute("src")) {
      img.src = fallbackSrc;
    }
  }

  function initEmployeeProfileCard() {
    const card = document.querySelector("[data-dsbev1-profile-card]");
    const content = card?.querySelector("[data-dsbev1-profile-content]");
    const toggle = card?.querySelector("[data-dsbev1-profile-toggle]");
    if (!card || !content || !toggle) return;

    const setExpanded = (expanded) => {
      card.classList.toggle("is-expanded", expanded);
      card.classList.toggle("is-collapsed", !expanded);
      toggle.setAttribute("aria-expanded", String(expanded));
      toggle.setAttribute("aria-label", expanded ? "Ringkas profil kepegawaian" : "Tampilkan seluruh profil kepegawaian");
      toggle.title = expanded ? "Ringkas profil" : "Tampilkan seluruh profil";
    };

    setExpanded(false);
    toggle.addEventListener("click", () => setExpanded(toggle.getAttribute("aria-expanded") !== "true"));
  }

  function initEmployeeProfileDocuments() {
    const form = document.querySelector("[data-dsbev1-document-upload]");
    if (!form) return;

    const pickerToggle = form.querySelector("[data-dsbev1-document-type-toggle]");
    const pickerPanel = form.querySelector("[data-dsbev1-document-type-panel]");
    const search = form.querySelector("[data-dsbev1-document-type-search]");
    const options = Array.from(form.querySelectorAll("[data-dsbev1-document-option]"));
    const emptyOptions = form.querySelector("[data-dsbev1-document-type-empty]");
    const selectedType = form.querySelector("[data-dsbev1-document-type-value]");
    const selectedLabel = form.querySelector("[data-dsbev1-document-type-label]");
    const nameInput = form.querySelector("[data-dsbev1-document-name]");
    const nameHelp = form.querySelector("[data-dsbev1-document-name-help]");
    const fileInput = form.querySelector("[data-dsbev1-document-file]");
    const fileName = form.querySelector("[data-dsbev1-document-file-name]");
    const submit = form.querySelector("[data-dsbev1-document-submit]");
    const status = form.querySelector("[data-dsbev1-document-status]");
    const documentList = document.querySelector("[data-dsbev1-profile-document-list]");
    const documentCount = document.querySelector("[data-dsbev1-document-count]");
    let autoName = "";

    const closePicker = () => {
      if (!pickerPanel || !pickerToggle) return;
      pickerPanel.hidden = true;
      pickerToggle.setAttribute("aria-expanded", "false");
    };
    const setSelection = (option) => {
      const code = option?.dataset.code || "";
      const label = option?.dataset.label || "";
      selectedType.value = code;
      selectedLabel.textContent = label || "Pilih jenis dokumen";
      pickerToggle.dataset.selectedLabel = label;
      options.forEach((item) => item.setAttribute("aria-selected", String(item === option)));
      status.textContent = "";
      const isOther = code === "other";
      nameInput.required = isOther;
      nameInput.placeholder = isOther ? "Contoh: Kartu vaksin" : "Otomatis mengikuti jenis dokumen";
      nameHelp.textContent = isOther ? "Nama dokumen wajib diisi untuk Lain-lain." : "Untuk Lain-lain, tuliskan nama dokumennya.";
      if (autoName && nameInput.value === autoName) nameInput.value = "";
      autoName = isOther ? "" : label;
      if (!isOther && !nameInput.value) nameInput.value = label;
      closePicker();
      pickerToggle.focus();
    };
    const filterOptions = () => {
      const query = (search?.value || "").trim().toLocaleLowerCase("id");
      let visible = 0;
      options.forEach((option) => {
        const matches = `${option.dataset.label || ""} ${option.dataset.code || ""}`.toLocaleLowerCase("id").includes(query);
        option.hidden = !matches;
        if (matches) visible += 1;
      });
      if (emptyOptions) emptyOptions.hidden = visible > 0;
    };

    pickerToggle?.addEventListener("click", () => {
      const opening = pickerPanel.hidden;
      pickerPanel.hidden = !opening;
      pickerToggle.setAttribute("aria-expanded", String(opening));
      if (opening) {
        filterOptions();
        search?.focus();
      }
    });
    search?.addEventListener("input", filterOptions);
    options.forEach((option) => option.addEventListener("click", () => setSelection(option)));
    fileInput?.addEventListener("change", () => {
      fileName.textContent = fileInput.files?.[0]?.name || "Belum ada berkas dipilih.";
    });
    document.addEventListener("click", (event) => {
      if (!form.contains(event.target)) closePicker();
    });
    form.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && pickerPanel && !pickerPanel.hidden) {
        closePicker();
        pickerToggle.focus();
      }
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!selectedType.value) {
        status.textContent = "Pilih jenis dokumen terlebih dahulu.";
        status.dataset.tone = "error";
        pickerToggle.focus();
        return;
      }
      if (selectedType.value === "other" && !nameInput.value.trim()) {
        status.textContent = "Isi nama dokumen untuk pilihan Lain-lain.";
        status.dataset.tone = "error";
        nameInput.focus();
        return;
      }
      if (!fileInput.files?.length) {
        status.textContent = "Pilih berkas dokumen terlebih dahulu.";
        status.dataset.tone = "error";
        fileInput.focus();
        return;
      }

      const formData = new FormData(form);
      if (csrfToken && !formData.has("csrf_token")) formData.append("csrf_token", csrfToken);
      submit.disabled = true;
      status.dataset.tone = "info";
      status.textContent = "Mengunggah dokumen...";
      const result = await safeFetch(form.action, {
        method: "POST",
        headers: csrfToken ? { "X-CSRF-Token": csrfToken } : {},
        body: formData,
      });
      submit.disabled = false;
      if (!result.ok) {
        status.dataset.tone = "error";
        status.textContent = result.message || "Dokumen belum berhasil diunggah. Silakan coba lagi.";
        return;
      }

      const row = result.data?.data || {};
      const label = pickerToggle.dataset.selectedLabel || row.document_type || "Dokumen";
      const details = [
        label,
        "Belum diverifikasi",
        row.uploaded_at ? `Diunggah ${row.uploaded_at}` : "Baru diunggah",
        row.expiry_date ? `Berlaku sampai ${row.expiry_date}` : "",
      ].filter(Boolean).join(" · ");
      const record = document.createElement("article");
      record.className = "dsbev1-profile-detail-record";
      record.dataset.dsbev1DocumentRecord = "";
      const title = document.createElement("strong");
      title.textContent = row.document_name || label;
      const detail = document.createElement("span");
      detail.textContent = details;
      record.append(title, detail);
      documentList?.querySelector("[data-dsbev1-document-empty]")?.remove();
      documentList?.prepend(record);
      if (documentCount) documentCount.textContent = String((Number(documentCount.textContent) || 0) + 1);

      form.reset();
      selectedType.value = "";
      selectedLabel.textContent = "Pilih jenis dokumen";
      options.forEach((option) => option.setAttribute("aria-selected", "false"));
      delete pickerToggle.dataset.selectedLabel;
      nameInput.required = false;
      nameInput.placeholder = "Otomatis mengikuti jenis dokumen";
      nameHelp.textContent = "Untuk Lain-lain, tuliskan nama dokumennya.";
      fileName.textContent = "Belum ada berkas dipilih.";
      autoName = "";
      status.dataset.tone = "success";
      status.textContent = "Dokumen tersimpan di profil kepegawaian.";
    });
  }

  function installDialogLightDismiss() {
    if ("closedBy" in HTMLDialogElement.prototype) return;
    const isOutside = (e, dialog) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      let pressedOutside = false;
      dialog.addEventListener("pointerdown", (e) => {
        pressedOutside = isOutside(e, dialog);
      });
      dialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && isOutside(e, dialog)) dialog.close();
      });
    });
  }

  function showToast(type, message, opts = {}) {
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
        leaveToastTimer = window.setTimeout(() => target.classList.remove("show"), timeoutMs);
      }
      return;
    }
    if (toastTimer) window.clearTimeout(toastTimer);
    if (!opts.persist) {
      toastTimer = window.setTimeout(() => target.classList.remove("show"), timeoutMs);
    }
  }

  async function safeFetch(url, options = {}) {
    let res = null;
    try {
      res = await fetch(url, options);
    } catch (_err) {
      return { ok: false, data: null, message: "Koneksi bermasalah. Coba lagi.", networkError: true };
    }
    let data = null;
    try {
      data = await res.json();
    } catch (_err) {
      data = null;
    }
    const ok = res.ok && data?.ok !== false;
    const message = data?.message || (ok ? "Berhasil." : "Permintaan gagal.");
    return { ok, data, message, status: res.status, networkError: false };
  }

  function appendCsrf(formData) {
    if (!formData || !csrfToken) return;
    formData.append("csrf_token", csrfToken);
  }

  function toIsoDate(value) {
    const raw = (value || "").trim();
    if (!raw) return "";
    const slashMatch = raw.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    if (slashMatch) return `${slashMatch[3]}-${slashMatch[2]}-${slashMatch[1]}`;
    const dashMatch = raw.match(/^(\d{2})-(\d{2})-(\d{4})$/);
    if (dashMatch) return `${dashMatch[3]}-${dashMatch[2]}-${dashMatch[1]}`;
    return raw;
  }

  function parseIsoDate(value) {
    const iso = toIsoDate(value);
    if (!iso) return null;
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return null;
    return { iso, date };
  }

  function setTabBadge(key, count) {
    if (!key) return;
    const badge = getTabBadgeEl(key);
    if (!badge) return;
    const normalized = Math.max(0, Number(count) || 0);
    badge.hidden = normalized <= 0;
    badge.textContent = normalized > 99 ? "99+" : normalized > 0 ? String(normalized) : "";
    const btn = badge.closest(".nav-btn");
    if (btn) {
      if (normalized > 0) {
        btn.setAttribute("data-badge-count", String(normalized));
        btn.setAttribute("aria-description", `${normalized} pembaruan belum selesai`);
      } else {
        btn.removeAttribute("data-badge-count");
        btn.removeAttribute("aria-description");
      }
    }
  }

  function syncTabOrb(options = {}) {
    if (!tabbarEl || !tabOrbEl) return;
    const activeBtn = tabbarEl.querySelector(`.nav-btn[data-tab="${swipeIndex}"]:not([hidden])`)
      || tabbarEl.querySelector(".nav-btn.active:not([hidden])");
    if (!activeBtn || activeBtn.offsetWidth <= 0) {
      tabOrbEl.dataset.ready = "false";
      return;
    }
    const iconEl = activeBtn.querySelector(".nav-icon") || activeBtn;
    const styles = getComputedStyle(tabbarEl);
    const maxOrbSize = parseFloat(styles.getPropertyValue("--app-tabbar-orb-max-size")) || 54;
    const orbLift = parseFloat(styles.getPropertyValue("--app-tabbar-orb-lift"));
    const liftY = Number.isFinite(orbLift) ? orbLift : -5;
    const orbSize = Math.min(maxOrbSize, Math.max(44, Math.round(activeBtn.offsetWidth - 2)));
    const nextX = Math.round((activeBtn.offsetLeft + (activeBtn.offsetWidth - orbSize) / 2) * 10) / 10;
    const nextY = Math.round((activeBtn.offsetTop + iconEl.offsetTop + (iconEl.offsetHeight - orbSize) / 2 + liftY) * 10) / 10;

    tabOrbEl.style.setProperty("--dsb-orb-size", `${orbSize}px`);
    const prev = orbPos;
    orbPos = { x: nextX, y: nextY };
    const settledTransform = `translate3d(${nextX}px, ${nextY}px, 0)`;

    const reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const shouldAnimate = Boolean(options.animate && prev && !reducedMotion && typeof tabOrbEl.animate === "function");
    if (orbAnim) {
      try {
        orbAnim.cancel();
      } catch (_err) {}
      orbAnim = null;
    }

    tabOrbEl.dataset.ready = "true";
    tabOrbEl.style.transform = settledTransform;

    if (shouldAnimate && (Math.abs(nextX - prev.x) > 1 || Math.abs(nextY - prev.y) > 1)) {
      const dx = nextX - prev.x;
      const midX = (prev.x + nextX) / 2;
      const stretchX = Math.min(1.52, 1.18 + Math.abs(dx) / 220);
      const squishY = Math.round((1 / Math.sqrt(stretchX)) * 100) / 100;
      const overshootX = nextX + Math.sign(dx) * 3;
      orbAnim = tabOrbEl.animate(
        [
          { transform: `translate3d(${prev.x}px, ${prev.y}px, 0) scale(1, 1)` },
          { transform: `translate3d(${midX}px, ${nextY + 2}px, 0) scale(${stretchX}, ${squishY})`, offset: 0.42 },
          { transform: `translate3d(${overshootX}px, ${nextY - 2}px, 0) scale(0.92, 1.09)`, offset: 0.74 },
          { transform: settledTransform },
        ],
        { duration: 420, easing: "cubic-bezier(0.22, 1, 0.36, 1)", fill: "none" }
      );
      orbAnim.onfinish = () => { orbAnim = null; };
      orbAnim.oncancel = () => { orbAnim = null; };
    }
  }

  // ── Mobile Tab Switching ───────────────────────────────────────────────────
  function go(index, options = {}) {
    const allPanes = Array.from(document.querySelectorAll(".app-view[data-pane]"));
    const enabledPanes = allPanes.filter((pane) => !pane.hasAttribute("hidden"));
    if (!enabledPanes.length) return;
    const previousIndex = swipeIndex;
    const requested = enabledPanes.find((pane) => Number(pane.dataset.pane) === Number(index));
    const activePane = requested || enabledPanes[0];
    swipeIndex = Number(activePane.dataset.pane || 0);
    if (options.userInitiated) userSelectedTab = true;

    allPanes.forEach((pane) => {
      const isActive = pane === activePane;
      pane.classList.toggle("is-active", isActive);
      pane.inert = !isActive;
    });

    getNavButtons().forEach((btn) => {
      const tab = parseInt(btn.dataset.tab || "", 10);
      if (Number.isNaN(tab)) return;
      const isActive = tab === swipeIndex;
      btn.classList.toggle("active", isActive);
      if (isActive) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });

    if (tabbarEl) tabbarEl.setAttribute("data-dsbev1-active-tab", String(swipeIndex));
    bodyEl.setAttribute("data-dsbev1-active-tab", String(swipeIndex));
    syncTabOrb({ animate: Boolean(options.animate ?? (previousIndex !== swipeIndex)) });

    if (previousIndex !== swipeIndex) {
      if (typeof selectHomePanel === "function" && !options.preserveHomePanel) {
        selectHomePanel("schedule", { scrollToCard: false });
      }
    }

    if (swipeIndex !== 1) {
      window.DSBEV1RequestToggle?.close?.();
      if (leaveDetailModal?.open) leaveDetailModal.close();
    }

    if (!options.preserveScroll) {
      const prefersReducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
      const behavior = options.userInitiated && previousIndex === swipeIndex && !prefersReducedMotion ? "smooth" : "auto";
      window.scrollTo({ top: 0, left: 0, behavior });
    }

    window.dispatchEvent(new CustomEvent("dsbev1:view-changed", { detail: { pane: swipeIndex } }));
  }

  tabbarEl?.addEventListener("click", (event) => {
    const btn = event.target.closest(".nav-btn[data-tab]");
    if (!btn || !tabbarEl.contains(btn)) return;
    if (btn.disabled || btn.hidden || btn.getAttribute("aria-disabled") === "true") return;
    const tabIndex = parseInt(btn.dataset.tab || "", 10);
    if (Number.isNaN(tabIndex)) return;
    go(tabIndex, { userInitiated: true });
  });

  if (typeof ResizeObserver !== "undefined" && tabbarEl) {
    const orbResizeObserver = new ResizeObserver(() => {
      if (orbResizeFrame) window.cancelAnimationFrame(orbResizeFrame);
      orbResizeFrame = window.requestAnimationFrame(() => syncTabOrb({ animate: false }));
    });
    orbResizeObserver.observe(tabbarEl);
  }
  window.addEventListener("resize", () => syncTabOrb({ animate: false }), { passive: true });
  syncTabOrb({ animate: false });

  function setLegacyCapabilities(capabilities) {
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
        document.querySelector(`.app-view[data-pane="${paneId}"]`)?.toggleAttribute("hidden", !enabled);
        document.querySelector(`#floatingNav .nav-btn[data-tab="${paneId}"]`)?.toggleAttribute("hidden", !enabled);
      });
    });

    const communicationEnabled =
      hasLegacyCapability("chat") || hasLegacyCapability("announcement") || hasLegacyCapability("incident");
    document.querySelector('.app-view[data-pane="4"]')?.toggleAttribute("hidden", !communicationEnabled);
    document.querySelector('#floatingNav .nav-btn[data-tab="4"]')?.toggleAttribute("hidden", !communicationEnabled);

    document.querySelectorAll("[data-legacy-feature]").forEach((node) => {
      node.toggleAttribute("hidden", !hasLegacyCapability(node.dataset.legacyFeature));
    });

    go(swipeIndex, { preserveScroll: true });
    if (focusedElement?.closest("[hidden]")) {
      document.querySelector(`#floatingNav .nav-btn[data-tab="${swipeIndex}"]`)?.focus();
    }
    window.dispatchEvent(new CustomEvent("dsbev1:capabilities-updated", { detail: legacyCapabilities }));
  }

  // ── Work Context & Attendance Readiness ────────────────────────────────────
  function legacyContextReady(readiness) {
    const requires = readiness?.requires || {};
    return (
      (!requires.task_context || Boolean(legacyTaskContext?.value.trim() || legacyGeneralContext?.value.trim())) &&
      (!requires.client_context || Boolean(legacyClientContext?.value.trim()))
    );
  }

  function renderLegacyWorkContext(readiness) {
    if (!legacyWorkContext) return;
    const requires = readiness?.requires || {};
    const summary = readiness?.work_plan_summary || {};
    const mode = summary.work_mode || readiness?.work_plan?.work_mode || "ONSITE";
    legacyWorkContext.hidden = !(requires.task_context || requires.client_context || mode !== "ONSITE");
    const modeLabelEl = document.getElementById("legacyWorkModeLabel");
    if (modeLabelEl) modeLabelEl.textContent = `Konteks kerja · ${summary.work_mode_label || mode}`;
    const taskField = document.getElementById("legacyTaskContextField");
    const clientField = document.getElementById("legacyClientContextField");
    if (taskField) taskField.hidden = !requires.task_context;
    if (clientField) clientField.hidden = !requires.client_context;
    if (legacyTaskContext) legacyTaskContext.required = Boolean(requires.task_context);
    if (legacyClientContext) legacyClientContext.required = Boolean(requires.client_context);
  }

  function appendLegacyWorkContext(formData, readiness) {
    if (!legacyContextReady(readiness)) {
      const requires = readiness?.requires || {};
      const missingClient = requires.client_context && !legacyClientContext?.value.trim();
      (missingClient ? legacyClientContext : legacyTaskContext)?.focus();
      return false;
    }
    if (legacyWorkContext?.hidden) return true;
    if (!legacyTaskContext?.closest("[hidden]") && legacyTaskContext?.value.trim()) {
      formData.append("mobile_task_context", legacyTaskContext.value.trim());
    }
    if (!legacyClientContext?.closest("[hidden]") && legacyClientContext?.value.trim()) {
      formData.append("client_visit_context", legacyClientContext.value.trim());
    }
    if (legacyGeneralContext?.value.trim()) {
      formData.append("work_context", legacyGeneralContext.value.trim());
    }
    formData.append("work_context_enforced", "1");
    return true;
  }

  [legacyTaskContext, legacyClientContext, legacyGeneralContext].forEach((input) => {
    input?.addEventListener("input", updatePresenceReadiness);
  });

  function updatePresenceReadiness() {
    const activeAction = legacyAttendanceState?.active_action || "checkin";
    const readiness = legacyAttendanceState?.readiness?.[activeAction] || null;
    const requirements = readiness?.requires || {};
    // The duty-profile preview is intentionally hidden before check-in; it must
    // not be used as proof that a newly captured attendance selfie is missing.
    const hasSelfie = Boolean(selfieFile?.files?.length);
    const hasQr = Boolean(qrData?.value?.trim());
    const contextReady = legacyContextReady(readiness);
    const localEvidenceReady = Boolean(
      isOnline &&
        (!requirements.location || (locationActive && hasLocation)) &&
        (!requirements.selfie || hasSelfie) &&
        (!requirements.qr || hasQr)
    );
    const serverReady = Boolean(attendanceStateAvailable && readiness?.ready);
    // The server readiness decision already resolves the canonical dated roster,
    // including Off/overnight and publication rules. Do not add a second gate
    // based on the display-only shift summary, which can lag or be incomplete.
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
    if (btnLocation) {
      btnLocation.classList.toggle("is-warning", Boolean(requirements.location) && !hasLocation);
    }

    const canCheckin = ready && activeAction === "checkin";
    const canCheckout = ready && activeAction === "checkout";

    const badgeReady = document.getElementById("badgeStatusReady");
    const badgeReadyLabel = document.getElementById("badgeStatusReadyLabel");
    const badgeNet = document.getElementById("badgeStatusNet");
    const badgeGps = document.getElementById("badgeStatusGps");
    const badgeMethod = document.getElementById("badgeStatusMethod");
    const badgeMethodLabel = document.getElementById("badgeStatusMethodLabel");
    const gpsOk = Boolean(locationActive && hasLocation);
    const activeMethod = (attMethod?.value || legacyAttendanceState?.selected_method || "gps_selfie").toLowerCase();
    if (badgeReady) {
      badgeReady.classList.toggle("is-ok", ready);
      badgeReady.classList.toggle("is-pending", !ready);
    }
    if (badgeReadyLabel) {
      badgeReadyLabel.textContent = ready ? "Siap" : "Belum siap";
    }
    if (badgeNet) {
      badgeNet.classList.toggle("is-ok", isOnline);
      badgeNet.classList.toggle("is-pending", !isOnline);
    }
    if (badgeGps) {
      badgeGps.classList.toggle("is-ok", gpsOk);
      badgeGps.classList.toggle("is-pending", !gpsOk);
    }
    if (badgeMethod) {
      badgeMethod.classList.remove("is-method-gps-selfie", "is-method-gps", "is-method-qr");
      if (activeMethod === "qr") {
        badgeMethod.classList.add("is-method-qr");
        if (badgeMethodLabel) badgeMethodLabel.textContent = "QR";
      } else if (activeMethod === "gps") {
        badgeMethod.classList.add("is-method-gps");
        if (badgeMethodLabel) badgeMethodLabel.textContent = "GPS";
      } else {
        badgeMethod.classList.add("is-method-gps-selfie");
        if (badgeMethodLabel) badgeMethodLabel.textContent = "GPS + Selfie";
      }
    }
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
      const reqs = decision?.requires || {};
      const enabled = Boolean(
        attendanceStateAvailable &&
          legacyAttendanceState?.break?.enabled &&
          decision?.ready &&
          isOnline &&
          !attendanceSubmitting &&
          legacyContextReady(decision) &&
          (!reqs.location || (locationActive && hasLocation)) &&
          (!reqs.selfie || hasSelfie) &&
          (!reqs.qr || hasQr)
      );
      if (button) {
        button.disabled = !enabled;
        button.setAttribute("aria-disabled", String(!enabled));
      }
    });
  }

  function refreshLocationKpi() {
    if (kpiLocationValue) kpiLocationValue.textContent = locationActive ? "Aktif" : "Tidak aktif";
  }

  function refreshLocationCoords() {
    if (!kpiLocationCoords || !latEl || !lonEl) return;
    const lat = (latEl.value || "").trim();
    const lon = (lonEl.value || "").trim();
    kpiLocationCoords.textContent = lat && lon ? `${lat}, ${lon}` : "Belum ada koordinat.";
  }

  function setLocationStatus(active) {
    locationActive = active;
    updatePresenceReadiness();
    refreshLocationKpi();
  }

  function refreshNetworkBadge() {
    const statusText = isOnline ? "Online" : "Offline";
    if (netStatusBadge) {
      netStatusBadge.classList.toggle("online", isOnline);
      netStatusBadge.classList.toggle("offline", !isOnline);
      netStatusBadge.setAttribute("aria-label", `${statusText} jaringan`);
      netStatusBadge.dataset.status = statusText.toLowerCase();
      if (netStatusLabel) netStatusLabel.textContent = statusText;
    }
    const badgeNet = document.getElementById("badgeStatusNet");
    if (badgeNet) {
      badgeNet.classList.toggle("is-ok", isOnline);
      badgeNet.classList.toggle("is-pending", !isOnline);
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

  function updateOnlineStatus() {
    isOnline = navigator.onLine;
    refreshNetworkBadge();
    updatePresenceReadiness();
  }

  function refreshMasukKpi() {
    const records = legacyAttendanceState?.records || [];
    const checkin = records.find((row) => row.action === "checkin");
    const checkout = records.find((row) => row.action === "checkout");
    if (kpiMasukValue) kpiMasukValue.textContent = (checkin?.time || "--:--").slice(0, 5);
    if (kpiMasukMeta) {
      const statusText = checkout ? "Pulang tercatat" : checkin ? "Masuk tercatat" : "Belum absen";
      kpiMasukMeta.textContent = `Status: ${statusText}`;
    }
    const masukCard = document.querySelector('[data-card="masuk"]');
    if (masukCard) masukCard.classList.toggle("is-success", Boolean(checkin));
  }

  async function requestLocationPermission() {
    try {
      const status = await Geolocation.requestPermissions();
      return status.location === "granted";
    } catch (_err) {
      return false;
    }
  }

  async function checkLocationStatus() {
    try {
      const status = await Geolocation.checkPermissions();
      setLocationStatus(status.location === "granted");
    } catch (_err) {
      setLocationStatus(false);
    }
  }

  async function getLocation() {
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

  async function ensureLocation() {
    const lat = latEl?.value || "";
    const lon = lonEl?.value || "";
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
    if (latEl) latEl.value = nextLat;
    if (lonEl) lonEl.value = nextLon;
    lastAccuracy = String(pos.coords.accuracy || "");
    lastDeviceTime = new Date().toISOString();
    refreshLocationCoords();
    hasLocation = true;
    setLocationStatus(true);
    btnLocation?.classList.add("is-ready");
    updatePresenceReadiness();
    return { lat: nextLat, lon: nextLon, accuracy: lastAccuracy, deviceTime: lastDeviceTime };
  }

  btnLocation?.addEventListener("click", async () => {
    try {
      if (kpiLocationCoords) kpiLocationCoords.textContent = "Mengambil lokasi...";
      const pos = await getLocation();
      if (latEl) latEl.value = pos.coords.latitude.toFixed(6);
      if (lonEl) lonEl.value = pos.coords.longitude.toFixed(6);
      lastAccuracy = String(pos.coords.accuracy || "");
      lastDeviceTime = new Date().toISOString();
      hasLocation = true;
      refreshLocationCoords();
      btnLocation.classList.add("is-ready");
      updatePresenceReadiness();
    } catch (_err) {
      if (kpiLocationCoords) kpiLocationCoords.textContent = "Gagal ambil lokasi.";
      btnLocation.classList.remove("is-ready");
      hasLocation = Boolean(latEl?.value && lonEl?.value);
      updatePresenceReadiness();
    }
  });

  if (btnLocation) {
    window.addEventListener("load", () => {
      btnLocation.click();
    });
  }

  function hideSelfiePreview() {
    if (!selfiePreview) return;
    selfiePreview.src = "";
    selfiePreview.style.display = "none";
  }

  function resetSelfieSelection() {
    if (selfieFile) selfieFile.value = "";
    selfiePick?.classList.remove("is-ready");
    hideSelfiePreview();
    const cardPrev = document.getElementById("selfieCardPreview");
    const emptyState = document.getElementById("selfieEmptyState");
    const cardBadge = document.getElementById("selfieCardStatusBadge");
    if (cardPrev) {
      cardPrev.hidden = true;
      cardPrev.removeAttribute("src");
    }
    if (emptyState) emptyState.hidden = false;
    if (cardBadge) {
      cardBadge.textContent = "Belum Diambil";
      cardBadge.classList.remove("success");
      cardBadge.classList.add("warning");
    }
    updatePresenceReadiness();
  }

  selfieFile?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (!file) {
      resetSelfieSelection();
      attendanceSelfieCapturedAt = "";
      return;
    }
    attendanceSelfieCapturedAt = new Date().toISOString();
    selfiePick?.classList.add("is-ready");
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = reader.result || "";
      if (selfiePreview) {
        const records = legacyAttendanceState?.records || [];
        const checkin = records.find((row) => row.action === "checkin");
        const checkout = records.find((row) => row.action === "checkout");
        const isOnDuty = Boolean(checkin && !checkout);
        if (isOnDuty) {
          selfiePreview.src = dataUrl;
          selfiePreview.style.display = "block";
        } else {
          selfiePreview.style.display = "none";
          selfiePreview.removeAttribute("src");
        }
      }
      const cardPrev = document.getElementById("selfieCardPreview");
      const emptyState = document.getElementById("selfieEmptyState");
      const cardBadge = document.getElementById("selfieCardStatusBadge");
      if (cardPrev) {
        cardPrev.src = dataUrl;
        cardPrev.hidden = false;
      }
      if (emptyState) emptyState.hidden = true;
      if (cardBadge) {
        cardBadge.textContent = "Siap";
        cardBadge.classList.remove("warning");
        cardBadge.classList.add("success");
      }
      if (document.getElementById("selfieSaveGalleryToggle")?.checked && dataUrl) {
        saveSelfieToGallery(dataUrl);
      }
      updatePresenceReadiness();
    };
    reader.readAsDataURL(file);
  });

  selfiePreview?.addEventListener("click", () => {
    if (!selfieFile || selfiePreview.style.display === "none") return;
    resetSelfieSelection();
    selfieFile.click();
  });

  function validateQrPayload(value) {
    const payload = (value || "").trim();
    if (!payload) return { ok: false, message: "QR code wajib di-scan." };
    if (payload.includes("|")) {
      const parts = payload.split("|");
      if (![4, 5, 6].includes(parts.length)) return { ok: false, message: "QR tidak valid." };
      if (parts[0].toUpperCase() !== "GMI") return { ok: false, message: "QR tidak dikenali." };
      if (!/^\d+$/.test(parts[1] || "")) return { ok: false, message: "QR tidak valid." };
      return { ok: true, message: "ok" };
    }
    if (payload.toUpperCase().startsWith("GMI-")) return { ok: true, message: "ok" };
    return { ok: false, message: "QR tidak dikenali." };
  }

  function stopScan() {
    qrActive = false;
    qrLastValue = "";
    if (qrStream) {
      qrStream.getTracks().forEach((t) => t.stop());
      qrStream = null;
    }
  }

  async function scanLoop() {
    if (!qrActive || !qrDetector || !qrVideo) return;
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
          if (qrStatus) qrStatus.textContent = validation.message;
          requestAnimationFrame(scanLoop);
          return;
        }
        if (qrData) qrData.value = rawValue;
        if (qrStatus) qrStatus.textContent = "QR terdeteksi.";
        stopScan();
        updatePresenceReadiness();
        return;
      }
    } catch (_err) {
      if (qrStatus) qrStatus.textContent = "Gagal scan QR.";
    }
    requestAnimationFrame(scanLoop);
  }

  async function startScan() {
    if (!navigator.mediaDevices?.getUserMedia) {
      if (qrStatus) qrStatus.textContent = "Kamera tidak tersedia.";
      return;
    }
    if (!("BarcodeDetector" in window)) {
      if (qrStatus) qrStatus.textContent = "Browser tidak mendukung scan QR.";
      return;
    }
    try {
      qrDetector = new BarcodeDetector({ formats: ["qr_code", "code_128", "code_39"] });
      if (qrStatus) qrStatus.textContent = "Memulai kamera...";
      qrStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      if (qrVideo) {
        qrVideo.srcObject = qrStream;
        qrVideo.style.display = "block";
        await qrVideo.play();
      }
      qrActive = true;
      scanLoop();
    } catch (_err) {
      if (qrStatus) qrStatus.textContent = "Gagal akses kamera.";
      stopScan();
    }
  }

  btnScan?.addEventListener("click", () => {
    if (qrActive) {
      stopScan();
      if (qrStatus) qrStatus.textContent = "Scan dihentikan.";
      return;
    }
    startScan();
  });

  qrData?.addEventListener("input", updatePresenceReadiness);

  function getMethodLabel(value) {
    return methodLabelMap[value] || (value ? value.replace(/_/g, " ").toUpperCase() : methodLabelMap.gps_selfie);
  }

  function setMethod(value, options = {}) {
    if (!attMethod) return;
    attMethod.value = value;
    const label = getMethodLabel(value);
    modeChips.forEach((chip) => {
      const isActive = chip.dataset.mode === value;
      chip.classList.toggle("active", isActive);
      chip.setAttribute("aria-pressed", isActive ? "true" : "false");
    });
    const chipsContainer = document.getElementById("attendanceModeChips");
    if (chipsContainer) chipsContainer.dataset.activeMode = value;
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
    if (options.refresh !== false) updatePresenceReadiness();
  }

  function getEnabledAttendanceModes() {
    const activeReadiness = legacyAttendanceState?.readiness?.[legacyAttendanceState?.active_action] || {};
    return Array.isArray(activeReadiness.allowed_methods) ? activeReadiness.allowed_methods : [];
  }

  function applyAttendanceModes() {
    if (!attMethod) return;
    const enabled = getEnabledAttendanceModes();
    if (!enabled.length) return;
    const current = attMethod.value || enabled[0];
    setMethod(enabled.includes(current) ? current : enabled[0], { refresh: false });
  }

  function initMethodChips() {
    if (!attMethod || !modeChips.length) return;
    setMethod(attMethod.value || "gps_selfie", { refresh: false });
    modeChips.forEach((chip) => {
      chip.setAttribute("disabled", "true");
      chip.setAttribute("aria-disabled", "true");
    });
    attMethod.disabled = true;
  }

  function formatDateDisplay(value) {
    if (!value) return "-";
    const parts = value.split("-");
    return parts.length === 3 ? `${parts[2]}/${parts[1]}` : value;
  }

  function createMethodBadge(method) {
    const methodName = (method || "N/A").toUpperCase().replace(/_/g, " + ");
    let badgeClass = "secondary";
    if (method === "gps_selfie") badgeClass = "primary";
    else if (method === "qr") badgeClass = "success";
    else if (method === "gps") badgeClass = "info";
    else if (method === "manual") badgeClass = "warning";
    return `<span class="badge ${badgeClass}">${methodName}</span>`;
  }

  function renderDailyReport(records) {
    if (!dailyReportRows) return;
    dailyReportRows.innerHTML = "";
    if (!records.length) {
      const rowEl = document.createElement("div");
      rowEl.className = "daily-report-row empty";
      rowEl.innerHTML = `<div class="muted">Belum ada</div>`;
      dailyReportRows.appendChild(rowEl);
      return;
    }
    records.forEach((row) => {
      const rowEl = document.createElement("div");
      rowEl.className = "daily-report-row";
      const statusLabel =
        { checkin: "Hadir", checkout: "Pulang", break_start: "Break In", break_end: "Break Out" }[row.action] || "Presensi";
      const timeText = row.time ? row.time.slice(0, 5) : "-";
      rowEl.innerHTML = `
        <div>${formatDateDisplay(row.date)}<div class="muted">${timeText}</div></div>
        <div>${statusLabel}</div>
        <div>${createMethodBadge(row.method)}</div>
      `;
      dailyReportRows.appendChild(rowEl);
    });
  }

  function renderLegacyAttendanceState(state) {
    legacyAttendanceState = state || null;
    const confirmedBreak = state?.break?.latest_break_action;
    if (confirmedBreak) delete attendanceAttemptKeys[confirmedBreak];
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

    renderLegacyWorkContext(state?.readiness?.[state?.active_action]);

    const planDetails = document.getElementById("legacyWorkPlanDetails");
    const plan = state?.readiness?.[state?.active_action]?.work_plan_summary || {};
    const profileDutyBadge = document.getElementById("profileDutyBadge");
    const profileDutyLabel = document.getElementById("profileDutyLabel");
    const presenceShiftRangeEl = document.getElementById("presenceShiftRange");
    const shiftText = plan.is_off_day
      ? "Hari libur"
      : `${plan.shift_name || "Belum ada shift"}${plan.time_label && plan.time_label !== "-" ? ` (${plan.time_label})` : ""}`;
    if (presenceShiftRangeEl) presenceShiftRangeEl.textContent = shiftText;
    const isOnDuty = Boolean(checkin && !checkout);
    const dutyText = isOnDuty ? "onduty" : "offduty";
    if (profileDutyBadge) {
      profileDutyBadge.classList.toggle("is-onduty", isOnDuty);
      profileDutyBadge.classList.toggle("is-offduty", !isOnDuty);
      profileDutyBadge.dataset.duty = dutyText;
      profileDutyBadge.setAttribute("aria-label", `Status tugas: ${dutyText}`);
    }
    if (profileDutyLabel) profileDutyLabel.textContent = dutyText;

    const kpiSelfieLabel = document.getElementById("kpiSelfieDutyLabel");
    if (kpiSelfieLabel) kpiSelfieLabel.textContent = dutyText;
    if (selfiePreview) {
      if (isOnDuty) {
        const checkinSelfieUrl = checkin?.selfie_url || "";
        if (checkinSelfieUrl) {
          selfiePreview.src = checkinSelfieUrl;
          selfiePreview.style.display = "block";
        } else if (selfiePreview.getAttribute("src")) {
          selfiePreview.style.display = "block";
        }
      } else {
        selfiePreview.style.display = "none";
        selfiePreview.removeAttribute("src");
      }
    }

    const pillTitle = document.getElementById("presencePillTitle");
    const recordedTime = document.getElementById("presenceRecordedTime");
    const swipeTrack = document.getElementById("presenceSwipeTrack");
    const swipeLabel = document.getElementById("presenceSwipeLabel");
    const activeAction = state?.active_action || "checkin";
    if (pillTitle) pillTitle.textContent = activeAction === "checkout" ? "Check out" : "Check in";
    if (recordedTime) {
      recordedTime.textContent = checkout?.time ? `Pulang ${checkout.time}` : checkin?.time ? `Masuk ${checkin.time}` : "Belum presensi";
    }
    if (swipeTrack) swipeTrack.dataset.action = activeAction;
    if (swipeLabel) swipeLabel.textContent = activeAction === "checkout" ? "Geser untuk Pulang »" : "Geser untuk Masuk »";
    if (planDetails) {
      const facts = [
        ["Tanggal", plan.date || "-"],
        ["Shift", plan.shift_name || "Belum ada shift"],
        ["Jam kerja", plan.time_label || "-"],
        ["Mode kerja", plan.work_mode_label || "-"],
        ["Sumber jadwal", plan.source_label || "-"],
        ["Lokasi", plan.requires_site_geofence ? `Radius ${plan.radius_label || "-"}` : plan.geofence_label || "-"],
        ["Status", plan.is_off_day ? "Hari libur" : plan.ready ? "Rencana kerja tersedia" : "Rencana kerja belum siap"],
      ];
      planDetails.replaceChildren(
        ...facts.flatMap(([label, value]) => {
          const term = document.createElement("dt");
          const detail = document.createElement("dd");
          term.textContent = label;
          detail.textContent = value;
          return [term, detail];
        })
      );
    }

    const breakControls = document.getElementById("legacyBreakControls");
    if (breakControls) breakControls.hidden = !state?.break?.enabled;
    const breakStatus = document.getElementById("legacyBreakStatus");
    if (breakStatus) {
      const action = state?.break?.break_open ? "break_end" : "break_start";
      const decision = state?.readiness?.[action];
      breakStatus.textContent = decision?.ready
        ? state?.break?.break_open
          ? "Istirahat berlangsung. Pilih Break Out setelah selesai."
          : "Siap memulai istirahat."
        : decision?.blockers?.[0]?.message || "Status istirahat belum tersedia.";
    }

    renderDailyReport(records);
    refreshMasukKpi();
    updatePresenceReadiness();
  }

  async function refreshLegacyDashboardState(options = {}) {
    const sequence = ++attendanceStateRequestSequence;
    const selectedMethod = attMethod?.value || "";
    const params = new URLSearchParams();
    if (selectedMethod) params.set("method", selectedMethod);
    const result = await safeFetch(`/api/employee/legacy-state?${params.toString()}`);
    if (sequence !== attendanceStateRequestSequence) return false;
    if (!result.ok || !result.data?.data) {
      attendanceStateAvailable = false;
      updatePresenceReadiness();
      if (!options.silent) {
        showToast("error", result.message || "Status presensi belum dapat dimuat.", { target: attToast, persist: true });
      }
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
    applyEmployeeCapabilities(state.employee_capabilities, state.leave_types);
    renderLegacyAttendanceState(state);
    return true;
  }

  const LEAVE_CAPABILITY_FALLBACK_OPTIONS = [
    { value: "annual", label: "Cuti Tahunan", legacy_type: "izin", capabilityKey: "leave.annual" },
    { value: "sick", label: "Sakit", legacy_type: "sakit", capabilityKey: "leave.sick" },
    { value: "permission", label: "Izin", legacy_type: "izin", capabilityKey: "leave.permission" },
    { value: "special", label: "Cuti Khusus", legacy_type: "izin", capabilityKey: "leave.special" },
    { value: "unpaid", label: "Unpaid Leave", legacy_type: "izin", capabilityKey: "leave.unpaid" },
  ];
  const LEAVE_OPTION_TO_CAP_KEY = {
    annual: "leave.annual",
    annual_leave: "leave.annual",
    cuti: "leave.annual",
    cuti_tahunan: "leave.annual",
    sick: "leave.sick",
    sakit: "leave.sick",
    permission: "leave.permission",
    izin: "leave.permission",
    izin_terlambat: "leave.permission",
    izin_pulang_cepat: "leave.permission",
    izin_tidak_masuk: "leave.permission",
    special: "leave.special",
    special_leave: "leave.special",
    cuti_khusus: "leave.special",
    unpaid: "leave.unpaid",
    unpaid_leave: "leave.unpaid",
  };
  const LEAVE_OPTION_LABELS = {
    annual: { id: "Cuti Tahunan", en: "Annual Leave" },
    annual_leave: { id: "Cuti Tahunan", en: "Annual Leave" },
    cuti: { id: "Cuti Tahunan", en: "Annual Leave" },
    cuti_tahunan: { id: "Cuti Tahunan", en: "Annual Leave" },
    sick: { id: "Sakit", en: "Sick Leave" },
    sakit: { id: "Sakit", en: "Sick Leave" },
    permission: { id: "Izin", en: "Permission" },
    izin: { id: "Izin", en: "Permission" },
    special: { id: "Cuti Khusus", en: "Special Leave" },
    special_leave: { id: "Cuti Khusus", en: "Special Leave" },
    cuti_khusus: { id: "Cuti Khusus", en: "Special Leave" },
    unpaid: { id: "Cuti Tidak Dibayar", en: "Unpaid Leave" },
    unpaid_leave: { id: "Cuti Tidak Dibayar", en: "Unpaid Leave" },
  };
  let initialLeaveTypesSnapshot = Array.from(leaveType?.options || []).map((opt) => ({
    value: opt.value,
    label: opt.textContent || opt.value,
    legacy_type: opt.dataset?.legacyType || "izin",
  }));

  function currentUiLanguage() {
    try {
      return document.body?.dataset.lang || localStorage.getItem("gmi_language") || "en";
    } catch (_err) {
      return document.body?.dataset.lang || "en";
    }
  }

  function localizedLeaveLabel(option) {
    const value = String(option?.value || "").trim().toLowerCase();
    const language = currentUiLanguage() === "id" ? "id" : "en";
    const known = LEAVE_OPTION_LABELS[value];
    if (known) return known[language];
    const raw = String(option?.label || option?.textContent || option?.value || "").trim();
    const parts = raw.split(/\s*\/\s*/);
    if (parts.length > 1) return language === "id" ? parts.slice(1).join(" / ") : parts[0];
    return raw;
  }

  function localizeLeaveTypeOptions() {
    leaveType?.querySelectorAll("option").forEach((option) => {
      if (!option.dataset.dsbeSourceLabel) option.dataset.dsbeSourceLabel = option.textContent || option.value;
      option.textContent = localizedLeaveLabel({
        value: option.value,
        label: option.dataset.dsbeSourceLabel,
      });
    });
  }

  function syncLeaveTypeSelection(selectedValue) {
    if (!leaveType) return;
    if (selectedValue) leaveType.value = selectedValue;
    if (!leaveType.value && leaveType.options.length > 0) {
      leaveType.value = leaveType.options[0].value;
    }
  }

  function applyEmployeeCapabilities(capabilitiesMap, explicitLeaveTypes) {
    const capMap = capabilitiesMap && typeof capabilitiesMap === "object" ? capabilitiesMap : null;
    if (capMap && ("patrol.guard_tour" in capMap || "patrol.guard_tour_setup" in capMap)) {
      const nextLegacy = { ...legacyCapabilities };
      if ("patrol.guard_tour" in capMap) nextLegacy.guard_tour = Boolean(capMap["patrol.guard_tour"]?.enabled);
      if ("patrol.guard_tour_setup" in capMap) nextLegacy.guard_tour_setup = Boolean(capMap["patrol.guard_tour_setup"]?.enabled);
      if (nextLegacy.guard_tour !== legacyCapabilities.guard_tour || nextLegacy.guard_tour_setup !== legacyCapabilities.guard_tour_setup) {
        setLegacyCapabilities(nextLegacy);
      }
    }
    const leaveRequestEnabled = capMap && "leave.request" in capMap
      ? Boolean(capMap["leave.request"]?.enabled)
      : Boolean(legacyCapabilities?.leave ?? true);
    const bulkEnabled = capMap && "attendance.bulk_regularization" in capMap
      ? Boolean(capMap["attendance.bulk_regularization"]?.enabled)
      : Boolean(legacyCapabilities?.bulk_regularization ?? false);

    if (btnBulkAttendanceLink) {
      btnBulkAttendanceLink.hidden = !bulkEnabled;
    }

    let optionsToRender = Array.isArray(explicitLeaveTypes) ? explicitLeaveTypes : null;
    if (!optionsToRender && capMap) {
      if (!leaveRequestEnabled) {
        optionsToRender = [];
      } else {
        const baseList = initialLeaveTypesSnapshot.length
          ? initialLeaveTypesSnapshot
          : LEAVE_CAPABILITY_FALLBACK_OPTIONS;
        optionsToRender = baseList.filter((item) => {
          const capKey = item.capabilityKey || LEAVE_OPTION_TO_CAP_KEY[String(item.value || "").toLowerCase()];
          if (!capKey || !(capKey in capMap)) return true;
          return Boolean(capMap[capKey]?.enabled);
        });
      }
    }

    if (optionsToRender && leaveType) {
      const prevVal = leaveType.value;
      leaveType.innerHTML = "";
      optionsToRender.forEach((opt) => {
        const optionEl = document.createElement("option");
        optionEl.value = opt.value;
        optionEl.dataset.dsbeSourceLabel = opt.label || opt.value;
        optionEl.textContent = localizedLeaveLabel(opt);
        optionEl.dataset.legacyType = opt.legacy_type || "izin";
        leaveType.appendChild(optionEl);
      });
      if (prevVal && optionsToRender.some((o) => o.value === prevVal)) {
        syncLeaveTypeSelection(prevVal);
      } else {
        syncLeaveTypeSelection(optionsToRender[0]?.value || "");
      }
    }

    const effectiveCount = leaveType ? leaveType.options.length : 0;
    const canOpenLeave = leaveRequestEnabled && effectiveCount > 0;
    if (btnOpenLeaveSheet) btnOpenLeaveSheet.disabled = !canOpenLeave;
    if (leavePolicyNotice) leavePolicyNotice.hidden = canOpenLeave;
  }

  async function fetchEmployeeCapabilities() {
    const result = await safeFetch("/api/employee/capabilities");
    if (!result.ok || !result.data?.data) return null;
    const capMap = result.data.data.capabilities;
    applyEmployeeCapabilities(capMap);
    return capMap;
  }

  function attendanceIdempotencyKey(action) {
    if (!attendanceAttemptKeys[action]) {
      const unique = window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
      attendanceAttemptKeys[action] = `legacy-${action}-${unique}`;
    }
    return attendanceAttemptKeys[action];
  }

  async function fetchAttendanceProof(action, method, businessDate) {
    if (method === "qr") return "";
    const params = new URLSearchParams({ action, method });
    if (businessDate) params.set("date", businessDate);
    const result = await safeFetch(`/api/attendance/proof?${params.toString()}`);
    if (!result.ok) throw new Error(result.message || "Bukti presensi tidak tersedia.");
    return result.data?.data?.attendance_proof || result.data?.attendance_proof || "";
  }

  function buildAttendanceDeviceMeta() {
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

  async function captureLiveAttendanceSelfie() {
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
      return { blob, capturedAt, mode: "live_capture", filename: `attendance-selfie-${Date.now()}.jpg` };
    } catch (_err) {
      return null;
    } finally {
      if (stream) stream.getTracks().forEach((track) => track.stop());
    }
  }

  async function resolveAttendanceSelfiePayload() {
    const liveCapture = await captureLiveAttendanceSelfie();
    if (liveCapture) return liveCapture;
    const file = selfieFile?.files?.[0];
    if (!file) return null;
    return {
      blob: file,
      capturedAt: attendanceSelfieCapturedAt || new Date().toISOString(),
      mode: "file_input_capture_hint",
      filename: file.name || `attendance-selfie-${Date.now()}.jpg`,
    };
  }

  function setPresenceLoading(activeBtn, isLoading) {
    Object.values(attendanceButtons).forEach((btn) => {
      if (!btn) return;
      const label = btn.querySelector(".btn-label");
      if (label) {
        if (!btn.dataset.label) btn.dataset.label = label.textContent || "";
        label.textContent = isLoading && btn === activeBtn ? "Memproses..." : btn.dataset.label || label.textContent;
      }
      btn.disabled = isLoading;
      btn.classList.toggle("is-loading", isLoading && btn === activeBtn);
      btn.setAttribute("aria-busy", isLoading && btn === activeBtn ? "true" : "false");
    });
  }

  async function submitAttendance(url, action) {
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

    let locationData = null;
    let selfiePayload = null;
    if (method === "qr") {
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
      if (requirements.location) {
        try {
          locationData = await ensureLocation();
        } catch (_err) {
          showToast("error", "Lokasi GPS wajib diisi.", { target: attToast });
          return { ok: false };
        }
      }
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
      if (proof) formData.append("attendance_proof", proof);
    } catch (err) {
      showToast("error", err.message || "Bukti presensi tidak tersedia.", { target: attToast });
      return { ok: false };
    }

    if (method !== "qr" && locationData) {
      formData.append("lat", locationData.lat);
      formData.append("lng", locationData.lon);
      formData.append("accuracy", locationData.accuracy || "");
      formData.append("device_time", locationData.deviceTime || new Date().toISOString());
    }
    if (selfiePayload) {
      formData.append("selfie", selfiePayload.blob, selfiePayload.filename);
      formData.append("selfie_capture_mode", selfiePayload.mode);
      formData.append("selfie_captured_at", selfiePayload.capturedAt);
    }
    if (qrData?.value?.trim()) {
      formData.append("qr_data", qrData.value.trim());
    }

    return safeFetch(url, {
      method: "POST",
      headers: { "Idempotency-Key": attendanceIdempotencyKey(action) },
      body: formData,
    });
  }

  async function handleAttendance(action) {
    const url = attendanceEndpoints[action];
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
      const result = await submitAttendance(url, action);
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

  function updateReportField(field, value) {
    const el = reportFieldEls[field];
    if (!el) return;
    const numeric = Number.isFinite(value) ? value : Number(value);
    el.textContent = Number.isFinite(numeric) ? String(Math.max(0, numeric)) : "0";
  }

  async function loadMonthlySummary() {
    try {
      const result = await safeFetch("/api/attendance/summary");
      if (!result.ok) return;
      const data = result.data?.data || {};
      updateReportField("present", data.present ?? 0);
      updateReportField("late", data.late ?? 0);
      updateReportField("izin", data.izin ?? 0);
      updateReportField("sakit", data.sakit ?? 0);
      const meta = document.getElementById("attendanceSummaryMeta");
      if (meta) {
        const schedule = data.payroll_schedule === "MID_MONTH" ? "Tengah Bulan" : "Akhir Bulan";
        meta.textContent = `${data.period_start || "-"} - ${data.period_end || "-"} | ${schedule}`;
      }
    } catch (_err) {}
  }

  async function loadLeaveStory() {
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
      setTabBadge("leave", pendingCount);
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
        const statusClass =
          status === "approved" ? "badge-approved" : status === "rejected" ? "badge-rejected" : "badge-pending";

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
        if (rawType) typeBadge.dataset.leaveType = rawType;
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
    } catch (_err) {
      showToast("error", "Gagal memuat data", { target: leaveToast });
    }
  }

  async function transitionLeaveRequest(requestId, action, button) {
    if (!requestId || leaveActionInFlight.has(requestId)) return;
    leaveActionInFlight.add(requestId);
    if (button) button.disabled = true;
    try {
      const result = await safeFetch(`/api/leave/requests/${requestId}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({}),
      });
      showToast(result.ok ? "success" : "error", result.message || "Pengajuan izin belum dapat diperbarui.", {
        target: leaveToast,
      });
      if (result.ok) await loadLeaveStory();
    } finally {
      leaveActionInFlight.delete(requestId);
      if (button) button.disabled = false;
    }
  }

  function openLeaveSheet(type) {
    if (!leaveSheet || !leaveType) return;
    const chosen = type || leaveType.value || leaveType.options[0]?.value || "";
    if (!chosen) {
      showToast("error", "Tidak ada fasilitas izin yang aktif sesuai Employee Capability.", { target: leaveToast });
      return;
    }
    syncLeaveTypeSelection(chosen);
    if (!leaveType.value) return;
    if (leaveSheetToast) leaveSheetToast.classList.remove("show");
    leaveSheet.hidden = false;
    leaveSheet.setAttribute("aria-hidden", "false");
  }

  function closeLeaveSheet() {
    if (!leaveSheet) return;
    if (window.DSBEV1RequestToggle?.close) {
      window.DSBEV1RequestToggle.close();
      return;
    }
    leaveSheet.hidden = true;
    leaveSheet.setAttribute("aria-hidden", "true");
  }

  function openLeaveDetail(item) {
    if (!leaveDetailModal) return;
    if (leaveDetailType) {
      const rawType = item.dataset.typeRaw || "";
      leaveDetailType.textContent = rawType === "izin" ? "Izin" : item.dataset.type || "-";
      if (rawType) leaveDetailType.dataset.leaveType = rawType;
      else delete leaveDetailType.dataset.leaveType;
    }
    if (leaveDetailRange) leaveDetailRange.textContent = item.dataset.range || "-";
    if (leaveDetailReason) leaveDetailReason.textContent = item.dataset.reason || "-";
    if (leaveDetailNote) leaveDetailNote.textContent = item.dataset.note || "-";
    if (!leaveDetailModal.open) leaveDetailModal.showModal();
  }

  async function submitLegacyLeave(requestAction) {
    if (btnLeave?.disabled || btnLeaveDraft?.disabled || !leaveType?.value) return;
    const activeToastTarget = leaveSheet && !leaveSheet.hidden && leaveSheetToast ? leaveSheetToast : leaveToast;
    if (!leaveFrom?.value || !leaveTo?.value) {
      showToast("error", "Tanggal mulai dan akhir wajib diisi.", { target: activeToastTarget });
      return;
    }
    const parsedFrom = parseIsoDate(leaveFrom.value);
    const parsedTo = parseIsoDate(leaveTo.value);
    if (!parsedFrom || !parsedTo) {
      showToast("error", "Tanggal tidak valid.", { target: activeToastTarget });
      return;
    }
    if (parsedTo.date < parsedFrom.date) {
      showToast("error", "Tanggal akhir harus setelah tanggal mulai.", { target: activeToastTarget });
      return;
    }
    if ((leaveReason?.value || "").trim().length < 5) {
      showToast("error", "Alasan minimal 5 karakter.", { target: activeToastTarget });
      return;
    }
    const file = leaveAttachment?.files?.[0];
    if (file) {
      if (file.size > 2 * 1024 * 1024) {
        showToast("error", "Lampiran maksimal 2MB.", { target: activeToastTarget });
        return;
      }
      if (!file.type.startsWith("image/") && file.type !== "application/pdf") {
        showToast("error", "Lampiran harus gambar atau PDF.", { target: activeToastTarget });
        return;
      }
    }
    const formData = new FormData();
    appendCsrf(formData);
    formData.append("type", leaveType.selectedOptions[0]?.dataset?.legacyType || "izin");
    formData.append("permission_type", leaveType.value);
    formData.append("request_action", requestAction);
    formData.append("date_from", parsedFrom.iso);
    formData.append("date_to", parsedTo.iso);
    formData.append("reason", leaveReason.value.trim());
    if (file) formData.append("attachment", file);

    if (btnLeave) btnLeave.disabled = true;
    if (btnLeaveDraft) btnLeaveDraft.disabled = true;
    const activeButton = requestAction === "draft" ? btnLeaveDraft : btnLeave;
    const idleLabel = activeButton?.textContent || "";
    if (activeButton) activeButton.textContent = requestAction === "draft" ? "Menyimpan..." : "Mengirim...";
    try {
      const result = await safeFetch("/api/leave/request", { method: "POST", body: formData });
      if (result.ok) {
        if (leaveReason) leaveReason.value = "";
        if (leaveAttachment) leaveAttachment.value = "";
        closeLeaveSheet();
        showToast("success", result.message || "Pengajuan izin dikirim.", { target: leaveToast });
        await loadLeaveStory();
      } else {
        showToast("error", result.message || "Pengajuan gagal.", { target: activeToastTarget });
      }
    } catch (_err) {
      showToast("error", "Pengajuan belum terkonfirmasi. Periksa riwayat sebelum mencoba lagi.", { target: activeToastTarget });
    } finally {
      if (btnLeave) btnLeave.disabled = false;
      if (btnLeaveDraft) btnLeaveDraft.disabled = false;
      if (activeButton) activeButton.textContent = idleLabel;
    }
  }

  btnLeave?.addEventListener("click", () => submitLegacyLeave("submit"));
  btnLeaveDraft?.addEventListener("click", () => submitLegacyLeave("draft"));

  btnLeaveRefresh?.addEventListener("click", loadLeaveStory);
  leaveType?.addEventListener("change", () => {
    syncLeaveTypeSelection(leaveType.value);
  });
  leaveSheetClose?.addEventListener("click", closeLeaveSheet);
  leaveDetailClose?.addEventListener("click", () => {
    if (leaveDetailModal?.open) leaveDetailModal.close();
  });
  localizeLeaveTypeOptions();
  window.addEventListener("gmi:language-applied", () => {
    localizeLeaveTypeOptions();
    syncLeaveTypeSelection(leaveType?.value || "");
  });
  leaveStory?.addEventListener("click", (e) => {
    const target = e.target.closest(".story-item");
    if (target) openLeaveDetail(target);
  });

  const btnProfileNotif = document.getElementById("btnProfileNotif");
  const profileNotifBadge = document.getElementById("profileNotifBadge");
  const notifSheet = document.getElementById("notifSheet");
  const btnNotifClose = document.getElementById("btnNotifClose");
  const notifSheetList = document.getElementById("notifSheetList");
  let notifCommState = { chatUnread: 0, announcementUnread: 0 };

  function renderProfileNotifications() {
    const danruEnabled = btnProfileNotif?.dataset?.danruEnabled === "1";
    const danruPending = Math.max(0, Number(btnProfileNotif?.dataset?.danruPending || 0));
    const total = notifCommState.chatUnread + notifCommState.announcementUnread + (danruEnabled ? danruPending : 0);

    if (profileNotifBadge) {
      profileNotifBadge.hidden = total <= 0;
      profileNotifBadge.textContent = total > 99 ? "99+" : total > 0 ? String(total) : "0";
    }
    if (!notifSheetList) return;
    const items = [];
    if (danruEnabled && danruPending > 0) {
      items.push(`<button type="button" class="story-item" data-notif-tab="1"><strong>Approval Tukar Jaga</strong><div class="meta">${danruPending} permohonan menunggu persetujuan</div></button>`);
    }
    if (notifCommState.announcementUnread > 0) {
      items.push(`<button type="button" class="story-item" data-notif-tab="4"><strong>Pengumuman</strong><div class="meta">${notifCommState.announcementUnread} pengumuman belum dibaca</div></button>`);
    }
    if (notifCommState.chatUnread > 0) {
      items.push(`<button type="button" class="story-item" data-notif-tab="4"><strong>Japri / Chat</strong><div class="meta">${notifCommState.chatUnread} pesan belum dibaca</div></button>`);
    }
    notifSheetList.innerHTML = items.length ? items.join("") : '<div class="muted">Tidak ada notifikasi baru.</div>';
    notifSheetList.querySelectorAll("[data-notif-tab]").forEach((el) => {
      el.addEventListener("click", () => {
        if (notifSheet?.open) notifSheet.close();
        go(Number(el.dataset.notifTab || 4), { userInitiated: true });
      });
    });
  }
  window.addEventListener("dsbev1:notifications-refresh", renderProfileNotifications);

  btnProfileNotif?.addEventListener("click", () => {
    go(0);
    selectHomePanel("info", { scrollToCard: true });
  });
  btnNotifClose?.addEventListener("click", () => {
    if (notifSheet?.open) notifSheet.close();
  });

  const profilePhotoEl = document.getElementById("profilePhoto");
  const profilePhotoSheet = document.getElementById("profilePhotoSheet");
  const btnProfilePhotoClose = document.getElementById("btnProfilePhotoClose");
  const btnProfilePhotoCamera = document.getElementById("btnProfilePhotoCamera");
  const btnProfilePhotoFile = document.getElementById("btnProfilePhotoFile");
  const profilePhotoCameraInput = document.getElementById("profilePhotoCameraInput");
  const profilePhotoFileInput = document.getElementById("profilePhotoFileInput");

  const openProfilePhotoSheet = () => {
    if (profilePhotoSheet && !profilePhotoSheet.open) profilePhotoSheet.showModal();
  };
  profilePhotoEl?.addEventListener("click", openProfilePhotoSheet);
  profilePhotoEl?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openProfilePhotoSheet();
    }
  });
  btnProfilePhotoClose?.addEventListener("click", () => {
    if (profilePhotoSheet?.open) profilePhotoSheet.close();
  });

  const homePanelButtons = Array.from(document.querySelectorAll("[data-home-panel]"));
  const homePanelCards = Array.from(document.querySelectorAll("[data-home-panel-card]"));
  const homeQuickActions = document.getElementById("homeQuickActions");
  const presenceScrollAnchor = document.querySelector("[data-presence-scroll-anchor]");
  const homeQuickActionPanels = new Set(["presence", "info", "report"]);
  const selfieLiveVideo = document.getElementById("selfieLiveVideo");
  const btnSelfieCamera = document.getElementById("btnSelfieCamera");
  const btnSelfieSnap = document.getElementById("btnSelfieSnap");
  let selfieStream = null;

  function stopSelfieCamera() {
    if (selfieStream) {
      selfieStream.getTracks().forEach((t) => t.stop());
      selfieStream = null;
    }
    if (selfieLiveVideo) {
      selfieLiveVideo.srcObject = null;
      selfieLiveVideo.hidden = true;
    }
    if (btnSelfieCamera) btnSelfieCamera.hidden = false;
    if (btnSelfieSnap) btnSelfieSnap.hidden = true;
  }

  const presenceViewToggle = document.getElementById("presenceViewToggle");
  const presenceSelfiePane = document.getElementById("presenceSelfiePane");
  const presenceMapPane = document.getElementById("presenceMapPane");

  function setPresenceView(viewName) {
    const showMap = viewName === "map";
    if (showMap) stopSelfieCamera();
    presenceViewToggle?.querySelectorAll("[data-presence-view]").forEach((btn) => {
      btn.setAttribute("aria-selected", btn.dataset.presenceView === (showMap ? "map" : "selfie") ? "true" : "false");
    });
    if (presenceSelfiePane) presenceSelfiePane.hidden = showMap;
    if (presenceMapPane) presenceMapPane.hidden = !showMap;
    if (showMap) syncPresenceMap();
  }

  presenceViewToggle?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-presence-view]");
    if (btn) setPresenceView(btn.dataset.presenceView);
  });

  let homeInfoActiveRoomId = 0;
  const homeInfoModuleButtons = Array.from(document.querySelectorAll("[data-home-info-module]"));
  const homeInfoModuleCards = Array.from(document.querySelectorAll("[data-home-info-module-card]"));

  function selectHomeInfoModule(moduleKey) {
    if (!moduleKey) return;
    homeInfoModuleButtons.forEach((button) => {
      const active = button.dataset.homeInfoModule === moduleKey;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.tabIndex = active ? 0 : -1;
    });
    homeInfoModuleCards.forEach((card) => {
      const active = card.dataset.homeInfoModuleCard === moduleKey;
      card.hidden = !active;
      card.setAttribute("aria-hidden", active ? "false" : "true");
    });
  }

  function scrollToPresenceAnchor() {
    if (!presenceScrollAnchor) return;
    const scrollMargin = Number.parseFloat(window.getComputedStyle(presenceScrollAnchor).scrollMarginBlockStart) || 0;
    const anchorTop = presenceScrollAnchor.getBoundingClientRect().top + window.scrollY;
    window.scrollTo({ top: Math.max(0, anchorTop - scrollMargin), behavior: "smooth" });
  }

  homeInfoModuleButtons.forEach((button) => {
    button.addEventListener("click", () => selectHomeInfoModule(button.dataset.homeInfoModule));
  });
  selectHomeInfoModule("registration");

  const requestToggleButtons = Array.from(document.querySelectorAll("[data-dsb-request-toggle]"));
  let activeRequestToggle = "";

  function selectRequestToggle(requestKey) {
    const nextKey = requestKey && activeRequestToggle !== requestKey ? requestKey : "";
    activeRequestToggle = nextKey;
    requestToggleButtons.forEach((button) => {
      const active = button.dataset.dsbRequestToggle === nextKey;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.tabIndex = active ? 0 : -1;
      const panel = document.getElementById(button.getAttribute("aria-controls") || "");
      if (panel) {
        panel.hidden = !active;
        panel.setAttribute("aria-hidden", active ? "false" : "true");
      }
    });
    window.dispatchEvent(new CustomEvent("dsbev1:request-panel-selected", { detail: { key: nextKey } }));
  }

  requestToggleButtons.forEach((button) => {
    button.addEventListener("click", () => selectRequestToggle(button.dataset.dsbRequestToggle));
  });
  window.DSBEV1RequestToggle = {
    close: () => selectRequestToggle(""),
    select: selectRequestToggle,
  };
  window.addEventListener("dsbev1:request-panel-selected", (event) => {
    if (event.detail?.key === "leave") openLeaveSheet();
  });

  const historyToggleButtons = Array.from(document.querySelectorAll("[data-dsb-history-toggle]"));
  const historyPanels = Array.from(document.querySelectorAll("[data-dsb-history-panel]"));

  function selectHistoryToggle(historyKey) {
    if (!historyKey || !historyToggleButtons.some((button) => button.dataset.dsbHistoryToggle === historyKey)) return;
    historyToggleButtons.forEach((button) => {
      const active = button.dataset.dsbHistoryToggle === historyKey;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.tabIndex = active ? 0 : -1;
    });
    historyPanels.forEach((panel) => {
      const active = panel.dataset.dsbHistoryPanel === historyKey;
      panel.hidden = !active;
      panel.setAttribute("aria-hidden", active ? "false" : "true");
    });
    window.dispatchEvent(new CustomEvent("dsbev1:history-panel-selected", { detail: { key: historyKey } }));
  }

  historyToggleButtons.forEach((button) => {
    button.addEventListener("click", () => selectHistoryToggle(button.dataset.dsbHistoryToggle));
  });
  window.DSBEV1HistoryToggle = { select: selectHistoryToggle };
  selectHistoryToggle("leave");

  function formatInfoCurrency(value) {
    const amount = Number(value || 0);
    if (!Number.isFinite(amount)) return "Rp 0";
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      maximumFractionDigits: 0,
    }).format(amount);
  }

  function setInfoModuleStatus(element, label, tone = "info") {
    if (!element) return;
    element.textContent = label;
    element.className = `badge badge-${tone}`;
  }

  function formatInfoDate(value) {
    const raw = String(value || "").slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(raw)) return "-";
    return raw.split("-").reverse().join("/");
  }

  function renderHomeOnboardingInfo(response) {
    const registrationStatus = document.getElementById("homeInfoRegistrationStatus");
    const registrationBalance = document.getElementById("homeInfoRegistrationBalance");
    const registrationInstallment = document.getElementById("homeInfoRegistrationInstallment");
    const registrationDocs = document.getElementById("homeInfoRegistrationDocs");
    const registrationNote = document.getElementById("homeInfoRegistrationNote");
    const logisticsStatus = document.getElementById("homeInfoLogisticsStatus");
    const logisticsItems = document.getElementById("homeInfoLogisticsItems");
    const logisticsInduction = document.getElementById("homeInfoLogisticsInduction");
    const logisticsDate = document.getElementById("homeInfoLogisticsDate");
    const logisticsNote = document.getElementById("homeInfoLogisticsNote");

    const data = response?.ok ? response.data?.data : null;
    const checklist = data?.found ? (data.checklist || {}) : null;
    if (!checklist) {
      setInfoModuleStatus(registrationStatus, "Belum ada", "info");
      setInfoModuleStatus(logisticsStatus, "Belum ada", "info");
      if (registrationNote) registrationNote.textContent = data?.message || "Belum ada data registrasi.";
      if (logisticsNote) logisticsNote.textContent = data?.message || "Belum ada data logistics.";
      if (registrationBalance) registrationBalance.textContent = "-";
      if (registrationInstallment) registrationInstallment.textContent = "-";
      if (registrationDocs) registrationDocs.textContent = "-";
      if (logisticsItems) logisticsItems.textContent = "-";
      if (logisticsInduction) logisticsInduction.textContent = "-";
      if (logisticsDate) logisticsDate.textContent = "-";
      return;
    }

    const fee = checklist.registration_fee || {};
    const docs = Array.isArray(checklist.admin_docs) ? checklist.admin_docs : [];
    const checkedDocs = docs.filter((doc) => Number(doc.is_checked) === 1).length;
    const items = Array.isArray(checklist.logistics_items) ? checklist.logistics_items : [];
    const requestedItems = items.filter((item) => Number(item.quantity || 0) > 0);
    const receivedItems = requestedItems.filter((item) => String(item.received_status || "").toUpperCase() === "RECEIVED");
    const completeness = String(checklist.completeness_status || "").toUpperCase();
    const complete = completeness === "LENGKAP";
    const inductionPassed = Number(checklist.operational_induction_passed) === 1;
    const shortageItems = Array.isArray(checklist.shortage_items) ? checklist.shortage_items : [];

    if (registrationBalance) registrationBalance.textContent = formatInfoCurrency(fee.remaining_balance);
    if (registrationInstallment) registrationInstallment.textContent = formatInfoCurrency(fee.monthly_installment);
    if (registrationDocs) registrationDocs.textContent = `${checkedDocs}/${docs.length || 0}`;
    setInfoModuleStatus(
      registrationStatus,
      String(fee.status || checklist.status || "Aktif").replace(/_/g, " "),
      String(fee.status || "").toUpperCase() === "SYNCED_PAYROLL" ? "approved" : "info",
    );
    if (registrationNote) {
      registrationNote.textContent = fee.deduction_start_period
        ? `Potongan mulai periode ${fee.deduction_start_period}.`
        : "Rincian biaya registrasi dari checklist kepegawaian.";
    }

    if (logisticsItems) logisticsItems.textContent = `${receivedItems.length}/${requestedItems.length}`;
    if (logisticsInduction) logisticsInduction.textContent = inductionPassed ? "Lulus" : "Belum";
    if (logisticsDate) logisticsDate.textContent = formatInfoDate(checklist.form_date);
    setInfoModuleStatus(logisticsStatus, complete ? "Lengkap" : "Kurang", complete ? "approved" : "pending");
    if (logisticsNote) {
      logisticsNote.textContent = shortageItems.length
        ? `Kurang: ${shortageItems.slice(0, 2).join(", ")}${shortageItems.length > 2 ? " dan lainnya" : ""}`
        : "Status perlengkapan dan induksi operasional.";
    }
  }

  async function loadHomeInfoPanel() {
    const annList = document.getElementById("homeInfoAnnouncementList");
    const chatList = document.getElementById("homeInfoChatList");
    const chatForm = document.getElementById("homeInfoChatForm");
    const chatModeNote = document.getElementById("homeInfoChatModeNote");
    const infoBadge = document.getElementById("homeInfoUnreadBadge");
    const twoWayAllowed = hasLegacyCapability("chat");

    const onboardingRes = await safeFetch("/api/onboarding-logistics/me");
    renderHomeOnboardingInfo(onboardingRes);

    if (chatForm) chatForm.hidden = !twoWayAllowed;
    if (chatModeNote) {
      chatModeNote.textContent = twoWayAllowed
        ? "Mode 2 arah aktif — Anda dapat membalas pesan"
        : "Mode informasi 1 arah (balasan diaktifkan oleh Admin / HR)";
    }

    let unreadTotal = 0;
    if (annList) {
      const annRes = await safeFetch("/api/announcement/list");
      const items = annRes.ok && Array.isArray(annRes.data?.data) ? annRes.data.data : [];
      unreadTotal += items.filter((i) => !i.is_read).length;
      if (!items.length) {
        annList.innerHTML = '<div class="muted">Belum ada pengumuman.</div>';
      } else {
        annList.innerHTML = "";
        items.slice(0, 6).forEach((item) => {
          const card = document.createElement("div");
          card.className = "story-item";
          const top = document.createElement("div");
          top.className = "story-row";
          const title = document.createElement("strong");
          title.textContent = item.title || "Pengumuman";
          const st = document.createElement("span");
          st.className = `badge ${item.is_read ? "badge-approved" : "badge-pending"}`;
          st.textContent = item.is_read ? "Dibaca" : "Baru";
          top.append(title, st);
          const body = document.createElement("div");
          body.className = "muted";
          body.textContent = item.content || item.message || "-";
          card.append(top, body);
          if (!item.is_read && item.id) {
            card.addEventListener("click", async () => {
              await safeFetch("/api/announcement/read", {
                method: "POST",
                headers: { "Content-Type": "application/json", ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}) },
                body: JSON.stringify({ announcement_id: item.id }),
              });
              loadHomeInfoPanel();
            }, { once: true });
          }
          annList.appendChild(card);
        });
      }
    }

    if (chatList) {
      const roomRes = await safeFetch("/api/chat/list");
      const roomListData = roomRes.ok && Array.isArray(roomRes.data?.data) ? roomRes.data.data : [];
      unreadTotal += roomListData.reduce((acc, r) => acc + Number(r.unread_count || 0), 0);
      const primaryRoom = roomListData[0];
      homeInfoActiveRoomId = Number(primaryRoom?.id || 0);
      if (!homeInfoActiveRoomId) {
        chatList.innerHTML = '<div class="muted">Belum ada pesan komunikasi.</div>';
      } else {
        const msgRes = await safeFetch(`/api/chat/room/${homeInfoActiveRoomId}`);
        const msgs = msgRes.ok && Array.isArray(msgRes.data?.data?.messages)
          ? msgRes.data.data.messages
          : Array.isArray(msgRes.data?.data) ? msgRes.data.data : [];
        if (!msgs.length) {
          chatList.innerHTML = '<div class="muted">Belum ada pesan pada ruang komunikasi.</div>';
        } else {
          chatList.innerHTML = "";
          msgs.slice(-6).forEach((m) => {
            const card = document.createElement("div");
            card.className = "story-item";
            const top = document.createElement("div");
            top.className = "story-row";
            const sender = document.createElement("strong");
            sender.textContent = m.sender_name || m.sender_role || "Admin / HR";
            const time = document.createElement("span");
            time.className = "story-date";
            time.textContent = String(m.created_at || "").slice(11, 16);
            top.append(sender, time);
            const text = document.createElement("div");
            text.className = "muted";
            text.textContent = m.message || m.content || "-";
            card.append(top, text);
            chatList.appendChild(card);
          });
        }
      }
    }

    if (infoBadge) infoBadge.textContent = `${unreadTotal} baru`;
  }

  document.getElementById("homeInfoChatForm")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("homeInfoChatInput");
    const msg = (input?.value || "").trim();
    if (!msg || !homeInfoActiveRoomId || !hasLegacyCapability("chat")) return;
    const res = await safeFetch("/api/chat/send", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}) },
      body: JSON.stringify({ room_id: homeInfoActiveRoomId, message: msg }),
    });
    if (res.ok) {
      if (input) input.value = "";
      loadHomeInfoPanel();
    }
  });

  function selectHomePanel(panelKey, opts = {}) {
    if (!panelKey) return;
    if (panelKey !== "presence") stopSelfieCamera();
    homePanelButtons.forEach((btn) => {
      const active = btn.dataset.homePanel === panelKey;
      btn.classList.toggle("is-selected", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    let activeCard = null;
    homePanelCards.forEach((card) => {
      const match = card.dataset.homePanelCard === panelKey;
      card.hidden = !match;
      if (match) activeCard = card;
    });
    if (panelKey === "presence" && presenceMapPane && !presenceMapPane.hidden) {
      syncPresenceMap();
    }
    if (panelKey === "info") {
      loadHomeInfoPanel();
    }
    if (opts.scrollToCard && panelKey === "presence" && presenceScrollAnchor) {
      window.requestAnimationFrame(() => {
        scrollToPresenceAnchor();
      });
    } else if (opts.scrollToCard && homeQuickActionPanels.has(panelKey) && homeQuickActions) {
      window.requestAnimationFrame(() => {
        homeQuickActions.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
  }

  homePanelButtons.forEach((btn) => {
    btn.addEventListener("click", () => selectHomePanel(btn.dataset.homePanel, { scrollToCard: true }));
  });

  btnSelfieCamera?.addEventListener("click", async () => {
    if (!navigator.mediaDevices?.getUserMedia || !selfieLiveVideo) {
      selfieFile?.click();
      return;
    }
    try {
      stopSelfieCamera();
      selfieStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "user" } }, audio: false });
      selfieLiveVideo.srcObject = selfieStream;
      selfieLiveVideo.hidden = false;
      const emptyState = document.getElementById("selfieEmptyState");
      const cardPrev = document.getElementById("selfieCardPreview");
      if (emptyState) emptyState.hidden = true;
      if (cardPrev) cardPrev.hidden = true;
      if (btnSelfieCamera) btnSelfieCamera.hidden = true;
      if (btnSelfieSnap) btnSelfieSnap.hidden = false;
    } catch (_err) {
      selfieFile?.click();
    }
  });

  btnSelfieSnap?.addEventListener("click", () => {
    if (!selfieLiveVideo || !selfieFile) return;
    const w = selfieLiveVideo.videoWidth || 640;
    const h = selfieLiveVideo.videoHeight || 480;
    const canvas = document.createElement("canvas");
    canvas.width = w;
    canvas.height = h;
    canvas.getContext("2d")?.drawImage(selfieLiveVideo, 0, 0, w, h);
    canvas.toBlob((blob) => {
      stopSelfieCamera();
      if (!blob) return;
      const file = new File([blob], `selfie-${Date.now()}.jpg`, { type: "image/jpeg" });
      const dt = new DataTransfer();
      dt.items.add(file);
      selfieFile.files = dt.files;
      selfieFile.dispatchEvent(new Event("change", { bubbles: true }));
    }, "image/jpeg", 0.9);
  });
  btnProfilePhotoCamera?.addEventListener("click", () => {
    profilePhotoCameraInput?.click();
    if (profilePhotoSheet?.open) profilePhotoSheet.close();
  });
  btnProfilePhotoFile?.addEventListener("click", () => {
    profilePhotoFileInput?.click();
    if (profilePhotoSheet?.open) profilePhotoSheet.close();
  });

  const profilePhotoToast = document.getElementById("profilePhotoToast");
  const uploadProfilePhoto = async (fileOrBlob, filename = "profile.jpg") => {
    if (!fileOrBlob) return false;
    const fd = new FormData();
    appendCsrf(fd);
    fd.append("avatar", fileOrBlob, filename);
    const result = await safeFetch("/api/user/profile_photo", {
      method: "POST",
      body: fd,
    });
    if (!result.ok) {
      showToast("error", result.message || "Gagal mengunggah foto profil.", { target: profilePhotoToast });
      return false;
    }
    const nextUrl = result.data?.path || result.data?.data?.path || result.data?.data?.photo_url;
    if (nextUrl && profilePhotoEl) {
      profilePhotoEl.src = `${nextUrl}${nextUrl.includes("?") ? "&" : "?"}t=${Date.now()}`;
    }
    showToast("ok", result.message || "Foto profil diperbarui.", { target: profilePhotoToast });
    return true;
  };

  const profileCropSheet = document.getElementById("profileCropSheet");
  const profileCropCanvas = document.getElementById("profileCropCanvas");
  const profileCropZoom = document.getElementById("profileCropZoom");
  const btnProfileCropClose = document.getElementById("btnProfileCropClose");
  const btnProfileCropCancel = document.getElementById("btnProfileCropCancel");
  const btnProfileCropSave = document.getElementById("btnProfileCropSave");
  let cropImg = null;
  let cropZoom = 1;
  let cropOffsetX = 0;
  let cropOffsetY = 0;
  let cropDragging = false;
  let cropDragStartX = 0;
  let cropDragStartY = 0;

  const drawCropCanvas = () => {
    if (!profileCropCanvas || !cropImg) return;
    const ctx = profileCropCanvas.getContext("2d");
    const size = profileCropCanvas.width;
    ctx.clearRect(0, 0, size, size);
    const baseScale = Math.max(size / cropImg.width, size / cropImg.height);
    const scale = baseScale * cropZoom;
    const drawW = cropImg.width * scale;
    const drawH = cropImg.height * scale;
    const maxOffsetX = Math.max(0, (drawW - size) / 2);
    const maxOffsetY = Math.max(0, (drawH - size) / 2);
    cropOffsetX = Math.max(-maxOffsetX, Math.min(maxOffsetX, cropOffsetX));
    cropOffsetY = Math.max(-maxOffsetY, Math.min(maxOffsetY, cropOffsetY));
    const x = (size - drawW) / 2 + cropOffsetX;
    const y = (size - drawH) / 2 + cropOffsetY;
    ctx.drawImage(cropImg, x, y, drawW, drawH);
  };

  const openProfileCrop = (file) => {
    if (!file || !profileCropSheet || !profileCropCanvas) return;
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      cropImg = img;
      cropZoom = 1;
      cropOffsetX = 0;
      cropOffsetY = 0;
      if (profileCropZoom) profileCropZoom.value = "1";
      drawCropCanvas();
      if (!profileCropSheet.open) profileCropSheet.showModal();
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      showToast("error", "Format gambar tidak didukung oleh browser ini.", { target: profilePhotoToast });
    };
    img.src = url;
  };

  profileCropZoom?.addEventListener("input", () => {
    cropZoom = Number(profileCropZoom.value) || 1;
    drawCropCanvas();
  });
  profileCropCanvas?.addEventListener("pointerdown", (e) => {
    cropDragging = true;
    cropDragStartX = e.clientX - cropOffsetX;
    cropDragStartY = e.clientY - cropOffsetY;
    profileCropCanvas.setPointerCapture?.(e.pointerId);
  });
  profileCropCanvas?.addEventListener("pointermove", (e) => {
    if (!cropDragging) return;
    cropOffsetX = e.clientX - cropDragStartX;
    cropOffsetY = e.clientY - cropDragStartY;
    drawCropCanvas();
  });
  const endCropDrag = () => { cropDragging = false; };
  profileCropCanvas?.addEventListener("pointerup", endCropDrag);
  profileCropCanvas?.addEventListener("pointercancel", endCropDrag);

  const closeProfileCrop = () => {
    if (profileCropSheet?.open) profileCropSheet.close();
  };
  btnProfileCropClose?.addEventListener("click", closeProfileCrop);
  btnProfileCropCancel?.addEventListener("click", closeProfileCrop);
  btnProfileCropSave?.addEventListener("click", () => {
    if (!cropImg || btnProfileCropSave.disabled) return;
    btnProfileCropSave.disabled = true;
    btnProfileCropSave.textContent = "Menyimpan...";
    const out = document.createElement("canvas");
    out.width = 512;
    out.height = 512;
    const ctx = out.getContext("2d");
    const size = out.width;
    const ratio = size / profileCropCanvas.width;
    const baseScale = Math.max(size / cropImg.width, size / cropImg.height);
    const scale = baseScale * cropZoom;
    const drawW = cropImg.width * scale;
    const drawH = cropImg.height * scale;
    const x = (size - drawW) / 2 + cropOffsetX * ratio;
    const y = (size - drawH) / 2 + cropOffsetY * ratio;
    ctx.drawImage(cropImg, x, y, drawW, drawH);
    out.toBlob(async (blob) => {
      try {
        if (blob) await uploadProfilePhoto(blob, "profile.jpg");
      } finally {
        btnProfileCropSave.disabled = false;
        btnProfileCropSave.textContent = "Simpan Foto";
        closeProfileCrop();
      }
    }, "image/jpeg", 0.85);
  });

  profilePhotoCameraInput?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) openProfileCrop(file);
    e.target.value = "";
  });
  profilePhotoFileInput?.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) openProfileCrop(file);
    e.target.value = "";
  });

  const presenceSheet = document.getElementById("presenceSheet");
  const btnOpenPresenceSheet = document.getElementById("btnOpenPresenceSheet");
  const btnPresenceClose = document.getElementById("btnPresenceClose");
  const btnPresenceRelocate = document.getElementById("btnPresenceRelocate");
  const presenceSwipeTrack = document.getElementById("presenceSwipeTrack");
  const presenceSwipeThumb = document.getElementById("presenceSwipeThumb");
  let presenceMap = null;
  let presenceMarker = null;

  function syncPresenceMap() {
    const mapEl = document.getElementById("presenceMap");
    if (!mapEl || typeof window.L === "undefined") return;
    const lat = parseFloat(latEl?.value || "") || -6.2;
    const lon = parseFloat(lonEl?.value || "") || 106.816666;
    if (!presenceMap) {
      presenceMap = window.L.map(mapEl, { zoomControl: true, attributionControl: false }).setView([lat, lon], 16);
      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19 }).addTo(presenceMap);
      presenceMarker = window.L.marker([lat, lon]).addTo(presenceMap);
    } else {
      presenceMap.setView([lat, lon], 16);
      presenceMarker?.setLatLng([lat, lon]);
    }
    window.setTimeout(() => presenceMap?.invalidateSize(), 120);
  }

  btnPresenceRelocate?.addEventListener("click", () => {
    btnLocation?.click();
    window.setTimeout(syncPresenceMap, 400);
  });

  if (presenceSwipeTrack && presenceSwipeThumb) {
    let dragging = false;
    let startX = 0;
    let currentX = 0;
    const maxSlide = () => Math.max(40, presenceSwipeTrack.clientWidth - presenceSwipeThumb.offsetWidth - 6);
    const resetThumb = () => {
      currentX = 0;
      presenceSwipeThumb.style.transform = "translateX(0px)";
    };
    presenceSwipeThumb.addEventListener("pointerdown", (e) => {
      dragging = true;
      startX = e.clientX - currentX;
      presenceSwipeThumb.setPointerCapture?.(e.pointerId);
    });
    presenceSwipeThumb.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      currentX = Math.max(0, Math.min(maxSlide(), e.clientX - startX));
      presenceSwipeThumb.style.transform = `translateX(${currentX}px)`;
    });
    const finishSwipe = () => {
      if (!dragging) return;
      dragging = false;
      if (currentX >= maxSlide() * 0.72) {
        const action = presenceSwipeTrack.dataset.action === "checkout" ? btnCheckout : btnCheckin;
        if (action && !action.disabled) action.click();
      }
      resetThumb();
    };
    presenceSwipeThumb.addEventListener("pointerup", finishSwipe);
    presenceSwipeThumb.addEventListener("pointercancel", finishSwipe);
  }

  btnHelp?.addEventListener("click", () => {
    if (helpModal && !helpModal.open) helpModal.showModal();
  });
  btnHelpClose?.addEventListener("click", () => {
    if (helpModal?.open) helpModal.close();
  });
  btnHelpConfirm?.addEventListener("click", () => {
    if (helpModal?.open) helpModal.close();
  });

  function initLegacySectionLinks() {
    document.querySelectorAll("[data-legacy-section]").forEach((button) => {
      button.addEventListener("click", () => {
        const sectionId = button.dataset.legacySection;
        if (sectionId === "legacySchedule" || sectionId === "legacyAttendanceReport") return;
        const target = document.getElementById(sectionId);
        if (!target) return;
        if (target.tagName === "DETAILS") target.open = true;
        go(1, { preserveScroll: true });
        target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
  }

  function initOnboardingProfileModal() {
    const openBtn = document.getElementById("btnEmployeeProfile");
    const modal = document.getElementById("employee-profile-modal");
    const form = document.getElementById("employee-profile-form");
    const msg = document.getElementById("employee-profile-msg");
    if (!modal) return;

    function openModal() {
      modal.setAttribute("aria-hidden", "false");
      modal.classList.add("show");
    }

    openBtn?.addEventListener("click", openModal);
    openModal();

    form?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(form);
      if (msg) msg.style.display = "none";
      try {
        const res = await fetch("/api/employee/profile", { method: "POST", body: formData });
        const data = await res.json().catch(() => ({}));
        const ok = res.ok && data.ok !== false;
        if (msg) {
          msg.textContent = data.message || (ok ? "Berhasil." : "Gagal.");
          msg.className = `hris-banner ${ok ? "hris-banner--success" : "hris-banner--danger"}`;
          msg.style.display = "block";
        }
        if (ok) window.setTimeout(() => window.location.reload(), 400);
      } catch (_err) {
        if (msg) {
          msg.textContent = "Terjadi masalah jaringan.";
          msg.className = "hris-banner hris-banner--danger";
          msg.style.display = "block";
        }
      }
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    installDialogLightDismiss();
    initTheme();
    initProfile();
    initEmployeeProfileCard();
    initEmployeeProfileDocuments();
    startClock();
    initMethodChips();
    initLegacySectionLinks();
    initOnboardingProfileModal();
    updateOnlineStatus();
    checkLocationStatus();
    hasLocation = Boolean(latEl?.value && lonEl?.value);

    if (checkinStatus) checkinStatus.dataset.label = "Check-in";
    if (checkoutStatus) checkoutStatus.dataset.label = "Check-out";

    renderProfileNotifications();
    await Promise.all([
      refreshLegacyDashboardState({ silent: false }),
      fetchEmployeeCapabilities(),
    ]);
    loadLeaveStory();
    loadMonthlySummary();

    const shouldOpenReport = bodyEl.dataset.openReport === "1";
    if (!userSelectedTab) {
      go(0);
      if (shouldOpenReport) {
        selectHomePanel("report", { scrollToCard: true });
        document.getElementById("legacyAttendanceReport")?.setAttribute("open", "");
      } else {
        selectHomePanel("schedule", { scrollToCard: false });
      }
    }
    refreshLocationKpi();
    refreshLocationCoords();
    refreshMasukKpi();
  });

  const selfieGalleryKey = `gmi_selfie_gallery_${(bodyEl.dataset.email || "user").toLowerCase()}`;
  const selfieGalleryGrid = document.getElementById("dsbSelfieGalleryGrid");
  const btnSelfieGalleryClear = document.getElementById("btnSelfieGalleryClear");

  function loadSelfieGalleryItems() {
    try {
      const raw = localStorage.getItem(selfieGalleryKey);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      return [];
    }
  }

  function renderSelfieGallery() {
    if (!selfieGalleryGrid) return;
    const items = loadSelfieGalleryItems();
    if (!items.length) {
      selfieGalleryGrid.innerHTML = '<div class="muted">Belum ada foto selfie tersimpan.</div>';
      return;
    }
    selfieGalleryGrid.innerHTML = "";
    items.forEach((item) => {
      const cell = document.createElement("div");
      cell.className = "selfie-gallery-item";
      const img = document.createElement("img");
      img.src = item.url || "";
      img.alt = `Selfie ${item.time || ""}`;
      const cap = document.createElement("span");
      cap.textContent = item.time || "-";
      cell.append(img, cap);
      selfieGalleryGrid.appendChild(cell);
    });
  }

  function saveSelfieToGallery(dataUrl) {
    if (!dataUrl) return;
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      const maxDim = 240;
      const scale = Math.min(1, maxDim / Math.max(img.width || maxDim, img.height || maxDim));
      canvas.width = Math.max(1, Math.round((img.width || maxDim) * scale));
      canvas.height = Math.max(1, Math.round((img.height || maxDim) * scale));
      canvas.getContext("2d")?.drawImage(img, 0, 0, canvas.width, canvas.height);
      const thumb = canvas.toDataURL("image/jpeg", 0.72);
      const now = new Date();
      const timeLabel = `${now.toLocaleDateString("id-ID", { day: "2-digit", month: "2-digit" })} ${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
      const items = [{ url: thumb, time: timeLabel }, ...loadSelfieGalleryItems()].slice(0, 12);
      try {
        localStorage.setItem(selfieGalleryKey, JSON.stringify(items));
      } catch (_err) {}
      renderSelfieGallery();
    };
    img.src = dataUrl;
  }

  btnSelfieGalleryClear?.addEventListener("click", () => {
    try {
      localStorage.removeItem(selfieGalleryKey);
    } catch (_err) {}
    renderSelfieGallery();
  });
  renderSelfieGallery();

  const kpiStatMarquee = document.getElementById("kpiStatMarquee");
  if (kpiStatMarquee) {
    let marqueeResumeTimer = null;
    kpiStatMarquee.addEventListener("touchstart", () => {
      if (marqueeResumeTimer) window.clearTimeout(marqueeResumeTimer);
      kpiStatMarquee.classList.add("is-paused");
    }, { passive: true });
    const resumeMarquee = () => {
      if (marqueeResumeTimer) window.clearTimeout(marqueeResumeTimer);
      marqueeResumeTimer = window.setTimeout(() => {
        kpiStatMarquee.classList.remove("is-paused");
      }, 1500);
    };
    kpiStatMarquee.addEventListener("touchend", resumeMarquee, { passive: true });
    kpiStatMarquee.addEventListener("touchcancel", resumeMarquee, { passive: true });
  }

  window.addEventListener("online", () => {
    updateOnlineStatus();
    refreshLegacyDashboardState({ silent: true });
  });
  window.addEventListener("offline", updateOnlineStatus);
  window.addEventListener("pagehide", stopScan);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stopScan();
      if (clockTimer) window.clearInterval(clockTimer);
    } else {
      startClock();
      refreshLegacyDashboardState({ silent: true });
    }
  });

  window.DSBEV1Core = {
    safeFetch,
    showToast,
    getCsrfToken: () => csrfToken,
    go,
    setTabBadge,
    setCommNotifications: (chatUnread, announcementUnread) => {
      notifCommState = {
        chatUnread: Math.max(0, Number(chatUnread) || 0),
        announcementUnread: Math.max(0, Number(announcementUnread) || 0),
      };
      renderProfileNotifications();
    },
    hasCapability: hasLegacyCapability,
  };
})();
