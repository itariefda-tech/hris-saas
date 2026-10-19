(function () {
  function bindRosterContinuationBulk() {
    const bulkForm = document.querySelector('[data-roster-continuation-bulk-form]');
    if (!bulkForm || bulkForm.dataset.bound === '1') return;
    bulkForm.dataset.bound = '1';

    const cyclesField = bulkForm.querySelector('[data-roster-continuation-cycles]');
    const errorMessage = bulkForm.querySelector('[data-roster-continuation-bulk-error]');
    const submitButton = bulkForm.querySelector('button[type="submit"]');

    bulkForm.addEventListener('submit', (event) => {
      const forms = Array.from(document.querySelectorAll('[data-roster-continuation-form]'));
      const cycles = [];
      let message = '';

      if (forms.length < 2) {
        message = 'Preview semua siklus memerlukan sedikitnya dua pola aktif.';
      }

      forms.forEach((form) => {
        const templateId = form.querySelector('[name="template_id"]')?.value || '';
        const dateFrom = form.querySelector('[name="date_from"]')?.value || '';
        const dateTo = form.querySelector('[name="date_to"]')?.value || '';
        const crewIds = Array.from(form.querySelectorAll('[name="crew_ids"]:checked'))
          .map((input) => input.value);

        if (!templateId || !dateFrom || !dateTo) {
          message = 'Lengkapi tanggal dan pola pada setiap siklus terlebih dahulu.';
        } else if (!crewIds.length) {
          message = 'Pilih minimal satu regu pada setiap siklus untuk Preview Semua Siklus.';
        }

        cycles.push({ template_id: templateId, crew_ids: crewIds, date_from: dateFrom, date_to: dateTo });
      });

      if (!message && cycles.some((cycle) =>
        cycle.date_from !== cycles[0].date_from || cycle.date_to !== cycles[0].date_to
      )) {
        message = 'Samakan tanggal mulai dan selesai pada semua siklus untuk membuat preview bulk.';
      }

      if (message) {
        event.preventDefault();
        if (errorMessage) {
          errorMessage.textContent = message;
          errorMessage.hidden = false;
          errorMessage.focus();
        }
        return;
      }

      if (errorMessage) {
        errorMessage.textContent = '';
        errorMessage.hidden = true;
      }
      if (cyclesField) cyclesField.value = JSON.stringify(cycles);
      if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = 'Menyiapkan Preview…';
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindRosterContinuationBulk, { once: true });
  } else {
    bindRosterContinuationBulk();
  }
})();
