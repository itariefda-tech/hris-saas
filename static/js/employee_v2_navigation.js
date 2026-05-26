(function(){
  const pageCache = new Map();
  const inflightPages = new Map();
  const B = "/dashboard/pegawai-enterprise";
  const groupOrders = {
    attendance: [
      `${B}/attendance`,
      `${B}/attendance/check`,
      `${B}/attendance/selfie`,
      `${B}/selfie`,
      `${B}/attendance/selfie-data-record`,
      `${B}/attendance/permission`,
      `${B}/attendance/report`,
    ],
    patrol: [
      `${B}/emergency`,
      `${B}/patrol`,
      `${B}/patrol/gate`,
      `${B}/patrol/incident`,
      `${B}/patrol/evidence`,
    ],
    guardtur: [
      `${B}/guardtur`,
      `${B}/guardtur/map`,
      `${B}/guardtur/scanner`,
      `${B}/guardtur/report`,
      `${B}/guardtur/setup`,
    ],
    personal: [
      `${B}/personal`,
      `${B}/personal/documents`,
      `${B}/personal/hr`,
      `${B}/personal/payroll`,
      `${B}/personal/settings`,
    ],
  };
  const ttlMs = 45 * 1000;
  let activeController = null;
  let pendingAnchor = null;
  let warmHandle = null;

  function isEmployeeV2Url(url){
    return url.origin === window.location.origin
      && url.pathname.startsWith(`${B}/`)
      && url.pathname !== B;
  }

  function groupFromPath(pathname){
    if (pathname === `${B}/selfie` || pathname.startsWith(`${B}/attendance`)) return "attendance";
    if (pathname === `${B}/emergency` || pathname.startsWith(`${B}/patrol`)) return "patrol";
    if (pathname.startsWith(`${B}/guardtur`)) return "guardtur";
    if (pathname.startsWith(`${B}/personal`)) return "personal";
    return "";
  }

  function isSameGroupUrl(url){
    const currentGroup = groupFromPath(window.location.pathname);
    return Boolean(currentGroup) && currentGroup === groupFromPath(url.pathname);
  }

  function pageIndex(group, pathname){
    const index = (groupOrders[group] || []).indexOf(pathname.replace(/\/$/, ""));
    return index < 0 ? 0 : index;
  }

  function groupUrlAt(group, index){
    const path = (groupOrders[group] || [])[index];
    return path ? new URL(path, window.location.origin) : null;
  }

  function pageKeyFromPath(pathname){
    const path = pathname.replace(/\/$/, "");
    const base = `${B}/`;
    if (path === `${B}/emergency`) return "emergency";
    if (path === `${B}/selfie`) return "selfie";
    if (path === `${B}/attendance` || path === `${B}/attendance/check`) return "attendance_check";
    if (path.startsWith(`${B}/attendance/`)) {
      return {
        "selfie": "attendance_selfie",
        "selfie-data-record": "attendance_selfie_bank",
        "permission": "attendance_permission",
        "report": "attendance_report",
      }[path.slice(`${B}/attendance/`.length)] || "";
    }
    if (path === `${B}/patrol`) return "patrol";
    if (path.startsWith(`${base}patrol/`)) return `patrol_${path.slice(`${base}patrol/`.length)}`.replace(/-/g, "_");
    if (path === `${B}/guardtur`) return "guardtur";
    if (path.startsWith(`${base}guardtur/`)) return `guardtur_${path.slice(`${base}guardtur/`.length)}`.replace(/-/g, "_");
    if (path === `${B}/personal`) return "personal";
    if (path.startsWith(`${base}personal/`)) return `personal_${path.slice(`${base}personal/`.length)}`.replace(/-/g, "_");
    return "";
  }

  function partialUrlFor(url){
    const pageKey = pageKeyFromPath(url.pathname);
    if (!pageKey) return "";
    const partial = new URL(`/api/employee/dashboard-v2/partial/${encodeURIComponent(pageKey)}`, window.location.origin);
    url.searchParams.forEach((value, key) => partial.searchParams.set(key, value));
    return partial.href;
  }

  function isSwipeIgnoredTarget(target){
    return Boolean(target?.closest?.('input,textarea,select,label,video,audio,[contenteditable="true"],[data-v2-no-swipe]'));
  }

  function swapDirection(url){
    const group = groupFromPath(window.location.pathname);
    return pageIndex(group, url.pathname) < pageIndex(group, window.location.pathname) ? "back" : "forward";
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

  function parseDocument(html){
    return new DOMParser().parseFromString(html, "text/html");
  }

  function ensureStylesheet(){}

  function syncPageStyles(){}

  async function fetchPage(url, signal){
    const cached = getCached(url);
    if (cached) return cached;
    if (inflightPages.has(url)) return inflightPages.get(url);
    const partialUrl = partialUrlFor(new URL(url, window.location.href));
    if (!partialUrl) throw new Error("Missing partial URL");
    const request = fetch(partialUrl, {
      headers: {"Accept":"application/json","X-Employee-V2-Partial":"1"},
      signal,
    }).then((response) => {
      if (!response.ok) throw new Error("Partial page fetch failed");
      return response.json();
    }).then((json) => {
      if (json?.ok === false || !json?.data?.html) throw new Error("Partial page payload failed");
      const page = {
        html: json.data.html || "",
        bottomNav: json.data.bottom_nav || "",
        bodyClass: json.data.body_class || "",
        title: json.data.title || "",
        payload: json.data.payload || null,
      };
      pageCache.set(url, { html: page, cachedAt: Date.now() });
      return page;
    });
    if (!signal) {
      inflightPages.set(url, request);
      request.finally(() => inflightPages.delete(url));
    }
    return request;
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
    window.setTimeout(() => document.documentElement.classList.remove("employee-v2-swap-enter"), 220);
  }

  async function swapPage(page, url){
    const doc = parseDocument(page.html || "");
    const nextMain = doc.querySelector("#v2-page-main");
    const currentMain = document.querySelector("#v2-page-main");
    if (!nextMain || !currentMain) throw new Error("Missing page root");

    syncPageStyles();
    window.dispatchEvent(new Event("employeev2:before-swap"));
    if (page.payload) {
      if (window.EmployeeV2Api?.state?.setDashboardPayload) {
        window.EmployeeV2Api.state.setDashboardPayload(page.payload);
      } else {
        window.__EMPLOYEE_DASHBOARD_V2__ = page.payload;
      }
    }

    document.title = page.title || document.title;
    document.body.className = page.bodyClass || document.body.className;
    currentMain.replaceWith(nextMain);
    if (page.bottomNav) updateActiveNav(parseDocument(page.bottomNav));
    window.history.pushState({ employeeV2: true }, "", url);
    window.scrollTo({ top: 0, behavior: "instant" });
    window.EmployeeV2Pages?.init?.();
    playSwapEnter();
    scheduleWarmGroupCache();
  }

  function prefetch(anchor){
    const url = new URL(anchor.href, window.location.href);
    if (document.querySelector("[data-v2-group-root]") && isSameGroupUrl(url)) return;
    if (!isEmployeeV2Url(url) || !isSameGroupUrl(url) || url.href === window.location.href || getCached(url.href)) return;
    fetchPage(url.href).catch(() => {});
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
    if (window.EmployeeV2GroupShell?.navigateToUrl?.(url)) return;
    setSwapDirection(swapDirection(url));
    activeController?.abort();
    activeController = new AbortController();
    setLoading(true);
    try {
      await swapPage(await fetchPage(url.href, activeController.signal), url.href);
    } catch (err) {
      window.location.href = url.href;
    } finally {
      setLoading(false);
      clearPendingAnchor();
    }
  }

  function bindSwipeNavigation(){
    let sx = 0, sy = 0, st = 0, pid = null, on = false, lastSwipeNavAt = 0;
    const reset = () => {
      on = false;
      pid = null;
    };
    const canSwipeFrom = (target) => Boolean(groupFromPath(window.location.pathname)) && !isSwipeIgnoredTarget(target);
    function maybeNavigateByDelta(dx, dy, elapsed){
      if (elapsed > 700 || Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy) * 1.2 || Date.now() - lastSwipeNavAt < 450) return;
      const group = groupFromPath(window.location.pathname);
      const nextUrl = groupUrlAt(group, pageIndex(group, window.location.pathname) + (dx < 0 ? 1 : -1));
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
      maybeNavigateByDelta(event.clientX - sx, event.clientY - sy, Date.now() - st);
    }, { passive: true });
    document.addEventListener("pointercancel", reset, { passive: true });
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
    if (window.EmployeeV2GroupShell?.navigateToUrl?.(new URL(location.href), { push: false })) return;
    location.reload();
  });
  bindSwipeNavigation();
  scheduleWarmGroupCache();
})();
