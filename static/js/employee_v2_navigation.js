(function(){
  const pageCache = new Map();
  const inflightPages = new Map();
  const groupOrders = {
    attendance: [
      "/dashboard/pegawai-enterprise/attendance",
      "/dashboard/pegawai-enterprise/attendance/check",
      "/dashboard/pegawai-enterprise/attendance/selfie",
      "/dashboard/pegawai-enterprise/selfie",
      "/dashboard/pegawai-enterprise/attendance/selfie-data-record",
      "/dashboard/pegawai-enterprise/attendance/permission",
      "/dashboard/pegawai-enterprise/attendance/report",
    ],
    patrol: [
      "/dashboard/pegawai-enterprise/emergency",
      "/dashboard/pegawai-enterprise/patrol",
      "/dashboard/pegawai-enterprise/patrol/gate",
      "/dashboard/pegawai-enterprise/patrol/incident",
      "/dashboard/pegawai-enterprise/patrol/evidence",
    ],
    guardtur: [
      "/dashboard/pegawai-enterprise/guardtur",
      "/dashboard/pegawai-enterprise/guardtur/map",
      "/dashboard/pegawai-enterprise/guardtur/scanner",
      "/dashboard/pegawai-enterprise/guardtur/report",
      "/dashboard/pegawai-enterprise/guardtur/setup",
    ],
    personal: [
      "/dashboard/pegawai-enterprise/personal",
      "/dashboard/pegawai-enterprise/personal/documents",
      "/dashboard/pegawai-enterprise/personal/hr",
      "/dashboard/pegawai-enterprise/personal/payroll",
      "/dashboard/pegawai-enterprise/personal/settings",
    ],
  };
  const ttlMs = 45 * 1000;
  let activeController = null;
  let pendingAnchor = null;
  let warmHandle = null;

  function isEmployeeV2Url(url){
    return url.origin === window.location.origin
      && url.pathname.startsWith("/dashboard/pegawai-enterprise/")
      && url.pathname !== "/dashboard/pegawai-enterprise";
  }

  function groupFromPath(pathname){
    if (pathname === "/dashboard/pegawai-enterprise/selfie"
      || pathname.startsWith("/dashboard/pegawai-enterprise/attendance")) return "attendance";
    if (pathname === "/dashboard/pegawai-enterprise/emergency"
      || pathname.startsWith("/dashboard/pegawai-enterprise/patrol")) return "patrol";
    if (pathname.startsWith("/dashboard/pegawai-enterprise/guardtur")) return "guardtur";
    if (pathname.startsWith("/dashboard/pegawai-enterprise/personal")) return "personal";
    return "";
  }

  function isSameGroupUrl(url){
    const currentGroup = groupFromPath(window.location.pathname);
    return Boolean(currentGroup) && currentGroup === groupFromPath(url.pathname);
  }

  function pageIndex(group, pathname){
    const path = pathname.replace(/\/$/, "");
    const order = groupOrders[group] || [];
    const index = order.indexOf(path);
    return index < 0 ? 0 : index;
  }

  function groupUrlAt(group, index){
    const order = groupOrders[group] || [];
    const path = order[index];
    return path ? new URL(path, window.location.origin) : null;
  }

  function isSwipeIgnoredTarget(target){
    return Boolean(target?.closest?.('input,textarea,select,button,video,audio,[contenteditable="true"],[data-v2-no-swipe]'));
  }

  function swapDirection(url){
    const group = groupFromPath(window.location.pathname);
    const fromIndex = pageIndex(group, window.location.pathname);
    const toIndex = pageIndex(group, url.pathname);
    return toIndex < fromIndex ? "back" : "forward";
  }

  function getCached(url){
    const entry = pageCache.get(url);
    if (!entry) return null;
    if (Date.now() - entry.cachedAt > ttlMs) {
      pageCache.delete(url);
      return null;
    }
    return entry.html;
  }

  async function fetchPage(url, signal){
    const cached = getCached(url);
    if (cached) return cached;
    if (inflightPages.has(url)) return inflightPages.get(url);
    const request = fetch(url, {
      headers: { "X-Employee-V2-Prefetch": "1" },
      signal,
    }).then((response) => {
      if (!response.ok) throw new Error("Page fetch failed");
      return response.text().then((html) => {
        pageCache.set(url, { html, cachedAt: Date.now() });
        return html;
      });
    });
    if (!signal) {
      inflightPages.set(url, request);
      request.then(
        () => inflightPages.delete(url),
        () => inflightPages.delete(url)
      );
    }
    return request;
  }

  function parseDocument(html){
    return new DOMParser().parseFromString(html, "text/html");
  }

  function stylesheetLoaded(link){
    try {
      return Boolean(link.sheet);
    } catch (err) {
      return true;
    }
  }

  function ensureStylesheet(sourceLink){
    const rawHref = sourceLink.getAttribute("href");
    if (!rawHref) return Promise.resolve();
    const href = new URL(rawHref, window.location.href).href;
    const existing = Array.from(document.querySelectorAll('link[rel~="stylesheet"]'))
      .find((link) => {
        try {
          return new URL(link.getAttribute("href") || "", window.location.href).href === href;
        } catch (err) {
          return false;
        }
      });
    if (existing) {
      return stylesheetLoaded(existing)
        ? Promise.resolve()
        : new Promise((resolve) => {
          existing.addEventListener("load", resolve, { once: true });
          existing.addEventListener("error", resolve, { once: true });
        });
    }

    const link = document.createElement("link");
    Array.from(sourceLink.attributes).forEach((attr) => link.setAttribute(attr.name, attr.value));
    link.href = href;
    return new Promise((resolve) => {
      link.addEventListener("load", resolve, { once: true });
      link.addEventListener("error", resolve, { once: true });
      document.head.appendChild(link);
    });
  }

  async function syncPageStyles(doc){
    const links = Array.from(doc.querySelectorAll('link[rel~="stylesheet"][href]'));
    await Promise.all(links.map(ensureStylesheet));
  }

  function parsePayload(html){
    const match = html.match(/window\.__EMPLOYEE_DASHBOARD_V2__\s*=\s*(\{[\s\S]*?\});/);
    if (!match) return null;
    try {
      return JSON.parse(match[1]);
    } catch (err) {
      return null;
    }
  }

  function setSwapDirection(direction){
    const root = document.documentElement;
    const sign = direction === "back" ? "-1" : "1";
    root.style.setProperty("--employee-v2-swap-enter-x", `calc(${sign} * 16px)`);
    root.style.setProperty("--employee-v2-swap-exit-x", `calc(${sign} * -10px)`);
    root.dataset.employeeV2SwapDirection = direction;
  }

  function setLoading(isLoading){
    document.documentElement.classList.toggle("employee-v2-is-swapping", Boolean(isLoading));
    document.querySelector("[data-floating-bottom-nav]")?.classList.toggle("is-loading", Boolean(isLoading));
  }

  function setPendingAnchor(anchor){
    if (pendingAnchor && pendingAnchor !== anchor) {
      pendingAnchor.classList.remove("is-swap-pending");
      pendingAnchor.removeAttribute("aria-busy");
    }
    pendingAnchor = anchor || null;
    if (pendingAnchor) {
      pendingAnchor.classList.add("is-swap-pending");
      pendingAnchor.setAttribute("aria-busy", "true");
    }
  }

  function clearPendingAnchor(){
    setPendingAnchor(null);
  }

  function updateActiveNav(doc){
    const nextNav = doc.querySelector("[data-floating-bottom-nav]");
    const currentNav = document.querySelector("[data-floating-bottom-nav]");
    if (nextNav && currentNav) currentNav.replaceWith(nextNav);
  }

  function playSwapEnter(){
    document.documentElement.classList.add("employee-v2-swap-enter");
    window.setTimeout(() => {
      document.documentElement.classList.remove("employee-v2-swap-enter");
    }, 220);
  }

  async function swapPage(html, url){
    const doc = parseDocument(html);
    const nextMain = doc.querySelector("#v2-page-main");
    const currentMain = document.querySelector("#v2-page-main");
    if (!nextMain || !currentMain) throw new Error("Missing page root");

    await syncPageStyles(doc);
    window.dispatchEvent(new Event("employeev2:before-swap"));
    const payload = parsePayload(html);
    if (payload) {
      if (window.EmployeeV2Api?.state?.setDashboardPayload) {
        window.EmployeeV2Api.state.setDashboardPayload(payload);
      } else {
        window.__EMPLOYEE_DASHBOARD_V2__ = payload;
      }
    }

    document.title = doc.title || document.title;
    document.body.className = doc.body.className;
    currentMain.replaceWith(nextMain);
    updateActiveNav(doc);
    window.history.pushState({ employeeV2: true }, "", url);
    window.scrollTo({ top: 0, behavior: "instant" });
    window.EmployeeV2Pages?.init?.();
    playSwapEnter();
    scheduleWarmGroupCache();
  }

  function prefetch(anchor){
    const url = new URL(anchor.href, window.location.href);
    if (!isEmployeeV2Url(url) || !isSameGroupUrl(url) || url.href === window.location.href || getCached(url.href)) return;
    fetchPage(url.href)
      .then((html) => syncPageStyles(parseDocument(html)))
      .catch(() => {});
  }

  function warmGroupCache(){
    if (navigator.connection?.saveData) return;
    const seen = new Set();
    Array.from(document.querySelectorAll('a[href]')).forEach((anchor) => {
      const url = new URL(anchor.href, window.location.href);
      if (seen.has(url.href)) return;
      seen.add(url.href);
      if (isEmployeeV2Url(url) && isSameGroupUrl(url) && url.href !== window.location.href) prefetch(anchor);
    });
  }

  function scheduleWarmGroupCache(){
    if (warmHandle) return;
    const run = () => {
      warmHandle = null;
      warmGroupCache();
    };
    warmHandle = window.requestIdleCallback
      ? window.requestIdleCallback(run, { timeout: 900 })
      : window.setTimeout(run, 480);
  }

  async function navigate(event, anchor){
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const url = new URL(anchor.href, window.location.href);
    if (!isEmployeeV2Url(url) || !isSameGroupUrl(url)) return;
    event.preventDefault();
    setPendingAnchor(anchor);
    navigateToUrl(url);
  }

  async function navigateToUrl(url){
    if (!isEmployeeV2Url(url) || !isSameGroupUrl(url) || url.href === window.location.href) return;
    setSwapDirection(swapDirection(url));
    activeController?.abort();
    activeController = new AbortController();
    setLoading(true);
    try {
      const html = await fetchPage(url.href, activeController.signal);
      await swapPage(html, url.href);
    } catch (err) {
      window.location.href = url.href;
    } finally {
      setLoading(false);
      clearPendingAnchor();
    }
  }

  function bindSwipeNavigation(){
    let sx = 0, sy = 0, st = 0, pid = null, on = false;
    let lastSwipeNavAt = 0;

    function reset(){
      on = false;
      pid = null;
    }

    function canSwipeFrom(target){
      return Boolean(groupFromPath(window.location.pathname)) && !isSwipeIgnoredTarget(target);
    }

    function maybeNavigateByDelta(dx, dy, elapsed){
      if (elapsed > 700 || Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.2) return;
      if (Date.now() - lastSwipeNavAt < 450) return;
      const group = groupFromPath(window.location.pathname);
      const currentIndex = pageIndex(group, window.location.pathname);
      const nextUrl = groupUrlAt(group, currentIndex + (dx < 0 ? 1 : -1));
      if (nextUrl) {
        lastSwipeNavAt = Date.now();
        navigateToUrl(nextUrl);
      }
    }

    document.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "mouse" || (event.button != null && event.button > 0) || !canSwipeFrom(event.target)) return;
      on = true;
      pid = event.pointerId;
      sx = event.clientX;
      sy = event.clientY;
      st = Date.now();
    }, { passive: true });

    document.addEventListener("pointerup", (event) => {
      if (!on || event.pointerId !== pid) return;
      reset();
      const dx = event.clientX - sx, dy = event.clientY - sy;
      maybeNavigateByDelta(dx, dy, Date.now() - st);
    }, { passive: true });

    document.addEventListener("pointercancel", reset, { passive: true });

    let touchStartX = 0;
    let touchStartY = 0;
    let touchStartAt = 0;
    let touchMoved = false;

    document.addEventListener("touchstart", (event) => {
      if (event.touches.length !== 1 || !canSwipeFrom(event.target)) return;
      const touch = event.touches[0];
      touchStartX = touch.clientX;
      touchStartY = touch.clientY;
      touchStartAt = Date.now();
      touchMoved = false;
    }, { passive: true });

    document.addEventListener("touchmove", (event) => {
      if (event.touches.length !== 1 || !touchStartAt) return;
      const touch = event.touches[0];
      const dx = touch.clientX - touchStartX;
      const dy = touch.clientY - touchStartY;
      if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > 10) {
        touchMoved = true;
        event.preventDefault();
      }
    }, { passive: false });

    document.addEventListener("touchend", (event) => {
      if (!touchMoved || !touchStartAt) {
        touchStartAt = 0;
        return;
      }
      const touch = event.changedTouches[0];
      const dx = touch.clientX - touchStartX;
      const dy = touch.clientY - touchStartY;
      const elapsed = Date.now() - touchStartAt;
      touchStartAt = 0;
      maybeNavigateByDelta(dx, dy, elapsed);
    }, { passive: true });

    document.addEventListener("touchcancel", () => {
      touchStartAt = 0;
      touchMoved = false;
    }, { passive: true });
  }

  document.addEventListener("pointerenter", (event) => {
    const anchor = event.target.closest?.("a[href]");
    if (anchor) prefetch(anchor);
  }, true);

  document.addEventListener("click", (event) => {
    const anchor = event.target.closest?.("a[href]");
    if (anchor) navigate(event, anchor);
  });

  window.addEventListener("popstate", () => {
    window.location.reload();
  });
  bindSwipeNavigation();
  scheduleWarmGroupCache();
})();
