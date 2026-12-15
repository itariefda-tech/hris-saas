(function () {
  if (window.__EMPLOYEE_V2_PATROL_MAP_INIT__) return;
  window.__EMPLOYEE_V2_PATROL_MAP_INIT__ = true;

  let leafletMap = null;
  let markersLayer = null;
  let userLayer = null;
  let watchId = null;
  let lastLiveGps = null;
  let lastPatrolState = null;
  let timerHandle = null;

  function haversineMeters(lat1, lng1, lat2, lng2) {
    const R = 6371000;
    const toRad = (deg) => (deg * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLng = toRad(lng2 - lng1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function parseTs(raw) {
    if (!raw) return null;
    const normalized = String(raw).trim().replace(" ", "T");
    const dt = new Date(normalized);
    return Number.isNaN(dt.getTime()) ? null : dt;
  }

  function formatDuration(totalSeconds) {
    const sec = Math.max(0, Math.floor(totalSeconds));
    const h = String(Math.floor(sec / 3600)).padStart(2, "0");
    const m = String(Math.floor((sec % 3600) / 60)).padStart(2, "0");
    const s = String(sec % 60).padStart(2, "0");
    return `${h}:${m}:${s}`;
  }

  function updateLiveTimers(patrol) {
    const els = document.querySelectorAll("[data-v2-patrol-live-timer]");
    if (!els.length) return;
    const tour = patrol?.tour || {};
    const status = String(tour.status || patrol?.status || "").toLowerCase();
    const startDt = parseTs(tour.started_at);
    const dueDt = parseTs(tour.due_at);
    let label = "Standby";
    if (status === "ongoing" && startDt) {
      const elapsedSec = Math.max(0, (Date.now() - startDt.getTime()) / 1000);
      label = `Berjalan ${formatDuration(elapsedSec)}`;
      if (dueDt) {
        const remSec = Math.floor((dueDt.getTime() - Date.now()) / 1000);
        label += remSec >= 0 ? ` · SLA -${formatDuration(remSec)}` : " · SLA Lewat";
      }
    } else if (status === "completed") {
      label = "Ronde Selesai";
    } else if (status === "incomplete" || status === "invalid") {
      label = "Ronde Ditutup";
    }
    els.forEach((el) => {
      el.textContent = label;
    });
  }

  function ensureTimerLoop() {
    if (timerHandle) return;
    timerHandle = window.setInterval(() => {
      if (lastPatrolState) updateLiveTimers(lastPatrolState);
    }, 1000);
  }

  function statusColor(status) {
    const s = String(status || "pending").toLowerCase();
    if (s === "done") return "#10b981";
    if (s === "next") return "#2563eb";
    return "#64748b";
  }

  function updateGpsBanner(patrol) {
    const el = document.querySelector("[data-v2-map-gps-status]");
    if (!el) return;
    const checkpoints = Array.isArray(patrol?.checkpoints) ? patrol.checkpoints : [];
    const nextCp = checkpoints.find((c) => c.status === "next") || checkpoints.find((c) => c.status === "pending");
    if (!lastLiveGps) {
      el.textContent = "Menunggu kunci GPS presisi tinggi...";
      return;
    }
    const accText = lastLiveGps.accuracy != null ? `Akurasi ±${Math.round(lastLiveGps.accuracy)}m` : "";
    if (nextCp && nextCp.latitude != null && nextCp.longitude != null) {
      const dist = Math.round(haversineMeters(lastLiveGps.lat, lastLiveGps.lng, Number(nextCp.latitude), Number(nextCp.longitude)));
      const rad = Number(nextCp.radius_meters || 15);
      const inside = dist <= rad;
      el.textContent = `Jarak ke #${nextCp.sequence_no} ${nextCp.name}: ${dist}m (Radius ${rad}m · ${inside ? "DALAM RADIUS" : "DI LUAR RADIUS"}) · ${accText}`;
    } else {
      el.textContent = `GPS aktif (${lastLiveGps.lat.toFixed(6)}, ${lastLiveGps.lng.toFixed(6)}) · ${accText}`;
    }
  }

  function renderUserLayer() {
    if (!leafletMap || !userLayer || typeof window.L === "undefined" || !lastLiveGps) return;
    userLayer.clearLayers();
    const { lat, lng, accuracy } = lastLiveGps;
    if (accuracy && accuracy > 0) {
      window.L.circle([lat, lng], {
        radius: Math.min(accuracy, 120),
        color: "#2563eb",
        fillColor: "#3b82f6",
        fillOpacity: 0.14,
        weight: 1,
      }).addTo(userLayer);
    }
    window.L.circleMarker([lat, lng], {
      radius: 7,
      color: "#ffffff",
      weight: 2.5,
      fillColor: "#2563eb",
      fillOpacity: 1,
    })
      .bindPopup(`Posisi Anda<br>Akurasi: ±${Math.round(accuracy || 0)}m`)
      .addTo(userLayer);
  }

  function startGpsWatch() {
    if (watchId !== null || !navigator.geolocation) return;
    watchId = navigator.geolocation.watchPosition(
      (pos) => {
        lastLiveGps = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        renderUserLayer();
        if (lastPatrolState) updateGpsBanner(lastPatrolState);
      },
      () => {
        const el = document.querySelector("[data-v2-map-gps-status]");
        if (el && !lastLiveGps) el.textContent = "Izin GPS belum aktif atau sinyal belum tersedia.";
      },
      { enableHighAccuracy: true, maximumAge: 0, timeout: 10000 }
    );
  }

  function renderSvgFallback(stage, geoPoints, checkpoints) {
    stage.innerHTML = "";
    if (!checkpoints.length) {
      stage.innerHTML = '<span class="map-empty">Belum ada checkpoint</span>';
      return;
    }
    if (!geoPoints.length) {
      // No GPS coords yet: render sequential corridor nodes cleanly
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 600 220");
      svg.style.width = "100%";
      svg.style.height = "220px";
      checkpoints.forEach((cp, idx) => {
        const x = 40 + ((idx % 8) * 520) / Math.max(1, Math.min(checkpoints.length, 8) - 1);
        const y = 55 + Math.floor(idx / 8) * 65;
        const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        c.setAttribute("cx", String(x));
        c.setAttribute("cy", String(y));
        c.setAttribute("r", "12");
        c.setAttribute("fill", statusColor(cp.status));
        svg.appendChild(c);
        const t = document.createElementNS("http://www.w3.org/2000/svg", "text");
        t.setAttribute("x", String(x));
        t.setAttribute("y", String(y + 4));
        t.setAttribute("text-anchor", "middle");
        t.setAttribute("fill", "#fff");
        t.setAttribute("font-size", "10");
        t.setAttribute("font-weight", "bold");
        t.textContent = String(cp.sequence_no || idx + 1);
        svg.appendChild(t);
      });
      stage.appendChild(svg);
      return;
    }
    const lats = geoPoints.map((p) => Number(p.latitude));
    const lngs = geoPoints.map((p) => Number(p.longitude));
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats);
    const minLng = Math.min(...lngs);
    const maxLng = Math.max(...lngs);
    const spanLat = Math.max(0.0005, maxLat - minLat);
    const spanLng = Math.max(0.0005, maxLng - minLng);
    const toXY = (lat, lng) => ({
      x: 40 + ((lng - minLng) / spanLng) * 520,
      y: 220 - (((lat - minLat) / spanLat) * 180 + 20),
    });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 600 240");
    svg.style.width = "100%";
    svg.style.height = "240px";
    const polyPts = geoPoints.map((p) => {
      const pt = toXY(Number(p.latitude), Number(p.longitude));
      return `${pt.x},${pt.y}`;
    }).join(" ");
    const poly = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    poly.setAttribute("points", polyPts);
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", "#2563eb");
    poly.setAttribute("stroke-width", "2.5");
    poly.setAttribute("stroke-dasharray", "5,4");
    svg.appendChild(poly);
    geoPoints.forEach((p) => {
      const pt = toXY(Number(p.latitude), Number(p.longitude));
      const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      c.setAttribute("cx", String(pt.x));
      c.setAttribute("cy", String(pt.y));
      c.setAttribute("r", "12");
      c.setAttribute("fill", statusColor(p.status));
      svg.appendChild(c);
      const t = document.createElementNS("http://www.w3.org/2000/svg", "text");
      t.setAttribute("x", String(pt.x));
      t.setAttribute("y", String(pt.y + 4));
      t.setAttribute("text-anchor", "middle");
      t.setAttribute("fill", "#fff");
      t.setAttribute("font-size", "10");
      t.setAttribute("font-weight", "bold");
      t.textContent = String(p.sequence_no || "");
      svg.appendChild(t);
    });
    stage.appendChild(svg);
  }

  function renderRealMap(patrol) {
    const stage = document.querySelector("[data-v2-map-stage]");
    if (!stage) return;
    const checkpoints = Array.isArray(patrol?.checkpoints) ? patrol.checkpoints : [];
    const geoPoints = checkpoints.filter(
      (cp) => cp && cp.latitude != null && cp.longitude != null && Number.isFinite(Number(cp.latitude)) && Number.isFinite(Number(cp.longitude))
    );
    const site = patrol?.site || {};
    const hasSiteCenter = site.latitude != null && site.longitude != null && Number.isFinite(Number(site.latitude)) && Number.isFinite(Number(site.longitude));

    if (typeof window.L === "undefined" || (!geoPoints.length && !hasSiteCenter)) {
      if (leafletMap) {
        leafletMap.remove();
        leafletMap = null;
        markersLayer = null;
        userLayer = null;
      }
      renderSvgFallback(stage, geoPoints, checkpoints);
      return;
    }

    if (!leafletMap) {
      stage.innerHTML = "";
      stage.style.height = "320px";
      stage.style.minHeight = "320px";
      stage.style.borderRadius = "14px";
      stage.style.overflow = "hidden";
      const initLat = geoPoints[0] ? Number(geoPoints[0].latitude) : Number(site.latitude);
      const initLng = geoPoints[0] ? Number(geoPoints[0].longitude) : Number(site.longitude);
      leafletMap = window.L.map(stage, { zoomControl: true }).setView([initLat, initLng], 18);
      window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 20,
        attribution: "&copy; OpenStreetMap",
      }).addTo(leafletMap);
      markersLayer = window.L.layerGroup().addTo(leafletMap);
      userLayer = window.L.layerGroup().addTo(leafletMap);
    }

    markersLayer.clearLayers();
    const latLngs = [];
    geoPoints.forEach((cp) => {
      const lat = Number(cp.latitude);
      const lng = Number(cp.longitude);
      const rad = Number(cp.radius_meters || 15);
      const color = statusColor(cp.status);
      latLngs.push([lat, lng]);
      window.L.circle([lat, lng], {
        radius: rad,
        color,
        fillColor: color,
        fillOpacity: 0.16,
        weight: 1.5,
      }).addTo(markersLayer);
      const icon = window.L.divIcon({
        className: "v2-patrol-pin",
        html: `<div style="width:26px;height:26px;border-radius:50%;background:${color};color:#fff;font-weight:800;font-size:12px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.3);">${Number(cp.sequence_no || 0)}</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      });
      window.L.marker([lat, lng], { icon })
        .bindPopup(
          `<strong>#${Number(cp.sequence_no || 0)} ${escapeHtml(cp.name || "-")}</strong><br>` +
            `Status: ${escapeHtml(cp.status || "pending")}<br>` +
            `Radius: ${rad}m (${lat.toFixed(6)}, ${lng.toFixed(6)})`
        )
        .addTo(markersLayer);
    });

    if (latLngs.length >= 2) {
      window.L.polyline(latLngs, { color: "#2563eb", weight: 3, opacity: 0.8, dashArray: "6, 6" }).addTo(markersLayer);
    }
    if (latLngs.length >= 2) {
      leafletMap.fitBounds(window.L.latLngBounds(latLngs), { padding: [32, 32], maxZoom: 19 });
    } else if (latLngs.length === 1) {
      leafletMap.setView(latLngs[0], 18);
    } else if (hasSiteCenter) {
      leafletMap.setView([Number(site.latitude), Number(site.longitude)], 17);
    }
    renderUserLayer();
    window.setTimeout(() => leafletMap?.invalidateSize?.(), 150);
  }

  function renderReportScans(patrol) {
    const tbody = document.querySelector("[data-v2-report-scans-body]");
    if (tbody) {
      const scans = Array.isArray(patrol?.recent_scans) ? patrol.recent_scans : [];
      if (!scans.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="muted">Belum ada log scan checkpoint pada ronde aktif.</td></tr>';
      } else {
        tbody.innerHTML = scans
          .map(
            (s) => `
            <tr>
              <td>${escapeHtml(s.timestamp || "-")}</td>
              <td><strong>#${Number(s.checkpoint_sequence || 0)} ${escapeHtml(s.checkpoint_name || "-")}</strong></td>
              <td>${escapeHtml(String(s.method || "-").toUpperCase())}</td>
              <td>${s.gps_distance_m != null ? `${Number(s.gps_distance_m)}m` : "-"}</td>
              <td><span class="guard-status-pill">${escapeHtml(s.validation_status || "-")}</span></td>
              <td>${escapeHtml(s.note || "-")}</td>
            </tr>
          `
          )
          .join("");
      }
    }
    const exportLink = document.querySelector("[data-v2-patrol-export-link]");
    if (exportLink) {
      const routeId = patrol?.route?.id ? `?route_id=${encodeURIComponent(patrol.route.id)}` : "";
      exportLink.setAttribute("href", `/api/patrol/report/export${routeId}`);
    }
  }

  window.EmployeeV2PatrolMap = {
    render(patrol) {
      lastPatrolState = patrol || {};
      ensureTimerLoop();
      updateLiveTimers(lastPatrolState);
      renderReportScans(lastPatrolState);
      if (document.querySelector("[data-v2-map-stage]")) {
        startGpsWatch();
        renderRealMap(lastPatrolState);
        updateGpsBanner(lastPatrolState);
      }
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    const initial = window.__EMPLOYEE_DASHBOARD_V2__?.patrol;
    if (initial) {
      window.EmployeeV2PatrolMap.render(initial);
    }
    document.querySelector("[data-v2-map-center-gps]")?.addEventListener("click", () => {
      if (leafletMap && lastLiveGps) {
        leafletMap.setView([lastLiveGps.lat, lastLiveGps.lng], 19);
      } else if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            lastLiveGps = { lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy };
            renderUserLayer();
            if (leafletMap) leafletMap.setView([lastLiveGps.lat, lastLiveGps.lng], 19);
            if (lastPatrolState) updateGpsBanner(lastPatrolState);
          },
          () => {},
          { enableHighAccuracy: true, maximumAge: 0, timeout: 10000 }
        );
      }
    });
  });
})();
