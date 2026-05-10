(function(){
  const root = document.querySelector("[data-dashboard-v2-root]");
  if (!root) return;

  let dashboardData = window.__EMPLOYEE_DASHBOARD_V2__ || {};
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const apiUrl = root.dataset.dashboardApi || "/api/employee/dashboard-v2";
  const networkBanner = document.querySelector("[data-v2-network-banner]");
  const panicSheet = document.querySelector("[data-v2-panic-sheet]");
  const panicStatus = document.querySelector("[data-v2-panic-status]");
  const panicSend = document.querySelector("[data-v2-panic-send]");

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

  function renderKpiBig(items){
    if (!Array.isArray(items)) return;
    items.forEach((item) => {
      const card = document.querySelector(`[data-v2-kpi-big] [data-kpi-key="${item.key}"]`);
      if (!card) return;
      card.className = `kpi-big-card tone-${item.tone || "muted"}`;
      const strong = card.querySelector("strong");
      const meta = card.querySelector("span:not(.kpi-symbol)");
      if (strong) strong.textContent = item.value || "-";
      if (meta) meta.textContent = item.meta || "";
    });
  }

  function renderKpiSmall(items){
    if (!Array.isArray(items)) return;
    items.forEach((item) => {
      const card = document.querySelector(`[data-v2-kpi-small] [data-kpi-key="${item.key}"]`);
      const value = card?.querySelector("strong");
      if (value) value.textContent = item.value || "-";
    });
  }

  function renderFacilities(items){
    if (!Array.isArray(items)) return;
    items.forEach((item) => {
      const tile = document.querySelector(`[data-v2-facilities] [data-facility-key="${item.key}"]`);
      if (!tile) return;
      tile.classList.toggle("is-disabled", !item.enabled);
      tile.setAttribute("aria-disabled", item.enabled ? "false" : "true");
    });
  }

  function render(data){
    if (!data || typeof data !== "object") return;
    dashboardData = data;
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
      const isHomeDock = document.body?.classList.contains("employee-v2-home");

      const syncHomeViewportDock = () => {
        if (!isHomeDock) return;
        const viewport = window.visualViewport;
        const width = viewport?.width || window.innerWidth || document.documentElement.clientWidth || 0;
        const left = (viewport?.offsetLeft || 0) + (width / 2);
        const dockWidth = Math.max(0, Math.min(410, width - (width <= 340 ? 20 : 26)));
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
          items.forEach((other) => {
            const isCurrent = other === item;
            other.classList.toggle("is-active", isCurrent);
            if (isCurrent) {
              other.setAttribute("aria-current", "page");
            } else {
              other.removeAttribute("aria-current");
            }
          });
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
  bindFloatingBottomNav();
  updateNetworkBanner();
  render(dashboardData);
  refreshDashboard();
})();
