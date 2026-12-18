/* DSBEV1 Guard Tour — online employee surface on the canonical patrol domain. */
(function () {
  "use strict";

  const pane = document.querySelector('[data-dsbev1-pane="guard-tour"]');
  if (!pane) return;
  const qs = (selector, root = pane) => root.querySelector(selector);
  const qsa = (selector, root = pane) => Array.from(root.querySelectorAll(selector));
  const core = () => window.DSBEV1Core || {};
  const state = { patrol: null, routeId: "", map: null, layers: null, userLayer: null, position: null, watchId: null, timer: null, cameraStream: null, cameraLoop: null, nfcAbort: null, initialized: false, busy: false };

  function setStatus(node, text, tone = "info") {
    if (!node) return;
    node.textContent = text || "";
    node.classList.remove("is-success", "is-error", "is-info");
    if (text) node.classList.add(`is-${tone}`);
  }
  function idempotencyKey(prefix) {
    return `${prefix}-${window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`}`;
  }
  function appendCsrf(formData) {
    const token = core().getCsrfToken?.();
    if (token) formData.append("csrf_token", token);
  }
  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  }
  function parseDate(raw) {
    if (!raw) return null;
    const parsed = new Date(String(raw).trim().replace(" ", "T"));
    return Number.isNaN(parsed.getTime()) ? null : parsed;
  }
  function duration(seconds) {
    const sec = Math.max(0, Math.floor(seconds));
    return `${String(Math.floor(sec / 3600)).padStart(2, "0")}:${String(Math.floor((sec % 3600) / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`;
  }
  function liveTimer() {
    const node = qs("[data-gt-timer]");
    if (!node || !state.patrol) return;
    const tour = state.patrol.tour || {};
    const status = String(tour.status || state.patrol.status || "").toLowerCase();
    const started = parseDate(tour.started_at);
    const due = parseDate(tour.due_at);
    if (status === "ongoing" && started) {
      let label = `Berjalan ${duration((Date.now() - started.getTime()) / 1000)}`;
      if (due) {
        const remaining = Math.floor((due.getTime() - Date.now()) / 1000);
        label += remaining >= 0 ? ` · SLA ${duration(remaining)}` : " · SLA terlewat";
      }
      node.textContent = label;
    } else if (status === "completed") node.textContent = "Ronde selesai";
    else if (["incomplete", "invalid"].includes(status)) node.textContent = "Ronde ditutup";
    else node.textContent = "Standby";
  }
  function routeFromState() {
    const routes = state.patrol?.routes || [];
    return routes.find((item) => String(item.id) === String(state.routeId)) || state.patrol?.route || null;
  }
  function renderRouteSelect() {
    const select = qs("[data-gt-route]");
    const setupSelect = qs("[data-gt-setup-route]");
    const routes = Array.isArray(state.patrol?.routes) ? state.patrol.routes : [];
    const activeId = String(state.patrol?.route?.id || state.routeId || routes[0]?.id || "");
    if (select) {
      select.replaceChildren();
      if (!routes.length) {
        const option = new Option("Belum ada route untuk shift ini", "");
        select.add(option);
      } else {
        routes.forEach((route) => select.add(new Option(`${route.name} · ${Number(route.checkpoint_count || 0)} titik`, String(route.id))));
        if (routes.some((route) => String(route.id) === activeId)) select.value = activeId;
      }
      select.disabled = routes.length < 2 || Boolean(state.patrol?.tour?.id && String(state.patrol?.tour?.status).toLowerCase() === "ongoing");
    }
    if (setupSelect) {
      setupSelect.replaceChildren();
      routes.forEach((route) => setupSelect.add(new Option(route.name, String(route.id))));
      if (routes.length) setupSelect.value = activeId;
    }
  }
  function renderCheckpoints() {
    const list = qs("[data-gt-checkpoints]");
    if (!list) return;
    const checkpoints = Array.isArray(state.patrol?.checkpoints) ? state.patrol.checkpoints : [];
    list.replaceChildren();
    if (!checkpoints.length) {
      const empty = document.createElement("li");
      empty.className = "muted";
      empty.textContent = "Belum ada checkpoint pada route aktif.";
      list.appendChild(empty);
      return;
    }
    checkpoints.forEach((checkpoint) => {
      const item = document.createElement("li");
      item.className = `dsbev1-guard-tour-checkpoint is-${String(checkpoint.status || "pending").toLowerCase()}`;
      const title = document.createElement("strong");
      title.textContent = `#${Number(checkpoint.sequence_no || 0)} ${checkpoint.name || "Checkpoint"}`;
      const detail = document.createElement("span");
      detail.textContent = `${checkpoint.status === "done" ? "Selesai" : checkpoint.status === "next" ? "Berikutnya" : "Menunggu"} · radius ${Number(checkpoint.radius_meters || 15)} m${checkpoint.scanned_at ? ` · ${checkpoint.scanned_at}` : ""}`;
      item.append(title, detail);
      list.appendChild(item);
    });
  }
  function renderScans() {
    const list = qs("[data-gt-scans]");
    if (!list) return;
    const scans = Array.isArray(state.patrol?.recent_scans) ? [...state.patrol.recent_scans].reverse() : [];
    list.replaceChildren();
    const title = document.createElement("h3");
    title.textContent = "Scan ronde aktif";
    list.appendChild(title);
    if (!scans.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Belum ada scan pada ronde aktif.";
      list.appendChild(empty);
    }
    scans.slice(0, 20).forEach((scan) => {
      const row = document.createElement("div");
      row.className = "dsbev1-guard-tour-history-row";
      row.textContent = `${scan.timestamp || "-"} · #${Number(scan.checkpoint_sequence || 0)} ${scan.checkpoint_name || "Checkpoint"} · ${String(scan.method || "-").toUpperCase()} · ${scan.validation_status || "-"}${scan.gps_distance_m != null ? ` · ${Math.round(Number(scan.gps_distance_m))} m` : ""}${scan.note ? ` · ${scan.note}` : ""}`;
      list.appendChild(row);
    });
    const historyNode = qs("[data-gt-history]");
    if (!historyNode) return;
    historyNode.replaceChildren();
    const historyTitle = document.createElement("h3");
    historyTitle.textContent = "Ronde terbaru";
    historyNode.appendChild(historyTitle);
    const history = Array.isArray(state.patrol?.history) ? state.patrol.history : [];
    if (!history.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "Belum ada riwayat ronde.";
      historyNode.appendChild(empty);
    }
    history.slice(0, 5).forEach((tour) => {
      const row = document.createElement("div");
      row.className = "dsbev1-guard-tour-history-row";
      const route = (state.patrol.routes || []).find((item) => Number(item.id) === Number(tour.route_id));
      row.textContent = `${tour.date || "-"} · ${route?.name || "Route"} · Ronde ${Number(tour.round_no || 1)} · ${tour.status || "-"} · ${Number(tour.completed_checkpoints || 0)}/${Number(tour.total_checkpoints || 0)} titik`;
      historyNode.appendChild(row);
    });
  }
  function renderMap() {
    const el = document.getElementById("dsbev1GuardTourMap");
    if (!el) return;
    const points = (state.patrol?.checkpoints || []).filter((item) => Number.isFinite(Number(item.latitude)) && Number.isFinite(Number(item.longitude)));
    const site = state.patrol?.site || {};
    const hasSite = Number.isFinite(Number(site.latitude)) && Number.isFinite(Number(site.longitude));
    if (!window.L) {
      el.textContent = "Peta tidak tersedia. Aktifkan koneksi untuk memuat peta.";
      return;
    }
    if (!state.map) {
      el.replaceChildren();
      const center = points[0] || (hasSite ? site : { latitude: -6.2, longitude: 106.8 });
      state.map = window.L.map(el, { zoomControl: true }).setView([Number(center.latitude), Number(center.longitude)], 16);
      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 20, attribution: "&copy; OpenStreetMap" }).addTo(state.map);
      state.layers = window.L.layerGroup().addTo(state.map);
      state.userLayer = window.L.layerGroup().addTo(state.map);
    }
    state.layers.clearLayers();
    const coords = [];
    points.forEach((point) => {
      const latLng = [Number(point.latitude), Number(point.longitude)];
      coords.push(latLng);
      const color = point.status === "done" ? "#10b981" : point.status === "next" ? "#2563eb" : "#64748b";
      window.L.circle(latLng, { radius: Number(point.radius_meters || 15), color, fillColor: color, fillOpacity: 0.15, weight: 1.5 }).addTo(state.layers);
      window.L.marker(latLng).bindPopup(`<strong>#${Number(point.sequence_no || 0)} ${escapeHtml(point.name || "Checkpoint")}</strong><br>Radius ${Number(point.radius_meters || 15)} m`).addTo(state.layers);
    });
    if (coords.length > 1) window.L.polyline(coords, { color: "#2563eb", weight: 3, opacity: 0.8, dashArray: "6,6" }).addTo(state.layers);
    if (coords.length > 1) state.map.fitBounds(window.L.latLngBounds(coords), { padding: [28, 28], maxZoom: 19 });
    else if (coords.length === 1) state.map.setView(coords[0], 18);
    else if (hasSite) state.map.setView([Number(site.latitude), Number(site.longitude)], 16);
    renderUserPosition();
    window.setTimeout(() => state.map?.invalidateSize?.(), 120);
  }
  function renderUserPosition() {
    if (!state.userLayer || !state.position) return;
    state.userLayer.clearLayers();
    window.L.circleMarker([state.position.lat, state.position.lng], { radius: 8, color: "#1d4ed8", fillColor: "#60a5fa", fillOpacity: 0.95 }).bindPopup(`Posisi Anda · akurasi ±${Math.round(state.position.accuracy || 0)} m`).addTo(state.userLayer);
    const checkpoints = state.patrol?.checkpoints || [];
    const next = checkpoints.find((item) => item.status === "next") || checkpoints.find((item) => item.status === "pending");
    const gpsNode = qs("[data-gt-gps-status]");
    if (next && next.latitude != null && next.longitude != null) {
      const distance = Math.round(window.L.latLng(state.position.lat, state.position.lng).distanceTo([Number(next.latitude), Number(next.longitude)]));
      const radius = Number(next.radius_meters || 15);
      gpsNode.textContent = `Checkpoint #${next.sequence_no}: ${distance} m · radius ${radius} m · akurasi ±${Math.round(state.position.accuracy || 0)} m`;
    }
  }
  function render() {
    const patrol = state.patrol;
    if (!patrol) return;
    const progress = patrol.progress || {};
    const rounds = patrol.rounds || {};
    const route = patrol.route || routeFromState();
    const percent = Math.max(0, Math.min(100, Number(progress.percent || 0)));
    qs('[data-gt-kpi="status"]').textContent = String(patrol.status || "standby").replaceAll("_", " ");
    qs('[data-gt-kpi="progress"]').textContent = `${Number(progress.completed || 0)} / ${Number(progress.total || 0)}`;
    qs('[data-gt-kpi="round"]').textContent = `${Number(rounds.current || rounds.next_round || 0)} / ${Number(rounds.target || 0)}`;
    qs("[data-gt-site]").textContent = patrol.site_name ? `Site: ${patrol.site_name} · tanggal kerja ${patrol.business_date || "-"}` : "Site dan jadwal mengikuti Assignment aktif.";
    qs("[data-gt-progress-bar]").style.width = `${percent}%`;
    const routeMeta = qs("[data-gt-route-meta]");
    routeMeta.textContent = route ? `${Number(route.rounds_per_shift || 1)} ronde/shift · interval ${Number(route.round_interval_minutes || 0)} menit · SLA ${Number(route.sla_window_minutes || 0)} menit · ${route.require_gps ? "GPS wajib" : "GPS opsional"}` : "Route belum tersedia untuk shift ini.";
    const start = qs("[data-gt-start]");
    start.disabled = state.busy || !patrol.allowed?.can_start;
    start.textContent = patrol.tour?.id && String(patrol.tour?.status).toLowerCase() === "ongoing" ? "Ronde sedang berjalan" : `Mulai ronde ${Number(rounds.next_round || 1)}`;
    const submit = qs("[data-gt-submit]");
    submit.disabled = state.busy || !patrol.allowed?.can_scan;
    const selfieWrap = qs("[data-gt-selfie-wrap]");
    selfieWrap.hidden = !Boolean(route?.require_selfie);
    const gpsNode = qs("[data-gt-gps-status]");
    if (!state.position) gpsNode.textContent = route?.require_gps ? "Menunggu GPS presisi tinggi untuk validasi scan." : "GPS route bersifat opsional.";
    renderRouteSelect();
    renderCheckpoints();
    renderScans();
    renderMap();
    liveTimer();
    if (!patrol.checkin_exists) setStatus(qs("[data-gt-status]"), "Check-in diperlukan sebelum ronde dapat dimulai.", "info");
    else if (patrol.checkout_exists) setStatus(qs("[data-gt-status]"), "Shift sudah check-out; ronde tidak dapat dilanjutkan.", "info");
    else if (!route) setStatus(qs("[data-gt-status]"), "Belum ada route yang ditugaskan untuk shift ini.", "info");
    else setStatus(qs("[data-gt-status]"), "Data route dan checkpoint tersinkron dengan Monitoring Guard Tour Admin.", "success");
  }
  async function loadSetupRequests() {
    const list = qs("[data-gt-setup-requests]");
    if (!list || !core().hasCapability?.("guard_tour_setup")) return;
    const result = await core().safeFetch("/api/employee/guard_tour/setup/requests");
    list.replaceChildren();
    const heading = document.createElement("h3");
    heading.textContent = "Status pengajuan";
    list.appendChild(heading);
    const rows = result.data?.data?.items || [];
    if (!result.ok || !rows.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = result.ok ? "Belum ada pengajuan setup." : result.message;
      list.appendChild(empty);
      return;
    }
    rows.forEach((row) => {
      const item = document.createElement("div");
      item.className = "dsbev1-guard-tour-history-row";
      item.textContent = `${row.status_label} · ${row.action_label} · ${row.route_name} / ${row.checkpoint_name} · ${row.created_at || ""}`;
      if (row.status === "rejected" && row.id) {
        const clear = document.createElement("button");
        clear.type = "button";
        clear.className = "btn secondary btn-compact";
        clear.textContent = "Bersihkan";
        clear.addEventListener("click", async () => {
          const token = core().getCsrfToken?.();
          const response = await core().safeFetch(`/api/employee/guard_tour/setup/request/${Number(row.id)}/clear-rejected`, { method: "POST", headers: token ? { "X-CSRF-Token": token } : {} });
          if (response.ok) loadSetupRequests();
          else setStatus(qs("[data-gt-setup-status]"), response.message, "error");
        });
        item.appendChild(clear);
      }
      list.appendChild(item);
    });
  }
  async function loadStatus(preferredRouteId = "") {
    const routeId = String(preferredRouteId || qs("[data-gt-route]")?.value || state.routeId || "");
    const query = routeId ? `?route_id=${encodeURIComponent(routeId)}` : "";
    const result = await core().safeFetch(`/api/patrol/status${query}`);
    if (!result.ok || !result.data?.data) {
      setStatus(qs("[data-gt-status]"), result.message || "Gagal memuat Guard Tour.", "error");
      return false;
    }
    state.patrol = result.data.data;
    state.routeId = String(state.patrol.route?.id || routeId || state.patrol.routes?.[0]?.id || "");
    render();
    await loadSetupRequests();
    return true;
  }
  function getPosition(fresh = false) {
    if (!navigator.geolocation) return Promise.resolve(null);
    if (state.position && !fresh) return Promise.resolve(state.position);
    return new Promise((resolve) => navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy }),
      () => resolve(null), { enableHighAccuracy: true, maximumAge: 0, timeout: 12000 }
    ));
  }
  function startGpsWatch() {
    if (state.watchId !== null || !navigator.geolocation) return;
    state.watchId = navigator.geolocation.watchPosition((pos) => {
      state.position = { lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy };
      renderUserPosition();
    }, () => {
      if (!state.position) qs("[data-gt-gps-status]").textContent = "Izin GPS belum aktif atau sinyal belum tersedia.";
    }, { enableHighAccuracy: true, maximumAge: 0, timeout: 12000 });
  }
  function stopGpsWatch() {
    if (state.watchId !== null) navigator.geolocation?.clearWatch(state.watchId);
    state.watchId = null;
  }
  function stopCamera() {
    if (state.cameraLoop) window.clearInterval(state.cameraLoop);
    state.cameraLoop = null;
    state.cameraStream?.getTracks?.().forEach((track) => track.stop());
    state.cameraStream = null;
    const video = qs("[data-gt-video]");
    if (video) { video.pause(); video.srcObject = null; video.hidden = true; }
  }
  async function scanQrWithCamera() {
    const status = qs("[data-gt-scan-status]");
    const video = qs("[data-gt-video]");
    if (!window.BarcodeDetector || !navigator.mediaDevices?.getUserMedia) {
      setStatus(status, "Scanner QR kamera tidak didukung browser ini. Gunakan scanner eksternal atau masukkan kode manual.", "info");
      qs("[data-gt-scan-data]").focus();
      return;
    }
    try {
      stopCamera();
      state.cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
      video.srcObject = state.cameraStream;
      video.hidden = false;
      await video.play();
      const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
      setStatus(status, "Arahkan kamera ke QR checkpoint.", "info");
      state.cameraLoop = window.setInterval(async () => {
        if (!video.videoWidth) return;
        try {
          const codes = await detector.detect(video);
          const value = codes[0]?.rawValue;
          if (value) {
            qs("[data-gt-scan-data]").value = value;
            setStatus(status, "QR terbaca. Periksa kode lalu simpan scan.", "success");
            stopCamera();
          }
        } catch (_err) {}
      }, 450);
    } catch (_err) {
      stopCamera();
      setStatus(status, "Kamera tidak dapat dibuka. Periksa izin kamera atau masukkan kode manual.", "error");
    }
  }
  async function scanNfc() {
    const status = qs("[data-gt-scan-status]");
    if (!("NDEFReader" in window)) {
      setStatus(status, "Web NFC tidak didukung browser ini. Gunakan aplikasi NFC/scanner atau masukkan UID manual.", "info");
      qs("[data-gt-scan-data]").focus();
      return;
    }
    try {
      state.nfcAbort?.abort();
      state.nfcAbort = new AbortController();
      const reader = new window.NDEFReader();
      await reader.scan({ signal: state.nfcAbort.signal });
      setStatus(status, "Dekatkan perangkat ke tag NFC.", "info");
      reader.onreading = (event) => {
        let value = String(event.serialNumber || "").trim();
        if (!value && event.message?.records?.length) {
          const record = event.message.records[0];
          try { value = new TextDecoder().decode(record.data).trim(); } catch (_err) {}
        }
        if (value) {
          qs("[data-gt-scan-data]").value = value;
          setStatus(status, "Tag NFC terbaca. Periksa UID lalu simpan scan.", "success");
          state.nfcAbort?.abort();
        }
      };
      reader.onreadingerror = () => setStatus(status, "Tag NFC tidak dapat dibaca. Coba lagi atau masukkan UID manual.", "error");
    } catch (_err) {
      setStatus(status, "NFC tidak dapat dimulai. Gunakan UID manual atau scanner perangkat.", "error");
    }
  }
  async function startRound() {
    if (state.busy || !state.patrol?.allowed?.can_start) return;
    state.busy = true;
    render();
    const formData = new FormData();
    formData.set("route_id", String(qs("[data-gt-route]")?.value || state.routeId));
    appendCsrf(formData);
    const result = await core().safeFetch("/api/patrol/start", { method: "POST", body: formData });
    state.busy = false;
    setStatus(qs("[data-gt-status]"), result.message, result.ok ? "success" : "error");
    await loadStatus(state.routeId);
  }
  async function submitScan(event) {
    event.preventDefault();
    if (state.busy || !state.patrol?.allowed?.can_scan) return;
    const form = event.currentTarget;
    const route = routeFromState();
    const code = qs("[data-gt-scan-data]").value.trim();
    if (!code) { setStatus(qs("[data-gt-scan-status]"), "Kode QR atau UID NFC wajib diisi.", "error"); return; }
    const pos = route?.require_gps ? await getPosition(true) : state.position;
    if (route?.require_gps && !pos) { setStatus(qs("[data-gt-scan-status]"), "GPS wajib untuk route ini. Aktifkan izin lokasi lalu coba lagi.", "error"); return; }
    if (route?.require_selfie && !qs("[data-gt-selfie]").files?.length) { setStatus(qs("[data-gt-scan-status]"), "Ambil selfie sebelum mengirim scan.", "error"); return; }
    state.busy = true;
    render();
    const formData = new FormData(form);
    formData.set("method", route?.scan_mode || "qr");
    formData.set("tour_id", String(state.patrol.tour?.id || ""));
    formData.set("scan_proof", String(state.patrol.scan_proof?.value || ""));
    formData.set("client_request_id", idempotencyKey("dsbev1-guard-tour"));
    formData.set("device_time", new Date().toISOString());
    if (pos) {
      formData.set("lat", String(pos.lat));
      formData.set("lng", String(pos.lng));
      formData.set("accuracy", String(Math.round(pos.accuracy || 0)));
    }
    appendCsrf(formData);
    const result = await core().safeFetch("/api/patrol/scan", { method: "POST", body: formData });
    state.busy = false;
    setStatus(qs("[data-gt-scan-status]"), result.message, result.ok ? "success" : "error");
    if (result.ok) { qs("[data-gt-scan-data]").value = ""; qs("[data-gt-selfie]").value = ""; form.elements.note.value = ""; }
    await loadStatus(state.routeId);
  }
  async function captureSetupCoordinates() {
    const pos = await getPosition(true);
    if (!pos) { setStatus(qs("[data-gt-setup-status]"), "GPS belum tersedia. Aktifkan izin lokasi dan coba lagi.", "error"); return; }
    qs("[data-gt-latitude]").value = String(pos.lat);
    qs("[data-gt-longitude]").value = String(pos.lng);
    setStatus(qs("[data-gt-setup-status]"), `Koordinat siap · akurasi ±${Math.round(pos.accuracy || 0)} m.`, "success");
  }
  async function submitSetup(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    const body = Object.fromEntries(formData.entries());
    const isCheckpoint = body.setup_action === "checkpoint";
    const targetRoute = (state.patrol?.routes || []).find((route) => String(route.id) === String(body.route_id));
    body.require_gps = isCheckpoint ? Number(Boolean(targetRoute?.require_gps)) : (form.elements.require_gps.checked ? 1 : 0);
    body.require_selfie = isCheckpoint ? 0 : (form.elements.require_selfie.checked ? 1 : 0);
    body.strict_mode = isCheckpoint ? 0 : (form.elements.strict_mode.checked ? 1 : 0);
    if (body.require_gps && !body.latitude) await captureSetupCoordinates();
    if (body.require_gps && !qs("[data-gt-latitude]").value) return;
    body.latitude = qs("[data-gt-latitude]").value;
    body.longitude = qs("[data-gt-longitude]").value;
    const token = core().getCsrfToken?.();
    const result = await core().safeFetch("/api/employee/guard_tour/setup/request", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(token ? { "X-CSRF-Token": token } : {}) },
      body: JSON.stringify(body),
    });
    setStatus(qs("[data-gt-setup-status]"), result.message, result.ok ? "success" : "error");
    if (result.ok) { form.reset(); qs("[data-gt-latitude]").value = ""; qs("[data-gt-longitude]").value = ""; loadSetupRequests(); }
  }
  function updateSetupAction() {
    const isCheckpoint = qs("[data-gt-setup-action]")?.value === "checkpoint";
    qs("[data-gt-setup-route-select]")?.toggleAttribute("hidden", !isCheckpoint);
    qs("[data-gt-route-name]")?.toggleAttribute("hidden", isCheckpoint);
    qsa("[data-gt-new-route-options]").forEach((node) => node.toggleAttribute("hidden", isCheckpoint));
  }
  function exportCsv() {
    const routeId = qs("[data-gt-route]")?.value || "";
    const params = new URLSearchParams();
    if (routeId) params.set("route_id", routeId);
    const dateFrom = qs("[data-gt-date-from]")?.value;
    const dateTo = qs("[data-gt-date-to]")?.value;
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    window.location.assign(`/api/patrol/report/export?${params.toString()}`);
  }
  function init() {
    if (state.initialized) return;
    state.initialized = true;
    qs("[data-gt-refresh]")?.addEventListener("click", () => loadStatus(state.routeId));
    qs("[data-gt-route]")?.addEventListener("change", (event) => loadStatus(event.target.value));
    qs("[data-gt-start]")?.addEventListener("click", startRound);
    qs("[data-gt-scan]")?.addEventListener("submit", submitScan);
    qs("[data-gt-camera]")?.addEventListener("click", scanQrWithCamera);
    qs("[data-gt-nfc]")?.addEventListener("click", scanNfc);
    qs("[data-gt-export]")?.addEventListener("click", exportCsv);
    qs("[data-gt-setup]")?.addEventListener("submit", submitSetup);
    qs("[data-gt-setup-action]")?.addEventListener("change", updateSetupAction);
    qs("[data-gt-capture-setup-gps]")?.addEventListener("click", captureSetupCoordinates);
    updateSetupAction();
    if (!state.timer) state.timer = window.setInterval(liveTimer, 1000);
    if (isPaneVisible()) {
      startGpsWatch();
      if (core().hasCapability?.("guard_tour")) loadStatus();
    }
  }
  function isPaneVisible() { return !pane.hidden && pane.classList.contains("is-active") && document.visibilityState === "visible"; }
  document.addEventListener("DOMContentLoaded", init, { once: true });
  window.addEventListener("dsbev1:view-changed", (event) => {
    if (Number(event.detail?.pane) === 2) {
      init();
      startGpsWatch();
      loadStatus(state.routeId);
    } else {
      stopCamera();
      state.nfcAbort?.abort();
      stopGpsWatch();
    }
  });
  window.addEventListener("dsbev1:capabilities-updated", (event) => {
    if (event.detail?.guard_tour) loadStatus(state.routeId);
  });
  window.addEventListener("pagehide", () => { stopCamera(); stopGpsWatch(); state.nfcAbort?.abort(); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { stopCamera(); stopGpsWatch(); }
    else if (isPaneVisible()) { startGpsWatch(); loadStatus(state.routeId); }
  });
})();
