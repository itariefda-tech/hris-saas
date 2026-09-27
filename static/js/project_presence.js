(() => {
  document.querySelectorAll('[data-project-presence-url]').forEach((header) => {
    if (header.dataset.presenceBound) return;
    const present = header.querySelector('[data-project-present]');
    const notArrived = header.querySelector('[data-project-not-arrived]');
    if (!present || !notArrived) return;
    header.dataset.presenceBound = 'true';
    const updated = header.querySelector('[data-project-presence-updated]');
    let stopped = false;
    let inFlight = false;
    let lifecycle = 0;
    let timer;
    let controller;
    const schedule = () => {
      clearTimeout(timer);
      if (!stopped && header.isConnected) timer = setTimeout(refresh, 60000);
    };
    const refresh = async () => {
      if (stopped || !header.isConnected || inFlight) return;
      if (!document.hidden) {
        inFlight = true;
        const generation = lifecycle;
        const requestController = new AbortController();
        controller = requestController;
        const timeout = setTimeout(() => requestController.abort(), 15000);
        const isCurrent = () => !stopped && header.isConnected && generation === lifecycle;
        try {
          const response = await fetch(header.dataset.projectPresenceUrl, {
            credentials: 'same-origin', cache: 'no-store',
            headers: { Accept: 'application/json' }, signal: requestController.signal,
          });
          if (!response.ok || response.redirected) throw new Error('Presence unavailable');
          const data = await response.json();
          if (!Number.isInteger(data.present) || data.present < 0 ||
              !Number.isInteger(data.not_arrived) || data.not_arrived < 0 ||
              typeof data.updated_at !== 'string') throw new Error('Invalid presence');
          if (!isCurrent()) return;
          present.textContent = data.present;
          notArrived.textContent = data.not_arrived;
          if (updated) updated.textContent = `Diperbarui ${data.updated_at} · otomatis setiap 60 detik`;
        } catch (error) {
          if (isCurrent()) {
            present.textContent = '—';
            notArrived.textContent = '—';
            if (updated) updated.textContent = 'Data kehadiran belum tersedia · mencoba lagi dalam 60 detik';
          }
        } finally {
          clearTimeout(timeout);
          // An aborted request from before bfcache restore must not own the new timer.
          if (generation === lifecycle) {
            inFlight = false;
            controller = null;
            schedule();
          }
        }
      } else {
        schedule();
      }
    };
    schedule();
    window.addEventListener('pagehide', () => {
      stopped = true;
      lifecycle += 1;
      inFlight = false;
      clearTimeout(timer);
      controller?.abort();
    });
    window.addEventListener('pageshow', (event) => {
      if (event.persisted && stopped) { stopped = false; refresh(); }
    });
  });
})();
