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

  function ensureGuardSetupScript(key){
    if (key !== "guardtur_setup" || window.QRCode?.toDataURL || document.querySelector("[data-v2-qrcode-lib]")) return;
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/qrcode@1.5.3/build/qrcode.min.js";
    script.dataset.v2QrcodeLib = "1";
    document.head.appendChild(script);
  }

  function activatePanel(panel, options){
    const groupRoot = root();
    if (!groupRoot || !panel) return false;
    const key = panel.dataset.v2PanelKey || "";
    const previous = groupRoot.querySelector("[data-v2-panel].is-active");
    if (previous === panel) return true;
    window.dispatchEvent(new CustomEvent("employeev2:group-panel-before-hide", { detail: { pageKey: previous?.dataset.v2PanelKey || "" } }));
    window.dispatchEvent(new CustomEvent("employeev2:group-panel-cleanup", { detail: { pageKey: previous?.dataset.v2PanelKey || "" } }));
    window.dispatchEvent(new Event("employeev2:before-swap"));
    groupRoot.querySelectorAll("[data-v2-panel]").forEach((item) => {
      const active = item === panel;
      item.hidden = !active;
      item.classList.toggle("is-active", active);
    });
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
    return panel ? activatePanel(panel, { ...options, url: targetUrl.href }) : false;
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
    if (!navigateToUrl(new URL(window.location.href), { push: false })) window.location.reload();
  });

  primeHistoryState();
  ensureGuardSetupScript(activePanel()?.dataset.v2PanelKey || "");
  window.EmployeeV2GroupShell = { navigateToUrl, qs, qsa };
})();
