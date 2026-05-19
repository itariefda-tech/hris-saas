(function(){
  const pageCache = new Map();
  const ttlMs = 45 * 1000;
  let activeController = null;

  function isEmployeeV2Url(url){
    return url.origin === window.location.origin
      && url.pathname.startsWith("/dashboard/pegawai-enterprise/")
      && url.pathname !== "/dashboard/pegawai-enterprise";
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
    const response = await fetch(url, {
      headers: { "X-Employee-V2-Prefetch": "1" },
      signal,
    });
    if (!response.ok) throw new Error("Page fetch failed");
    const html = await response.text();
    pageCache.set(url, { html, cachedAt: Date.now() });
    return html;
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

  function setLoading(isLoading){
    document.documentElement.classList.toggle("employee-v2-is-swapping", Boolean(isLoading));
    document.querySelector("[data-floating-bottom-nav]")?.classList.toggle("is-loading", Boolean(isLoading));
  }

  function updateActiveNav(doc){
    const nextNav = doc.querySelector("[data-floating-bottom-nav]");
    const currentNav = document.querySelector("[data-floating-bottom-nav]");
    if (nextNav && currentNav) currentNav.replaceWith(nextNav);
  }

  function swapPage(html, url){
    const doc = new DOMParser().parseFromString(html, "text/html");
    const nextMain = doc.querySelector("#v2-page-main");
    const currentMain = document.querySelector("#v2-page-main");
    if (!nextMain || !currentMain) throw new Error("Missing page root");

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
  }

  function prefetch(anchor){
    const url = new URL(anchor.href, window.location.href);
    if (!isEmployeeV2Url(url) || getCached(url.href)) return;
    fetchPage(url.href).catch(() => {});
  }

  async function navigate(event, anchor){
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const url = new URL(anchor.href, window.location.href);
    if (!isEmployeeV2Url(url)) return;
    event.preventDefault();
    activeController?.abort();
    activeController = new AbortController();
    setLoading(true);
    try {
      const html = await fetchPage(url.href, activeController.signal);
      swapPage(html, url.href);
    } catch (err) {
      window.location.href = url.href;
    } finally {
      setLoading(false);
    }
  }

  document.addEventListener("pointerenter", (event) => {
    const anchor = event.target.closest?.("a[href]");
    if (anchor) prefetch(anchor);
  }, true);

  document.addEventListener("touchstart", (event) => {
    const anchor = event.target.closest?.("a[href]");
    if (anchor) prefetch(anchor);
  }, { passive: true, capture: true });

  document.addEventListener("click", (event) => {
    const anchor = event.target.closest?.("a[href]");
    if (anchor) navigate(event, anchor);
  });

  window.addEventListener("popstate", () => {
    window.location.reload();
  });
})();
