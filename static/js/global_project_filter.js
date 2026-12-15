/**
 * HRIS Global Project Filter State & Shared Application Context
 * Synchronizes selected operational project (sites.id) across global dashboard pages.
 */
(() => {
  'use strict';

  const STORAGE_KEY = 'hris_global_site_id';
  const GLOBAL_MODULE_PATHS = new Set([
    '/dashboard/admin/attendance',
    '/dashboard/admin/approvals',
    '/dashboard/approvals/attendance-bulk',
    '/dashboard/admin/payroll',
    '/dashboard/admin/rosters',
    '/dashboard/admin/rosters/add',
    '/dashboard/admin/policies',
    '/dashboard/admin/employee-capabilities',
    '/dashboard/admin/timesheets',
    '/dashboard/admin/overtime',
    '/dashboard/admin/work-time/review',
    '/dashboard/admin/work-time-review',
    '/dashboard/admin/work-time/reconciliation',
    '/dashboard/admin/work-time-reconciliation',
    '/dashboard/admin/employees/movement-status',
    '/dashboard/admin/communication',
    '/dashboard/admin/guard-tour',
    '/dashboard/admin/patroli-ops'
  ]);

  function getStoredSiteId() {
    try {
      return sessionStorage.getItem(STORAGE_KEY) || localStorage.getItem(STORAGE_KEY) || null;
    } catch (_) {
      return null;
    }
  }

  function setStoredSiteId(siteId) {
    if (!siteId) {
      clearStoredSiteId();
      return;
    }
    const idStr = String(siteId).trim();
    try {
      sessionStorage.setItem(STORAGE_KEY, idStr);
      localStorage.setItem(STORAGE_KEY, idStr);
    } catch (_) {}
  }

  function clearStoredSiteId() {
    try {
      sessionStorage.removeItem(STORAGE_KEY);
      localStorage.removeItem(STORAGE_KEY);
    } catch (_) {}
  }

  function syncFromCurrentPage() {
    try {
      const urlParams = new URLSearchParams(window.location.search);
      if (urlParams.has('site_id')) {
        const querySiteId = urlParams.get('site_id');
        if (querySiteId && querySiteId.trim() !== '') {
          setStoredSiteId(querySiteId.trim());
          return;
        } else {
          // Explicitly cleared (?site_id=)
          clearStoredSiteId();
          return;
        }
      }

      // If no query parameter, check any project selector on the page
      const activeSelect = document.querySelector(
        'form[data-global-project-filter] select[name="site_id"], #attendance-project-filter, #manual-approval-project-filter, #payrollProjectSelect, #communication-project-filter, select[name="site_id"]'
      );
      if (activeSelect && activeSelect.value && activeSelect.value.trim() !== '') {
        setStoredSiteId(activeSelect.value.trim());
      }
    } catch (_) {}
  }

  function initSelectListeners() {
    document.addEventListener('change', (event) => {
      const target = event.target;
      if (!(target instanceof HTMLSelectElement)) return;
      if (target.name === 'site_id' || target.closest('[data-global-project-filter]')) {
        const val = target.value ? target.value.trim() : '';
        if (val) {
          setStoredSiteId(val);
        } else {
          clearStoredSiteId();
        }
      }
    }, true);
  }

  function initLinkPropagation() {
    document.addEventListener('click', (event) => {
      const link = event.target.closest('a[href]');
      if (!link) return;
      const rawHref = link.getAttribute('href');
      if (!rawHref || rawHref.startsWith('#') || rawHref.startsWith('javascript:')) return;

      try {
        const targetUrl = new URL(link.href, window.location.origin);
        if (GLOBAL_MODULE_PATHS.has(targetUrl.pathname)) {
          // If the link does not specify site_id and user has a stored site_id, propagate it
          const activeSite = getStoredSiteId();
          if (activeSite && !targetUrl.searchParams.has('site_id')) {
            targetUrl.searchParams.set('site_id', activeSite);
            link.href = targetUrl.pathname + targetUrl.search + targetUrl.hash;
          }
        }
      } catch (_) {}
    }, true);
  }

  // Public API
  window.HrisGlobalProjectFilter = {
    getActiveSiteId: getStoredSiteId,
    setActiveSiteId: setStoredSiteId,
    clearActiveSiteId: clearStoredSiteId
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      syncFromCurrentPage();
      initSelectListeners();
      initLinkPropagation();
    });
  } else {
    syncFromCurrentPage();
    initSelectListeners();
    initLinkPropagation();
  }
})();
