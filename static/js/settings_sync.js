(function(){
  const endpoint = "/api/app/settings-revision";
  const pollMs = 10000;
  let currentRevision = String(window.__GMI_SETTINGS_REVISION || "0");
  let reloading = false;

  async function checkRevision(){
    if (reloading || typeof fetch !== "function") return;
    try {
      const response = await fetch(endpoint, {
        cache: "no-store",
        credentials: "same-origin",
      });
      const payload = await response.json().catch(() => ({}));
      const nextRevision = String(payload?.data?.revision || payload?.revision || "0");
      if (!response.ok || !nextRevision || nextRevision === "0"){
        return;
      }
      if (!currentRevision || currentRevision === "0"){
        currentRevision = nextRevision;
        window.__GMI_SETTINGS_REVISION = nextRevision;
        return;
      }
      if (nextRevision !== currentRevision){
        reloading = true;
        window.location.reload();
      }
    } catch (_err) {
      // Best effort only; the next poll/focus event will retry.
    }
  }

  window.GMISettingsSync = {
    check: checkRevision,
    setRevision(revision){
      currentRevision = String(revision || "0");
      window.__GMI_SETTINGS_REVISION = currentRevision;
    },
  };

  window.setTimeout(checkRevision, 3000);
  window.setInterval(checkRevision, pollMs);
  window.addEventListener("focus", checkRevision);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) checkRevision();
  });
})();
