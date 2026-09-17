(() => {
  document.querySelectorAll('[data-project-presence-url]').forEach((header) => {
    if (header.dataset.presenceBound) return;
    header.dataset.presenceBound = 'true';
    const updated = header.querySelector('[data-project-presence-updated]');
    let stopped = false;
    let timer;
    let controller;
    const refresh = async () => {
      if (stopped || !header.isConnected) return;
      if (!document.hidden) {
        controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 15000);
        try {
          const response = await fetch(header.dataset.projectPresenceUrl, {
            credentials: 'same-origin', cache: 'no-store',
            headers: { Accept: 'application/json' }, signal: controller.signal,
          });
          if (!response.ok || response.redirected) throw new Error('Presence unavailable');
          const data = await response.json();
          if (!Number.isInteger(data.present) || data.present < 0 ||
              !Number.isInteger(data.not_arrived) || data.not_arrived < 0 ||
              typeof data.updated_at !== 'string') throw new Error('Invalid presence');
          header.querySelector('[data-project-present]').textContent = data.present;
          header.querySelector('[data-project-not-arrived]').textContent = data.not_arrived;
          updated.textContent = `Diperbarui ${data.updated_at} · otomatis setiap 60 detik`;
        } catch (error) {
          if (!stopped) {
            header.querySelector('[data-project-present]').textContent = '—';
            header.querySelector('[data-project-not-arrived]').textContent = '—';
            updated.textContent = 'Data kehadiran belum tersedia · mencoba lagi dalam 60 detik';
          }
        } finally {
          clearTimeout(timeout);
        }
      }
      if (!stopped) timer = setTimeout(refresh, 60000);
    };
    timer = setTimeout(refresh, 60000);
    window.addEventListener('pagehide', () => {
      stopped = true;
      clearTimeout(timer);
      controller?.abort();
    });
    window.addEventListener('pageshow', (event) => {
      if (event.persisted && stopped) { stopped = false; refresh(); }
    });
  });
})();
