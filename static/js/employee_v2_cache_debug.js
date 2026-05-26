(function(){
  const VERSION = "employee-v2-cache-debug-20260527";
  const CLEAR_PARAMS = ["v2_clear_cache", "clear_v2_cache", "employee_v2_clear_cache"];
  const DEBUG_KEYS = ["employee-v2", "employee_v2", "dashboard-v2", "dashboard_v2"];

  function wantsClear(){
    const params = new URLSearchParams(window.location.search);
    return CLEAR_PARAMS.some((key) => params.has(key));
  }

  function removeParamFromUrl(){
    const url = new URL(window.location.href);
    CLEAR_PARAMS.forEach((key) => url.searchParams.delete(key));
    url.searchParams.set("v2_cache_bust", String(Date.now()));
    window.history.replaceState(window.history.state, "", url.href);
    return url.href;
  }

  function clearWebStorage(storage){
    if (!storage) return [];
    const removed = [];
    for (let index = storage.length - 1; index >= 0; index -= 1) {
      const key = storage.key(index);
      if (key && DEBUG_KEYS.some((needle) => key.toLowerCase().includes(needle))) {
        storage.removeItem(key);
        removed.push(key);
      }
    }
    return removed;
  }

  async function clearBrowserCaches(){
    const removed = { caches: [], serviceWorkers: 0, localStorage: [], sessionStorage: [] };
    if (window.caches?.keys) {
      const keys = await window.caches.keys();
      await Promise.all(keys.map(async (key) => {
        if (DEBUG_KEYS.some((needle) => key.toLowerCase().includes(needle))) {
          if (await window.caches.delete(key)) removed.caches.push(key);
        }
      }));
    }
    if (navigator.serviceWorker?.getRegistrations) {
      const registrations = await navigator.serviceWorker.getRegistrations();
      await Promise.all(registrations.map(async (registration) => {
        if (await registration.unregister()) removed.serviceWorkers += 1;
      }));
    }
    try { removed.localStorage = clearWebStorage(window.localStorage); } catch (err) {}
    try { removed.sessionStorage = clearWebStorage(window.sessionStorage); } catch (err) {}
    return removed;
  }

  async function clearAndReload(){
    const removed = await clearBrowserCaches();
    window.__EMPLOYEE_V2_CACHE_DEBUG_LAST__ = { version: VERSION, removed, clearedAt: new Date().toISOString() };
    window.location.replace(removeParamFromUrl());
  }

  window.EmployeeV2CacheDebug = {
    version: VERSION,
    clear: clearBrowserCaches,
    clearAndReload,
  };

  if (wantsClear()) clearAndReload();
})();
