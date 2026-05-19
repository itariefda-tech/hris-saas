(function(){
  const listeners = [];
  const observers = [];
  const mediaCleanups = new Set();

  function on(target, type, handler, options){
    if (!target || !type || !handler) return () => {};
    target.addEventListener(type, handler, options);
    const cleanup = () => target.removeEventListener(type, handler, options);
    listeners.push(cleanup);
    return cleanup;
  }

  function observe(observer){
    if (!observer || typeof observer.disconnect !== "function") return observer;
    observers.push(observer);
    return observer;
  }

  function registerMediaCleanup(cleanup){
    if (typeof cleanup !== "function") return () => {};
    mediaCleanups.add(cleanup);
    return () => mediaCleanups.delete(cleanup);
  }

  function cleanupMedia(){
    mediaCleanups.forEach((cleanup) => {
      try { cleanup(); } catch (err) {}
    });
    mediaCleanups.clear();
  }

  function cleanupPage(){
    cleanupMedia();
    while (observers.length) {
      try { observers.pop().disconnect(); } catch (err) {}
    }
    while (listeners.length) {
      try { listeners.pop()(); } catch (err) {}
    }
  }

  window.EmployeeV2Lifecycle = {
    on,
    observe,
    registerMediaCleanup,
    cleanupMedia,
    cleanupPage,
  };

  window.addEventListener("employeev2:before-swap", cleanupPage);
  window.addEventListener("pagehide", cleanupMedia);
})();
