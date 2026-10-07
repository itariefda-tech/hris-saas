/* Shared Roster/Attendance display preference; never writes domain records.
 * Keep the v1 roster storage key so existing operator order survives upgrades.
 */
(function () {
  document.querySelectorAll('[data-matrix-reorderable], [data-roster-matrix-reorderable]').forEach(shell => {
    if (shell.dataset.orderBound === 'true') return;
    const body = shell.querySelector('tbody');
    if (!body) return;
    shell.dataset.orderBound = 'true';
    const storageKey = shell.dataset.orderStorageKey;
    const status = shell.querySelector('[data-matrix-order-status]');
    const rows = () => Array.from(body.querySelectorAll('[data-matrix-row]'));
    const legacyKeys = new Map();
    rows().forEach(row => {
      const alias = row.dataset.orderLegacyKey;
      if (!alias) return;
      if (!legacyKeys.has(alias)) legacyKeys.set(alias, row.dataset.employeeKey);
      else if (legacyKeys.get(alias) !== row.dataset.employeeKey) legacyKeys.set(alias, null);
    });
    let saved = [];
    const read = () => {
      saved = [];
      try {
        const value = JSON.parse(localStorage.getItem(storageKey) || '[]');
        if (Array.isArray(value)) saved = [...new Set(value.filter(key => typeof key === 'string')
          .map(key => legacyKeys.get(key) || key))];
      } catch (_) { /* A missing or damaged preference must not block the matrix. */ }
    };
    read();

    const sync = () => {
      const current = rows();
      current.forEach((row, index) => {
        row.querySelector('[data-matrix-row-number]').textContent = String(index + 1);
        row.querySelector('[data-matrix-row-move="up"]').disabled = index === 0;
        row.querySelector('[data-matrix-row-move="down"]').disabled = index === current.length - 1;
      });
    };
    const persist = message => {
      // Another open matrix may have changed the same Project preference.
      read();
      const visible = rows().map(row => row.dataset.employeeKey);
      const visibleSet = new Set(visible);
      const remaining = [...visible];
      // Keep absent employees in their slots when another period has fewer rows.
      saved = saved.map(key => visibleSet.has(key) ? remaining.shift() : key).concat(remaining);
      try {
        if (storageKey) localStorage.setItem(storageKey, JSON.stringify(saved));
        if (status) status.textContent = message;
      } catch (_) {
        if (status) {
          status.classList.remove('sr-only');
          status.textContent = 'Urutan berubah, tetapi browser tidak dapat menyimpannya. Izinkan penyimpanan browser agar urutan bertahan setelah reload.';
        }
      }
    };
    const restore = () => {
      const byKey = new Map(rows().map(row => [row.dataset.employeeKey, row]));
      saved.forEach(key => {
        const row = byKey.get(key);
        if (row) { body.appendChild(row); byKey.delete(key); }
      });
      byKey.forEach(row => body.appendChild(row));
      sync();
    };
    restore();
    window.addEventListener('storage', event => {
      if (event.key !== storageKey) return;
      saved = [];
      read(); restore();
      if (status) status.textContent = 'Urutan Employee diperbarui dari matriks Project ini.';
    });
    window.addEventListener('pageshow', () => { read(); restore(); });

    shell.addEventListener('click', event => {
      if (event.target.closest('[data-matrix-sort-name]')) {
        rows().sort((a, b) => a.querySelector('.matrix-emp-name').textContent.trim()
          .localeCompare(b.querySelector('.matrix-emp-name').textContent.trim(), 'id', {sensitivity: 'base', numeric: true}))
          .forEach(row => body.appendChild(row));
        sync(); persist('Urutan Employee A–Z disimpan untuk Project ini.');
        return;
      }
      const button = event.target.closest('[data-matrix-row-move]');
      if (!button || button.disabled) return;
      const row = button.closest('[data-matrix-row]');
      const current = rows();
      const index = current.indexOf(row);
      const delta = (button.dataset.matrixRowMove === 'up' ? -1 : 1) * (event.shiftKey ? 5 : 1);
      const target = Math.max(0, Math.min(current.length - 1, index + delta));
      if (target === index) return;
      body.insertBefore(row, target < index ? current[target] : current[target].nextSibling);
      sync();
      persist(`${row.querySelector('.matrix-emp-name').textContent.trim()} dipindahkan ke urutan ${target + 1}.`);
      const focusTarget = button.disabled ? row.querySelector('[data-matrix-row-move]:not(:disabled)') : button;
      focusTarget?.focus({preventScroll: true});
    });
  });
})();
