(function(){
  const existingUtils = window.EmployeeV2Utils || {};
  window.EmployeeV2Utils = {
    ...existingUtils,
    setStatus(node, message, ok){
      if (!node) return;
      node.textContent = message || "";
      node.classList.toggle("is-success", ok === true);
      node.classList.toggle("is-error", ok === false);
    },
    escapeHtml(value){
      return String(value == null ? "" : value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    },
    async safeFetch(url, options = {}){
      try {
        const response = await fetch(url, options);
        const payload = await response.json().catch(() => ({}));
        return {
          ok: response.ok && payload.ok !== false,
          status: response.status,
          message: payload.message || (response.ok ? "Berhasil." : "Permintaan gagal."),
          data: payload.data || payload,
          summary: payload.summary || null,
          readiness: payload.readiness || null,
        };
      } catch (err) {
        return { ok: false, status: 0, message: "Koneksi bermasalah.", data: null };
      }
    },
    appendCsrf(formData, csrfToken){
      if (csrfToken && formData && typeof formData.append === "function" && !formData.has("csrf_token")) {
        formData.append("csrf_token", csrfToken);
      }
    },
    async uploadProfilePhoto(fileOrFormData, csrfToken){
      const form = fileOrFormData instanceof FormData ? fileOrFormData : new FormData();
      if (!(fileOrFormData instanceof FormData) && fileOrFormData) form.append("avatar", fileOrFormData);
      this.appendCsrf(form, csrfToken);
      return this.safeFetch("/api/user/profile_photo", { method: "POST", body: form });
    },
  };

  const root = document.querySelector("[data-dashboard-v2-root]");
  if (!root) return;

  const sharedUtils = window.EmployeeV2Utils;
  const escapeHtml = sharedUtils.escapeHtml;
  let dashboardData = window.__EMPLOYEE_DASHBOARD_V2__ || {};
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const apiUrl = root.dataset.dashboardApi || "/api/employee/dashboard-v2";
  const networkBanner = document.querySelector("[data-v2-network-banner]");
  const panicSheet = document.querySelector("[data-v2-panic-sheet]");
  const panicStatus = document.querySelector("[data-v2-panic-status]");
  const panicSend = document.querySelector("[data-v2-panic-send]");
  let facilityRollResizeBound = false;

  function setText(selector, value){
    document.querySelectorAll(selector).forEach((node) => {
      node.textContent = value == null || value === "" ? "-" : String(value);
    });
  }

  function setDutyState(status){
    document.querySelectorAll("[data-v2-duty-status]").forEach((node) => {
      node.textContent = status || "OFF DUTY";
      node.classList.toggle("is-off", status !== "ON DUTY");
    });
  }

  function fallbackProfilePhoto(img){
    const avatar = img?.closest("[data-v2-profile-photo]");
    if (!avatar) return;
    if (img.dataset.v2RetryAttempted !== "1") {
      img.dataset.v2RetryAttempted = "1";
      const rawSrc = img.getAttribute("src") || "";
      try {
        const retryUrl = new URL(rawSrc, window.location.origin);
        if (retryUrl.pathname.startsWith("/static/uploads/")) {
          retryUrl.pathname = retryUrl.pathname.replace(/^\/static\/uploads\//, "/uploads/");
        }
        retryUrl.searchParams.set("_avatar_retry", String(Date.now()));
        img.setAttribute("src", retryUrl.pathname + retryUrl.search);
        return;
      } catch (err) {
        if (rawSrc.startsWith("/static/uploads/")) {
          img.setAttribute("src", rawSrc.replace(/^\/static\/uploads\//, "/uploads/"));
          return;
        }
      }
    }
    avatar.classList.add("is-photo-broken");
    img.removeAttribute("src");
  }

  function bindProfilePhotoFallback(scope){
    (scope || document).querySelectorAll("[data-v2-profile-photo] img").forEach((img) => {
      if (img.dataset.v2FallbackBound === "1") return;
      img.dataset.v2FallbackBound = "1";
      img.addEventListener("error", () => fallbackProfilePhoto(img));
    });
  }

  function renderProfilePhoto(profile){
    const initial = String(profile?.name || "G").trim().charAt(0).toUpperCase() || "G";
    document.querySelectorAll("[data-v2-profile-photo]").forEach((avatar) => {
      const fallback = avatar.querySelector("span");
      if (fallback) fallback.textContent = initial;
      let img = avatar.querySelector("img");
      const photoUrl = profile?.photo_url || "";
      if (!photoUrl) {
        img?.remove();
        avatar.classList.remove("has-photo");
        avatar.classList.add("is-photo-broken");
        return;
      }
      if (!img) {
        img = document.createElement("img");
        img.alt = "";
        img.loading = "eager";
        img.decoding = "async";
        img.fetchPriority = "high";
        avatar.appendChild(img);
      }
      avatar.classList.add("has-photo");
      avatar.classList.remove("is-photo-broken");
      img.dataset.v2RetryAttempted = "0";
      img.loading = "eager";
      img.decoding = "async";
      img.fetchPriority = "high";
      if (img.getAttribute("src") !== photoUrl) img.setAttribute("src", photoUrl);
    });
    bindProfilePhotoFallback();
  }

  window.EmployeeV2Shell = {
    ...(window.EmployeeV2Shell || {}),
    renderProfilePhoto,
    setDashboardData(payload){
      dashboardData = {
        ...(dashboardData || {}),
        ...(payload || {}),
      };
      window.__EMPLOYEE_DASHBOARD_V2__ = dashboardData;
      return dashboardData;
    },
  };

  function isMobileCameraDevice(){
    return window.matchMedia?.("(pointer: coarse)")?.matches
      || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || "");
  }

  function setAvatarStatus(message, isError){
    document.querySelectorAll("[data-v2-avatar-status]").forEach((node) => {
      node.textContent = message || "";
      node.classList.toggle("is-error", isError === true);
    });
  }

  function bindHeroAvatarUpload(){
    const input = document.querySelector("[data-v2-avatar-input]");
    if (!input || input.dataset.v2AvatarBound === "1") return;
    input.dataset.v2AvatarBound = "1";
    let previewUrl = "";

    document.querySelectorAll("[data-v2-avatar-trigger]").forEach((trigger) => {
      trigger.addEventListener("click", () => {
        if (isMobileCameraDevice()) {
          input.setAttribute("capture", "user");
        } else {
          input.removeAttribute("capture");
        }
        input.click();
      });
    });

    input.addEventListener("change", async () => {
      const file = input.files?.[0];
      if (!file) return;
      document.querySelectorAll("[data-v2-profile-photo]").forEach((node) => node.classList.add("is-uploading"));
      setAvatarStatus("Mengunggah foto...", false);
      try {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = URL.createObjectURL(file);
        renderProfilePhoto({ ...(dashboardData.profile || {}), photo_url: previewUrl });
        const result = await sharedUtils.uploadProfilePhoto(file, csrfToken);
        if (!result.ok) throw new Error(result.message || "Foto profil gagal diperbarui.");
        const photoUrl = result.data?.path || result.data?.photo_url || "";
        if (photoUrl) {
          dashboardData.profile = { ...(dashboardData.profile || {}), photo_url: photoUrl };
          window.__EMPLOYEE_DASHBOARD_V2__ = {
            ...(window.__EMPLOYEE_DASHBOARD_V2__ || {}),
            profile: dashboardData.profile,
          };
          window.EmployeeV2Api?.cache?.invalidate?.("dashboard-v2");
          renderProfilePhoto(dashboardData.profile);
        }
        setAvatarStatus(result.message || "Foto profil diperbarui.", false);
        window.setTimeout(() => setAvatarStatus("", false), 2200);
      } catch (err) {
        setAvatarStatus(err.message || "Foto profil gagal diperbarui.", true);
      } finally {
        if (previewUrl) {
          window.setTimeout(() => {
            URL.revokeObjectURL(previewUrl);
            previewUrl = "";
          }, 2500);
        }
        document.querySelectorAll("[data-v2-profile-photo]").forEach((node) => node.classList.remove("is-uploading"));
        input.value = "";
      }
    });
  }

  function renderKpiBig(items){
    if (!Array.isArray(items)) return;
    const cards = Array.from(document.querySelectorAll("[data-v2-kpi-big] [data-kpi-key]"));
    items.forEach((item, index) => {
      const key = String(item.key || "");
      const card = document.querySelector(`[data-v2-kpi-big] [data-kpi-key="${key}"]`) || cards[index];
      if (!card) return;
      card.dataset.kpiKey = key;
      card.className = `kpi-big-card tone-${item.tone || "muted"}`;
      const symbol = card.querySelector(".kpi-symbol");
      const label = card.querySelector("small");
      const strong = card.querySelector("strong");
      const meta = card.querySelector("span:not(.kpi-symbol)");
      if (symbol) symbol.className = `kpi-symbol kpi-symbol--${key}`;
      if (label) label.textContent = item.label || "";
      if (strong) strong.textContent = item.value || "-";
      if (meta) meta.textContent = item.meta || "";
    });
  }

  function renderKpiSmall(items){
    if (!Array.isArray(items)) return;
    const cards = Array.from(document.querySelectorAll("[data-v2-kpi-small] [data-kpi-key]"));
    items.forEach((item, index) => {
      const key = String(item.key || "");
      const card = document.querySelector(`[data-v2-kpi-small] [data-kpi-key="${key}"]`) || cards[index];
      if (!card) return;
      card.dataset.kpiKey = key;
      const icon = card.querySelector(".kpi-small-icon");
      const value = card?.querySelector("strong");
      const label = Array.from(card.children).find((child) => child.tagName === "SPAN");
      if (icon) icon.className = `kpi-small-icon kpi-small-icon--${key}`;
      if (value) value.textContent = item.value || "-";
      if (label) label.textContent = item.label || "";
    });
  }

  function renderFacilities(items){
    if (!Array.isArray(items)) return;
    const allowedKeys = new Set(items.filter((item) => item?.enabled !== false).map((item) => String(item.key || "")));
    document.querySelectorAll("[data-v2-facilities] [data-facility-key]").forEach((tile) => {
      if (!allowedKeys.has(String(tile.dataset.facilityKey || ""))) tile.remove();
    });
    items.forEach((item) => {
      const tile = document.querySelector(`[data-v2-facilities] [data-facility-key="${item.key}"]`);
      if (!tile) return;
      tile.classList.toggle("is-disabled", !item.enabled);
      tile.setAttribute("aria-disabled", item.enabled ? "false" : "true");
    });
    syncFacilityRoll();
  }

  function reconcileVerticalAccess(data){
    const capabilities = data?.capabilities || {};
    const nav = data?.nav || {};
    const patrolEnabled = nav.patrol === true && capabilities.patrol_ops === true;
    const guardturEnabled = nav.guardtur === true && capabilities.guard_tour === true;
    const removeNavGroup = (key, enabled) => {
      if (enabled) return;
      document.querySelectorAll(`[data-floating-bottom-nav] [data-nav-key="${key}"]`).forEach((item) => item.remove());
    };
    removeNavGroup("patrol", patrolEnabled);
    removeNavGroup("guardtur", guardturEnabled);
    document.querySelectorAll('[data-v2-policy-group="patrol"]').forEach((item) => item.toggleAttribute("hidden", !patrolEnabled));
    document.querySelectorAll('[data-v2-policy-group="guardtur"]').forEach((item) => item.toggleAttribute("hidden", !guardturEnabled));
    document.querySelectorAll("[data-floating-bottom-nav]").forEach((dock) => {
      const items = Array.from(dock.querySelectorAll("[data-nav-item]"));
      dock.dataset.navItemCount = String(items.length);
      dock.style.setProperty("--nav-item-count", String(items.length));
      items.forEach((item, index) => {
        item.dataset.navIndex = String(index);
      });
    });
  }

  function syncFacilityRoll(){
    document.querySelectorAll("[data-v2-facility-roll]").forEach((section) => {
      const panel = section.querySelector("[data-v2-facility-panel]");
      const toggle = section.querySelector("[data-v2-facility-toggle]");
      if (!panel || !toggle) return;
      const tiles = Array.from(panel.querySelectorAll(".facility-tile"));
      if (!tiles.length) {
        section.classList.remove("is-collapsed", "is-expanded", "open");
        toggle.hidden = true;
        return;
      }
      toggle.hidden = false;
      panel.style.setProperty("--facility-expanded-height", `${Math.max(1, Math.ceil(panel.scrollHeight))}px`);
    });
  }

  function bindFacilityRoll(){
    document.querySelectorAll("[data-v2-facility-roll]").forEach((section) => {
      if (section.dataset.v2FacilityRollBound === "1") return;
      section.dataset.v2FacilityRollBound = "1";
      const toggle = section.querySelector("[data-v2-facility-toggle]");

      const applyFacilityState = (isOpen) => {
        section.classList.toggle("is-expanded", isOpen);
        section.classList.toggle("open", isOpen);
        section.classList.toggle("is-collapsed", !isOpen);
        section.dataset.facilityExpanded = isOpen ? "true" : "false";
        toggle?.setAttribute("aria-expanded", isOpen ? "true" : "false");
        toggle?.setAttribute("aria-label", isOpen ? "Tutup fasilitas utama" : "Buka fasilitas utama");
        window.requestAnimationFrame(syncFacilityRoll);
      };

      applyFacilityState(section.classList.contains("is-expanded") || section.classList.contains("open"));
      toggle?.addEventListener("click", (event) => {
        event.preventDefault();
        applyFacilityState(section.dataset.facilityExpanded !== "true");
      });
    });
    syncFacilityRoll();
    if (!facilityRollResizeBound) {
      facilityRollResizeBound = true;
      window.addEventListener("resize", syncFacilityRoll, { passive: true });
      window.visualViewport?.addEventListener("resize", syncFacilityRoll, { passive: true });
    }
  }

  // Partial navigation replaces Home while this shared script remains loaded.
  // Rebind the replacement panel so its Facilities launcher is never left inert.
  window.addEventListener("employeev2:after-init", (event) => {
    if (event.detail?.pageKey !== "home") return;
    bindFacilityRoll();
    renderFacilities(window.__EMPLOYEE_DASHBOARD_V2__?.facilities || []);
  });

  function render(data){
    if (!data || typeof data !== "object") return;
    dashboardData = data;
    reconcileVerticalAccess(data);
    setText("[data-v2-profile-name]", data.profile?.name);
    setText("[data-v2-job-title]", data.profile?.job_title);
    setText("[data-v2-site]", data.profile?.site);
    setText("[data-v2-client]", data.profile?.client);
    setDutyState(data.profile?.duty_status);
    renderProfilePhoto(data.profile);
    setText("[data-v2-sos-status]", `${data.kpi_small?.[4]?.value || 0} digunakan hari ini - buka halaman command untuk kirim SOS asli`);
    setText("[data-v2-patrol-status]", titleCase(data.patrol?.status || "disabled"));
    setText("[data-v2-patrol-route]", data.patrol?.route?.name || "Rute belum aktif");
    setText("[data-v2-attendance-status]", data.attendance?.duty_status || "OFF DUTY");
    setText("[data-v2-incident-open]", `${data.operations?.today?.open || 0} open`);
    renderKpiBig(data.kpi_big);
    renderKpiSmall(data.kpi_small);
    renderFacilities(data.facilities);
  }

  function titleCase(value){
    return String(value || "")
      .replace(/[_-]+/g, " ")
      .replace(/\w\S*/g, (part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase());
  }

  function updateNetworkBanner(){
    if (!networkBanner) return;
    networkBanner.hidden = navigator.onLine !== false;
  }

  function bindFloatingBottomNav(){
    document.querySelectorAll("[data-floating-bottom-nav]").forEach((nav) => {
      if (nav.dataset.floatingNavBound === "1") return;
      nav.dataset.floatingNavBound = "1";
      const items = Array.from(nav.querySelectorAll("[data-nav-item]"));
      const activeItem = () => nav.querySelector("[data-nav-item].is-active") || items[2] || items[0];
      const isLiteDock = nav.dataset.fabVariant === "lite";
      const isHomeDock = document.body?.classList.contains("employee-v2-home");

      const activateItem = (item) => {
        items.forEach((other) => {
          const isCurrent = other === item;
          other.classList.toggle("is-active", isCurrent);
          if (isCurrent) {
            other.setAttribute("aria-current", "page");
          } else {
            other.removeAttribute("aria-current");
          }
        });
      };

      if (isLiteDock) {
        items.forEach((item) => {
          item.addEventListener("click", () => activateItem(item));
        });
        return;
      }

      const syncHomeViewportDock = () => {
        if (!isHomeDock) return;
        const viewport = window.visualViewport;
        const width = viewport?.width || window.innerWidth || document.documentElement.clientWidth || 0;
        const left = (viewport?.offsetLeft || 0) + (width / 2);
        // Support up to 5 nav items (4 groups + 1 home when all facilities enabled)
        const itemCount = parseInt(nav.dataset.navItemCount, 10) || 3;
        const maxWidth = itemCount >= 5 ? 470 : 410;
        const dockWidth = Math.max(0, Math.min(maxWidth, width - (width <= 340 ? 20 : 26)));
        nav.style.left = `${left}px`;
        nav.style.width = `${dockWidth}px`;
        nav.style.right = "auto";
        nav.style.marginInline = "0";
      };

      const syncLiquid = (target) => {
        syncHomeViewportDock();
        const item = target || activeItem();
        if (!item) return;
        const navRect = nav.getBoundingClientRect();
        const itemRect = item.getBoundingClientRect();
        nav.style.setProperty("--dock-active-left", `${itemRect.left - navRect.left}px`);
        nav.style.setProperty("--dock-item-width", `${itemRect.width}px`);
      };

      const pressItem = (item, event) => {
        const rect = item.getBoundingClientRect();
        const x = event?.clientX ? event.clientX - rect.left : rect.width / 2;
        const y = event?.clientY ? event.clientY - rect.top : rect.height / 2;
        item.style.setProperty("--ripple-x", `${x}px`);
        item.style.setProperty("--ripple-y", `${y}px`);
        item.classList.remove("is-rippling");
        item.classList.add("is-pressing");
        requestAnimationFrame(() => item.classList.add("is-rippling"));
        window.setTimeout(() => item.classList.remove("is-rippling", "is-pressing"), 580);
      };

      items.forEach((item) => {
        item.addEventListener("pointerenter", () => syncLiquid(item));
        item.addEventListener("focus", () => syncLiquid(item));
        item.addEventListener("pointerleave", () => syncLiquid());
        item.addEventListener("blur", () => syncLiquid());
        item.addEventListener("pointerdown", (event) => {
          pressItem(item, event);
          syncLiquid(item);
        });
        item.addEventListener("click", () => {
          activateItem(item);
          syncLiquid(item);
        });
      });

      syncLiquid();
      window.addEventListener("resize", () => syncLiquid(), { passive: true });
      window.visualViewport?.addEventListener("resize", () => syncLiquid(), { passive: true });
      window.visualViewport?.addEventListener("scroll", () => syncLiquid(), { passive: true });
      if ("ResizeObserver" in window) {
        const observer = new ResizeObserver(() => syncLiquid());
        observer.observe(nav);
        items.forEach((item) => observer.observe(item));
      }
    });
  }

  async function refreshDashboard(){
    try {
      const response = await fetch(apiUrl, { headers: { "Accept": "application/json" } });
      const payload = await response.json().catch(() => ({}));
      if (response.ok && payload.ok) render(payload.data);
    } catch (err) {
      // Refresh is opportunistic; the server-rendered payload remains usable offline.
    }
  }

  function openPanic(){
    if (!panicSheet) return;
    panicSheet.hidden = false;
    if (panicStatus) panicStatus.textContent = "";
  }

  function closePanic(){
    if (!panicSheet) return;
    panicSheet.hidden = true;
  }

  function getPosition(){
    return new Promise((resolve) => {
      if (!("geolocation" in navigator)) {
        resolve({ unavailable: "geolocation_not_supported" });
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (position) => resolve({
          lat: position.coords.latitude,
          lng: position.coords.longitude,
          accuracy: position.coords.accuracy,
        }),
        () => resolve({ unavailable: "gps_unavailable" }),
        { enableHighAccuracy: true, timeout: 6500, maximumAge: 15000 }
      );
    });
  }

  function requestId(){
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return `sos-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }

  async function sendPanic(){
    const endpoint = dashboardData.actions?.patrol_ops_create || "/api/patrol_ops/create";
    const form = new FormData();
    form.append("csrf_token", csrfToken);
    form.append("category", "incident");
    form.append("event_type", "emergency");
    form.append("severity", "critical");
    form.append("is_emergency", "1");
    form.append("note", "Emergency signal from Security Guard System V2");
    form.append("device_time", new Date().toISOString());
    form.append("client_request_id", requestId());
    const position = await getPosition();
    if (position.lat != null && position.lng != null) {
      form.append("lat", String(position.lat));
      form.append("lng", String(position.lng));
      form.append("gps_accuracy", String(Math.round(position.accuracy || 0)));
    } else {
      form.append("gps_unavailable_reason", position.unavailable || "gps_unavailable");
    }

    if (panicStatus) panicStatus.textContent = "Mengirim SOS...";
    if (panicSend) panicSend.disabled = true;
    try {
      const response = await fetch(endpoint, { method: "POST", body: form });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) {
        throw new Error(payload.message || "SOS gagal dikirim.");
      }
      if (panicStatus) panicStatus.textContent = "Emergency terkirim.";
      await refreshDashboard();
      window.setTimeout(closePanic, 950);
    } catch (err) {
      if (panicStatus) panicStatus.textContent = err.message || "SOS gagal dikirim.";
    } finally {
      if (panicSend) panicSend.disabled = false;
    }
  }

  function syncPermissionBaseType(form){
    const selected = form.querySelector('input[name="permission_type"]:checked')?.value || "";
    const base = form.querySelector("[data-v2-permission-base-type]");
    if (base) base.value = ["sakit", "sick"].includes(selected) ? "sakit" : "izin";
  }

  function permissionStatusLabel(status){
    const value = String(status || "draft").toLowerCase();
    if (value === "draft") return "Draft";
    if (value === "cancelled") return "Cancelled";
    return "Submitted";
  }

  function permissionTypeLabel(item){
    if (item?.type_label) return item.type_label;
    const reason = String(item?.reason || "");
    const markers = [
      ["[Izin terlambat]", "Izin Terlambat"],
      ["[Izin pulang cepat]", "Izin Pulang Cepat"],
      ["[Izin tidak masuk]", "Izin Tidak Masuk"],
      ["[Cuti / izin khusus]", "Cuti / Izin Khusus"],
      ["[Sakit]", "Sakit"],
    ];
    const found = markers.find(([marker]) => reason.toLowerCase().startsWith(marker.toLowerCase()));
    if (found) return found[1];
    return titleCase(item?.type || item?.leave_type || "izin");
  }

  function permissionReason(item){
    let reason = String(item?.reason || "-").trim();
    ["[Izin terlambat]", "[Izin pulang cepat]", "[Izin tidak masuk]", "[Cuti / izin khusus]", "[Sakit]"].forEach((marker) => {
      if (reason.toLowerCase().startsWith(marker.toLowerCase())) {
        reason = reason.slice(marker.length).trim();
      }
    });
    return reason || "-";
  }

  function syncPermissionSummary(items){
    if (!Array.isArray(items)) return;
    const counts = { pending: 0, approved: 0, rejected: 0 };
    const today = new Date().toISOString().slice(0, 10);
    let todayStatus = "Tidak ada izin aktif";
    let pendingToday = 0;
    items.forEach((item) => {
      const status = String(item.status || "pending").toLowerCase();
      if (Object.prototype.hasOwnProperty.call(counts, status)) counts[status] += 1;
      const start = String(item.date_from || "");
      const end = String(item.date_to || "");
      if (start && end && start <= today && today <= end) {
        if (status === "approved" && todayStatus === "Tidak ada izin aktif") {
          todayStatus = permissionTypeLabel(item);
        } else if (status === "pending") {
          pendingToday += 1;
        }
      }
    });
    if (todayStatus === "Tidak ada izin aktif" && pendingToday) todayStatus = "Pending approval";
    setText("[data-v2-permission-pending]", counts.pending);
    setText("[data-v2-permission-approved]", counts.approved);
    setText("[data-v2-permission-rejected]", counts.rejected);
    setText("[data-v2-permission-total]", items.length);
    setText("[data-v2-permission-today]", todayStatus);
  }

  function renderPermissionHistory(items){
    const list = document.querySelector("[data-v2-leave-list]");
    if (!list || !Array.isArray(items)) return;
    syncPermissionSummary(items);
    if (!items.length) {
      list.innerHTML = '<div class="permission-empty"><span class="attendance-menu-icon attendance-menu-icon--permission" aria-hidden="true"></span><strong>Belum ada pengajuan</strong><p>Riwayat perizinan pribadi akan muncul di sini setelah pengajuan dikirim.</p></div>';
      return;
    }
    list.innerHTML = items.slice(0, 12).map((item) => {
      const status = String(item.status || "pending").toLowerCase();
      const note = item.note ? `<small>Catatan: ${escapeHtml(item.note)}</small>` : "";
      const approver = item.approver && item.approver !== "-" ? ` / ${escapeHtml(item.approver)}` : "";
      const attachment = item.attachment_url ? `<a href="${escapeHtml(item.attachment_url)}" target="_blank" rel="noopener">Lampiran</a>` : "";
      const submit = item.can_submit ? `<button class="small-action" type="button" data-v2-leave-submit="${escapeHtml(item.id || "")}">Submit</button>` : "";
      const cancel = item.can_cancel ? `<button class="small-action" type="button" data-v2-leave-cancel="${escapeHtml(item.id || "")}">Cancel</button>` : "";
      return `
        <article class="permission-history-item is-${escapeHtml(status)}">
          <div>
            <strong>${escapeHtml(permissionTypeLabel(item))}</strong>
            <span>${escapeHtml(item.date_from || "-")} - ${escapeHtml(item.date_to || "-")}</span>
          </div>
          <em>${escapeHtml(permissionStatusLabel(status))}</em>
          <p>${escapeHtml(permissionReason(item))}</p>
          <small>${escapeHtml(item.created_at || "-")}${approver}</small>
          ${note}
          ${attachment}
          ${submit}
          ${cancel}
        </article>
      `;
    }).join("");
    list.querySelectorAll("[data-v2-leave-submit]").forEach((button) => {
      button.addEventListener("click", () => transitionPermissionRequest(button, "submit"));
    });
    list.querySelectorAll("[data-v2-leave-cancel]").forEach((button) => {
      button.addEventListener("click", () => transitionPermissionRequest(button, "cancel"));
    });
  }

  async function transitionPermissionRequest(button, action){
    const id = button?.dataset.v2LeaveSubmit || button?.dataset.v2LeaveCancel || "";
    if (!id) return;
    const status = document.querySelector("[data-v2-leave-status]");
    button.disabled = true;
    if (status) status.textContent = action === "submit" ? "Submit draft izin..." : "Membatalkan izin...";
    const data = new FormData();
    data.append("csrf_token", csrfToken);
    try {
      const response = await fetch(`/api/leave/requests/${encodeURIComponent(id)}/${action}`, { method: "POST", body: data });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) throw new Error(payload.message || "Pengajuan izin gagal diproses.");
      if (status) status.textContent = payload.message || "Pengajuan izin diproses.";
      await refreshPermissionHistory();
    } catch (err) {
      if (status) status.textContent = err.message || "Pengajuan izin gagal diproses.";
      button.disabled = false;
    }
  }

  async function refreshPermissionHistory(){
    const endpoint = dashboardData.actions?.leave_my || "/api/leave/my";
    try {
      const response = await fetch(endpoint, { headers: { "Accept": "application/json" } });
      const payload = await response.json().catch(() => ({}));
      if (response.ok && payload.ok) renderPermissionHistory(payload.data || []);
    } catch (err) {
      // The current server-rendered history remains visible if refresh fails.
    }
  }

  function bindPermissionForm(){
    document.querySelectorAll("[data-v2-leave-form]").forEach((form) => {
      if (form.dataset.v2LeaveBound === "1") return;
      form.dataset.v2LeaveBound = "1";
      const status = form.querySelector("[data-v2-leave-status]");
      const startDate = form.querySelector('input[name="date_from"]');
      const endDate = form.querySelector('input[name="date_to"]');
      const today = new Date().toISOString().slice(0, 10);
      if (startDate && startDate.type === "date") startDate.min = today;
      if (endDate && endDate.type === "date") endDate.min = today;
      startDate?.addEventListener("change", () => {
        if (!endDate) return;
        endDate.min = startDate.value || today;
        if (!endDate.value || endDate.value < startDate.value) endDate.value = startDate.value;
      });
      form.querySelectorAll('input[name="permission_type"]').forEach((input) => {
        input.addEventListener("change", () => syncPermissionBaseType(form));
      });
      syncPermissionBaseType(form);
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        syncPermissionBaseType(form);
        if (startDate?.value && endDate?.value && endDate.value < startDate.value) {
          if (status) status.textContent = "Tanggal selesai harus sama atau setelah tanggal mulai.";
          return;
        }
        const submit = form.querySelector('button[type="submit"]');
        const endpoint = dashboardData.actions?.leave_request || "/api/leave/request";
        const data = new FormData(form);
        data.append("csrf_token", csrfToken);
        data.set("request_action", event.submitter?.value || "submit");
        if (status) status.textContent = "Mengirim pengajuan...";
        if (submit) submit.disabled = true;
        try {
          const response = await fetch(endpoint, { method: "POST", body: data });
          const payload = await response.json().catch(() => ({}));
          if (!response.ok || !payload.ok) {
            throw new Error(payload.message || "Pengajuan izin gagal dikirim.");
          }
          if (status) status.textContent = payload.message || "Pengajuan izin dikirim.";
          form.reset();
          syncPermissionBaseType(form);
          await refreshPermissionHistory();
        } catch (err) {
          if (status) status.textContent = err.message || "Pengajuan izin gagal dikirim.";
        } finally {
          if (submit) submit.disabled = false;
        }
      });
    });
  }

  document.querySelectorAll("[data-v2-panic-open]").forEach((button) => {
    button.addEventListener("click", openPanic);
  });
  document.querySelectorAll("[data-v2-panic-close]").forEach((button) => {
    button.addEventListener("click", closePanic);
  });
  panicSheet?.addEventListener("click", (event) => {
    if (event.target === panicSheet) closePanic();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closePanic();
  });
  panicSend?.addEventListener("click", sendPanic);
  document.querySelector("[data-v2-refresh]")?.addEventListener("click", refreshDashboard);
  document.querySelector("[data-v2-facilities]")?.addEventListener("click", (event) => {
    const tile = event.target.closest(".facility-tile");
    if (tile?.classList.contains("is-disabled")) event.preventDefault();
  });
  window.addEventListener("online", updateNetworkBanner);
  window.addEventListener("offline", updateNetworkBanner);

  bindProfilePhotoFallback();
  bindHeroAvatarUpload();
  bindFacilityRoll();
  bindFloatingBottomNav();
  bindPermissionForm();
  updateNetworkBanner();
  render(dashboardData);
})();
