(() => {
  if (window.HrisNotifications) return;
  const region = document.querySelector('[data-floating-notifications]');
  if (!region) return;
  const entries = new Map();
  const sources = new WeakMap();
  const normalizeTone = (value) => {
    if (['error', 'danger', 'err', 'is-error'].includes(value)) return 'error';
    if (['success', 'ok', 'is-success'].includes(value)) return 'success';
    return value === 'warning' ? 'warning' : 'info';
  };

  function syncLayer(raise = false) {
    // Native modal dialogs occupy the browser top layer and make body inert.
    // Keep feedback interactive inside the active dialog, then raise its popover.
    const modal = Array.from(document.querySelectorAll('dialog:modal')).at(-1);
    const parent = modal || document.body;
    const supportsPopover = typeof region.showPopover === 'function';
    if (region.parentElement !== parent) {
      if (supportsPopover && region.matches(':popover-open')) region.hidePopover();
      parent.append(region);
      raise = true;
    }
    if (!supportsPopover) return;
    region.setAttribute('popover', 'manual');
    if (!entries.size) {
      if (region.matches(':popover-open')) region.hidePopover();
    } else {
      if (raise && region.matches(':popover-open')) region.hidePopover();
      if (!region.matches(':popover-open')) region.showPopover();
    }
  }

  function dismiss(node) {
    const entry = entries.get(node);
    if (!entry) return;
    clearTimeout(entry.timer);
    if (node.contains(document.activeElement) && entry.returnFocus?.isConnected) entry.returnFocus.focus();
    entries.delete(node);
    node.remove();
    syncLayer();
  }

  function resume(node, reason) {
    const entry = entries.get(node);
    if (!entry) return;
    entry.pauses.delete(reason);
    if (entry.persistent || entry.pauses.size || entry.timer) return;
    entry.started = Date.now();
    entry.timer = setTimeout(() => dismiss(node), entry.remaining);
  }

  function pause(node, reason) {
    const entry = entries.get(node);
    if (!entry) return;
    entry.pauses.add(reason);
    if (!entry.timer) return;
    clearTimeout(entry.timer);
    entry.timer = null;
    entry.remaining = Math.max(0, entry.remaining - (Date.now() - entry.started));
  }

  function mount(node, options = {}) {
    const tone = node.dataset.notificationTone;
    const entry = {
      timer: null, started: 0, remaining: options.duration ?? 8000,
      persistent: options.persist ?? ['error', 'warning'].includes(tone),
      pauses: new Set(document.hidden ? ['document'] : []),
      sources: new Set(), returnFocus: document.activeElement,
    };
    entries.set(node, entry);
    const close = node.querySelector('[data-notification-close]');
    close.hidden = false;
    close.addEventListener('click', () => dismiss(node));
    node.addEventListener('mouseenter', () => pause(node, 'pointer'));
    node.addEventListener('mouseleave', () => resume(node, 'pointer'));
    node.addEventListener('focusin', (event) => {
      if (event.relatedTarget && !region.contains(event.relatedTarget)) entry.returnFocus = event.relatedTarget;
      pause(node, 'focus');
    });
    node.addEventListener('focusout', (event) => {
      if (!node.contains(event.relatedTarget)) resume(node, 'focus');
    });
    resume(node, 'initial');
    syncLayer(true);
    return node;
  }

  function show(message, type = 'info', options = {}) {
    const text = String(message ?? '').trim();
    if (!text) return null;
    const tone = normalizeTone(type);
    // Multiple views of one result (e.g. Payroll page + detail modal) share a card.
    for (const [node, entry] of entries) {
      if (node.dataset.notificationTone === tone && node.querySelector('.floating-notification__message').textContent === text) {
        clearTimeout(entry.timer);
        entry.timer = null;
        entry.remaining = options.duration ?? 8000;
        entry.persistent = entry.persistent || options.persist === true;
        resume(node, 'initial');
        syncLayer(true);
        return node;
      }
    }
    const node = document.createElement('div');
    node.className = 'floating-notification';
    node.dataset.notificationTone = tone;
    node.setAttribute('role', ['error', 'warning'].includes(tone) ? 'alert' : 'status');
    node.setAttribute('aria-atomic', 'true');
    const content = document.createElement('span');
    content.className = 'floating-notification__message';
    content.textContent = text;
    const close = document.createElement('button');
    close.className = 'floating-notification__close';
    close.type = 'button';
    close.dataset.notificationClose = '';
    close.setAttribute('aria-label', 'Tutup notifikasi');
    close.textContent = '×';
    node.append(content, close);
    region.append(node);
    return mount(node, options);
  }

  function syncSource(source) {
    const previous = sources.get(source);
    const message = source.textContent.trim();
    const visible = source.isConnected && !source.hidden && source.style.display !== 'none'
      && (source.dataset.floatingFeedback !== 'show' || source.classList.contains('show')) && message;
    if (previous) {
      const entry = entries.get(previous);
      if (entry) {
        entry.sources.delete(source);
        if (!visible && !entry.sources.size) dismiss(previous);
      }
      sources.delete(source);
    }
    if (!visible) return;
    const tone = source.dataset.error === 'true' ? 'error'
      : Array.from(source.classList).map(normalizeTone).find((value) => value !== 'info') || 'info';
    const node = show(message, tone, { persist: source.hasAttribute('data-notification-persist') || undefined });
    if (previous !== node) {
      const previousEntry = entries.get(previous);
      if (previousEntry && !previousEntry.sources.size) dismiss(previous);
    }
    entries.get(node).sources.add(source);
    sources.set(source, node);
  }

  region.querySelectorAll('.floating-notification').forEach((node) => mount(node));
  document.querySelectorAll('[data-floating-feedback]').forEach(syncSource);
  // Keep legacy handlers/IDs/DOM ownership intact; only forward opted-in feedback.
  new MutationObserver((records) => {
    const changed = new Set();
    let dialogChanged = false;
    for (const record of records) {
      const target = record.target.nodeType === Node.ELEMENT_NODE ? record.target : record.target.parentElement;
      if (record.attributeName === 'open' && target?.matches('dialog')) dialogChanged = true;
      const source = target?.closest('[data-floating-feedback]');
      if (source) changed.add(source);
      for (const node of [...record.addedNodes, ...record.removedNodes]) {
        if (node.nodeType !== Node.ELEMENT_NODE) continue;
        if (node.matches('dialog') || node.querySelector('dialog')) dialogChanged = true;
        if (node.matches('[data-floating-feedback]')) changed.add(node);
        node.querySelectorAll('[data-floating-feedback]').forEach((element) => changed.add(element));
      }
    }
    changed.forEach(syncSource);
    if (dialogChanged) syncLayer(true);
  }).observe(document.body, {
    subtree: true, childList: true, characterData: true, attributes: true,
    attributeFilter: ['class', 'style', 'hidden', 'data-error', 'open'],
  });
  document.addEventListener('visibilitychange', () => {
    for (const node of entries.keys()) document.hidden ? pause(node, 'document') : resume(node, 'document');
  });
  window.HrisNotifications = { show, dismiss };
})();
