(function(){
  const cache = new Map();
  const controllers = new Map();
  const defaultTtlMs = 30 * 1000;

  function cacheKey(url, options = {}){
    return `${String(options.method || "GET").toUpperCase()} ${url}`;
  }

  function getCached(key){
    const entry = cache.get(key);
    if (!entry) return null;
    if (Date.now() - entry.cachedAt > entry.ttlMs) {
      cache.delete(key);
      return null;
    }
    return entry.value;
  }

  async function request(url, options = {}){
    const method = String(options.method || "GET").toUpperCase();
    const key = cacheKey(url, options);
    if (method === "GET" && options.cache !== false) {
      const cached = getCached(key);
      if (cached) return cached;
    }

    if (options.abortKey) controllers.get(options.abortKey)?.abort();
    const controller = new AbortController();
    if (options.abortKey) controllers.set(options.abortKey, controller);
    const fetchOptions = { ...options, method, signal: options.signal || controller.signal };
    delete fetchOptions.abortKey;
    delete fetchOptions.ttlMs;
    delete fetchOptions.cache;

    const helper = window.EmployeeV2Utils?.safeFetch;
    const result = helper
      ? await helper(url, fetchOptions)
      : await fetch(url, fetchOptions).then((response) => response.json());

    if (method === "GET" && result?.ok !== false) {
      cache.set(key, { value: result, cachedAt: Date.now(), ttlMs: options.ttlMs || defaultTtlMs });
    }
    return result;
  }

  function dashboard(options = {}){
    return request("/api/employee/dashboard-v2", { abortKey: "dashboard", ...options });
  }

  function attendanceToday(options = {}){
    return request("/api/attendance/today", { abortKey: "attendance_today", ...options });
  }

  function leaveMine(options = {}){
    return request("/api/leave/my", { abortKey: "leave_my", ...options });
  }

  function patrolStatus(options = {}){
    const routeId = options.routeId || options.route_id || "";
    const requestOptions = { ...options };
    delete requestOptions.routeId;
    delete requestOptions.route_id;
    const query = routeId ? `?route_id=${encodeURIComponent(routeId)}` : "";
    return request(`/api/patrol/status${query}`, { abortKey: "patrol_status", ...requestOptions });
  }

  function patrolOpsTimeline(options = {}){
    return request("/api/patrol_ops/timeline", { abortKey: "patrol_ops_timeline", ...options });
  }

  function personal(options = {}){
    return request("/api/employee/dashboard-v2/personal", { abortKey: "personal", ...options });
  }

  function setDashboardPayload(payload){
    window.__EMPLOYEE_DASHBOARD_V2__ = {
      ...(window.__EMPLOYEE_DASHBOARD_V2__ || {}),
      ...(payload || {}),
    };
    return window.__EMPLOYEE_DASHBOARD_V2__;
  }

  function getDashboardPayload(){
    return window.__EMPLOYEE_DASHBOARD_V2__ || {};
  }

  function invalidate(prefix){
    Array.from(cache.keys()).forEach((key) => {
      if (!prefix || key.includes(prefix)) cache.delete(key);
    });
  }

  window.EmployeeV2Api = {
    request,
    dashboard,
    attendance: { today: attendanceToday },
    leave: { mine: leaveMine },
    patrol: { status: patrolStatus },
    patrolOps: { timeline: patrolOpsTimeline },
    profile: { uploadPhoto: (formData) => window.EmployeeV2Utils?.uploadProfilePhoto?.(formData) },
    personal,
    cache: { invalidate },
    state: { getDashboardPayload, setDashboardPayload },
  };
})();
