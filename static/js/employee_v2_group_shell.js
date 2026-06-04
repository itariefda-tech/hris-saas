(function(){
  function root(){
    return document.querySelector("[data-v2-group-root]");
  }

  function payloadFor(key){
    return (window.__EMPLOYEE_V2_GROUP_PAYLOADS__ || {})[key] || null;
  }

  function activePanel(){
    return root()?.querySelector("[data-v2-panel].is-active");
  }

  function isInsideHiddenPanel(node, panel){
    const owner = node?.closest?.("[data-v2-panel]");
    return Boolean(owner && owner !== panel);
  }

  function qs(selector){
    const groupRoot = root(), panel = activePanel();
    if (!groupRoot || !panel) return null;
    const panelNode = panel.querySelector(selector);
    if (panelNode) return panelNode;
    const sharedNode = groupRoot.querySelector(selector);
    return sharedNode && !isInsideHiddenPanel(sharedNode, panel) ? sharedNode : null;
  }

  function qsa(selector){
    const groupRoot = root(), panel = activePanel();
    if (!groupRoot || !panel) return null;
    const nodes = new Set();
    panel.querySelectorAll(selector).forEach((node) => nodes.add(node));
    groupRoot.querySelectorAll(selector).forEach((node) => {
      if (!isInsideHiddenPanel(node, panel)) nodes.add(node);
    });
    return Array.from(nodes);
  }

  function samePanelUrl(url){
    const panel = root()?.querySelector(`[data-v2-panel][data-v2-panel-url="${url.pathname}"]`);
    return panel || Array.from(root()?.querySelectorAll("[data-v2-panel]") || []).find((item) => {
      try {
        return new URL(item.dataset.v2PanelUrl || "", window.location.href).pathname === url.pathname;
      } catch (err) {
        return false;
      }
    });
  }

  function setText(selector, value){
    const node = document.querySelector(selector);
    if (node) node.textContent = value || "";
  }

  function setActiveLink(key){
    document.querySelectorAll("[data-v2-panel-link]").forEach((link) => {
      const active = link.dataset.v2PanelKey === key;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  function panelIndex(panel){
    return Array.from(root()?.querySelectorAll("[data-v2-panel]") || []).indexOf(panel);
  }

  function animatePanelEnter(panel, previous){
    if (!panel || !window.matchMedia("(max-width: 900px)").matches) return;
    const direction = panelIndex(panel) >= panelIndex(previous)
      ? "employee-v2-panel-enter--forward"
      : "employee-v2-panel-enter--back";
    panel.classList.add("employee-v2-panel-enter", direction);
    window.setTimeout(() => {
      panel.classList.remove(
        "employee-v2-panel-enter",
        "employee-v2-panel-enter--forward",
        "employee-v2-panel-enter--back"
      );
    }, 260);
  }

  function partialUrlForKey(key, sourceUrl){
    const url = new URL(`/api/employee/dashboard-v2/partial/${encodeURIComponent(key)}`, window.location.origin);
    const current = sourceUrl ? new URL(sourceUrl, window.location.href) : new URL(window.location.href);
    current.searchParams.forEach((value, name) => {
      if (name === "route_id") url.searchParams.set(name, value);
    });
    return url.href;
  }

  function stripGroupChrome(main){
    const clone = main.cloneNode(true);
    clone.querySelector(".employee-v2-topbar")?.remove();
    clone.querySelector(".page-hero")?.remove();
    clone.querySelector("[data-v2-group-menu]")?.remove();
    clone.querySelector(".attendance-menu-grid")?.remove();
    clone.querySelector(".patrol-ops-menu-grid")?.remove();
    return clone.innerHTML.trim();
  }

  async function loadLazyPanel(panel, key, options){
    if (!panel || panel.dataset.v2PanelLazy !== "1") return true;
    panel.dataset.v2PanelLazy = "loading";
    panel.classList.add("is-loading");
    try {
      const response = await fetch(partialUrlForKey(key, options?.url), {
        credentials: "same-origin",
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      const json = await response.json().catch(() => null);
      if (!response.ok || !json?.ok || !json.data?.html) throw new Error(json?.message || "Gagal memuat panel.");
      const doc = new DOMParser().parseFromString(json.data.html, "text/html");
      const main = doc.querySelector("#v2-page-main") || doc.querySelector("main");
      if (!main) throw new Error("Fragment panel tidak valid.");
      const bodyHtml = stripGroupChrome(main);
      if (!bodyHtml) throw new Error("Konten panel kosong.");
      panel.innerHTML = bodyHtml;
      const page = json.data.v2_page || {};
      panel.dataset.v2PanelTitle = page.title || main.querySelector("h1")?.textContent?.trim() || panel.dataset.v2PanelTitle || "";
      panel.dataset.v2PanelDescription = page.description || main.querySelector(".page-hero__description")?.textContent?.trim() || panel.dataset.v2PanelDescription || "";
      panel.dataset.v2PanelKicker = page.kicker || main.querySelector(".section-kicker")?.textContent?.trim() || panel.dataset.v2PanelKicker || "";
      panel.dataset.v2PanelBodyClass = json.data.body_class || panel.dataset.v2PanelBodyClass || "";
      panel.dataset.v2PanelDocumentTitle = json.data.title || panel.dataset.v2PanelDocumentTitle || document.title;
      if (json.data.payload) {
        window.__EMPLOYEE_V2_GROUP_PAYLOADS__ = window.__EMPLOYEE_V2_GROUP_PAYLOADS__ || {};
        window.__EMPLOYEE_V2_GROUP_PAYLOADS__[key] = json.data.payload;
      }
      panel.dataset.v2PanelLazy = "0";
      return true;
    } catch (err) {
      panel.dataset.v2PanelLazy = "1";
      console.warn("[EmployeeV2GroupShell] lazy panel failed", err);
      return false;
    } finally {
      panel.classList.remove("is-loading");
    }
  }

  function ensureGuardSetupScript(key){
    if (key !== "guardtur_setup" || window.QRCode?.toDataURL || document.querySelector("[data-v2-qrcode-lib]")) return;
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/qrcode@1.5.3/build/qrcode.min.js";
    script.dataset.v2QrcodeLib = "1";
    document.head.appendChild(script);
  }

  async function activatePanel(panel, options){
    const groupRoot = root();
    if (!groupRoot || !panel) return false;
    const key = panel.dataset.v2PanelKey || "";
    const previous = groupRoot.querySelector("[data-v2-panel].is-active");
    if (previous === panel) return true;
    const loaded = await loadLazyPanel(panel, key, options);
    if (!loaded) {
      window.location.href = options?.url || panel.dataset.v2PanelUrl || window.location.href;
      return false;
    }
    window.dispatchEvent(new CustomEvent("employeev2:group-panel-before-hide", { detail: { pageKey: previous?.dataset.v2PanelKey || "" } }));
    window.dispatchEvent(new CustomEvent("employeev2:group-panel-cleanup", { detail: { pageKey: previous?.dataset.v2PanelKey || "" } }));
    window.dispatchEvent(new Event("employeev2:before-swap"));
    groupRoot.querySelectorAll("[data-v2-panel]").forEach((item) => {
      const active = item === panel;
      item.hidden = !active;
      item.classList.toggle("is-active", active);
    });
    animatePanelEnter(panel, previous);
    groupRoot.dataset.v2ActivePanel = key;
    groupRoot.dataset.v2Page = key;
    document.title = panel.dataset.v2PanelDocumentTitle || document.title;
    document.body.className = panel.dataset.v2PanelBodyClass || document.body.className;
    setText("[data-v2-group-title]", panel.dataset.v2PanelTitle);
    setText("[data-v2-group-description]", panel.dataset.v2PanelDescription);
    setText("[data-v2-group-kicker]", panel.dataset.v2PanelKicker || "Attendance Ops");
    setActiveLink(key);
    const payload = payloadFor(key);
    if (payload) {
      if (window.EmployeeV2Api?.state?.setDashboardPayload) window.EmployeeV2Api.state.setDashboardPayload(payload);
      else window.__EMPLOYEE_DASHBOARD_V2__ = payload;
    }
    delete groupRoot.dataset.v2PageInitialized;
    window.EmployeeV2Pages?.init?.();
    const targetUrl = options?.url || panel.dataset.v2PanelUrl || window.location.href;
    if (options?.push !== false) window.history.pushState({ employeeV2Group: true, pageKey: key }, "", targetUrl);
    window.scrollTo({ top: 0, behavior: "instant" });
    ensureGuardSetupScript(key);
    window.dispatchEvent(new CustomEvent("employeev2:group-panel-after-show", { detail: { pageKey: key } }));
    return true;
  }

  function navigateToUrl(url, options){
    if (!root()) return false;
    const targetUrl = url instanceof URL ? url : new URL(url, window.location.href);
    if (targetUrl.origin !== window.location.origin) return false;
    const panel = samePanelUrl(targetUrl);
    if (!panel) return false;
    activatePanel(panel, { ...options, url: targetUrl.href });
    return true;
  }

  function scheduleWarmLazyPanels(){
    if (navigator.connection?.saveData) return;
    const run = async () => {
      const groupRoot = root();
      if (!groupRoot) return;
      const panels = Array.from(groupRoot.querySelectorAll('[data-v2-panel][data-v2-panel-lazy="1"]'));
      for (const panel of panels) {
        await loadLazyPanel(panel, panel.dataset.v2PanelKey || "");
        await new Promise((resolve) => window.setTimeout(resolve, 120));
      }
    };
    if (window.requestIdleCallback) {
      window.requestIdleCallback(run, { timeout: 1200 });
    } else {
      window.setTimeout(run, 650);
    }
  }

  function primeHistoryState(){
    const panel = activePanel();
    if (!panel || !window.history?.replaceState) return;
    window.history.replaceState({ employeeV2Group: true, pageKey: panel.dataset.v2PanelKey || "" }, "", window.location.href);
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("[data-v2-panel-link]");
    if (!link || !root()) return;
    const url = new URL(link.href, window.location.href);
    if (navigateToUrl(url)) {
      event.preventDefault();
      event.stopPropagation();
    }
  }, true);

  window.addEventListener("popstate", () => {
    const targetUrl = new URL(window.location.href);
    if (navigateToUrl(targetUrl, { push: false })) return;
    if (targetUrl.pathname.startsWith("/dashboard/pegawai-enterprise/")) return;
    window.location.reload();
  });

  primeHistoryState();
  ensureGuardSetupScript(activePanel()?.dataset.v2PanelKey || "");
  scheduleWarmLazyPanels();
  window.EmployeeV2GroupShell = { navigateToUrl, qs, qsa };
})();
