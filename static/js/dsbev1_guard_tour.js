/* DSBEV1 Guard Tour — online employee surface on the canonical patrol domain. */
(function () {
  "use strict";

  const pane = document.querySelector('[data-dsbev1-pane="guard-tour"]');
  if (!pane) return;
  const qs = (selector, root = pane) => root.querySelector(selector);
  const qsa = (selector, root = pane) => Array.from(root.querySelectorAll(selector));
  const core = () => window.DSBEV1Core || {};
  const SVG_NS = "http://www.w3.org/2000/svg";
  const reduceMotionQuery = window.matchMedia?.("(prefers-reduced-motion: reduce)") || null;
  const SIM_VIEW_W = 800;
  const SIM_VIEW_H = 502;
  const DEMO_SIM_NODES = [
    { seq: 1, shortCode: "CP-01", codeLabel: "CP-01 · GF Outdoor", name: "Jl. Bendungan Walahar", sub: "Perimeter Barat · Tier 0 · QR", x: 128, y: 316, lat: -6.21392, lng: 106.81724, radiusLabel: "15 m", radiusPx: 28, status: "done", qrKey: "key_v3", nfcTag: "-", bssid: "-", battery: "-", selfie: "Ya, wajib", checklist: ["Portal terkunci", "Lampu perimeter menyala"] },
    { seq: 2, shortCode: "CP-02", codeLabel: "CP-02 · GF Indoor", name: "Lobby & ATM BRI", sub: "Plaza BRI · Tier 1 · NFC / Wi-Fi", x: 264, y: 231, lat: -6.21355, lng: 106.81802, radiusLabel: "15 m (Indoor)", radiusPx: 28, status: "done", qrKey: "key_v3", nfcTag: "04:8F:2A:9C:11:52:80", bssid: "a4:2b:8c:10:01:0a", battery: "-", selfie: "Ya, wajib", checklist: ["Pintu kaca aman", "Resepsionis kosong bersih"] },
    { seq: 3, shortCode: "CP-03", codeLabel: "CP-03 · B1 Indoor", name: "Lapangan BRI & Panel B1", sub: "Utilitas · Tier 2 · BLE / DynQR", x: 416, y: 286, lat: -6.21378, lng: 106.81891, radiusLabel: "12 m (Indoor)", radiusPx: 24, status: "flagged", qrKey: "key_v4", nfcTag: "04:7C:19:4E:8A:22:10", bssid: "a4:2b:8c:10:01:0b", battery: "82%", selfie: "Ya, wajib", checklist: ["Panel bebas bau panas", "APAR tekanan hijau"] },
    { seq: 4, shortCode: "CP-04", codeLabel: "CP-04 · GF Indoor", name: "Koridor Mori Tower", sub: "Area Timur · Tier 2 · BLE / DynQR", x: 592, y: 321, lat: -6.21388, lng: 106.81996, radiusLabel: "10 m (Indoor)", radiusPx: 22, status: "next", qrKey: "key_v4", nfcTag: "04:3A:9B:61:FF:04:19", bssid: "a4:2b:8c:10:02:1c", battery: "31%", selfie: "Ya, wajib", checklist: ["Segel pintu utuh", "Suhu ruang normal"] },
    { seq: 5, shortCode: "CP-05", codeLabel: "CP-05 · GF Outdoor", name: "Jl. Bendungan Hilir Timur", sub: "Perimeter Timur · Tier 0 · QR", x: 704, y: 141, lat: -6.21318, lng: 106.82048, radiusLabel: "18 m", radiusPx: 34, status: "pending", qrKey: "key_v3", nfcTag: "-", bssid: "-", battery: "-", selfie: "Opsional", checklist: ["Rolling door rapat", "CCTV sorot aktif"] },
    { seq: 6, shortCode: "CP-06", codeLabel: "CP-06 · GF Outdoor", name: "Perimeter Utara Gg. II", sub: "Area Utara · Tier 1 · NFC / Wi-Fi", x: 472, y: 131, lat: -6.21304, lng: 106.81912, radiusLabel: "15 m", radiusPx: 28, status: "pending", qrKey: "key_v3", nfcTag: "-", bssid: "a4:2b:8c:10:01:0a", battery: "-", selfie: "Opsional", checklist: ["Jalur bebas barang", "Pintu darurat tidak diganjal"] },
  ];
  const state = {
    patrol: null,
    routeId: "",
    stageTab: "simulation",
    map: null,
    layers: null,
    userLayer: null,
    position: null,
    watchId: null,
    timer: null,
    cameraStream: null,
    cameraLoop: null,
    nfcAbort: null,
    initialized: false,
    busy: false,
    sim: {
      progress: 22,
      walkPhase: 0,
      playing: !(reduceMotionQuery?.matches),
      speed: 1,
      rafId: null,
      lastTs: 0,
      selectedIndex: 3,
      manualSelection: false,
      simulatedDoneSeqs: new Set(),
      layers: { drone: true, satelit: true, radius: true, sinyal: true },
      night: false,
      scenario: "normal",
      sosResponders: 0,
      usingLiveData: false,
      nodes: DEMO_SIM_NODES.map((item) => ({ ...item })),
      guards: [
        { name: "Budi Santoso", offset: 0, uniform: "#112437", accent: "#C7922E" },
        { name: "Rama Pratama", offset: 0.52, uniform: "#1E4D6B", accent: "#38BDF8" },
      ],
      guardSprites: [],
      trailDots: [],
    },
  };
  const SCENARIO_PRESETS = {
    normal: {
      night: false,
      progress: 14,
      selectedIndex: 1,
      statusLabel: "PATROLI NORMAL",
      statusClass: "",
      slaText: "SLA 98% · Anti-Fake GPS Aktif",
      logs: [
        ["22:00", "Ronde dimulai dari Pos Utama"],
        ["22:04", "CP-01 Valid GPS ±4m + Gate IN B 1234 XYZ"],
        ["22:07", "Handover Shift OK · HT ✓ Senter ✓ Kunci ✓"],
      ],
    },
    night: {
      night: true,
      progress: 42,
      selectedIndex: 2,
      statusLabel: "NIGHT PATROL",
      statusClass: "is-night",
      slaText: "Shift Malam · Sorot Senter & CCTV Aktif",
      logs: [
        ["01:10", "Mode Malam aktif · senter & CCTV perimeter nyala"],
        ["01:14", "CP-03 Basement B1: Sinyal offline, data aman di HP"],
        ["01:16", "Keluar basement · Data tersinkron ke server ✓"],
      ],
    },
    sos: {
      night: true,
      progress: 44,
      selectedIndex: 2,
      statusLabel: "EMERGENCY SOS",
      statusClass: "is-sos",
      slaText: "DISPATCH AKTIF · Respon Back-up < 1 Menit",
      logs: [
        ["02:14", "SOS dipicu di CP-03 Panel B1 · GPS terkunci ±4m"],
        ["02:14", "Alert terkirim ke Danru / Rekan + Room Kejadian"],
        ["02:15", "Danru / Rekan bergerak cepat menuju titik SOS · Bukti siap"],
      ],
    },
  };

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
        const option = new Option("Tidak ada route aktif", "");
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
  function isLiveMapActive() { return state.stageTab === "live-map"; }
  function isSimTabActive() { return state.stageTab === "simulation"; }
  function svgEl(tag, attrs = {}, text = "") {
    const el = document.createElementNS(SVG_NS, tag);
    Object.entries(attrs).forEach(([key, val]) => {
      if (val !== undefined && val !== null) el.setAttribute(key, String(val));
    });
    if (text) el.textContent = text;
    return el;
  }
  function simColors(status) {
    if (status === "done") return { fill: "#10b981", stroke: "#34d399", badgeText: "Selesai", badgeClass: "is-done" };
    if (status === "next") return { fill: "#2563eb", stroke: "#60a5fa", badgeText: "Berikutnya", badgeClass: "is-next" };
    if (status === "flagged") return { fill: "#ef4444", stroke: "#f87171", badgeText: "Flagged", badgeClass: "is-flagged" };
    return { fill: "#475569", stroke: "#94a3b8", badgeText: "Menunggu", badgeClass: "is-pending" };
  }
  function currentOfficerName() {
    const profileName = document.getElementById("profileFullName")?.textContent?.trim();
    if (profileName && profileName !== "-") return profileName;
    const email = String(document.body?.dataset?.email || "").trim();
    if (email && email.includes("@")) return email.split("@")[0].replace(/[._-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    return "Petugas Patroli";
  }
  function projectLiveCheckpoints(checkpoints, route) {
    const count = checkpoints.length;
    const validGeo = checkpoints.filter((cp) => Number.isFinite(Number(cp.latitude)) && Number.isFinite(Number(cp.longitude)));
    const lats = validGeo.map((cp) => Number(cp.latitude));
    const lngs = validGeo.map((cp) => Number(cp.longitude));
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats);
    const minLng = Math.min(...lngs);
    const maxLng = Math.max(...lngs);
    const hasSpread = validGeo.length >= 2 && (maxLat - minLat > 0.00003 || maxLng - minLng > 0.00003);
    const scanMode = String(route?.scan_mode || "qr").toUpperCase();
    return checkpoints.map((cp, idx) => {
      let x = SIM_VIEW_W / 2;
      let y = SIM_VIEW_H / 2;
      if (hasSpread && Number.isFinite(Number(cp.latitude)) && Number.isFinite(Number(cp.longitude))) {
        const nx = (Number(cp.longitude) - minLng) / Math.max(maxLng - minLng, 0.00005);
        const ny = 1 - (Number(cp.latitude) - minLat) / Math.max(maxLat - minLat, 0.00005);
        x = Math.round(112 + nx * 576);
        y = Math.round(90 + ny * 316);
      } else if (count > 1) {
        const angle = (Math.PI * 2 * idx) / count + Math.PI * 0.72;
        x = Math.round(400 + Math.cos(angle) * 248);
        y = Math.round(251 + Math.sin(angle) * 148);
      }
      const seq = Number(cp.sequence_no || idx + 1);
      const rawStatus = String(cp.status || "pending").toLowerCase();
      const simDone = state.sim.simulatedDoneSeqs.has(seq);
      const effectiveStatus = simDone ? "done" : (rawStatus === "done" || rawStatus === "next" ? rawStatus : "pending");
      const radiusM = Number(cp.radius_meters || 15);
      const checklist = Array.isArray(cp.checklist) && cp.checklist.length ? cp.checklist.map((item) => typeof item === "string" ? item : (item?.label || item?.name || "Verifikasi area")) : ["Segel & akses titik aman", "Validasi GPS & bukti scan"];
      return {
        seq,
        shortCode: `CP-${String(seq).padStart(2, "0")}`,
        codeLabel: `CP-${String(seq).padStart(2, "0")} · ${route?.name || "Route"}`,
        name: cp.name || `Checkpoint ${seq}`,
        sub: `${state.patrol?.site_name || "Site Aktif"} · ${scanMode}${route?.strict_mode ? " · Ketat" : ""}`,
        x,
        y,
        lat: Number.isFinite(Number(cp.latitude)) ? Number(cp.latitude) : -6.21355,
        lng: Number.isFinite(Number(cp.longitude)) ? Number(cp.longitude) : 106.81891,
        radiusLabel: `${radiusM} m`,
        radiusPx: Math.max(20, Math.min(54, Math.round(radiusM * 1.9))),
        status: effectiveStatus,
        qrKey: scanMode === "QR" ? "HMAC aktif" : "NFC UID",
        nfcTag: cp.marker_value ? String(cp.marker_value).slice(0, 22) : (cp.marker_ready ? "Terdaftar" : "Menunggu tag"),
        bssid: route?.require_gps ? "GPS Wajib" : "GPS Opsional",
        battery: cp.marker_ready ? "Siap scan" : "Perlu setup",
        selfie: route?.require_selfie ? "Ya, wajib" : "Opsional",
        checklist,
      };
    });
  }
  function effectiveSimStatus(node) {
    if (state.sim.simulatedDoneSeqs.has(node.seq)) return "done";
    return node.status;
  }
  function interpolateRoutePoint(percent) {
    const nodes = state.sim.nodes;
    if (!nodes.length) return { x: SIM_VIEW_W / 2, y: SIM_VIEW_H / 2, lat: -6.21355, lng: 106.81891, segIndex: 0, headingDeg: 0 };
    if (nodes.length === 1) return { x: nodes[0].x, y: nodes[0].y, lat: nodes[0].lat, lng: nodes[0].lng, segIndex: 0, headingDeg: 0 };
    const totalSegs = nodes.length;
    const lengths = [];
    let totalLen = 0;
    for (let i = 0; i < totalSegs; i++) {
      const a = nodes[i];
      const b = nodes[(i + 1) % totalSegs];
      const len = Math.hypot(b.x - a.x, b.y - a.y);
      lengths.push(len);
      totalLen += len;
    }
    if (totalLen <= 0) return { x: nodes[0].x, y: nodes[0].y, lat: nodes[0].lat, lng: nodes[0].lng, segIndex: 0, headingDeg: 0 };
    const norm = ((percent % 100) + 100) % 100 / 100;
    let dist = norm * totalLen;
    for (let i = 0; i < totalSegs; i++) {
      const segLen = lengths[i];
      if (dist <= segLen || i === totalSegs - 1) {
        const localT = segLen > 0 ? dist / segLen : 0;
        const a = nodes[i];
        const b = nodes[(i + 1) % totalSegs];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        return {
          x: a.x + dx * localT,
          y: a.y + dy * localT,
          lat: a.lat + (b.lat - a.lat) * localT,
          lng: a.lng + (b.lng - a.lng) * localT,
          segIndex: i,
          headingDeg: (Math.atan2(dy, dx) * 180) / Math.PI,
        };
      }
      dist -= segLen;
    }
    return { x: nodes[0].x, y: nodes[0].y, lat: nodes[0].lat, lng: nodes[0].lng, segIndex: 0, headingDeg: 0 };
  }
  function renderSimulationInspector() {
    const nodes = state.sim.nodes;
    if (!nodes.length) return;
    const idx = Math.max(0, Math.min(nodes.length - 1, state.sim.selectedIndex));
    const cp = nodes[idx];
    const status = effectiveSimStatus(cp);
    const theme = simColors(status);
    const codeNode = qs("[data-gt-sim-cp-code]");
    const badgeNode = qs("[data-gt-sim-cp-status]");
    const nameNode = qs("[data-gt-sim-cp-name]");
    const subNode = qs("[data-gt-sim-cp-sub]");
    if (codeNode) codeNode.textContent = cp.codeLabel;
    if (badgeNode) {
      badgeNode.textContent = theme.badgeText;
      badgeNode.className = `dsbev1-gt-sim-cp-badge ${theme.badgeClass}`;
    }
    if (nameNode) nameNode.textContent = cp.name;
    if (subNode) subNode.textContent = cp.sub;
    const specMap = { radius: cp.radiusLabel, qr: cp.qrKey, nfc: cp.nfcTag, bssid: cp.bssid, battery: cp.battery, selfie: cp.selfie };
    Object.entries(specMap).forEach(([key, val]) => {
      const el = qs(`[data-gt-sim-spec="${key}"]`);
      if (el) el.textContent = val;
    });
    const list = qs("[data-gt-sim-checklist]");
    if (list) {
      list.replaceChildren();
      cp.checklist.forEach((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        list.appendChild(li);
      });
    }
  }
  function updateGuardSprite(sprite, x, y, headingDeg, walkPhase, scale, isMoving) {
    const amp = isMoving ? 1 : 0.08;
    const stride = Math.sin(walkPhase) * 6.8 * amp;
    const armSwing = -stride * 0.78;
    const shoulderSway = Math.sin(walkPhase) * 4.5 * amp;
    const headBob = Math.cos(walkPhase * 2) * 0.45 * amp;
    sprite.root.setAttribute("transform", `translate(${x.toFixed(1)}, ${y.toFixed(1)}) scale(${scale.toFixed(2)})`);
    sprite.body.setAttribute("transform", `rotate(${headingDeg.toFixed(1)})`);
    sprite.cone.setAttribute("fill-opacity", isMoving ? "0.24" : "0.12");
    sprite.feetGroup.setAttribute("transform", `rotate(${(shoulderSway * 0.4).toFixed(2)})`);
    sprite.leftFoot.setAttribute("cx", stride.toFixed(2));
    sprite.rightFoot.setAttribute("cx", (-stride).toFixed(2));
    sprite.torsoGroup.setAttribute("transform", `rotate(${shoulderSway.toFixed(2)})`);
    sprite.leftArm.setAttribute("transform", `translate(${armSwing.toFixed(2)}, -10.2)`);
    sprite.rightArm.setAttribute("transform", `translate(${(-armSwing).toFixed(2)}, 10.2)`);
    sprite.headGroup.setAttribute("transform", `translate(${headBob.toFixed(2)}, 0)`);
  }
  function syncNightAndScenarioDom() {
    const viewport = qs("#dsbev1GuardTourSimViewport");
    const preset = SCENARIO_PRESETS[state.sim.scenario] || SCENARIO_PRESETS.normal;
    if (viewport) {
      viewport.setAttribute("data-sim-night", state.sim.night ? "1" : "0");
      viewport.setAttribute("data-sim-scenario", state.sim.scenario);
    }
    const nightBtn = qs("[data-gt-sim-night-toggle]");
    if (nightBtn) nightBtn.setAttribute("aria-pressed", state.sim.night ? "true" : "false");
    qsa("[data-gt-sim-scenario]").forEach((btn) => {
      btn.setAttribute("aria-pressed", btn.dataset.gtSimScenario === state.sim.scenario ? "true" : "false");
    });
    const modePill = qs("[data-gt-sim-mode-pill]");
    if (modePill) {
      if (state.sim.scenario === "sos") modePill.textContent = "SOS Dispatch";
      else if (state.sim.night) modePill.textContent = "Night Patrol";
      else modePill.textContent = state.sim.layers.satelit ? "Drone-View" : "Taktis";
    }
    const teleStatus = qs("[data-gt-sim-tele-status]");
    const teleSla = qs("[data-gt-sim-tele-sla]");
    const ticker = qs("[data-gt-sim-ticker]");
    if (teleStatus) {
      teleStatus.textContent = state.sim.night && state.sim.scenario === "normal" ? "PATROLI MALAM" : preset.statusLabel;
      teleStatus.className = `dsbev1-gt-sim-tele-pill${state.sim.scenario === "sos" ? " is-sos" : (state.sim.night ? " is-night" : "")}`;
    }
    if (teleSla) teleSla.textContent = preset.slaText;
    if (ticker) {
      ticker.replaceChildren();
      preset.logs.forEach(([tm, msg]) => {
        const li = document.createElement("li");
        const s1 = document.createElement("span");
        s1.textContent = tm;
        const s2 = document.createElement("span");
        s2.textContent = msg;
        li.append(s1, s2);
        ticker.appendChild(li);
      });
    }
  }
  function renderSimulationNightAndOpsProps() {
    const nightLayer = qs("[data-sim-night-layer]");
    const opsLayer = qs("[data-sim-ops-props-layer]");
    const nodes = state.sim.nodes;
    if (nightLayer) {
      nightLayer.replaceChildren();
      nightLayer.appendChild(svgEl("rect", { width: SIM_VIEW_W, height: SIM_VIEW_H, fill: "#030A18", "fill-opacity": 0.64 }));
      nodes.forEach((node) => {
        nightLayer.appendChild(svgEl("circle", { cx: node.x, cy: node.y, r: Math.max(26, node.radiusPx + 14), fill: "url(#gtSimLampGlowGrad)" }));
      });
      const cctvNode = nodes[4] || nodes[nodes.length - 1];
      if (cctvNode) {
        const cg = svgEl("g", { transform: `translate(${cctvNode.x}, ${cctvNode.y})` });
        const sweep = svgEl("g", { class: "dsbev1-gt-sim-cctv-sweep" });
        sweep.appendChild(svgEl("path", { d: "M 0 0 L -78 -26 A 84 84 0 0 1 -78 26 Z", fill: "#38BDF8", "fill-opacity": 0.24 }));
        cg.appendChild(sweep);
        cg.appendChild(svgEl("circle", { cx: 0, cy: 0, r: 4, fill: "#38BDF8", stroke: "#ffffff", "stroke-width": 1.2 }));
        nightLayer.appendChild(cg);
      }
    }
    if (opsLayer && nodes.length) {
      opsLayer.replaceChildren();
      const gateNode = nodes[0];
      const gx = gateNode.x - 32;
      const gy = gateNode.y - 26;
      const gg = svgEl("g", { transform: `translate(${gx}, ${gy})` });
      gg.appendChild(svgEl("rect", { x: -12, y: -7, width: 24, height: 14, rx: 3.5, fill: "#0F2947", stroke: "#34D399", "stroke-width": 1.2 }));
      gg.appendChild(svgEl("text", { x: 0, y: 2.5, "text-anchor": "middle", fill: "#A7F3D0", "font-size": 7.4, "font-weight": 800 }, "GATE"));
      opsLayer.appendChild(gg);
      if (nodes[1]) {
        const hx = nodes[1].x + 32;
        const hy = nodes[1].y - 26;
        const hg = svgEl("g", { transform: `translate(${hx}, ${hy})` });
        hg.appendChild(svgEl("rect", { x: -16, y: -7, width: 32, height: 14, rx: 3.5, fill: "#1E293B", stroke: "#FBBF24", "stroke-width": 1.1 }));
        hg.appendChild(svgEl("text", { x: 0, y: 2.5, "text-anchor": "middle", fill: "#FDE68A", "font-size": 7.1, "font-weight": 800 }, "POS 1"));
        opsLayer.appendChild(hg);
      }
    }
  }
  function updateSimulationSosAndBanner(primaryPt, backupPt) {
    const sosLayer = qs("[data-sim-sos-layer]");
    if (sosLayer) {
      if (state.sim.scenario === "sos") {
        if (!sosLayer.firstChild) {
          const pulseOuter = svgEl("circle", { cx: 0, cy: 0, r: 44, fill: "url(#gtSimEmergencyGrad)", class: "dsbev1-gt-sim-sos-pulse" });
          const pulseInner = svgEl("circle", { cx: 0, cy: 0, r: 22, fill: "none", stroke: "#EF4444", "stroke-width": 2.2 });
          const link = svgEl("line", { x1: 0, y1: 0, x2: 0, y2: 0, stroke: "#EF4444", "stroke-width": 2.6, "stroke-dasharray": "6 4", class: "dsbev1-gt-sim-route-flow" });
          const tag = svgEl("g", {});
          tag.appendChild(svgEl("rect", { x: -24, y: 18, width: 48, height: 15, rx: 4, fill: "#DC2626", stroke: "#FFFFFF", "stroke-width": 1 }));
          tag.appendChild(svgEl("text", { x: 0, y: 28.5, "text-anchor": "middle", fill: "#FFFFFF", "font-size": 8.5, "font-weight": 900 }, "SOS"));
          sosLayer.append(pulseOuter, pulseInner, link, tag);
          sosLayer._parts = { pulseOuter, pulseInner, link, tag };
        }
        const parts = sosLayer._parts;
        parts.pulseOuter.setAttribute("cx", primaryPt.x.toFixed(1));
        parts.pulseOuter.setAttribute("cy", primaryPt.y.toFixed(1));
        parts.pulseInner.setAttribute("cx", primaryPt.x.toFixed(1));
        parts.pulseInner.setAttribute("cy", primaryPt.y.toFixed(1));
        parts.tag.setAttribute("transform", `translate(${primaryPt.x.toFixed(1)}, ${primaryPt.y.toFixed(1)})`);
        if (backupPt) {
          parts.link.setAttribute("x1", primaryPt.x.toFixed(1));
          parts.link.setAttribute("y1", primaryPt.y.toFixed(1));
          parts.link.setAttribute("x2", backupPt.x.toFixed(1));
          parts.link.setAttribute("y2", backupPt.y.toFixed(1));
          parts.link.style.display = "";
        } else {
          parts.link.style.display = "none";
        }
      } else if (sosLayer.firstChild) {
        sosLayer.replaceChildren();
        sosLayer._parts = null;
      }
    }
    const banner = qs("[data-gt-sim-banner]");
    const bannerText = qs("[data-gt-sim-banner-text]");
    if (banner && bannerText) {
      let msg = "GPS Valid ±4m · QR/NFC Cocok";
      let cls = "";
      const p = state.sim.progress;
      if (state.sim.scenario === "sos") {
        const dist = backupPt ? Math.max(8, Math.round(Math.hypot(backupPt.x - primaryPt.x, backupPt.y - primaryPt.y) * 0.6)) : 18;
        msg = `SOS AKTIF · Danru / Rekan Menuju Lokasi (${dist}m)`;
        cls = "is-sos";
      } else if (p < 18) {
        msg = "Gate IN · B 1234 XYZ · Tamu Gudang";
      } else if (p < 36) {
        msg = "Handover OK · HT ✓ Senter ✓ Kunci ✓";
      } else if (p < 62) {
        msg = state.sim.night ? "Basement B1 · Tersimpan Offline -> Sync ✓" : "Basement B1 Indoor · NFC Terverifikasi";
        cls = state.sim.night ? "is-warn" : "";
      } else if (state.sim.night) {
        msg = "Patroli Malam · Sorot Senter & CCTV Aktif";
      }
      bannerText.textContent = msg;
      banner.className = `dsbev1-gt-sim-hud-banner${cls ? ` ${cls}` : ""}`;
    }
  }
  function applyScenarioPreset(key, options = {}) {
    const presetKey = key in SCENARIO_PRESETS ? key : "normal";
    const preset = SCENARIO_PRESETS[presetKey];
    state.sim.scenario = presetKey;
    if (options.keepNight !== true) state.sim.night = Boolean(preset.night);
    state.sim.manualSelection = false;
    state.sim.progress = preset.progress;
    state.sim.walkPhase = (preset.progress / 100) * 52;
    state.sim.selectedIndex = Math.min(state.sim.nodes.length - 1, preset.selectedIndex);
    state.sim.playing = true;
    syncSimulationPlayButton();
    syncNightAndScenarioDom();
    renderSimulationAll();
    startSimLoop();
  }
  function updateSimulationFrame() {
    const pct = Math.round(state.sim.progress);
    const pctNode = qs("[data-gt-sim-pct]");
    const scrubber = qs("[data-gt-sim-scrubber]");
    const coordsNode = qs("[data-gt-sim-coords]");
    const svg = qs("#dsbev1GuardTourSimSvg");
    const zoomTag = qs("[data-gt-sim-zoom-tag]");
    const scaleLabel = qs("[data-gt-sim-scale-label]");
    if (pctNode) pctNode.textContent = `${pct}%`;
    if (scrubber && document.activeElement !== scrubber) scrubber.value = String(state.sim.progress.toFixed(1));
    const primaryPt = interpolateRoutePoint(state.sim.progress);
    if (coordsNode) coordsNode.textContent = `${primaryPt.lat.toFixed(5)}, ${primaryPt.lng.toFixed(5)}`;
    const followDrone = state.sim.layers.drone;
    const zoomFactor = followDrone ? 1.85 : 1;
    if (svg) {
      const vbW = SIM_VIEW_W / zoomFactor;
      const vbH = SIM_VIEW_H / zoomFactor;
      const vbX = followDrone ? Math.max(0, Math.min(SIM_VIEW_W - vbW, primaryPt.x - vbW / 2)) : 0;
      const vbY = followDrone ? Math.max(0, Math.min(SIM_VIEW_H - vbH, primaryPt.y - vbH / 2)) : 0;
      svg.setAttribute("viewBox", `${vbX.toFixed(2)} ${vbY.toFixed(2)} ${vbW.toFixed(2)} ${vbH.toFixed(2)}`);
    }
    if (zoomTag) zoomTag.hidden = !followDrone;
    if (scaleLabel) scaleLabel.textContent = followDrone ? "14 m" : "25 m";
    state.sim.trailDots.forEach((dotEl, idx) => {
      const pos = interpolateRoutePoint(state.sim.progress - (idx + 1) * 1.15);
      dotEl.setAttribute("cx", pos.x.toFixed(1));
      dotEl.setAttribute("cy", pos.y.toFixed(1));
    });
    let backupPt = null;
    state.sim.guards.forEach((guard, idx) => {
      const sprite = state.sim.guardSprites[idx];
      if (!sprite) return;
      let pos;
      if (idx > 0 && state.sim.scenario === "sos") {
        const basePos = interpolateRoutePoint((state.sim.progress + guard.offset * 100) % 100);
        const approach = 0.25 + 0.65 * Math.abs(Math.sin((state.sim.walkPhase * 0.14)));
        const bx = basePos.x + (primaryPt.x - basePos.x) * approach;
        const by = basePos.y + (primaryPt.y - basePos.y) * approach;
        pos = { x: bx, y: by, headingDeg: (Math.atan2(primaryPt.y - basePos.y, primaryPt.x - basePos.x) * 180) / Math.PI };
        backupPt = pos;
      } else {
        pos = idx === 0 ? primaryPt : interpolateRoutePoint((state.sim.progress + guard.offset * 100) % 100);
        if (idx > 0) backupPt = pos;
      }
      if (state.sim.night) {
        sprite.cone.setAttribute("d", "M 10 0 L 94 -28 A 98 98 0 0 1 94 28 Z");
        sprite.cone.setAttribute("fill", "url(#gtSimFlashlightGrad)");
        sprite.cone.setAttribute("fill-opacity", "0.95");
      } else {
        sprite.cone.setAttribute("d", "M 10 0 L 44 -16 A 46 46 0 0 1 44 16 Z");
        sprite.cone.setAttribute("fill", guard.accent);
        sprite.cone.setAttribute("fill-opacity", state.sim.playing ? "0.24" : "0.12");
      }
      const scale = followDrone ? (idx === 0 ? 1.12 : 1.02) : (idx === 0 ? 1.32 : 1.18);
      updateGuardSprite(sprite, pos.x, pos.y, pos.headingDeg, state.sim.walkPhase + idx * 2.1, scale, state.sim.playing);
    });
    updateSimulationSosAndBanner(primaryPt, backupPt);
    const trail = qs("[data-sim-active-trail]");
    if (trail && state.sim.nodes.length > 1) {
      const segs = state.sim.nodes.length;
      const passed = Math.floor((state.sim.progress / 100) * segs);
      const pts = state.sim.nodes.slice(0, passed + 1).map((n) => `${n.x},${n.y}`);
      pts.push(`${primaryPt.x.toFixed(1)},${primaryPt.y.toFixed(1)}`);
      trail.setAttribute("points", pts.join(" "));
    }
    if (!state.sim.manualSelection && state.sim.nodes.length) {
      const targetIdx = (primaryPt.segIndex + 1) % state.sim.nodes.length;
      if (targetIdx !== state.sim.selectedIndex) {
        state.sim.selectedIndex = targetIdx;
        renderSimulationStageNodes();
        renderSimulationInspector();
      }
    }
  }
  function renderSimulationStageNodes() {
    const radiusLayer = qs("[data-sim-radius-layer]");
    const sinyalLayer = qs("[data-sim-sinyal-layer]");
    const routeLayer = qs("[data-sim-route-layer]");
    const nodesLayer = qs("[data-sim-nodes-layer]");
    if (!radiusLayer || !sinyalLayer || !routeLayer || !nodesLayer) return;
    radiusLayer.replaceChildren();
    sinyalLayer.replaceChildren();
    routeLayer.replaceChildren();
    nodesLayer.replaceChildren();
    const nodes = state.sim.nodes;
    if (!nodes.length) return;
    if (nodes.length > 1) {
      const d = nodes.map((n, i) => `${i === 0 ? "M" : "L"} ${n.x} ${n.y}`).join(" ") + " Z";
      routeLayer.appendChild(svgEl("path", { d, fill: "none", stroke: "#0B1722", "stroke-width": 5.4, "stroke-opacity": 0.55, "stroke-linecap": "round", "stroke-linejoin": "round" }));
      routeLayer.appendChild(svgEl("path", { class: "dsbev1-gt-sim-route-flow", d, fill: "none", stroke: "#ffffff", "stroke-width": 2.4, "stroke-dasharray": "8 6", "stroke-linecap": "round", "stroke-linejoin": "round" }));
      routeLayer.appendChild(svgEl("polyline", { "data-sim-active-trail": "1", points: `${nodes[0].x},${nodes[0].y}`, fill: "none", stroke: "#34d399", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round", opacity: 0.85 }));
    }
    nodes.forEach((node, idx) => {
      const status = effectiveSimStatus(node);
      const colors = simColors(status);
      const isSelected = idx === state.sim.selectedIndex;
      radiusLayer.appendChild(svgEl("circle", { cx: node.x, cy: node.y, r: node.radiusPx, fill: colors.fill, "fill-opacity": isSelected ? 0.28 : 0.16, stroke: colors.stroke, "stroke-width": isSelected ? 2.2 : 1.4, "stroke-dasharray": status === "pending" ? "4 3" : null }));
      if (status === "next" || status === "flagged" || isSelected) {
        sinyalLayer.appendChild(svgEl("circle", { class: "dsbev1-gt-sim-sinyal-pulse", cx: node.x, cy: node.y, r: node.radiusPx + 12, fill: "url(#gtSimBleGrad)", stroke: "#60A5FA", "stroke-opacity": 0.65, "stroke-width": 1.4, "stroke-dasharray": "3 3" }));
      }
      const g = svgEl("g", { class: "dsbev1-gt-sim-node", tabindex: "0", role: "button", "aria-label": `${node.shortCode} ${node.name} (${colors.badgeText})` });
      g.appendChild(svgEl("circle", { cx: node.x, cy: node.y, r: 24, fill: "transparent" }));
      if (isSelected) g.appendChild(svgEl("circle", { cx: node.x, cy: node.y, r: 17, fill: "#ffffff", "fill-opacity": 0.95, stroke: "#112437", "stroke-width": 2.2 }));
      g.appendChild(svgEl("circle", { cx: node.x, cy: node.y, r: 11.5, fill: colors.fill, stroke: "#ffffff", "stroke-width": 2.2, filter: "url(#gtSimSoftShadow)" }));
      g.appendChild(svgEl("text", { x: node.x, y: node.y + 3.5, "text-anchor": "middle", fill: "#ffffff", "font-size": 10, "font-weight": 800 }, String(node.seq)));
      if (status === "flagged") {
        g.appendChild(svgEl("circle", { cx: node.x + 10, cy: node.y - 10, r: 6.5, fill: "#dc2626", stroke: "#ffffff", "stroke-width": 1.4 }));
        g.appendChild(svgEl("text", { x: node.x + 10, y: node.y - 6.5, "text-anchor": "middle", fill: "#ffffff", "font-size": 9, "font-weight": 900 }, "!"));
      }
      const pillW = Math.max(52, node.shortCode.length * 7.2 + 12);
      g.appendChild(svgEl("rect", { x: node.x - pillW / 2, y: node.y + 14.5, width: pillW, height: 16, rx: 4, fill: isSelected ? "#112437" : "#ffffff", "fill-opacity": 0.95, stroke: isSelected ? "#C7922E" : "#CBD6D2", "stroke-width": 0.9 }));
      g.appendChild(svgEl("text", { x: node.x, y: node.y + 25.5, "text-anchor": "middle", fill: isSelected ? "#ffffff" : "#13202A", "font-size": 8.8, "font-weight": 800 }, node.shortCode));
      const selectNode = () => {
        state.sim.manualSelection = true;
        state.sim.selectedIndex = idx;
        renderSimulationStageNodes();
        renderSimulationInspector();
      };
      g.addEventListener("click", selectNode);
      g.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          selectNode();
        }
      });
      nodesLayer.appendChild(g);
    });
  }
  function createGuardSpriteGroup(guard) {
    const root = svgEl("g", { "aria-label": `Petugas berjalan ${guard.name}` });
    root.appendChild(svgEl("circle", { r: 19, fill: "none", stroke: "#ffffff", "stroke-width": 1.8, "stroke-opacity": 0.85, class: "dsbev1-gt-sim-sinyal-pulse" }));
    root.appendChild(svgEl("circle", { r: 17, fill: "#112437", "fill-opacity": 0.22, stroke: guard.accent, "stroke-width": 1.4, "stroke-opacity": 0.72 }));

    const body = svgEl("g", { transform: "rotate(0)" });
    const cone = svgEl("path", { d: "M 10 0 L 44 -16 A 46 46 0 0 1 44 16 Z", fill: guard.accent, "fill-opacity": 0.24 });
    body.appendChild(cone);
    body.appendChild(svgEl("ellipse", { cx: -3, cy: 4, rx: 11, ry: 13, fill: "#07111A", "fill-opacity": 0.34 }));

    const feetGroup = svgEl("g", {});
    const leftFoot = svgEl("ellipse", { cx: 0, cy: -5.2, rx: 5.2, ry: 2.9, fill: "#1D2730", stroke: "#090F15", "stroke-width": 0.9 });
    const rightFoot = svgEl("ellipse", { cx: 0, cy: 5.2, rx: 5.2, ry: 2.9, fill: "#1D2730", stroke: "#090F15", "stroke-width": 0.9 });
    feetGroup.append(leftFoot, rightFoot);
    body.appendChild(feetGroup);

    const torsoGroup = svgEl("g", {});
    const leftArm = svgEl("g", { transform: "translate(0, -10.2)" });
    leftArm.appendChild(svgEl("rect", { x: -5.5, y: -2.6, width: 11, height: 5.2, rx: 2.6, fill: guard.uniform, stroke: "#ffffff", "stroke-width": 0.7, "stroke-opacity": 0.6 }));
    leftArm.appendChild(svgEl("circle", { cx: 5.2, cy: 0, r: 2.2, fill: "#D9B08C", stroke: "#8C6649", "stroke-width": 0.5 }));
    const rightArm = svgEl("g", { transform: "translate(0, 10.2)" });
    rightArm.appendChild(svgEl("rect", { x: -5.5, y: -2.6, width: 11, height: 5.2, rx: 2.6, fill: guard.uniform, stroke: "#ffffff", "stroke-width": 0.7, "stroke-opacity": 0.6 }));
    rightArm.appendChild(svgEl("circle", { cx: 5.2, cy: 0, r: 2.2, fill: "#D9B08C", stroke: "#8C6649", "stroke-width": 0.5 }));
    torsoGroup.append(leftArm, rightArm);
    torsoGroup.appendChild(svgEl("rect", { x: -6.2, y: -10.6, width: 12.4, height: 21.2, rx: 5.4, fill: guard.uniform, stroke: "#ffffff", "stroke-width": 1.2 }));
    torsoGroup.appendChild(svgEl("rect", { x: -1.2, y: -9.2, width: 2.6, height: 4, rx: 0.8, fill: guard.accent }));
    torsoGroup.appendChild(svgEl("rect", { x: -1.2, y: 5.2, width: 2.6, height: 4, rx: 0.8, fill: guard.accent }));
    torsoGroup.appendChild(svgEl("rect", { x: 2.2, y: -7.6, width: 2.4, height: 2.8, rx: 0.6, fill: "#0B131B" }));
    body.appendChild(torsoGroup);

    const headGroup = svgEl("g", {});
    headGroup.appendChild(svgEl("path", { d: "M 2.5 -4.8 Q 10.8 0 2.5 4.8 L 1.2 0 Z", fill: "#0A141F", stroke: "#ffffff", "stroke-width": 0.6, "stroke-opacity": 0.45 }));
    headGroup.appendChild(svgEl("circle", { cx: 0, cy: 0, r: 5.8, fill: "#1A2D42", stroke: "#ffffff", "stroke-width": 1.25 }));
    headGroup.appendChild(svgEl("circle", { cx: 2.8, cy: 0, r: 1.25, fill: guard.accent }));
    headGroup.appendChild(svgEl("circle", { cx: -0.5, cy: 0, r: 3.1, fill: "none", stroke: "#ffffff", "stroke-opacity": 0.22, "stroke-width": 0.7 }));
    body.appendChild(headGroup);
    root.appendChild(body);

    const tag = svgEl("g", { transform: "translate(0, -25)" });
    const pillW = Math.max(72, Math.min(132, guard.name.length * 6.2 + 20));
    tag.appendChild(svgEl("rect", { x: -pillW / 2, y: -9, width: pillW, height: 17, rx: 5, fill: "#112437", "fill-opacity": 0.92, stroke: "#ffffff", "stroke-width": 0.9 }));
    tag.appendChild(svgEl("text", { x: 0, y: 2.6, "text-anchor": "middle", fill: "#ffffff", "font-size": 8.8, "font-weight": 600 }, guard.name.slice(0, 18)));
    root.appendChild(tag);

    return { root, body, cone, feetGroup, leftFoot, rightFoot, torsoGroup, leftArm, rightArm, headGroup };
  }
  function renderSimulationGuards() {
    const trailLayer = qs("[data-sim-trail-layer]");
    const guardsLayer = qs("[data-sim-guards-layer]");
    if (!guardsLayer) return;
    if (trailLayer) {
      trailLayer.replaceChildren();
      state.sim.trailDots = Array.from({ length: 7 }, (_, i) => {
        const opacity = Math.max(0.1, 0.74 - i * 0.095);
        const dot = svgEl("circle", { cx: 0, cy: 0, r: Math.max(1.8, 3.6 - i * 0.25), fill: "#C7922E", "fill-opacity": opacity.toFixed(2), stroke: "#112437", "stroke-width": 0.7, "stroke-opacity": (opacity * 0.8).toFixed(2) });
        trailLayer.appendChild(dot);
        return dot;
      });
    }
    guardsLayer.replaceChildren();
    state.sim.guardSprites = state.sim.guards.map((guard) => {
      const sprite = createGuardSpriteGroup(guard);
      guardsLayer.appendChild(sprite.root);
      return sprite;
    });
  }
  function renderSimulationAll() {
    renderSimulationStageNodes();
    renderSimulationNightAndOpsProps();
    renderSimulationGuards();
    renderSimulationInspector();
    syncNightAndScenarioDom();
    updateSimulationFrame();
  }
  function syncSimulationPlayButton() {
    const btn = qs("[data-gt-sim-play]");
    const playIcon = qs("[data-sim-play-icon]");
    const pauseIcon = qs("[data-sim-pause-icon]");
    if (!btn) return;
    btn.setAttribute("aria-label", state.sim.playing ? "Jeda simulasi" : "Putar simulasi");
    if (playIcon) playIcon.hidden = state.sim.playing;
    if (pauseIcon) pauseIcon.hidden = !state.sim.playing;
  }
  function stopSimLoop() {
    if (state.sim.rafId) window.cancelAnimationFrame(state.sim.rafId);
    state.sim.rafId = null;
    state.sim.lastTs = 0;
  }
  function startSimLoop() {
    stopSimLoop();
    if (!state.sim.playing || !isPaneVisible() || !isSimTabActive()) return;
    const tick = (ts) => {
      if (!state.sim.playing || !isPaneVisible() || !isSimTabActive()) {
        state.sim.rafId = null;
        return;
      }
      if (!state.sim.lastTs) state.sim.lastTs = ts;
      const dt = Math.min(0.1, Math.max(0, (ts - state.sim.lastTs) / 1000));
      state.sim.lastTs = ts;
      state.sim.progress = (state.sim.progress + dt * 2.25 * state.sim.speed) % 100;
      state.sim.walkPhase += dt * 6.2 * state.sim.speed;
      updateSimulationFrame();
      state.sim.rafId = window.requestAnimationFrame(tick);
    };
    state.sim.rafId = window.requestAnimationFrame(tick);
  }
  function syncSimulationFromPatrol() {
    const patrol = state.patrol;
    const subtitle = qs("[data-gt-sim-subtitle]");
    const liveCheckpoints = Array.isArray(patrol?.checkpoints) ? patrol.checkpoints : [];
    const route = patrol?.route || routeFromState();
    if (liveCheckpoints.length > 0) {
      state.sim.usingLiveData = true;
      state.sim.nodes = projectLiveCheckpoints(liveCheckpoints, route);
      state.sim.guards = [
        { name: currentOfficerName(), offset: 0, uniform: "#112437", accent: "#C7922E" },
        { name: "Danru / Rekan", offset: 0.48, uniform: "#1E4D6B", accent: "#38BDF8" },
      ];
      const nextIdx = state.sim.nodes.findIndex((n) => effectiveSimStatus(n) === "next");
      const pendingIdx = state.sim.nodes.findIndex((n) => effectiveSimStatus(n) === "pending");
      if (!state.sim.manualSelection) state.sim.selectedIndex = nextIdx >= 0 ? nextIdx : (pendingIdx >= 0 ? pendingIdx : 0);
      if (subtitle) {
        const defaultRadius = Number(liveCheckpoints[0]?.radius_meters || 15);
        subtitle.textContent = `${patrol.site_name || "Site Aktif"} · ${route?.name || "Rute Patroli"} · Default r=${defaultRadius}m`;
      }
    } else {
      state.sim.usingLiveData = false;
      state.sim.nodes = DEMO_SIM_NODES.map((item) => ({ ...item }));
      state.sim.guards = [
        { name: "Budi Santoso", offset: 0, uniform: "#112437", accent: "#C7922E" },
        { name: "Rama Pratama", offset: 0.52, uniform: "#1E4D6B", accent: "#38BDF8" },
      ];
      if (!state.sim.manualSelection) state.sim.selectedIndex = 3;
      if (subtitle) subtitle.textContent = `${patrol?.site_name || "Menara Sudirman HQ"} · GPS maks ±35m · Default r=15m`;
    }
    renderSimulationAll();
  }
  function switchStageTab(nextTab, focusTab = false) {
    const target = nextTab === "live-map" ? "live-map" : "simulation";
    state.stageTab = target;
    qsa("[data-gt-stage-tab]").forEach((btn) => {
      const selected = btn.dataset.gtStageTab === target;
      btn.setAttribute("aria-selected", selected ? "true" : "false");
      btn.tabIndex = selected ? 0 : -1;
      if (selected && focusTab) btn.focus();
    });
    qsa("[data-gt-stage-panel]").forEach((panel) => {
      panel.hidden = panel.dataset.gtStagePanel !== target;
    });
    if (target === "live-map") {
      stopSimLoop();
      renderMap();
      window.requestAnimationFrame(() => state.map?.invalidateSize?.());
      window.setTimeout(() => state.map?.invalidateSize?.(), 150);
    } else {
      updateSimulationFrame();
      startSimLoop();
    }
  }
  function initSimulationControls() {
    const tabButtons = qsa("[data-gt-stage-tab]");
    tabButtons.forEach((btn, index) => {
      btn.addEventListener("click", () => switchStageTab(btn.dataset.gtStageTab, false));
      btn.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        let nextIndex = index;
        if (event.key === "ArrowRight") nextIndex = (index + 1) % tabButtons.length;
        else if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabButtons.length) % tabButtons.length;
        else if (event.key === "Home") nextIndex = 0;
        else if (event.key === "End") nextIndex = tabButtons.length - 1;
        switchStageTab(tabButtons[nextIndex].dataset.gtStageTab, true);
      });
    });
    const viewport = qs("#dsbev1GuardTourSimViewport");
    qsa("[data-gt-sim-layer]").forEach((chip) => {
      chip.addEventListener("click", () => {
        const key = chip.dataset.gtSimLayer;
        if (!key || !(key in state.sim.layers)) return;
        state.sim.layers[key] = !state.sim.layers[key];
        chip.setAttribute("aria-pressed", state.sim.layers[key] ? "true" : "false");
        if (viewport) viewport.setAttribute(`data-sim-${key}`, state.sim.layers[key] ? "1" : "0");
        if (key === "satelit") {
          const modePill = qs("[data-gt-sim-mode-pill]");
          if (modePill) modePill.textContent = state.sim.layers.satelit ? "Drone-View" : "Taktis";
        }
      });
    });
    qsa("[data-gt-sim-scenario]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyScenarioPreset(btn.dataset.gtSimScenario || "normal");
      });
    });
    qs("[data-gt-sim-night-toggle]")?.addEventListener("click", () => {
      state.sim.night = !state.sim.night;
      syncNightAndScenarioDom();
      updateSimulationFrame();
    });
    window.addEventListener("dsbev1:gt-demo-scenario", (event) => {
      const key = event.detail?.scenario || "normal";
      applyScenarioPreset(key);
    });
    qs("[data-gt-sim-play]")?.addEventListener("click", () => {
      state.sim.playing = !state.sim.playing;
      syncSimulationPlayButton();
      if (state.sim.playing) startSimLoop();
      else stopSimLoop();
    });
    qs("[data-gt-sim-reset]")?.addEventListener("click", () => {
      state.sim.progress = 0;
      state.sim.walkPhase = 0;
      state.sim.manualSelection = false;
      state.sim.simulatedDoneSeqs.clear();
      renderSimulationAll();
      setStatus(qs("[data-gt-sim-feedback]"), "Simulasi direset ke titik awal rute.", "info");
    });
    qs("[data-gt-sim-speed]")?.addEventListener("click", (event) => {
      const speeds = [1, 1.5, 2];
      const next = speeds[(speeds.indexOf(state.sim.speed) + 1) % speeds.length];
      state.sim.speed = next;
      event.currentTarget.textContent = `${next}×`;
    });
    qs("[data-gt-sim-scrubber]")?.addEventListener("input", (event) => {
      state.sim.progress = Math.max(0, Math.min(100, Number(event.target.value || 0)));
      state.sim.walkPhase = (state.sim.progress / 100) * 52;
      updateSimulationFrame();
    });
    qsa("[data-gt-sim-layer]").forEach((chip) => {
      if (chip.dataset.gtSimLayer === "drone") {
        // Re-sync when Drone zoom chip toggles: update frame viewBox immediately
        chip.addEventListener("click", () => updateSimulationFrame());
      }
    });
    qs("[data-gt-sim-test-scan]")?.addEventListener("click", () => {
      const nodes = state.sim.nodes;
      if (!nodes.length) return;
      const idx = Math.max(0, Math.min(nodes.length - 1, state.sim.selectedIndex));
      const cp = nodes[idx];
      state.sim.simulatedDoneSeqs.add(cp.seq);
      state.sim.manualSelection = false;
      const nextIdx = nodes.findIndex((n) => effectiveSimStatus(n) !== "done");
      if (nextIdx >= 0) {
        state.sim.selectedIndex = nextIdx;
        state.sim.progress = Math.round((nextIdx / nodes.length) * 100);
      }
      renderSimulationAll();
      setStatus(qs("[data-gt-sim-feedback]"), `Simulasi scan ${cp.shortCode} (${cp.name}) berhasil · Radius ${cp.radiusLabel} tervalidasi.`, "success");
    });
    syncSimulationPlayButton();
    renderSimulationAll();
  }
  function renderMap() {
    if (!isLiveMapActive()) return;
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
    syncSimulationFromPatrol();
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
    initSimulationControls();
    updateSetupAction();
    if (!state.timer) state.timer = window.setInterval(liveTimer, 1000);
    if (isPaneVisible()) {
      startGpsWatch();
      startSimLoop();
      if (core().hasCapability?.("guard_tour")) loadStatus();
    }
  }
  function isPaneVisible() { return !pane.hidden && pane.classList.contains("is-active") && document.visibilityState === "visible"; }
  document.addEventListener("DOMContentLoaded", init, { once: true });
  window.addEventListener("dsbev1:view-changed", (event) => {
    if (Number(event.detail?.pane) === 2) {
      init();
      startGpsWatch();
      startSimLoop();
      loadStatus(state.routeId);
    } else {
      stopCamera();
      stopSimLoop();
      state.nfcAbort?.abort();
      stopGpsWatch();
    }
  });
  window.addEventListener("dsbev1:capabilities-updated", (event) => {
    if (event.detail?.guard_tour) loadStatus(state.routeId);
  });
  window.addEventListener("pagehide", () => { stopCamera(); stopSimLoop(); stopGpsWatch(); state.nfcAbort?.abort(); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { stopCamera(); stopSimLoop(); stopGpsWatch(); }
    else if (isPaneVisible()) { startGpsWatch(); startSimLoop(); loadStatus(state.routeId); }
  });
})();
