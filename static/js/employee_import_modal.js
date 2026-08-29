(() => {
  const modal = document.querySelector('[data-employee-import-modal]');
  const openButton = document.querySelector('[data-employee-import-open]');
  const closeButton = modal?.querySelector('[data-employee-import-close]');
  const content = modal?.querySelector('[data-employee-import-modal-content]');
  if (!modal || !content) return;

  let loading = null;
  let returnFocus = null;

  const importUrl = () => {
    const url = new URL(modal.dataset.contentUrl, window.location.origin);
    const current = new URL(window.location.href);
    ['batch_id', 'view', 'selected'].forEach((key) => {
      const value = current.searchParams.get(key);
      if (value) url.searchParams.set(key, value);
    });
    return url;
  };

  const loadWorkspace = async () => {
    if (modal.dataset.loaded === 'true') return;
    if (loading) return loading;
    loading = (async () => {
      const response = await fetch(importUrl(), { credentials: 'same-origin', headers: { Accept: 'text/html' } });
      if (!response.ok) throw new Error(`Workspace Import gagal dimuat (${response.status}).`);
      content.innerHTML = await response.text();
      modal.dataset.loaded = 'true';
      await new Promise((resolve, reject) => {
        const existing = document.querySelector('script[data-employee-import-runtime]');
        if (existing) { resolve(); return; }
        const script = document.createElement('script');
        script.src = modal.dataset.runtimeUrl;
        script.dataset.employeeImportRuntime = 'true';
        script.onload = resolve;
        script.onerror = () => reject(new Error('Runtime Import gagal dimuat.'));
        document.body.appendChild(script);
      });
    })();
    try { await loading; }
    catch (error) {
      content.innerHTML = `<div class="alert error" role="alert">${String(error.message || error)}</div>`;
      loading = null;
      throw error;
    }
  };

  const syncUrl = (open, mode = 'push') => {
    const url = new URL(window.location.href);
    if (open) url.searchParams.set('import', '1');
    else ['import', 'batch_id', 'view', 'selected'].forEach((key) => url.searchParams.delete(key));
    history[`${mode}State`]({ employeeImportOpen: open }, '', url);
  };

  const openModal = async ({ updateHistory = true } = {}) => {
    returnFocus = document.activeElement;
    if (!modal.open) modal.showModal();
    if (updateHistory) syncUrl(true);
    try { await loadWorkspace(); }
    catch (_error) { /* The modal already exposes an actionable load error. */ }
  };

  const closeModal = ({ updateHistory = true } = {}) => {
    if (modal.open) modal.close();
    if (updateHistory) syncUrl(false, 'replace');
    if (returnFocus instanceof HTMLElement) returnFocus.focus();
  };

  openButton?.addEventListener('click', () => openModal());
  closeButton?.addEventListener('click', () => closeModal());
  modal.addEventListener('click', (event) => { if (event.target === modal) closeModal(); });
  modal.addEventListener('cancel', (event) => { event.preventDefault(); closeModal(); });
  window.addEventListener('popstate', () => {
    const shouldOpen = new URL(window.location.href).searchParams.get('import') === '1';
    if (shouldOpen) openModal({ updateHistory: false });
    else if (modal.open) closeModal({ updateHistory: false });
  });

  if (new URL(window.location.href).searchParams.get('import') === '1') {
    openModal({ updateHistory: false });
  }
})();
