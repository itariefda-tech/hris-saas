(() => {
  document.querySelectorAll('[data-pkwt-root]').forEach(root => {
    if (root.dataset.pkwtPdfExportReady === '1') return;
    root.dataset.pkwtPdfExportReady = '1';

    const dialog = document.querySelector('[data-pkwt-wage-dialog]');
    const form = dialog?.querySelector('[data-pkwt-wage-form]');
    const wageInput = form?.elements.namedItem('wage_amount');
    const employeeLabel = dialog?.querySelector('[data-pkwt-wage-employee]');
    const note = root.querySelector('[data-pkwt-note]');
    let pendingContractId = null;

    if (!dialog || !form || !wageInput || !employeeLabel) return;

    function scopedUrl(path) {
      const siteId = root.dataset.projectSiteId;
      if (!siteId) return path;
      const url = new URL(path, window.location.origin);
      url.searchParams.set('site_id', siteId);
      if (root.dataset.pkwtProjectContext === '1') url.searchParams.set('project_site_id', siteId);
      return url.pathname + url.search;
    }

    function downloadBlob(blob, filename) {
      const objectUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = objectUrl;
      link.download = filename;
      link.hidden = true;
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
    }

    function responseFilename(response, fallback) {
      const disposition = response.headers.get('Content-Disposition') || '';
      const encoded = disposition.match(/filename\*=UTF-8''([^;]+)/i);
      const plain = disposition.match(/filename="?([^";]+)"?/i);
      try {
        return encoded ? decodeURIComponent(encoded[1]) : plain?.[1] || fallback;
      } catch {
        return plain?.[1] || fallback;
      }
    }

    async function requestPdf(url, options, fallbackName) {
      const headers = { ...(options.headers || {}) };
      const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
      if (csrfToken && options.method !== 'GET') headers['X-CSRF-Token'] = csrfToken;
      const response = await fetch(scopedUrl(url), { ...options, headers });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(payload.message || payload.code || 'PKWT_PDF_EXPORT_FAILED');
      }
      const blob = await response.blob();
      downloadBlob(blob, responseFilename(response, fallbackName));
    }

    function openWageDialog(button) {
      if (root.dataset.pkwtCanGenerate !== '1') return;
      pendingContractId = button.dataset.exportPdf;
      employeeLabel.textContent = button.dataset.employeeName || 'Employee';
      wageInput.value = '';
      dialog.showModal();
      wageInput.focus();
    }

    root.addEventListener('click', async event => {
      const exportButton = event.target.closest('[data-export-pdf]');
      if (exportButton) {
        openWageDialog(exportButton);
        return;
      }

      const existingPdfButton = event.target.closest('[data-pkwt-download-pdf]');
      if (!existingPdfButton) return;
      existingPdfButton.disabled = true;
      try {
        await requestPdf(
          `/api/employment-contracts/${existingPdfButton.dataset.pkwtDownloadPdf}/document.pdf`,
          { method: 'GET', headers: { Accept: 'application/pdf' } },
          'PKWT.pdf'
        );
      } catch (error) {
        if (note) note.textContent = error.message;
      } finally {
        existingPdfButton.disabled = false;
      }
    });

    dialog.querySelector('[data-pkwt-wage-cancel]')?.addEventListener('click', () => dialog.close());
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (!pendingContractId || !form.reportValidity()) return;
      const submitButton = form.querySelector('button[type="submit"]');
      submitButton.disabled = true;
      if (note) note.textContent = 'Menyiapkan PDF PKWT...';
      try {
        await requestPdf(
          `/api/employment-contracts/${pendingContractId}/export-pdf`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/pdf' },
            body: JSON.stringify({ wage_amount: wageInput.value })
          },
          'PKWT.pdf'
        );
        dialog.close();
        if (note) note.textContent = 'PDF PKWT berhasil diekspor.';
        root.querySelector('[data-pkwt-refresh]')?.click();
      } catch (error) {
        if (note) note.textContent = error.message;
      } finally {
        submitButton.disabled = false;
      }
    });
  });
})();
