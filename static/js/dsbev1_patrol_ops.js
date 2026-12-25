/* DSBEV1 Patrol Ops — operational field logging, escalation, and timeline. */
(function () {
  "use strict";

  const pane = document.querySelector('[data-dsbev1-pane="patrol-ops"]');
  if (!pane) return;

  const KPI_KEYS = ["total", "open", "gate", "incident", "critical_open"];
  const core = () => window.DSBEV1Core || {};
  const qs = (selector, root = pane) => root.querySelector(selector);
  const qsa = (selector, root = pane) => Array.from(root.querySelectorAll(selector));
  let initialized = false;
  let loading = false;
  let sosDemoTimers = [];

  function clearSosDemoTimers() {
    sosDemoTimers.forEach((id) => window.clearTimeout(id));
    sosDemoTimers = [];
  }

  function setSosStepState(stepIdx) {
    qsa("[data-sos-step]").forEach((li) => {
      const n = Number(li.dataset.sosStep || 0);
      li.classList.toggle("is-done", n < stepIdx);
      li.classList.toggle("is-active", n === stepIdx);
    });
    const responder = qs("[data-dsb-ops-responder]");
    if (responder) {
      const points = {
        1: "translate(306, 58)",
        2: "translate(245, 70)",
        3: "translate(178, 84)",
        4: "translate(128, 95)",
      };
      responder.setAttribute("transform", points[stepIdx] || points[1]);
    }
    const eta = qs("[data-dsb-ops-sos-eta]");
    if (eta) {
      eta.textContent = stepIdx >= 4 ? "Back-up Tiba · Respon 42s" : `Back-up Tiba: 00:${String(Math.max(12, 58 - stepIdx * 14)).padStart(2, "0")}`;
    }
    const preview = qs("[data-dsb-ops-sos-preview]");
    if (preview) preview.hidden = stepIdx < 4;
  }

  function stopSosDemo() {
    clearSosDemoTimers();
    const stage = qs("[data-dsb-ops-sos-stage]");
    const btn = qs("[data-dsb-ops-demo-sos]");
    if (stage) stage.hidden = true;
    if (btn) btn.setAttribute("aria-expanded", "false");
    qsa(".dsbev1-patrol-kpi").forEach((el) => el.classList.remove("is-sos-highlight"));
  }

  function startSosDemo() {
    clearSosDemoTimers();
    const stage = qs("[data-dsb-ops-sos-stage]");
    const btn = qs("[data-dsb-ops-demo-sos]");
    const jumpBtn = qs("[data-dsb-ops-open-gt-sos]");
    const gtNav = document.querySelector('#floatingNav .nav-btn[data-tab="2"]');
    if (!stage) return;
    stage.hidden = false;
    if (btn) btn.setAttribute("aria-expanded", "true");
    if (jumpBtn) jumpBtn.hidden = !Boolean(gtNav && !gtNav.hidden && (core().hasCapability?.("guard_tour") ?? window.__employeeLegacyCapabilities?.guard_tour));
    qs('.dsbev1-patrol-kpi--red')?.classList.add("is-sos-highlight");
    qs('.dsbev1-patrol-kpi--purple')?.classList.add("is-sos-highlight");
    setSosStepState(1);
    sosDemoTimers.push(window.setTimeout(() => setSosStepState(2), 950));
    sosDemoTimers.push(window.setTimeout(() => setSosStepState(3), 2100));
    sosDemoTimers.push(window.setTimeout(() => setSosStepState(4), 3400));
  }

  function triggerRealSosForm() {
    const card = qs('[data-dsb-patrol-card="primary"]');
    const form = qs('[data-dsb-patrol-form="incident"]', card || pane);
    switchForm("incident", card);
    if (!form) return;
    const typeSelect = form.querySelector('select[name="event_type"]');
    const sevSelect = form.querySelector('select[name="severity"]');
    const emgToggle = form.querySelector('input[name="is_emergency"]');
    const locInput = form.querySelector('input[name="location"]');
    if (typeSelect) typeSelect.value = "emergency";
    if (sevSelect) sevSelect.value = "critical";
    if (emgToggle) emgToggle.checked = true;
    form.scrollIntoView({ behavior: "smooth", block: "nearest" });
    locInput?.focus();
  }

  function hasCapability() {
    return Boolean(core().hasCapability?.("patrol_ops") ?? window.__employeeLegacyCapabilities?.patrol_ops);
  }

  function setStatus(node, message, tone = "info") {
    if (!node) return;
    node.textContent = message || "";
    node.classList.remove("is-success", "is-error", "is-info");
    if (message) node.classList.add(`is-${tone}`);
  }

  function requestId(prefix) {
    if (window.crypto?.randomUUID) return `${prefix}-${window.crypto.randomUUID()}`;
    return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }

  function appendCsrf(formData) {
    const token = core().getCsrfToken?.();
    if (token) formData.append("csrf_token", token);
  }

  function categoryLabel(category) {
    return {
      activity: "Catatan patroli",
      gate: "Gate log",
      incident: "Insiden",
      handover: "Handover",
    }[String(category || "").toLowerCase()] || "Patroli Ops";
  }

  function statusLabel(status) {
    return {
      open: "Open",
      acknowledged: "Acknowledged",
      reviewed: "Reviewed",
      resolved: "Resolved",
    }[String(status || "").toLowerCase()] || String(status || "Open");
  }

  function formatTime(value) {
    if (!value) return "Waktu tidak tersedia";
    const parsed = new Date(String(value).replace(" ", "T"));
    if (Number.isNaN(parsed.getTime())) return String(value);
    return new Intl.DateTimeFormat("id-ID", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(parsed);
  }

  function renderSummary(summary) {
    if (!summary || typeof summary !== "object") return;
    KPI_KEYS.forEach((key) => {
      const node = qs(`[data-dsb-patrol-kpi="${key}"]`);
      if (node) node.textContent = String(Number(summary[key] || 0));
    });
    const evidence = Number(summary.photo_count || 0)
      + Number(summary.video_count || 0)
      + Number(summary.document_count || 0);
    const evidenceNode = qs('[data-dsb-patrol-kpi="evidence"]');
    if (evidenceNode) evidenceNode.textContent = String(evidence);
    const criticalOpen = Number(summary.critical_open || 0);
    const readiness = qs("[data-dsb-patrol-readiness]");
    if (readiness) {
      readiness.textContent = criticalOpen > 0 ? `${criticalOpen} critical perlu tindak lanjut` : "Siap dicatat";
      readiness.classList.remove("info", "success", "warning", "error");
      readiness.classList.toggle("error", criticalOpen > 0);
      readiness.classList.toggle("warning", criticalOpen === 0);
    }
  }

  function appendBadge(container, text, tone) {
    if (!text) return;
    const badge = document.createElement("span");
    badge.className = `badge${tone ? ` ${tone}` : ""}`;
    badge.textContent = text;
    container.appendChild(badge);
  }

  function renderTimeline(rows) {
    const list = qs("[data-dsb-patrol-timeline]");
    if (!list) return;
    list.replaceChildren();
    if (!rows.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Belum ada log patroli untuk hari ini.";
      list.appendChild(empty);
      return;
    }
    rows.slice(0, 30).forEach((row) => {
      const item = document.createElement("article");
      item.className = "dsbev1-patrol-timeline__item";

      const meta = document.createElement("div");
      meta.className = "dsbev1-patrol-timeline__meta";
      const time = document.createElement("time");
      time.dateTime = row.created_at || "";
      time.textContent = formatTime(row.created_at);
      const metaSite = document.createElement("span");
      metaSite.textContent = row.site_name || "Site aktif";
      meta.append(time, metaSite);

      const title = document.createElement("div");
      title.className = "dsbev1-patrol-timeline__title";
      title.textContent = `${categoryLabel(row.category)} · ${statusLabel(row.status)}`;

      const note = document.createElement("div");
      note.className = "dsbev1-patrol-timeline__note";
      note.textContent = row.note || row.event_type || "Tidak ada keterangan";

      const badges = document.createElement("div");
      badges.className = "dsbev1-patrol-timeline__badges";
      if (row.severity && row.category === "incident") {
        appendBadge(badges, String(row.severity).toUpperCase(), row.severity === "critical" ? "error" : "warning");
      }
      if (row.is_emergency) appendBadge(badges, "EMERGENCY", "error");
      if (row.photo_path) appendBadge(badges, "Evidence", "info");
      if (row.lat != null && row.lng != null) appendBadge(badges, "GPS", "success");
      item.append(meta, title, note, badges);
      list.appendChild(item);
    });
  }

  async function loadTimeline(options = {}) {
    if (!hasCapability() || loading) return;
    const list = qs("[data-dsb-patrol-timeline]");
    if (!list) return;
    loading = true;
    if (!options.silent) {
      const status = qs("[data-dsb-patrol-readiness]");
      if (status) status.textContent = "Memuat log...";
    }
    const result = await core().safeFetch?.("/api/patrol_ops/timeline", { cache: "no-store" });
    loading = false;
    if (!result) return;
    if (!result.ok) {
      list.replaceChildren();
      const error = document.createElement("p");
      error.className = "dsbev1-patrol-status is-error";
      error.textContent = result.message || "Timeline Patroli Ops gagal dimuat.";
      list.appendChild(error);
      return;
    }
    const payload = result.data || {};
    renderSummary(payload.summary || {});
    renderTimeline(Array.isArray(payload.data) ? payload.data : []);
  }

  function capturePosition() {
    if (!navigator.geolocation) return Promise.resolve({ unavailable: "geolocation_unsupported" });
    return new Promise((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (position) => resolve({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
          accuracy: position.coords.accuracy,
        }),
        () => resolve({ unavailable: "permission_or_signal_unavailable" }),
        { enableHighAccuracy: true, timeout: 7000, maximumAge: 15000 },
      );
    });
  }

  function validateForm(form, formData) {
    const category = String(formData.get("category") || "").toLowerCase();
    const note = String(formData.get("note") || "").trim();
    const selectedFile = formData.get("photo");
    const hasSelectedFile = Boolean(selectedFile && typeof selectedFile.name === "string" && selectedFile.name);
    if (category === "activity" && String(formData.get("event_type") || "") !== "evidence" && !note) {
      return "Hasil observasi wajib diisi.";
    }
    if (category === "handover") {
      const checklist = qsa("[data-dsb-patrol-check]:checked", form).map((input) => input.value).filter(Boolean);
      if (!note && !String(formData.get("area_condition") || "").trim() && !String(formData.get("pending_issue") || "").trim() && !checklist.length && !hasSelectedFile) {
        return "Handover perlu catatan, kondisi area, pending issue, checklist, atau evidence.";
      }
      formData.set("checklist", JSON.stringify(checklist));
    }
    if (category === "gate") {
      const eventType = String(formData.get("event_type") || "").toLowerCase();
      const plate = String(formData.get("vehicle_plate") || "").trim();
      const visitor = String(formData.get("visitor_name") || "").trim();
      if (!plate && !(["visitor", "goods"].includes(eventType) && visitor)) {
        return "Isi plat nomor, atau isi nama visitor/driver untuk visitor/barang.";
      }
    }
    if (category === "incident" && !note) return "Deskripsi insiden wajib diisi.";
    if (category === "incident" && !String(formData.get("location") || "").trim()) return "Lokasi/post wajib diisi.";
    if (String(formData.get("event_type") || "") === "evidence" && !hasSelectedFile) {
      return "File evidence wajib dipilih.";
    }
    return "";
  }

  function normalizeFormData(form, formData) {
    const category = String(formData.get("category") || "").toLowerCase();
    const eventType = String(formData.get("event_type") || "").toLowerCase();
    if (category === "activity" && eventType !== "evidence") {
      const area = String(formData.get("patrol_area") || "").trim();
      const note = String(formData.get("note") || "").trim();
      formData.set("note", area ? `Area/post: ${area} — ${note}` : note);
      formData.delete("patrol_area");
    }
    if (category === "incident") {
      const location = String(formData.get("location") || "").trim();
      const note = String(formData.get("note") || "").trim();
      formData.set("note", location ? `Lokasi: ${location} — ${note}` : note);
      formData.delete("location");
      if (formData.get("is_emergency")) {
        formData.set("event_type", "emergency");
        formData.set("severity", "critical");
        formData.set("is_emergency", "1");
      } else {
        formData.delete("is_emergency");
      }
    }
    formData.set("device_time", new Date().toISOString());
    formData.set("client_request_id", requestId("dsbev1-patrol"));
  }

  async function submitForm(form) {
    const button = form.querySelector('button[type="submit"]');
    const status = qs("[data-dsb-patrol-form-status]", form);
    const formData = new FormData(form);
    const validationError = validateForm(form, formData);
    if (validationError) {
      setStatus(status, validationError, "error");
      return;
    }
    normalizeFormData(form, formData);
    appendCsrf(formData);
    const category = String(formData.get("category") || "").toLowerCase();
    const severity = String(formData.get("severity") || "").toLowerCase();
    if (category === "incident" && (severity === "critical" || formData.get("is_emergency"))) {
      setStatus(status, "Mengambil lokasi untuk eskalasi...", "info");
      const position = await capturePosition();
      if (position.lat != null && position.lng != null) {
        formData.set("lat", String(position.lat));
        formData.set("lng", String(position.lng));
        formData.set("gps_accuracy", String(Math.round(position.accuracy || 0)));
      } else {
        formData.set("gps_unavailable_reason", position.unavailable || "gps_unavailable");
      }
    }
    if (button) button.disabled = true;
    setStatus(status, "Menyimpan ke laporan Patrol Ops...", "info");
    const result = await core().safeFetch?.("/api/patrol_ops/create", { method: "POST", body: formData });
    if (button) button.disabled = false;
    if (!result) return;
    setStatus(status, result.message || (result.ok ? "Log tersimpan." : "Log gagal disimpan."), result.ok ? "success" : "error");
    if (result.ok) {
      form.reset();
      await loadTimeline({ silent: true });
    }
  }

  function switchForm(key, card) {
    if (!card) return;
    card.querySelectorAll("[data-dsb-patrol-open]").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.dsbPatrolOpen === key);
    });
    card.querySelectorAll("[data-dsb-patrol-form]").forEach((form) => {
      form.toggleAttribute("hidden", form.dataset.dsbPatrolForm !== key);
    });
  }

  function init() {
    if (initialized) return;
    initialized = true;
    qsa("[data-dsb-patrol-open]").forEach((button) => {
      button.addEventListener("click", () => {
        switchForm(button.dataset.dsbPatrolOpen || "activity", button.closest("[data-dsb-patrol-card]"));
      });
    });
    qsa("[data-dsb-patrol-form]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        submitForm(form);
      });
    });
    qs("[data-dsb-patrol-refresh]")?.addEventListener("click", () => loadTimeline());
    qs("[data-dsb-ops-real-sos]")?.addEventListener("click", triggerRealSosForm);
    qs("[data-dsb-ops-demo-sos]")?.addEventListener("click", startSosDemo);
    qs("[data-dsb-ops-demo-reset]")?.addEventListener("click", stopSosDemo);
    qs("[data-dsb-ops-open-gt-sos]")?.addEventListener("click", () => {
      document.querySelector('#floatingNav .nav-btn[data-tab="2"]')?.click();
      window.setTimeout(() => {
        window.dispatchEvent(new CustomEvent("dsbev1:gt-demo-scenario", { detail: { scenario: "sos" } }));
      }, 60);
    });
    switchForm("incident", qs('[data-dsb-patrol-card="primary"]'));
    switchForm("gate", qs('[data-dsb-patrol-card="support"]'));
    if (hasCapability()) loadTimeline({ silent: true });
  }

  document.addEventListener("DOMContentLoaded", init, { once: true });
  window.addEventListener("dsbev1:view-changed", (event) => {
    if (Number(event.detail?.pane) === 3) {
      init();
      loadTimeline({ silent: true });
    } else {
      clearSosDemoTimers();
    }
  });
  window.addEventListener("dsbev1:capabilities-updated", (event) => {
    if (event.detail?.patrol_ops) loadTimeline({ silent: true });
  });
})();
